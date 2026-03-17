# pylint: disable=fixme
"""Module for conversion between p4p and pyarrow"""

from functools import cached_property
from typing import Generic, Sequence, TypeGuard, TypeVar

import numpy as np
import p4p  # type: ignore
import pyarrow as pa  # type: ignore
from typing_extensions import override

from csml_data.convert import _arrow_types, _p4p_types
from csml_data.schema._utils import get_subclasses
from csml_data.schema.data_type import (
    ArrayType,
    DataType,
    ScalarType,
    StructType,
    VariantType,
)

T = TypeVar("T", bound=DataType)


class ConvertorBase(Generic[T]):
    """Convert between p4p and arrow."""

    data_type: T

    @classmethod
    def validate(cls, __type) -> TypeGuard[T]:
        """Test wether type is accepted."""
        return False

    @cached_property
    def arrow_data_type(self) -> pa.DataType:
        """The pyarrow datatype."""
        return _arrow_types.from_data_type(self.data_type)

    @cached_property
    def p4p_data_type(self):
        """The p4p datatype."""
        return _p4p_types.from_data_type(self.data_type)

    def __init__(self, data_type: T):
        self.data_type = data_type

    def arrow_scalar2p4p(self, __value: pa.Scalar, /):
        """Convert arrow values to p4p.Value or python types."""
        return __value.as_py()

    def p4p2arrow_scalar(self, __value, /) -> pa.Scalar:
        """Convert p4p.Value or python types to arrow scalars."""
        result = pa.scalar(__value, self.arrow_data_type)
        return result

    def list2arrow_list(self, __value, /) -> pa.ListScalar:
        """Convert list of p4p.Value or python types to arrow list."""
        result = pa.scalar(__value, self.arrow_data_type)
        return result


class ConvertorFactory:
    """Factory for converting between p4p and arrow."""

    def __init__(self, root: type[ConvertorBase]):
        self.root: type[ConvertorBase] = root
        self._mapping: dict[DataType, ConvertorBase] = {}

    def default(self, data_type: DataType) -> ConvertorBase:
        """Return default convertor

        Args:
            data_type (DataType): The datatype.

        Raises:
            NotImplementedError: If datatype is not accepted by the root

        Returns:
            ConvertorBase: The convertor.
        """
        for subclass in get_subclasses(self.root):
            assert issubclass(subclass, self.root)
            if subclass.validate(data_type):
                return subclass(data_type)
        raise NotImplementedError(f"{data_type} is not accepted by {self.root}")

    def __getitem__(self, obj: DataType) -> ConvertorBase:
        return self._mapping.setdefault(obj, self.default(obj))

    def validate(self, data_type: DataType) -> bool:
        """Test if class accepts the data_type

        Args:
            data_type (DataType): the datatype

        Returns:
            bool: True if data_type is accepted
        """
        try:
            self[data_type]  # pylint: disable= pointless-statement
            return True
        except NotImplementedError:
            return False


convertor = ConvertorFactory(ConvertorBase)


class ScalarConvertor(ConvertorBase[ScalarType]):
    """Convertor for scalar types."""

    # TODO: Create separat convertor for all scalar types?
    # TODO: p4p.Values does not accept numpy generic types.
    # (although it accepts numpy ndarray for array data).
    # This imply that data will be copied and that information about the type
    # will be lost for variant types.

    @classmethod
    def validate(cls, __type: DataType) -> TypeGuard[ScalarType]:
        return isinstance(__type, ScalarType)

    @cached_property
    @override
    def p4p_data_type(self) -> _p4p_types.P4pScalar:
        return super().p4p_data_type

    @override
    def arrow_scalar2p4p(self, __value: pa.Scalar, /) -> int | str | float | bool:
        # TODO: Overload methods to show types.
        # TODO: When p4p.Value accepts numpy generic types: Change retun statement below
        # return pa.array([__value],self.data_type).to_pandas()[0]
        return super().arrow_scalar2p4p(__value)

    @override
    def p4p2arrow_scalar(self, __value: int | bool | str | float, /) -> pa.Scalar:
        # if __value is None:
        #    return None
        result = super().p4p2arrow_scalar(__value)
        return result

    @override
    def list2arrow_list(
        self, __value: list[int] | list[bool] | list[str] | list[float], /
    ) -> pa.ListScalar:
        result = super().list2arrow_list(__value)
        return result


