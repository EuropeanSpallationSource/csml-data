from typing import Optional

import pyarrow as pa  # type: ignore

from csml_data._datamodel import Array, Struct, Variant
from csml_data.data_type import (
    ArrayType,
    DataType,
    FieldSchema,
    StructType,
    VariantType,
    find_schema,
)
from csml_data.schema import (
    Boolean,
    Byte,
    Double,
    Float,
    Int,
    Long,
    Short,
    String,
    UByte,
    UInt,
    ULong,
    UShort,
)

scalar2arrow_type = {
    String: pa.string(),
    Double: pa.float64(),
    Float: pa.float32(),
    ULong: pa.uint64(),
    Long: pa.int64(),
    UInt: pa.uint64(),
    Int: pa.int32(),
    UShort: pa.uint16(),
    Short: pa.int16(),
    UByte: pa.uint8(),
    Byte: pa.int8(),
    Boolean: pa.bool_(),
}

arrow_type2scalar = {v: k for k, v in scalar2arrow_type.items()}


def from_data_type(data_type: DataType) -> pa.DataType:
    fields = data_type.fields
    if not fields:
        if data_type.schema in scalar2arrow_type:
            return scalar2arrow_type[data_type.schema]  # type: ignore
    elif all(isinstance(f.name, str) for f in fields):
        pa_fields = [
            pa.field(f.name, from_data_type(f.data_type), f.optional)
            for f in data_type.fields
        ]
        if isinstance(data_type, StructType):
            return pa.struct(pa_fields)
        elif isinstance(data_type, VariantType):
            return pa.dense_union(pa_fields)
    elif len(fields) == 1 and isinstance(data_type, ArrayType):
        return pa.list_(from_data_type(data_type.fields[0].data_type))
    raise ValueError(f"{data_type=} could not be parsed")


def to_data_type(
    arrow_type: pa.DataType,
) -> DataType:
    if arrow_type in arrow_type2scalar:
        schema = arrow_type2scalar[arrow_type]
    elif isinstance(arrow_type, pa.StructType):
        fields = {}
        for pa_field in arrow_type.fields:
            field_schema = to_data_type(pa_field.type).schema
            if pa_field.nullable:
                field_schema = Optional[field_schema]
            fields[pa_field.name] = field_schema
        schema = find_schema(fields, Struct)  # type: ignore

    elif isinstance(arrow_type, pa.UnionType):
        fields = {}
        for n in arrow_type.type_codes:
            pa_field = arrow_type.field(n)
            field_schema = to_data_type(pa_field.type).schema
            fields[pa_field.name] = field_schema
        schema = find_schema(fields, Variant)

    elif isinstance(arrow_type, pa.ListType):
        array_field = to_data_type(arrow_type.value_field.type).schema
        schema = Array[array_field]  # type:ignore
    else:
        raise ValueError(f"{arrow_type=} could not be parsed")
    return DataType(schema)


def from_schema(
    schema: FieldSchema,
):
    data_type = DataType(schema)
    return from_data_type(data_type)
