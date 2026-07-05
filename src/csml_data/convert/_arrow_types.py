"""Module for conversion to and from arrow types"""

# Schema subclasses below are pure data wrappers (no methods) — same pattern
# as the Scalar/Struct subclasses in csml_data.schema.normative_types.
# pylint: disable=too-few-public-methods

from typing import Optional

import pyarrow as pa  # type: ignore

from csml_data import _environment
from csml_data.schema.data_type import (
    ArrayField,
    ArrayType,
    DataType,
    ScalarType,
    Schema,
    StructField,
    StructFieldSchema,
    StructType,
    VariantType,
    match_schema,
)
from csml_data.schema.datamodel import Array, Struct, Variant
from csml_data.schema.normative_types import (
    Boolean,
    Byte,
    Double,
    Float,
    Int,
    Long,
    Scalar,
    Short,
    String,
    Time,
    UByte,
    UInt,
    ULong,
    UShort,
)


class Nanoseconds(Scalar):
    """Integer representing nanoseconds past Epoch."""


class Index(Struct):
    """Alternative structure to ``Time``.

    Folds ``Time.secondsPastEpoch + Time.nanoseconds`` into a single
    ``Nanoseconds`` ``value`` for the pandas/arrow representation. ``userTag``
    is kept alongside because the current EPICS spec nests it inside ``Time``.

    FUTURE: Revisit when the EPICS Normative Types spec makes
    ``Time.nanoseconds`` and ``Time.userTag`` optional (and likely hoists
    ``userTag`` to the parent struct, as explored in
    ``src/future/future_schema.py``). With that change ``Time`` could be emitted
    directly as ``pa.timestamp[s|ns]`` in the arrow layer, making
    ``_to_timestamp`` / ``_from_timestamp`` in
    ``csml_data.convert.p4p2pandas`` redundant.
    """

    value: Nanoseconds
    userTag: Int


scalar_to_arrow_type: dict[type[Scalar], pa.Scalar] = {
    String: pa.string(),
    Double: pa.float64(),
    Float: pa.float32(),
    ULong: pa.uint64(),
    Long: pa.int64(),
    UInt: pa.uint32(),
    Int: pa.int32(),
    UShort: pa.uint16(),
    Short: pa.int16(),
    UByte: pa.uint8(),
    Byte: pa.int8(),
    Boolean: pa.bool_(),
    Nanoseconds: pa.timestamp("ns", tz=_environment.TIMEZONE),
}

arrow_type_to_scalar = {v: k for k, v in scalar_to_arrow_type.items()}
# pandas >= 3.0 emits its default (Arrow-backed) string dtype as
# ``large_string`` in ``pa.Table.from_pandas``. Accept it as an alias on the
# way in; ``to_arrow_type`` keeps emitting plain ``string``.
arrow_type_to_scalar[pa.large_string()] = String


def to_arrow_type(data_type: DataType) -> pa.DataType:
    """Create an arrow data type.

    Args:
        data_type (DataType): A datatype representing a python schema.

    Raises:
        ValueError: If the Arrow type could not be created.

    Returns:
        pa.DataType: arrow datatype
    """
    if isinstance(data_type, ScalarType):
        return scalar_to_arrow_type[data_type.schema]  # type: ignore
    if isinstance(data_type, ArrayType):
        return pa.list_(to_arrow_type(data_type.field.data_type))
    if isinstance(data_type, StructType):
        pa_fields = [
            pa.field(f.name, to_arrow_type(f.data_type), f.optional)
            for f in data_type.fields
        ]
        return pa.struct(pa_fields)
    if isinstance(data_type, VariantType):
        pa_fields = [
            pa.field(f.name, to_arrow_type(f.data_type), False)
            for f in data_type.fields
        ]
        return pa.dense_union(pa_fields)
    raise NotImplementedError(f"{data_type=}")


def from_arrow_type(arrow_type: pa.DataType) -> DataType:
    """Convert an Arrow datatype to a datatype.

    Args:
        arrow_type (pa.DataType): The arrow datatype

    Raises:
        ValueError: If the arrow type could not be parsed.

    Returns:
        DataType: A datatype representing a python schema.
    """

    schema: Schema
    name: str
    if arrow_type in arrow_type_to_scalar:
        schema = arrow_type_to_scalar[arrow_type]
    elif isinstance(arrow_type, pa.StructType):
        struct_fields: dict[str, StructFieldSchema] = {}
        for pa_field in arrow_type.fields:
            name = pa_field.name
            struct_fields[name] = (
                Optional[from_arrow_type(pa_field.type).schema]  # type: ignore
                if pa_field.nullable
                else from_arrow_type(pa_field.type).schema
            )
        schema = match_schema(struct_fields, Struct)
    elif isinstance(arrow_type, pa.UnionType):
        variant_fields: dict[str, Schema] = {}
        for n in arrow_type.type_codes:
            pa_field = arrow_type.field(n)
            variant_field_schema: Schema = from_arrow_type(pa_field.type).schema
            name = pa_field.name
            variant_fields[name] = variant_field_schema
        schema = match_schema(variant_fields, Variant)
    elif isinstance(arrow_type, pa.ListType):
        array_field = from_arrow_type(arrow_type.value_field.type).schema
        assert ArrayField.is_valid(array_field)
        schema = Array[array_field]  # type: ignore
    else:
        raise ValueError(f"{arrow_type=} could not be parsed")
    return DataType(schema)


def _yield_pandas_fields(data_type: DataType, prefix: list[str], optional: bool):
    if data_type == DataType(Time):
        data_type = DataType(Index)
    if isinstance(data_type, StructType):
        for field in data_type.fields:
            yield from _yield_pandas_fields(
                field.data_type,
                prefix + [field.name],
                optional or field.optional,
            )
    else:
        yield prefix, Optional[data_type.schema] if optional else data_type.schema


def flat_pandas_fields(schema: Schema, separator: str = ".") -> list[StructField]:
    """Flatten a struct schema into pandas-friendly columns.

    The EPICS ``Time`` struct is replaced with ``Index`` recursively, so
    timestamps render as a single nanoseconds-since-epoch ``value`` plus a
    ``userTag`` -- matching the arrow ``timestamp[ns]`` representation --
    instead of the spec's three-field ``secondsPastEpoch + nanoseconds +
    userTag`` layout.
    """
    return [
        StructField(separator.join(prefix), leaf_schema, Struct)
        for prefix, leaf_schema in _yield_pandas_fields(DataType(schema), [], False)
    ]


def schema_to_arrow_type(schema: Schema):
    """_summary_

    Args:
        schema (Schema): _description_

    Returns:
        _type_: _description_
    """
    data_type = DataType(schema)
    return to_arrow_type(data_type)