class ArrayConvertor(ConvertorBase[ArrayType]):
    """Convertor for array types."""

    @cached_property
    def is_struct_array(self):
        """Test if instance is struct array."""
        return isinstance(self.data_type.field.data_type, StructType)

    @classmethod
    def validate(cls, __type) -> TypeGuard[ArrayType]:
        return isinstance(__type, ArrayType) and convertor.validate(
            __type.field.data_type
        )

    @cached_property
    @override
    def p4p_data_type(self) -> _p4p_types.P4pArray:
        return super().p4p_data_type

    @override
    def arrow_scalar2p4p(
        self, __value: pa.ListScalar, /
    ) -> list[p4p.Value] | list[int] | list[float] | list[str] | list[bool]:

        # if __value is None:
        #    return None
        return __value.as_py()

    @override
    def p4p2arrow_scalar(
        self,
        __value: list[int] | list[float] | list[str] | list[bool] | list[p4p.Value],
        /,
    ) -> pa.ListScalar:
        result = pa.scalar(__value, self.arrow_data_type)
        return result

    @override
    def list2arrow_list(self, __value: list[np.ndarray], /) -> pa.ListScalar:
        # TODO: After inconsistency in optional list in p4p is fixed,
        # ([] instead of None for Optional[Array[String]] in p4p),remove method.
        # if __value is None or len(__value) == 0:
        #    return None
        result = super().list2arrow_list(__value)
        return result


class StructConvertor(ConvertorBase[StructType]):
    """Convertor for struct types."""

    @classmethod
    def validate(cls, __type: DataType) -> TypeGuard[StructType]:
        if isinstance(__type, StructType):
            return all(convertor.validate(f.data_type) for f in __type.fields)
        return False

    @cached_property
    @override
    def p4p_data_type(self) -> p4p.Type:
        return super().p4p_data_type

    @cached_property
    def _convertor(self):
        return dict(self._items())

    def _items(self):
        return [(f.name, convertor[f.data_type]) for f in self.data_type.fields]

    @cached_property
    def _required(self):
        return tuple(f.name for f in self.data_type.fields if not f.optional)

    @override
    def arrow_scalar2p4p(self, __value: pa.StructScalar, /) -> p4p.Value:

        assert isinstance(__value, pa.StructScalar)
        cods = self._convertor
        __value = {k: cods[k].arrow_scalar2p4p(v) for k, v in __value.items()}
        __type = p4p.Type(
            [(k, t) for k, t in self.p4p_data_type.items() if k in __value],
            id=self.p4p_data_type.getID(),
        )
        # __type = self.p4p_data_type
        result = p4p.Value(__type, __value)
        return result

    def _arrow_fields(self, names) -> list[pa.Field]:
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

    def _arrow_data_type_from_keys(self, keys) -> pa.StructType:
        fields = self._arrow_fields(keys)
        arrow_data_type = pa.struct(fields)
        return arrow_data_type

    @override
    def list2arrow_list(self, __value: list[p4p.Value], /) -> pa.StructArray:
        # TODO: implement for p4p.Values for different data types.
        value = [v.todict() for v in __value]
        if not value:
            return pa.array(value, self.arrow_data_type)
        names = value[0].keys()
        fields = self._arrow_fields(names)
        dtype = pa.struct(fields)
        return pa.array(value, dtype)

    @override
    def p4p2arrow_scalar(self, __value: p4p.Value, /) -> pa.StructScalar:
        value = __value.todict()
        names = value.keys()
        fields = self._arrow_fields(names)
        dtype = pa.struct(fields)
        return pa.scalar(value, dtype)


class VariantConvertor(ConvertorBase[VariantType]):
    """Convertr for Variant types"""

    @classmethod
    def validate(cls, __type: DataType) -> TypeGuard[VariantType]:
        if isinstance(__type, VariantType):
            return all(convertor.validate(f.data_type) for f in __type.fields)
        return False

    @cached_property
    @override
    def p4p_data_type(self) -> _p4p_types.P4pVariant:
        return super().p4p_data_type

    @override
    def arrow_scalar2p4p(self, __value: dict, /) -> p4p.Value:
        raise NotImplementedError

    @override
    def list2arrow_list(
        self, __value: Sequence[p4p.Value | int | float | str | bool | np.ndarray], /
    ) -> pa.Array:
        raise NotImplementedError

    @override
    def p4p2arrow_scalar(
        self, __value: p4p.Value | int | float | str | bool | np.ndarray, /
    ) -> pa.Scalar:
        raise NotImplementedError
