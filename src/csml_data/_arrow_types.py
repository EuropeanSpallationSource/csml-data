from typing import Optional

import pyarrow as pa  # type: ignore

# from csml_data import schema as nt
from csml_data._datamodel import Array, Schema, Struct, Variant
from csml_data.data_type import DataType, Fields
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

basic2arrow_type = {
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

arrow_type2basic = {v: k for k, v in basic2arrow_type.items()}

struct = DataType(Struct)
variant = DataType(Variant.type_var)


def from_data_type(data_type: DataType) -> pa.DataType:
    required_schema = data_type.as_required.schema
    if required_schema in basic2arrow_type:
        return basic2arrow_type[required_schema]  # type: ignore
    if data_type.is_struct():
        fields = [
            pa.field(f.name, from_data_type(f.as_required), f.is_optional())
            for f in data_type.fields
        ]
        return pa.struct(fields)
    if data_type.is_variant():
        fields = [pa.field(f.name, from_data_type(f)) for f in data_type.fields]
        return pa.dense_union(fields)
    if data_type.is_array():
        return pa.list_(from_data_type(data_type.fields[0]))
    raise ValueError(f"{data_type=} could not be parsed")


def to_data_type(
    arrow_type: pa.DataType,
    parent: Optional[DataType] = None,
    name: Optional[str] = None,
    optional: bool = False,
) -> DataType:
    if arrow_type in arrow_type2basic:
        schema = arrow_type2basic[arrow_type]
    elif isinstance(arrow_type, pa.StructType):
        fields = Fields()
        for field in arrow_type.fields:
            structure_field = to_data_type(
                field.type, struct, field.name, field.nullable
            )
            fields.append(structure_field)
        schema = fields.parent_schema() if fields else Struct  # type: ignore

    elif isinstance(arrow_type, pa.UnionType):
        fields = Fields()
        for n in arrow_type.type_codes:
            field = arrow_type.field(n)
            variant_field = to_data_type(field.type, variant, field.name, False)
            fields.append(variant_field)
        schema = fields.parent_schema() if fields else Variant  # type: ignore

    elif isinstance(arrow_type, pa.ListType):
        array_field = to_data_type(arrow_type.value_field.type).schema
        schema = Array[array_field]  # type:ignore
    else:
        raise ValueError(f"{arrow_type=} could not be parsed")
    if optional:
        schema = Optional[schema]  # type: ignore
    return DataType(schema, parent, name)


def from_schema(
    schema: Schema, parent: Optional[DataType] = None, name: Optional[str] = None
):
    data_type = DataType(schema, parent, name)
    return from_data_type(data_type)
