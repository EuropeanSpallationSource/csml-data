from typing import Optional

import pyarrow as pa  # type: ignore

from csml_data import _datamodel as dm
from csml_data import schema as nt

basic2arrow_type = {
    nt.String: pa.string(),
    nt.Double: pa.float64(),
    nt.Float: pa.float32(),
    nt.ULong: pa.uint64(),
    nt.Long: pa.int64(),
    nt.UInt: pa.uint64(),
    nt.Int: pa.int32(),
    nt.UShort: pa.uint16(),
    nt.Short: pa.int16(),
    nt.UByte: pa.uint8(),
    nt.Byte: pa.int8(),
    nt.Boolean: pa.bool_(),
}

arrow_type2basic = {v: k for k, v in basic2arrow_type.items()}

any_struct = dm.DataType(nt.AnyStruct)
any_variant = dm.DataType(dm.Variant)


def from_data_type(data_type: dm.DataType) -> pa.DataType:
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
    parent: Optional[dm.DataType] = None,
    name: Optional[str] = None,
    optional: bool = False,
) -> dm.DataType:
    if arrow_type in arrow_type2basic:
        schema = arrow_type2basic[arrow_type]
    elif isinstance(arrow_type, pa.StructType):
        structure_fields: list[dm.DataType] = []
        for field in arrow_type.fields:
            structure_field = to_data_type(
                field.type, any_struct, field.name, field.nullable
            )
            structure_fields.append(structure_field)
        schema = dm.get_schema_from_fields(tuple(structure_fields))  # type: ignore
    elif isinstance(arrow_type, pa.UnionType):
        variant_fields = []
        for n in arrow_type.type_codes:
            field = arrow_type.field(n)
            variant_field = to_data_type(field.type, any_variant, field.name, False)
            variant_fields.append(variant_field)
        schema = dm.get_schema_from_fields(tuple(variant_fields))  # type:ignore
    elif isinstance(arrow_type, pa.ListType):
        array_field = to_data_type(arrow_type.value_field.type).schema
        schema = dm.Array[array_field]  # type:ignore
    else:
        raise ValueError(f"{arrow_type=} could not be parsed")
    if optional:
        schema = Optional[schema]  # type: ignore
    return dm.DataType(schema, parent, name)


def from_schema(
    schema: dm.Schema, parent: Optional[dm.DataType] = None, name: Optional[str] = None
):
    data_type = dm.DataType(schema, parent, name)
    return from_data_type(data_type)
