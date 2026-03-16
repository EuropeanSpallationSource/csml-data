from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Iterable as _Iterable, Mapping as _Mapping, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class PayloadType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SCALAR_STRING: _ClassVar[PayloadType]
    SCALAR_SHORT: _ClassVar[PayloadType]
    SCALAR_FLOAT: _ClassVar[PayloadType]
    SCALAR_ENUM: _ClassVar[PayloadType]
    SCALAR_BYTE: _ClassVar[PayloadType]
    SCALAR_INT: _ClassVar[PayloadType]
    SCALAR_DOUBLE: _ClassVar[PayloadType]
    WAVEFORM_STRING: _ClassVar[PayloadType]
    WAVEFORM_SHORT: _ClassVar[PayloadType]
    WAVEFORM_FLOAT: _ClassVar[PayloadType]
    WAVEFORM_ENUM: _ClassVar[PayloadType]
    WAVEFORM_BYTE: _ClassVar[PayloadType]
    WAVEFORM_INT: _ClassVar[PayloadType]
    WAVEFORM_DOUBLE: _ClassVar[PayloadType]
    V4_GENERIC_BYTES: _ClassVar[PayloadType]
SCALAR_STRING: PayloadType
SCALAR_SHORT: PayloadType
SCALAR_FLOAT: PayloadType
SCALAR_ENUM: PayloadType
SCALAR_BYTE: PayloadType
SCALAR_INT: PayloadType
SCALAR_DOUBLE: PayloadType
WAVEFORM_STRING: PayloadType
WAVEFORM_SHORT: PayloadType
WAVEFORM_FLOAT: PayloadType
WAVEFORM_ENUM: PayloadType
WAVEFORM_BYTE: PayloadType
WAVEFORM_INT: PayloadType
WAVEFORM_DOUBLE: PayloadType
V4_GENERIC_BYTES: PayloadType

class ScalarString(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: str
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[str] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class ScalarByte(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: bytes
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[bytes] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class ScalarShort(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: int
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[int] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class ScalarInt(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: int
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[int] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class ScalarEnum(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: int
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[int] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class ScalarFloat(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: float
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[float] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class ScalarDouble(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: float
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[float] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorString(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: _containers.RepeatedScalarFieldContainer[str]
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[_Iterable[str]] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorChar(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: bytes
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[bytes] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorShort(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: _containers.RepeatedScalarFieldContainer[int]
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[_Iterable[int]] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorInt(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: _containers.RepeatedScalarFieldContainer[int]
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[_Iterable[int]] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorEnum(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: _containers.RepeatedScalarFieldContainer[int]
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[_Iterable[int]] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorFloat(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: _containers.RepeatedScalarFieldContainer[float]
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[_Iterable[float]] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class VectorDouble(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: _containers.RepeatedScalarFieldContainer[float]
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[_Iterable[float]] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ...) -> None: ...

class V4GenericBytes(_message.Message):
    __slots__ = ("secondsintoyear", "nano", "val", "severity", "status", "repeatcount", "fieldvalues", "fieldactualchange", "userTag")
    class FieldvaluesEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    SECONDSINTOYEAR_FIELD_NUMBER: _ClassVar[int]
    NANO_FIELD_NUMBER: _ClassVar[int]
    VAL_FIELD_NUMBER: _ClassVar[int]
    SEVERITY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REPEATCOUNT_FIELD_NUMBER: _ClassVar[int]
    FIELDVALUES_FIELD_NUMBER: _ClassVar[int]
    FIELDACTUALCHANGE_FIELD_NUMBER: _ClassVar[int]
    USERTAG_FIELD_NUMBER: _ClassVar[int]
    secondsintoyear: int
    nano: int
    val: bytes
    severity: int
    status: int
    repeatcount: int
    fieldvalues: _containers.ScalarMap[str, str]
    fieldactualchange: bool
    userTag: int
    def __init__(self, secondsintoyear: _Optional[int] = ..., nano: _Optional[int] = ..., val: _Optional[bytes] = ..., severity: _Optional[int] = ..., status: _Optional[int] = ..., repeatcount: _Optional[int] = ..., fieldvalues: _Optional[_Mapping[str, str]] = ..., fieldactualchange: bool = ..., userTag: _Optional[int] = ...) -> None: ...

class PayloadInfo(_message.Message):
    __slots__ = ("type", "pvname", "year", "elementCount", "headers")
    class HeadersEntry(_message.Message):
        __slots__ = ("key", "value")
        KEY_FIELD_NUMBER: _ClassVar[int]
        VALUE_FIELD_NUMBER: _ClassVar[int]
        key: str
        value: str
        def __init__(self, key: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...
    TYPE_FIELD_NUMBER: _ClassVar[int]
    PVNAME_FIELD_NUMBER: _ClassVar[int]
    YEAR_FIELD_NUMBER: _ClassVar[int]
    ELEMENTCOUNT_FIELD_NUMBER: _ClassVar[int]
    HEADERS_FIELD_NUMBER: _ClassVar[int]
    type: PayloadType
    pvname: str
    year: int
    elementCount: int
    headers: _containers.ScalarMap[str, str]
    def __init__(self, type: _Optional[_Union[PayloadType, str]] = ..., pvname: _Optional[str] = ..., year: _Optional[int] = ..., elementCount: _Optional[int] = ..., headers: _Optional[_Mapping[str, str]] = ...) -> None: ...
