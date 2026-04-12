"""Convert between p4p and schema"""

from typing import Any, Literal, TypeAlias, TypeGuard, TypeVar, get_args

import p4p  # type: ignore

from csml_data.schema._datamodel import Array, Scalar, Struct, Variant
from csml_data.schema.data_type import (
    ArrayField,
    ArrayType,
    DataType,
    ScalarType,
    Schema,
    StructFieldSchema,
    StructType,
    VariantType,
    match_schema,
)
from csml_data.schema.normative_types import (
    NTURI,
    Alarm,
    AlarmLimit,
    AnyScalar,
    Boolean,
    Byte,
    Codec,
    Control,
    Dimension,
    Display,
    Double,
    Enum,
    Float,
    Int,
    Long,
    NTAttribute,
    NTEnum,
    NTMultiChannel,
    NTNDArray,
    NTScalar,
    NTScalarArray,
    NTTable,
    Short,
    String,
    Time,
    UByte,
    UInt,
    ULong,
    UShort,
)

P4pScalar: TypeAlias = Literal[
    "s", "d", "f", "L", "l", "I", "i", "H", "h", "B", "b", "?", "v"
]

P4pScalarArray = Literal[
    "as", "ad", "af", "aL", "al", "aI", "ai", "aH", "ah", "aB", "ab", "a?", "av"
]

struct_to_p4p_id: dict[type[Struct], str] = {
    NTMultiChannel: "epics:nt/NTMultiChannel:1.0",
    NTURI: "epics:nt/NTURI:1.0",
    NTTable: "epics:nt/NTTable:1.0",
    NTNDArray: "epics:nt/NTNDArray:1.0",
    Dimension: "dimension_t",
    Codec: "codec_t",
    NTEnum: "epics:nt/NTEnum:1.0",
    NTScalarArray: "epics:nt/NTScalarArray:1.0",
    NTScalar: "epics:nt/NTScalar:1.0",
    NTAttribute: "epics:nt/NTAttribute:1.0",
    Control: "structure",
    Display: "structure",
    AlarmLimit: "structure",
    Alarm: "alarm_t",
    Time: "time_t",
    Enum: "enum_t",
}

scalar_to_p4p_code: dict[type[Scalar], P4pScalar] = {
    String: "s",
    Double: "d",
    Float: "f",
    ULong: "L",
    Long: "l",
    UInt: "I",
    Int: "i",
    UShort: "H",
    Short: "h",
    UByte: "B",
    Byte: "b",
    Boolean: "?",
    AnyScalar: "v",
}


p4p_code_to_scalar = {v: k for k, v in scalar_to_p4p_code.items()}
p4p_id_to_struct = {v: k for k, v in struct_to_p4p_id.items() if v != "structure"}

P4pFields = list[tuple[str, "P4pTypeSpec"]]
P4pStructure = tuple[Literal["S"], str, P4pFields]
P4pVariant = Literal["v"] | tuple[Literal["U"], str, P4pFields]
P4pTupleArray = tuple[Literal["aU", "aS"], str, P4pFields]
P4pTupleCode = Literal["S", "aS", "U", "aU"]
P4pTuple = tuple[P4pTupleCode, str, P4pFields]
P4pArray: TypeAlias = P4pTupleArray | P4pScalarArray
P4pTypeSpec: TypeAlias = P4pScalar | P4pVariant | P4pArray | p4p.Type


def _is_p4p_tuple(__type: Any, /) -> TypeGuard[P4pTuple]:
    if isinstance(__type, tuple):
        try:
            s, _id, fields = __type
        except ValueError:
            return False
        return (
            s in get_args(P4pTupleCode)
            and isinstance(_id, str)
            and (all(_is_p4p_field(f) for f in fields))
        )
    return False


def _is_p4p_scalar(__type: Any, /) -> TypeGuard[P4pScalar]:
    return __type in get_args(P4pScalar)


def _is_p4p_structure(__type: Any, /) -> TypeGuard[P4pStructure]:
    return _is_p4p_tuple(__type) and __type[0] == "S"


def _is_p4p_variant(__type: Any, /) -> TypeGuard[P4pVariant]:
    return __type == "v" or _is_p4p_tuple(__type) and __type[0] == "U"


def _is_p4p_array(__type: Any, /) -> TypeGuard[P4pArray]:
    return (
        __type in get_args(P4pScalarArray)
        or _is_p4p_tuple(__type)
        and __type[0].startswith("a")
    )


def _is_p4p_field(__type: Any, /) -> bool:
    if isinstance(__type, tuple):
        try:
            name, t = __type
            return isinstance(name, str) and _is_p4p_type_spec(t)
        except ValueError:
            pass
    return False


def _is_p4p_type_spec(__type: Any) -> TypeGuard[P4pTypeSpec]:
    return (
        _is_p4p_scalar(__type)
        or _is_p4p_structure(__type)
        or _is_p4p_array(__type)
        or _is_p4p_variant(__type)
    )


