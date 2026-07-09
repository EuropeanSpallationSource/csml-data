"""Conversion between p4p and PyArrow.

This module converts p4p Values to and from PyArrow arrays and scalars.
The conversion is designed to minimise data copies:

* **p4p → Arrow (reading):** Struct fields are extracted column-by-column
  rather than converting each p4p.Value to a dict.  Numeric array fields
  backed by pvxs ``shared_array`` pass through as numpy views, so
  ``pa.array`` can consume them without an extra copy.
* **Arrow → p4p (writing):** Numeric array fields are extracted from Arrow
  buffers as zero-copy numpy views via ``to_numpy(zero_copy_only=True)``
  and handed directly to p4p, avoiding an intermediate Python list of
  boxed scalars.  String arrays fall back to ``.as_py()``.
"""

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


class ConverterBase(Generic[T]):
    """Convert between p4p and arrow."""

    data_type: T

    @classmethod
    def validate(cls, __type) -> TypeGuard[T]:
        """Test wether type is accepted."""
        return False

    @cached_property
    def arrow_data_type(self) -> pa.DataType:
        """The pyarrow datatype."""
        return _arrow_types.to_arrow_type(self.data_type)

    @cached_property
    def p4p_data_type(self):
        """The p4p datatype."""
        return _p4p_types.to_p4p_type(self.data_type)

    def __init__(self, data_type: T):
        self.data_type = data_type

    def arrow_to_p4p(self, __value: pa.Scalar, /):
        """Convert arrow values to p4p.Value or python types."""
        return __value.as_py()

    def p4p_to_arrow(self, __value, /) -> pa.Scalar:
        """Convert p4p.Value or python types to arrow scalars."""
        result = pa.scalar(__value, self.arrow_data_type)
        return result

    def p4p_list_to_arrow(self, __value, /) -> pa.ListScalar:
        """Convert list of p4p.Value or python types to arrow list."""
        result = pa.scalar(__value, self.arrow_data_type)
        return result


class ConverterFactory:
    """Factory for converting between p4p and arrow."""

    def __init__(self, root: type[ConverterBase]):
        self.root: type[ConverterBase] = root
        self._mapping: dict[DataType, ConverterBase] = {}

    def default(self, data_type: DataType) -> ConverterBase:
        """Return default converter

        Args:
            data_type (DataType): The datatype.

        Raises:
            NotImplementedError: If datatype is not accepted by the root

        Returns:
            ConverterBase: The converter.
        """
        for subclass in get_subclasses(self.root):
            assert issubclass(subclass, self.root)
            if subclass.validate(data_type):
                return subclass(data_type)
        raise NotImplementedError(f"{data_type} is not accepted by {self.root}")

    def __getitem__(self, obj: DataType) -> ConverterBase:
        try:
            return self._mapping[obj]
        except KeyError:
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


converter = ConverterFactory(ConverterBase)


class ScalarConverter(ConverterBase[ScalarType]):
    """Converter for scalar types."""

    # FUTURE: Create separat converter for all scalar types?
    # FUTURE: p4p.Values does not accept numpy generic types.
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
    def arrow_to_p4p(self, __value: pa.Scalar, /) -> int | str | float | bool:
        # FUTURE: Overload methods to show types.
        # FUTURE: When p4p.Value accepts numpy generic types: change the return below
        # return pa.array([__value],self.data_type).to_pandas()[0]
        return super().arrow_to_p4p(__value)

    @override
    def p4p_to_arrow(self, __value: int | bool | str | float, /) -> pa.Scalar:
        # if __value is None:
        #    return None
        result = super().p4p_to_arrow(__value)
        return result

    @override
    def p4p_list_to_arrow(
        self, __value: list[int] | list[bool] | list[str] | list[float], /
    ) -> pa.ListScalar:
        result = super().p4p_list_to_arrow(__value)
        return result


