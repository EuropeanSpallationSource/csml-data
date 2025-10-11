from typing import Literal

import p4p  # type: ignore

from csml_data import schema as nt
from csml_data._datamodel import Array, Struct, Variant, Wrapper
from csml_data.data_type import (
    ArrayType,
    DataType,
    FieldSchema,
    ScalarType,
    StructType,
    VariantType,
    find_schema,
)

wrapper2id = {
    nt.NTMultiChannel: "epics:nt/NTMultiChannel:1.0",
    nt.NTURI: "epics:nt/NTURI:1.0",
    nt.NTTable: "epics:nt/NTTable:1.0",
    nt.NTNDArray: "epics:nt/NTNDArray:1.0",
    nt.Dimension: "dimension_t",
    nt.Codec: "codec_t",
    nt.NTEnum: "epics:nt/NTEnum:1.0",
    nt.NTScalarArray: "epics:nt/NTScalarArray:1.0",
    nt.NTScalar: "epics:nt/NTScalar:1.0",
    nt.NTAttribute: "epics:nt/NTAttribute:1.0",
    nt.Control: "structure",
    nt.Display: "structure",
    nt.AlarmLimit: "structure",
    nt.Alarm: "alarm_t",
    nt.Time: "time_t",
    nt.Enum: "enum_t",
    nt.T: "v",
}

basic2code = {
    nt.String: "s",
    nt.Double: "d",
    nt.Float: "f",
    nt.ULong: "L",
    nt.Long: "l",
    nt.UInt: "I",
    nt.Int: "i",
    nt.UShort: "H",
    nt.Short: "h",
    nt.UByte: "B",
    nt.Byte: "b",
    nt.Boolean: "?",
    nt.T: "v",
}


code2basic = {v: k for k, v in basic2code.items()}

TypeArg = str | tuple[str, str, list["TypeArg"]]


def drop_none(__value: p4p.Value):
    """Removes None or [] values."""

    def mask(v):
        return (v is None) or (isinstance(v, list) and (len(v) == 0))

    try:
        __type = __value.type()
        __value = {k: drop_none(v) for k, v in __value.items() if not mask(v)}
        __type = p4p.Type(
            [(k, v) for k, v in __type.items() if (k in __value)], __type.getID()
        )
        return p4p.Value(__type, __value)
    except AttributeError:
        return __value


def from_data_type(data_type: DataType):
    if isinstance(data_type, StructType):
        return _structure2p4p(data_type)
    if isinstance(data_type, ScalarType):
        return _basic2str(data_type)
    if isinstance(data_type, VariantType):
        return _from_typevar(data_type)
    if isinstance(data_type, ArrayType):
        return _from_array(data_type)
    raise ValueError(f"{data_type=} could not be parsed")


def _from_typevar(
    data_type: DataType,
) -> tuple[Literal["U"], str | None, list] | Literal["v"]:
    id_ = wrapper2id.get(data_type.wrapper)
    if id_ == "v":
        return "v"
    fields = []
    for f in data_type.fields:
        name = f.name
        assert name is not None
        fields.append((name, from_data_type(f.data_type)))
    return ("U", id_, fields)


def _structure2p4p(data_type: DataType) -> p4p.Type:
    id_ = wrapper2id.get(data_type.wrapper)
    fields = [(f.name, from_data_type(f.data_type)) for f in data_type.fields]
    return p4p.Type(fields, id=id_)


def _basic2str(data_type: DataType) -> str | None:
    id_ = basic2code.get(data_type.wrapper)
    return id_


def _from_array(data_type: DataType) -> tuple[str, str, list] | str:
    array_fields = data_type.fields
    assert len(array_fields) == 1
    [field] = array_fields
    t = from_data_type(field.data_type)
    if isinstance(t, str):
        return "a" + t
    if isinstance(t, p4p.Type):
        t = t.aspy()
    if isinstance(t, tuple):
        (kind, _id, fields) = t
    return ("a" + kind, _id, fields)


def to_data_type(arg: str | tuple[str, str, list] | p4p.Type) -> DataType:
    if isinstance(arg, p4p.Type):
        return to_data_type(arg.aspy())
    if isinstance(arg, str):
        is_array = arg[0] == "a"
        kind = arg[-1]
        if kind in code2basic:
            schema = code2basic[kind]
        else:
            raise ValueError(f"{arg=} is not valid")
    elif isinstance(arg, tuple):
        kind, id_, fields = arg
        is_array = kind[0] == "a"
        kind = kind[-1]
        if kind == "U":
            other: type[Wrapper] = Variant
        elif kind == "S":
            other = Struct
        else:
            raise ValueError(f"{arg=} is not valid")
        struct_fields = {k: to_data_type(v).schema for k, v in fields}
        schema = find_schema(struct_fields, other)
    else:
        raise ValueError(f"{arg=} could not be parsed")

    if is_array:
        schema = Array[schema]  # type: ignore
    return DataType(schema)  # type:ignore


def from_schema(
    schema: FieldSchema,
):
    data_type = DataType(schema)
    return from_data_type(data_type)
