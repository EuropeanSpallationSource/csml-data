from functools import cached_property
from typing import Sequence

import numpy as np
import p4p  # type: ignore
import pyarrow as pa  # type: ignore

from csml_data import _arrow_types, _p4p_types
from csml_data._utils import get_subclasses
from csml_data.data_type import (
    ArrayType,
    DataType,
    ScalarType,
    StructType,
    VariantType,
)


class ConvertorBase:
    """Convert between p4p and arrow."""

    data_type: DataType

    @classmethod
    def validate(cls, __type: DataType) -> bool:
        """Test wether type is accepted."""
        return False

    @cached_property
    def arrow_data_type(self) -> pa.DataType:
        return _arrow_types.from_data_type(self.data_type)

    @cached_property
    def p4p_data_type(self):
        return _p4p_types.from_data_type(self.data_type)

    def __init__(self, obj: DataType):
        self.data_type = obj

    def arrow_scalar2p4p(
        self, __value: pa.Scalar
    ) -> p4p.Value | int | float | str | bool | np.ndarray:
        """Convert arrow values to p4p.Value or python types."""
        return __value.as_py()

    def p4p2arrow_scalar(self, __value, /) -> pa.Scalar:
        """Convert p4p.Value or python types to arrow scalars."""
        result = pa.scalar(__value, self.arrow_data_type)
        return result

    def list2arrow_array(self, __value, /) -> pa.Array:
        """Convert list of p4p.Value or python types to arrow arrays."""
        result = pa.scalar(__value, self.arrow_data_type)
        return result


class ConvertorFactory:

    def __init__(self, root: type[ConvertorBase]):
        self.root: type[ConvertorBase] = root
        self._mapping: dict[DataType, ConvertorBase] = {}

    def default(self, data_type: DataType) -> ConvertorBase:
        for subclass in get_subclasses(self.root):
            assert issubclass(subclass, self.root)
            if subclass.validate(data_type):
                return subclass(data_type)
        raise NotImplementedError(f"{data_type} is not accepted by {self.root}")

    def validate(self, data_type: DataType) -> bool:
        try:
            self[data_type]
            return True
        except NotImplementedError:
            return False

    def __getitem__(self, obj: DataType) -> ConvertorBase:
        return self._mapping.setdefault(obj, self.default(obj))


convertor = ConvertorFactory(ConvertorBase)


class ScalarConvertor(ConvertorBase):
    """Convertor for scalar types.

    TODO: Create separat codecs for all scalar types?
    TODO: p4p.Values does not accept numpy generic types.
    (although it accepts numpy ndarray for array data).
    This imply that data will be copied and that information about the type
    will be lost for variant types.
    """

    @classmethod
    def validate(cls, __type: DataType) -> bool:
        return isinstance(__type, ScalarType)

    def arrow_scalar2p4p(self, __value: pa.Scalar):
        # TODO: When p4p.Value accepts numpy generic types, change line below to
        # return pa.array([__value],self.data_type).to_pandas()[0]
        return __value.as_py()

    def p4p2arrow_scalar(self, __value: int | bool | str | float, /) -> pa.Scalar:
        # if __value is None:
        #    return None
        result = pa.scalar(__value, self.arrow_data_type)
        return result

    def list2arrow_array(
        self, __value: list[int] | list[bool] | list[str] | list[float]
    ):
        result = super().list2arrow_array(__value)
        return result


class ArrayConvertor(ConvertorBase):

    @cached_property
    def is_struct_array(self):
        return self.data_type.is_struct_array()

    @classmethod
    def validate(cls, __type: DataType) -> bool:
        if isinstance(__type, ArrayType):
            return all([convertor.validate(f.data_type) for f in __type.fields])
        return False

    def arrow_scalar2p4p(
        self, __value: pa.ListScalar, /
    ) -> list[p4p.Value] | list[int] | list[float] | list[str] | list[bool]:

        # if __value is None:
        #    return None
        return __value.as_py()

    def p4p2arrow_scalar(
        self,
        __value: list[int] | list[float] | list[str] | list[bool] | list[p4p.Value],
    ) -> pa.ListScalar:
        return super().p4p2arrow_scalar(__value)

    def list2arrow_array(self, __value: list[np.ndarray]) -> pa.Array:
        # TODO: After inconsistency in optional list in p4p is fixed,
        # ([] instead of None for Optional[Array[String]] in p4p),remove method.
        # if __value is None or len(__value) == 0:
        #    return None
        result = super().list2arrow_array(__value)
        return result


class StructConvertor(ConvertorBase):

    @classmethod
    def validate(cls, __type: DataType) -> bool:
        if isinstance(__type, StructType):
            return all([convertor.validate(f.data_type) for f in __type.fields])
        return False

    @cached_property
    def codecs(self):
        return dict(self.items())

    def items(self):
        return [(f.name, convertor[f.data_type]) for f in self.data_type.fields]

    @cached_property
    def required(self):
        return tuple(f.name for f in self.data_type.fields if not f.is_optional())

    def arrow_scalar2p4p(self, __value: pa.StructScalar) -> p4p.Value:
        assert isinstance(__value, pa.StructScalar)
        cods = self.codecs
        __value = {k: cods[k].arrow_scalar2p4p(v) for k, v in __value.items()}
        __type = p4p.Type(
            [(k, t) for k, t in self.p4p_data_type.items() if k in __value],
            id=self.p4p_data_type.getID(),
        )
        # __type = self.p4p_data_type
        result = p4p.Value(__type, __value)
        return result

    def arrow_fields(self, names) -> list[pa.Field]:
        fields = [
            pa.field(
                f.name,
                _arrow_types.from_data_type(f.data_type),
                f.optional,
            )
            for f in self.data_type.fields
            if f.name in names
        ]
        return fields

    def arrow_data_type_from_keys(self, keys) -> pa.StructType:
        fields = self.arrow_fields(keys)
        arrow_data_type = pa.struct(fields)
        return arrow_data_type

    def list2arrow_array(self, __value: list[p4p.Value]) -> pa.StructArray:
        # TODO: implement for p4p.Values for different data types.
        value = [v.todict() for v in __value]
        names = value[0].keys()
        fields = self.arrow_fields(names)
        dtype = pa.struct(fields)
        return pa.array(value, dtype)

    def p4p2arrow_scalar(self, __value: p4p.Value) -> pa.StructScalar:
        value = __value.todict()
        names = value.keys()
        fields = self.arrow_fields(names)
        dtype = pa.struct(fields)
        return pa.scalar(value, dtype)


class VariantConvertor(ConvertorBase):

    @classmethod
    def validate(cls, __type: DataType) -> bool:
        if isinstance(__type, VariantType):
            return all([convertor.validate(f.data_type) for f in __type.fields])
        return False

    def arrow_scalar2p4p(self, __value: dict) -> p4p.Value:
        raise NotImplementedError

    def list2arrow_array(
        self, __value: Sequence[p4p.Value | int | float | str | bool | np.ndarray]
    ) -> pa.Array:
        raise NotImplementedError

    def p4p2arrow(
        self, __value: p4p.Value | int | float | str | bool | np.ndarray
    ) -> pa.Scalar:
        raise NotImplementedError