def strip_empty_fields(__value: p4p.Value):
    """Removes None or [] values."""

    def mask(v):
        return (v is None) or (isinstance(v, list) and (len(v) == 0))

    try:
        __type = __value.type()
        __value = {k: strip_empty_fields(v) for k, v in __value.items() if not mask(v)}
        __type = p4p.Type(
            [(k, v) for k, v in __type.items() if k in __value], __type.getID()
        )
        return p4p.Value(__type, __value)
    except AttributeError:
        return __value


def _from_variant_type(
    data_type: VariantType,
) -> P4pVariant:
    # Bound TypeVar variants (e.g. ScalarT bound=Scalar) whose wrapper
    # has a direct p4p scalar code (e.g. AnyScalar → "v") use that code
    # directly rather than expanding into a named union.
    wrapper = data_type.wrapper
    if wrapper in scalar_to_p4p_code:
        code = scalar_to_p4p_code[wrapper]  # type: ignore[index]  # Variant ∩ Scalar
        assert code == "v"  # only AnyScalar reaches this path
        return code
    fields = []
    for f in data_type.fields:
        name = f.name
        assert name is not None
        fields.append((name, to_p4p_type(f.data_type)))
    return ("U", "structure", fields)


def _from_struct_type(data_type: StructType) -> p4p.Type:
    id_ = struct_to_p4p_id.get(data_type.wrapper)
    fields = [(f.name, to_p4p_type(f.data_type)) for f in data_type.fields]
    return p4p.Type(fields, id=id_)


def _from_scalar_type(data_type: ScalarType | VariantType) -> P4pScalar:
    wrapper = data_type.wrapper
    assert issubclass(wrapper, Scalar)
    code = scalar_to_p4p_code[wrapper]
    return code


def _from_array_type(data_type: ArrayType) -> P4pArray:
    dt = data_type.fields[0].data_type
    assert isinstance(dt, (ScalarType, StructType, VariantType))
    t = to_p4p_type(dt)
    result: str | tuple
    if _is_p4p_scalar(t):
        result = "a" + t
    else:
        p4p_tuple = t.aspy() if isinstance(t, p4p.Type) else t
        assert (
            _is_p4p_structure(p4p_tuple)
            or _is_p4p_variant(p4p_tuple)
            and p4p_tuple != "v"
        )
        (kind, _id, fields) = p4p_tuple
        result = ("a" + kind, _id, fields)
    assert _is_p4p_array(result)
    return result


def to_p4p_type(data_type: DataType) -> P4pScalar | P4pVariant | P4pArray | p4p.Type:
    """Return p4p type.

    Args:
        data_type (DataType): the data type.

    Raises:
        ValueError: If data_type cannot be resolved from the `data_type`

    Returns:
        p4p.Type | P4pTypeSpec: type definition for p4p.
    """
    if isinstance(data_type, StructType):
        return _from_struct_type(data_type)
    if isinstance(data_type, ScalarType):
        return _from_scalar_type(data_type)
    if isinstance(data_type, VariantType):
        return _from_variant_type(data_type)
    if isinstance(data_type, ArrayType):
        return _from_array_type(data_type)
    raise ValueError(f"{data_type=} could not be parsed")


def schema_to_p4p_type(schema: Schema, /):
    """Return P4P Type from schema

    Args:
        schema (Schema): The schema

    Returns:
        _type_: _description_
    """
    data_type = DataType(schema)
    return to_p4p_type(data_type)


def from_p4p_type(arg: p4p.Type | P4pTuple | P4pScalar | P4pScalarArray, /) -> DataType:
    """Translate P4P type to data type

    Args:
        arg (p4p.Type | P4pTuple | P4pBasic | P4pBasicArray): _description_

    Returns:
        DataType: _description_
    """
    schema: TypeVar | type[Struct] | type[Scalar]
    if isinstance(arg, p4p.Type):
        return from_p4p_type(arg.aspy())
    if _is_p4p_tuple(arg):
        (kind, id_, p4p_fields) = arg
        code = str(kind)
        if code.endswith("S"):
            struct_fields: dict[str, StructFieldSchema] = {
                k: from_p4p_type(v).schema for k, v in p4p_fields
            }
            schema = match_schema(struct_fields, p4p_id_to_struct.get(id_, Struct))
        else:
            variant_fields: dict[str, Schema] = {
                k: from_p4p_type(v).schema for k, v in p4p_fields
            }
            schema = match_schema(variant_fields, Variant)
    else:
        code = str(arg)
        index = code[-1]
        assert _is_p4p_scalar(index)
        schema = p4p_code_to_scalar[index]
        if issubclass(schema, Variant):
            schema = schema.get_type_var()
    if code.startswith("a"):
        assert ArrayField.is_valid(schema)
        return DataType(Array[schema])  # type: ignore
    return DataType(schema)
