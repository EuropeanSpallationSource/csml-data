"""Module for conversion to and from arrow types"""

from typing import Optional

import pyarrow as pa  # type: ignore

from csml_data.schema._datamodel import Array, Struct, Variant
from csml_data.schema.data_type import (
    ArrayField,
    ArrayType,
    DataType,
    ScalarType,
    Schema,
    StructFieldSchema,
    StructType,
    VariantType,
    find_schema,
)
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
    UByte,
    UInt,
    ULong,
    UShort,
)

scalar2arrow_type: dict[type[Scalar], pa.Scalar] = {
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
}

arrow_type2scalar = {v: k for k, v in scalar2arrow_type.items()}


def from_data_type(data_type: DataType) -> pa.DataType:
    """Create an arrow data type.

    Args:
        data_type (DataType): A datatype representing a python schema.

    Raises:
        ValueError: If the Arrow type could not be created.

    Returns:
        pa.DataType: arrow datatype
    """
    if isinstance(data_type, ScalarType):
        return scalar2arrow_type[data_type.schema]  # type: ignore
    if isinstance(data_type, ArrayType):
        return pa.list_(from_data_type(data_type.field.data_type))
    if isinstance(data_type, StructType):
        pa_fields = [
            pa.field(f.name, from_data_type(f.data_type), f.optional)
            for f in data_type.fields
        ]
        return pa.struct(pa_fields)
    if isinstance(data_type, VariantType):
        pa_fields = [
            pa.field(f.name, from_data_type(f.data_type), False)
            for f in data_type.fields
        ]
        return pa.dense_union(pa_fields)
    raise NotImplementedError(f"{data_type=}")


def to_data_type(arrow_type: pa.DataType) -> DataType:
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
    if arrow_type in arrow_type2scalar:
        schema = arrow_type2scalar[arrow_type]
    elif isinstance(arrow_type, pa.StructType):
        struct_fields: dict[str, StructFieldSchema] = {}
        for pa_field in arrow_type.fields:
            name = pa_field.name
            struct_fields[name] = (
                Optional[to_data_type(pa_field.type).schema]  # type: ignore
                if pa_field.nullable
                else to_data_type(pa_field.type).schema
            )
        schema = find_schema(struct_fields, Struct)
    elif isinstance(arrow_type, pa.UnionType):
        variant_fields: dict[str, Schema] = {}
        for n in arrow_type.type_codes:
            pa_field = arrow_type.field(n)
            variant_field_schema: Schema = to_data_type(pa_field.type).schema
            name = pa_field.name
            variant_fields[name] = variant_field_schema
        schema = find_schema(variant_fields, Variant)
    elif isinstance(arrow_type, pa.ListType):
        array_field = to_data_type(arrow_type.value_field.type).schema
        assert ArrayField.is_valid(array_field)
        schema = Array[array_field]  # type: ignore
    else:
        raise ValueError(f"{arrow_type=} could not be parsed")
    return DataType(schema)


def from_schema(schema: Schema):
    """_summary_

    Args:
        schema (Schema): _description_

    Returns:
        _type_: _description_
    """
    data_type = DataType(schema)
    return from_data_type(data_type)