class ArrayConverter(ConverterBase[ArrayType]):
    """Converter for array types."""

    @cached_property
    def is_struct_array(self):
        """Test if instance is struct array."""
        return isinstance(self.data_type.field.data_type, StructType)

    @classmethod
    def validate(cls, __type) -> TypeGuard[ArrayType]:
        return isinstance(__type, ArrayType) and converter.validate(
            __type.field.data_type
        )

    @cached_property
    @override
    def p4p_data_type(self) -> _p4p_types.P4pArray:
        return super().p4p_data_type

    @override
    def arrow_to_p4p(
        self, __value: pa.ListScalar, /
    ) -> np.ndarray | list[str] | list[p4p.Value]:
        # For numeric/boolean arrays, extract a numpy view (zero-copy from
        # Arrow buffer) instead of creating a Python list of boxed scalars.
        # p4p accepts numpy arrays directly for array fields.
        # String arrays don't support zero-copy and fall back to .as_py().
        try:
            return __value.values.to_numpy(zero_copy_only=True)
        except pa.lib.ArrowInvalid:
            return __value.as_py()

    @override
    def p4p_to_arrow(
        self,
        __value: list[int] | list[float] | list[str] | list[bool] | list[p4p.Value],
        /,
    ) -> pa.ListScalar:
        result = pa.scalar(__value, self.arrow_data_type)
        return result

    @override
    def p4p_list_to_arrow(self, __value: list[np.ndarray], /) -> pa.ListScalar:
        # FUTURE: After inconsistency in optional list in p4p is fixed,
        # ([] instead of None for Optional[Array[String]] in p4p),remove method.
        # if __value is None or len(__value) == 0:
        #    return None
        result = super().p4p_list_to_arrow(__value)
        return result


