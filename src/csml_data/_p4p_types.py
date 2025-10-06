from typing import Literal, Optional

import p4p  # type: ignore

from csml_data import _datamodel as dm
from csml_data import schema as nt
from csml_data.data_type import DataType, Fields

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
    nt.AnyBasic: "v",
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
    nt.AnyBasic: "v",
}

any_variant = DataType(dm.Variant)
any_struct = DataType(nt.AnyStruct)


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
    if data_type.is_struct():
        return _structure2p4p(data_type)
    if data_type.is_basic():
        return _basic2str(data_type)
    if data_type.is_variant():
        return _from_typevar(data_type)
    if data_type.is_array():
        return _from_array(data_type)
    raise ValueError(f"{data_type=} could not be parsed")


def _from_typevar(
    data_type: DataType,
) -> tuple[Literal["U"], str | None, list] | Literal["v"]:
    id_ = wrapper2id.get(data_type.origin.schema)
    if id_ == "v":
        return "v"
    fields = []
    for f in data_type.fields:
        name = f.name
        assert name is not None
        fields.append((name, from_data_type(f)))
    return ("U", id_, fields)


def _structure2p4p(data_type: DataType) -> p4p.Type:
    id_ = wrapper2id.get(data_type.origin.schema)
    fields = [(f.name, from_data_type(f.as_required)) for f in data_type.fields]
    return p4p.Type(fields, id=id_)


def _basic2str(data_type: DataType) -> str | None:
    id_ = basic2code.get(data_type.origin.schema)
    return id_


def _from_array(data_type: DataType) -> tuple[str, str, list] | str:
    array_fields = data_type.fields
    assert len(array_fields) == 1
    [field] = array_fields
    t = from_data_type(field)
    if isinstance(t, str):
        return "a" + t
    if isinstance(t, p4p.Type):
        t = t.aspy()
    if isinstance(t, tuple):
        (kind, _id, fields) = t
    return ("a" + kind, _id, fields)


def to_data_type(
    arg: str | tuple[str, str, list] | p4p.Type,
    parent: Optional[DataType] = None,
    name: Optional[str] = None,
) -> DataType:
    if isinstance(arg, p4p.Type):
        return to_data_type(arg.aspy(), parent, name)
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
            other = any_variant
        elif kind == "S":
            other = any_struct
        else:
            raise ValueError(f"{arg=} is not valid")
        struct_fields = Fields([to_data_type(v, other, k) for k, v in fields])
        schema = struct_fields.parent_schema()
    else:
        raise ValueError(f"{arg=} could not be parsed")

    if is_array:
        schema = dm.Array[schema]  # type: ignore
    return DataType(schema, parent, name)  # type:ignore


def from_schema(
    schema: dm.Schema, parent: Optional[DataType] = None, name: Optional[str] = None
):
    data_type = DataType(schema, parent, name)
    return from_data_type(data_type)