class StructConverter(ConverterBase[StructType]):
    """Converter for struct types.

    Converts p4p struct Values to/from Arrow StructArrays using a
    column-oriented strategy: each field is extracted across all rows into
    a single Arrow array, then assembled via
    ``pa.StructArray.from_arrays``.  This avoids creating one Python dict
    per row and lets ``pa.array`` receive numpy buffers from pvxs
    ``shared_array`` directly for numeric array fields.
    """

    @classmethod
    def validate(cls, __type: DataType) -> TypeGuard[StructType]:
        if isinstance(__type, StructType):
            return all(converter.validate(f.data_type) for f in __type.fields)
        return False

    @cached_property
    @override
    def p4p_data_type(self) -> p4p.Type:
        return super().p4p_data_type

    @cached_property
    def _converter(self):
        return dict(self._items())

    def _items(self):
        return [(f.name, converter[f.data_type]) for f in self.data_type.fields]

    @cached_property
    def _required(self):
        return tuple(f.name for f in self.data_type.fields if not f.optional)

    @override
    def arrow_to_p4p(self, __value: pa.StructScalar, /) -> p4p.Value:
        assert isinstance(__value, pa.StructScalar)
        cods = self._converter
        __value = {k: cods[k].arrow_to_p4p(v) for k, v in __value.items()}
        __type = p4p.Type(
            [(k, t) for k, t in self.p4p_data_type.items() if k in __value],
            id=self.p4p_data_type.getID(),
        )
        result = p4p.Value(__type, __value)
        return result

    def arrow_list_to_p4p(self, __value: pa.StructArray, /) -> list[p4p.Value]:
        """Convert a StructArray to a list of p4p.Values (column-oriented).

        Extracts each field column once, then assembles p4p Values row-by-row
        from pre-extracted column data — avoids repeated per-scalar
        ``.items()`` calls.
        """
        n = len(__value)
        if n == 0:
            return []
        cods = self._converter
        # Determine which fields are present in the Arrow array
        present_set = {__value.type.field(i).name
                       for i in range(__value.type.num_fields)}
        present = [k for k in cods if k in present_set]
        # Extract columns once
        col_data: dict[str, list] = {}
        for name in present:
            conv = cods[name]
            child = __value.field(name)
            if isinstance(conv, StructConverter):
                col_data[name] = conv.arrow_list_to_p4p(child)
            elif isinstance(conv, ArrayConverter):
                col_data[name] = [conv.arrow_to_p4p(child[i]) for i in range(n)]
            else:
                # Scalar: extract as python list
                col_data[name] = child.to_pylist()
        # Build p4p type for present fields
        p4p_type = p4p.Type(
            [(k, t) for k, t in self.p4p_data_type.items() if k in present_set],
            id=self.p4p_data_type.getID(),
        )
        # Assemble row-by-row from pre-extracted columns
        result = []
        for i in range(n):
            row = {k: col_data[k][i] for k in present if col_data[k][i] is not None}
            result.append(p4p.Value(p4p_type, row))
        return result

    def _arrow_fields(self, names) -> list[pa.Field]:
        fields = [
            pa.field(
                f.name,
                _arrow_types.to_arrow_type(f.data_type),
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
    def p4p_list_to_arrow(self, __value: list[p4p.Value], /) -> pa.StructArray:
        if not __value:
            return pa.array([], self.arrow_data_type)
        # Build one Arrow array per field (column-oriented) instead of
        # converting each p4p.Value to a dict first.  This avoids N*M
        # intermediate Python dict entries and lets pa.array handle numpy
        # buffers from pvxs shared_array directly.
        present = set(__value[0].type().keys())
        fields = self._arrow_fields(present)
        arrays = []
        for f in fields:
            name = f.name
            conv = self._converter[name]
            col = [v[name] for v in __value]
            if isinstance(conv, StructConverter):
                # Nested struct: recurse column-wise
                arrays.append(conv.p4p_list_to_arrow(col))
            else:
                # Scalars, arrays, strings — pa.array handles all of these
                # including None for nullable fields and numpy views from
                # pvxs shared_array.
                arrays.append(pa.array(col, type=f.type))
        return pa.StructArray.from_arrays(arrays, fields=fields)

    @override
    def p4p_to_arrow(self, __value: p4p.Value, /) -> pa.StructScalar:
        # Delegate to p4p_list_to_arrow and extract the single element,
        # avoiding todict().
        arr = self.p4p_list_to_arrow([__value])
        return arr[0]


class VariantConverter(ConverterBase[VariantType]):
    """Converter for Variant types.

    All conversion methods raise NotImplementedError because PyArrow's
    dense_union type cannot be converted to pandas (arrow#31211, open since
    2022) and pa.array() does not accept union type hints (arrow#19157, open
    since 2017). Parquet also has no union logical type (PARQUET-756).

    The schema and p4p type-code layers fully support variants and union
    arrays (e.g. Array[ScalarT] round-trips as p4p "av"), so the limitation
    is confined to the Arrow/pandas conversion step.

    FUTURE: Implement when PyArrow adds to_pandas() support for union types.
        Possible workarounds before that:
        - Use to_pylist() and reconstruct manually.
        - Flatten the union into separate nullable columns per variant member.
        - Encode as a struct with a type-tag column plus value columns.
    """

    @classmethod
    def validate(cls, __type: DataType) -> TypeGuard[VariantType]:
        if isinstance(__type, VariantType):
            return all(converter.validate(f.data_type) for f in __type.fields)
        return False

    @cached_property
    @override
    def p4p_data_type(self) -> _p4p_types.P4pVariant:
        return super().p4p_data_type

    @override
    def arrow_to_p4p(self, __value: dict, /) -> p4p.Value:
        raise NotImplementedError

    @override
    def p4p_list_to_arrow(
        self, __value: Sequence[p4p.Value | int | float | str | bool | np.ndarray], /
    ) -> pa.Array:
        raise NotImplementedError

    @override
    def p4p_to_arrow(
        self, __value: p4p.Value | int | float | str | bool | np.ndarray, /
    ) -> pa.Scalar:
        raise NotImplementedError
