# pylint: disable=too-few-public-methods
"""EPICS V4 Normative Types expressed as Python type hints.

This module models the `EPICS V4 Normative Types
<https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html>`_
(see also the `ntCPP reference
<https://epics-docs-dev2.readthedocs.io/en/latest/normative-types/ntCPP.html>`_)
as Python classes built on :mod:`csml_data.schema.datamodel`. Each Normative
Type (``NTScalar``, ``NTScalarArray``, ``NTNDArray``, ``NTTable``, ``NTEnum``,
``NTMatrix``, ``NTMultiChannel``, ``NTAttribute``, ``NTURI``, ``NTAggregate``)
is a :class:`~csml_data.schema.datamodel.Struct` subclass whose fields are
declared as class-level type
annotations, and whose element type is parameterised through
:class:`~typing.Generic`.

Why Python type hints
---------------------

The EPICS specification defines Normative Types as nested p4p / pvData
structures. Working with them directly means reading ``Value`` objects whose
field names, nullability, and element dtypes are only visible at runtime. By
re-expressing the same structures as Python classes with type hints,
``csml_data`` gains:

* **Visibility in the editor.** Fields and their types appear in IDE
  autocompletion, hover tooltips, and "go to definition" — a user writing
  ``nt.value`` or ``nt.alarm.severity`` sees the structure without opening the
  spec.
* **Static verification.** Tools like ``mypy`` and ``pyright`` check that
  constructed values match the Normative Type shape, catching missing or
  misnamed fields before runtime.
* **Generic element types.** Parameterised types such as ``NTScalar[Double]``
  or ``NTNDArray[Array[Float]]`` keep the element dtype in the type system, so
  downstream conversions to PyArrow or pandas can be driven by introspection
  instead of string tags.
* **Single source of truth.** The same class declarations drive p4p type-code
  generation, PyArrow schema generation, and docstring / Sphinx API docs —
  keeping code, schema, and documentation in sync.
* **Structural subtyping.** :mod:`csml_data.schema.data_type` uses these
  annotations to compute :class:`~csml_data.schema.data_type.Fields`
  objects, which in turn power schema-matching: a p4p ``Value`` is
  identified as an ``NTScalar[Double]`` by checking that its fields are a
  superset of the declared ones.

Layout of this module
---------------------

Scalar wrappers (``Boolean``, ``Byte``, ``Int``, ``Double``, ``String``, …)
correspond to the primitive ``scalar_t`` types in the spec. ``Array[T]`` wraps
the homogeneous ``scalarArray`` types. Common metadata structs (``Alarm``,
``Time``, ``Display``, ``Control``, ``AlarmLimit``, ``Enum``) are reused across
several Normative Types. The ``NT*`` classes at the bottom of the file compose
these building blocks into the full Normative Type definitions.
"""

from typing import Generic, Optional, TypeVar

from csml_data.schema.datamodel import Array, Scalar, ScalarBase, Struct, Variant

# FUTURE: subclass scalar to numerical and str

#: any scalar type (scalar_t)
ScalarT = TypeVar("ScalarT", bound=Scalar)


class AnyScalar(Variant, Scalar):
    """Wrapper class for any scalar Type."""

    _type_var = ScalarT


StructT = TypeVar("StructT", bound=Struct)


class AnyStruct(Variant, Struct):
    """Wrapper class for any struct type (structure)"""

    _type_var = StructT


ValueT = TypeVar("ValueT", bound=ScalarBase)


class AnyValue(Variant, ScalarBase):
    """Any value type covering both scalars and structs (general variant union)"""

    _type_var = ValueT


#: Scalar Normative Types
#: https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#scalar-t


class Boolean(Scalar):
    """True or False."""


class Byte(Scalar):
    """8 bit signed integer."""


class UByte(Scalar):
    """8 bit unsigned integer."""


class Short(Scalar):
    """16 bit signed integer."""


class UShort(Scalar):
    """16 bit unsigned integer."""


class Int(Scalar):
    """32 bit signed integer."""


class UInt(Scalar):
    """32 bit unsigned integer."""


class Long(Scalar):
    """64 bit signed integer."""


class ULong(Scalar):
    """64 bit unsigned integer."""


class Float(Scalar):
    """Single precision IEEE 754."""


class Double(Scalar):
    """Double precision IEEE 754."""


class String(Scalar):
    """UTF-8."""


# FUTURE: add half type (float16)

### Common metadata fields


class Enum(Struct):
    """Enumeration field.

    Describes a value drawn from a given set of valid values also given in each.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#enum-t

    FUTURE: Distinguish between ordered and not-ordered categorical types.
    FUTURE: Replace Int with Byte or Short.
    """

    #:Index of the value of the enumeration in the array choices below
    index: Int

    #:Labels for the valid values of the enumeration.
    choices: Array[String]


class Time(Struct):
    """
    A point in time.

    Describing a time relative to midnight on January 1st, 1970 UTC.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#time-t

    FUTURE: Make nanoseconds and usertag optional (Optional[Int]).
    """

    #: Seconds since the UTC Unix epoch (1970-01-01 midnight UTC).
    secondsPastEpoch: Long

    #: Nanoseconds relative to the ``secondsPastEpoch`` field.
    nanoseconds: Int

    #: Interpretation is deliberately undefined.
    #: MAY be used by EPICS V4 agents in a user defined way.
    userTag: Int


class Alarm(Struct):
    """Process alarm.

    An alarm describes a diagnostic of the value of a control system process variable.
    It indicates essentially whether the associated value is good or bad,
    and whether agent systems should alert people to the status of the process.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#alarm-t

    FUTURE: Use enumeration for severity and status.
    TODO: Check interpretation of status enumerations.
    FUTURE: Remove severity undefinedAlarm. (It is not a severity)
    """

    #: Defined as integer, but MUST be functionally interpreted as the
    #: enumeration {noAlarm, minorAlarm, majorAlarm, invalidAlarm, undefinedAlarm }
    severity: Int

    #: Functionally interpreted as the enumeration
    #: {noStatus, deviceStatus, driverStatus, recordStatus, dbStatus, confStatus,
    #: undefinedStatus, clientStatus } indexed from noStatus=0 bib:epicsrecref.
    status: Int

    #: A message string.
    message: String


class AlarmLimit(Struct, Generic[ScalarT]):
    """Alarm boundaries.

    An alarmLimit gives the numeric intervals to be used for the high and low limit
    ranges of an associated value field. The specific value to which the alarmLimit
    refers is not specified in the alarmLimit structure.
    It is usually a value field that appears in the same structure as the alarm limit.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#alarmlimit-t

    FUTURE: Separate sub-fields for each of the four limits
    FUTURE: Add description, operator instruction and potential risk for
    each alarm limit.
    FUTURE: Replace AnyScalar with any numeric.
    FUTURE: Rename to AlarmLimits
    FUTURE: Change datatype of hysteris to ScalarT
    """

    #: Is alarming active? If no then alarms are not raised. If yes then the associated
    #: value is checked for alarm conditions.
    active: Boolean

    #: If value <= lowAlarmLimit the severity is lowAlarmSeverity.
    lowAlarmLimit: ScalarT

    #: If value > lowAlarmLimit and <= lowWarningLimit then the severity is
    #: lowWarningSeverity.
    lowWarningLimit: ScalarT

    #: If value is >= highWarningLimit and < highAlarmLimit then the severity is
    #: highWarningLimit.
    highWarningLimit: ScalarT

    #:  If value is >= highAlarmLimit then the severity is highAlarmSeverity.
    highAlarmLimit: ScalarT

    #: Severity for value that satisfies lowAlarmLimit.
    lowAlarmSeverity: Int

    #: Severity for value that satisfies lowWarningLimit.
    lowWarningSeverity: Int

    #: Severity for value that satisfies highWarningLimit.
    highWarningSeverity: Int

    #: Severity for value that satisfies highAlarmLimit.
    highAlarmSeverity: Int

    #: When a value enters an alarm limit this is how much it must change before is it
    #:  put into a lower severity state. This prevents alarm chatter.
    hysteresis: Double


class Display(Struct, Generic[ScalarT]):
    """Parameters for display.

    Describes some typical attributes of a numerical value that are of interest when
    displaying the value on a computer screen or similar medium. The units field
    SHOULD contain a string representation of the physical units for the value, if
    any. The description field SHOULD contain a short (one-line) description of what
    the value represents, such as can be used as a label in a display. The fields
    limitLow and limitHigh represent the range in between which the value should be
    presented as adjustable.

    Where an display_t structure instance is present in a Normative Type structure, it
    MUST be interpreted as referring to that Normative Type's field named "value".
    Therefore it is only used in Normative Types that have a single numeric "value"
    field.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#display-t

    FUTURE: Use constraint field (ge:Optional[AnyNum], lt:Optional[AnyNum])
    FUTURE: unit instead of units.
    """

    #: The lower bound of range within which the value must be set, to be presented to a
    #: user.
    limitLow: Optional[ScalarT]

    #: The upper bound of range within which the value must be set, to be presented to
    #: a user.
    limitHigh: Optional[ScalarT]

    #: A textual summary of the variable that the value quantifies.
    description: String

    #: The units for the value field.
    units: String

    #: Number of digits.
    precision: Optional[Int]

    #: specify formatting a value to be displayed. By default, a floating point number
    #: is formatted with the number of decimal points defined in the precision field.
    #: Formatting of an EPICS database record value can be configured by including eg.
    #: info(Q:form, "Hex") in record definition. Choises are [Default,String,Binary,
    #: Decimal,Hex,Exponential,Engineering].
    form: Optional[Enum]


class Control(Struct, Generic[ScalarT]):
    """Control contraints.

    Describes a range, given by the interval (limitLow,limitHigh), within which it is
    expected some control software or hardware shall bind the control PV to which this
    Normative Type instance value field refers as well as a minimum step change of the
    control PV.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#control-t

    FUTURE: Combine value field with control field.
    It is only used for numeric value field.
    FUTURE: Use generic type instead of double.
    FUTURE: Use constraint field (ge, lt, step)
    """

    #: The control low limit for the value field.
    limitLow: ScalarT

    #: The control high limit for the value field.
    limitHigh: ScalarT

    #: The minimum step change for the value field.
    minStep: ScalarT


###General Normative Types


class NTScalar(Struct, Generic[ScalarT]):
    """Normative Type that describes a single scalar value plus metadata.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntscalar

    FUTURE: Combine the value field with the display, control and valueAlarm, since
    field since these fields only applies to numeric types but scalar types can be
    both numerical and non-numerical.
    FUTURE: Add channel name as optional fiels.
    """

    #: The primary data
    value: ScalarT

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]

    #: Display information
    display: Optional[Display[ScalarT]]

    #: Value contraint
    control: Optional[Control[ScalarT]]

    #: Alarm configuraton metadata
    valueAlarm: Optional[AlarmLimit[ScalarT]]


class NTScalarArray(Struct, Generic[ScalarT]):
    """Normative Type that describes a single scalar value plus metadata.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntscalar

    FUTURE: Display and control only applies to numeric types but scalar types can be
    both numerical and non-numerical.
    """

    #: The primary data.
    value: Array[ScalarT]

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]

    #: Display information
    display: Optional[Display[ScalarT]]

    #: Value contraint
    control: Optional[Control[ScalarT]]

    #: Alarm configuraton metadata
    valueAlarm: Optional[AlarmLimit[ScalarT]]


class NTEnum(Struct):
    """Normative Type that describes an enumeration.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntenum
    (a closed set of possible values each described by an n-tuple)
    """

    #: The primary data
    value: Enum

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]

    #: Display information
    display: Optional[Display[Int]]

    #: Value contraint
    control: Optional[Control[Int]]

    #: Alarm configuraton metadata
    valueAlarm: Optional[AlarmLimit[Int]]


class NTMatrix(Struct):
    """EPICS V4 Normative Type used to define a matrix, specifically a 2-dimensional
    array of real numbers.


    FUTURE: Rename class to NTTensor and allow other dimensions than 2.
    FUTURE: Make dim Optional.
    FUTURE: Rename dim to shape to avoid confusion and to be compatible with e.g. numpy.
    FUTURE: Use generic type instead of double to allow for any scalar datatype.
    """

    #: Numerical data comprising the matrix. The value is given as a single
    #: array of doubles. When value holds the data of a matrix, rather than a vector,
    #: then the data MUST be laid out in "row major order"; that is, all the elements of
    #: the first row, then all the elements of the second row, and so on. For instance,
    #: where NTMatrix represented a 6x6 matrix, element (1,2) of the matrix would be in
    #: the 2nd element of value, and element (3,4) would be in the 16th element.
    value: Array[Double]

    #: Indicates the dimensions of the matrix. If dim is not present, value
    #: MUST be interpreted as a vector, of length equal to the number of elements of
    #: value. If dim is present, then it must have 1 or 2 elements; its one element
    #: value
    #: or both elements values MUST be > 0, and the number of elements in value MUST be
    #: equal to the product of the elements of dim. If dim is present and contains a
    #: single element, then the NTMatrix MUST be interpreted as describing a vector. A
    #: dim] of 2 elements describes a matrix, where the first element of dim gives the
    #: number of rows, and the second element of dim gives the number columns. If dim is
    #: present and contains 2 elements, of which the first is unity, and the second is
    #: not (therefore is >1) then the NTMatrix MUST be interpreted as describing a row
    #: vector. If dim is present as contains 2 elements, of which the second is unity,
    #: and the first is not (therefore is >1) then the NTMatrix MUST be interpreted as
    #: describing a column vector.
    dim: Optional[Array[Int]]

    #: Contextual information
    descriptor: Optional[String]

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]

    #: Display information
    display: Optional[Display[Double]]


class NTURI(Struct, Generic[StructT]):
    """Uniform Resource Indentifier

    NTURI is the EPICS V4 Normative Type that describes a Uniform Resource Identifier
    (URI) bib:uri. Specifically, NTURI carries the four parts of a "Generic URI", as
    described in bib:uri as the subset of URI that share a common syntax for
    representing hierarchical relationships within the namespace. As such, NTURI is
    intended to be able to encode any generic URI scheme's data. However, NTURI's
    primary purpose in the context of EPICS, is to offer a well formed and standard
    compliant way that EPICS agents can make a request for an identified resource from
    a channel, especially an EPICS V4 RPC channel. See ChannelRPC.

    The "pva" scheme is introduced here for EPICS V4 interactions. The pva scheme
    implies but does not require use of the pvAccess protocol. A scheme description
    for Channel Access (implying the ca protocol) will be added later. What follows is
    a description of the syntax and semantics for the pva scheme.

    Zero or more pvData Fields whose type are not defined until runtime, may be added
    to an NTURI by an agent creating an NTURI. This is the mechanism by which complex
    data may be sent to a channel. For instance a table of magnet setpoints.

    FUTURE: Required field path comes after optional field authority, which is not
    allowed.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#nturi

    """

    #: The scheme name must be given. For the pva scheme, the scheme name
    #: is "pva". The pva scheme implies but does not require use of the pvAccess
    #: protocol
    scheme: String

    #: If given, then the IP name or address of an EPICS network
    #: pvAccess or channel access server.
    authority: Optional[String]

    #: The path gives the channel from which data is being requested.
    path: String

    #: A name value system for passing parameters. The types of the
    #: argument value MUST be drawn from the following restricted set of scalar types:
    #: double, int, or string.
    query: Optional[StructT]


class NTNameValue(Struct, Generic[ScalarT]):
    """Normative Type that describes a system of name and scalar values.

    Each name (or "key") in the array of names, MUST be interpreted as being associated
    with its same indexed element of the value array.

    Use cases: In a school, a single NTNamedValue might describe the grades from a
    number of classes for one student.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntnamevalue

    """

    #: The keys associated with the valuefield. Each element of name identifies the same
    #: indexed element of thevalue` field, using a string label.
    name: Array[String]

    #: The data values, each element of which is associated with the correspondingly
    #: indexed element of the name field.
    value: Array[ScalarT]

    #: Contextual information
    descriptor: Optional[String]

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]


class NTTable(Struct, Generic[StructT]):
    """EPICS V4 Normative Type for column-oriented tabular data.

    An NTTable is made up of a number of arrays. Each array can be thought of as a
    column. Each array MUST be of a scalar type (Array[Basic]) and all the arrays MUST
    be of the same length. Each array may be of a different scalar type.
    The set of the ith array members of all the columns make up one row, or n-tuple.
    The number of elements of labels MUST be equal to the number of fields of value.

    Agents SHOULD use the elements of labels as the column headings. There is no
    normative requirement that the field names of ``value`` match the strings in
    ``labels``. The number of scalar_t[] fields in the value structure, and the length
    of labels MUST be the same. All scalar_t[] fields in the value structure MUST have
    the same length, which is the number of "rows" in the table.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntndarray
    """

    #: Very short text describing each field below, i.e. column labels.
    #: The table column headings are given by the labels field. Each column heading
    #: given as one element of the array of strings.
    labels: Array[String]

    #: 0 or more scalar array instances, the column values. ({scalar_t[]  colname}0+)
    #: The data of the table are encoded in a structure named value. The columnar data
    #: field is named "value" (rather than, for instance, "columndata") so that the
    #: primary field of the type is named the same for all Normative Types. That helps
    #: general purpose clients identify the primary field of any Normative Type instance
    value: StructT

    #: Contextual information
    descriptor: Optional[String]

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]


class NTAttribute(Struct):
    """
    EPICS V4 Normative Type for a named attribute of any type.

    It is is essentially a key-value pair which optionally can be tagged with
    additional strings. This allows, for example, a collection of attributes to be
    queried on the basis of attribute name or tags.

    The ``value`` field is a variant union over all scalar types, matching the
    EPICS spec and p4p's use of a variant (``"v"``) type code.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntattribute
    """

    #: The name of the attribute. The "key" of the key-value pair.
    name: String

    #: The value of the attribute. The "value" of a key-value pair.
    #: Represented as a variant union (any scalar type).
    value: ScalarT  # type: ignore[valid-type]  # unbound TypeVar = variant union

    #: Additional tags that an attribute can carry.
    tags: Optional[Array[String]]

    #: Contextual information
    descriptor: Optional[String]

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]

    #: ?
    sourceType: Int

    #: ?
    source: String


### Specific Normative Types


class NTMultiChannel(Struct, Generic[ScalarT]):
    """EPICS V4 Normative Type that aggregates values from different PVs.

    aggregates
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntmultichannel
    FUTURE: Fix inconsistency of optional fields between p4p and nt for
    severity, status, message, secondsPastEpoch, nanoseconds, userTag and isConnected.
    FUTURE: Replace value with array of NTScalar and remove fields after timeStamp.
    """

    #: Array of values from each EPICS Process Variable (PV) channel,
    #: Not necessarily of the same type, into a single variable.
    value: Array[ScalarT]

    #: The name of each channel.
    channelName: Array[String]

    #: Contextual information
    descriptor: Optional[String]

    #: Control system event summary
    alarm: Optional[Alarm]

    #: Event time
    timeStamp: Optional[Time]

    #: Alarm severity of each channel
    severity: Optional[Array[Int]]

    #: Alarm status of each channel
    status: Optional[Array[Int]]

    #: Alarm message of each channel
    message: Optional[Array[String]]

    #: Event time seconds  of each channel
    secondsPastEpoch: Optional[Array[Long]]

    #: Event time nanosecons of each channel
    nanoseconds: Optional[Array[Int]]

    #: Event time user tag of each channel
    userTag: Optional[Array[Int]]

    #: ?
    isConnected: Optional[Array[Boolean]]


class Codec(Struct, Generic[ScalarT]):
    """Information on the how the data in value encodes the N-dimensional array.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#image-data-and-codec
    """

    #: Identifies the scheme by which the data in value is encoded, such as an algorithm
    #: used to compress the data. If it is not the empty string, the value of the
    #: codec.name field SHOULD be namespace qualified.
    name: String

    #: Contains any additional information required to interpret the data in value.
    #: The format and meaning of codec.parameters is codec.name-dependent.
    parameters: ScalarT


class Dimension(Struct):  # pylint: disable=too-few-public-methods
    """The number of elements in this dimension of the array.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#dimensions
    """

    #: The number of elements in this dimension of the array.
    size: Int

    #: The offset in this dimension relative to the origin of the original
    offset: Int

    #: The number of elements in this dimension of the the original data source
    fullSize: Int

    #: The binning (pixel summation, 1=no binning) in this dimension
    binning: Int

    #: The orientation (false=normal, true=reversed) in this dimension relative to the
    #: original data source
    reverse: Boolean


_tags = (
    "booleanValue",
    "byteValue",
    "shortValue",
    "intValue",
    "longValue",
    "ubyteValue",
    "ushortValue",
    "uintValue",
    "ulongValue",
    "floatValue",
    "doubleValue",
)

NumberArrayT = TypeVar(
    "NumberArrayT",
    Array[Boolean],
    Array[Byte],
    Array[Short],
    Array[Int],
    Array[Long],
    Array[UByte],
    Array[UShort],
    Array[UInt],
    Array[ULong],
    Array[Float],
    Array[Double],
)


class AnyNumberArray(Variant, Array):
    """Wrapper class for number arrays

    FUTURE: Define a type variant NumberT bound to Numbers Array[NumberT] instead
    """

    _type_var = NumberArrayT
    _type_var_tags = _tags


class NTNDArray(Struct, Generic[NumberArrayT]):
    """Normative Type designed to encode data from detectors and cameras.

    Especially for areaDetector applications. The type is heavily modeled on
    areaDetector's NDArray class. One NTNDArray gives one frame.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntndarray

    FUTURE: define NumberT and replace value:NumberArraayT with value:Array[NumberT]

    """

    #: The value stored as an array.
    value: NumberArrayT

    #: Describes how the N-dimensional scalar array is represented.
    codec: Codec

    #: The size of the data in bytes after any compression or other encoding. The value
    #: MUST be equal to the product of the length of the scalar array field stored in
    #: the value field and the size of the scalar
    #: type in bytes (i.e. 1, 2, 4 or 8 for signed or unsigned byte, short, int or long
    #: respectively, 1 for boolean, 4 for float and 8 for double).
    compressedSize: Long

    #: The size of the data in bytes before any compression or other encoding. The value
    #: MUST be equal to the product of the value of the size field of each element in
    #: the structure array dimension field (described below) and the size in bytes of
    #: the scalar type of the scalar array represented by value. If the number of
    #: elements of the dimension field is 0 the value of the uncompressedSize MUST be 0.
    uncompressedSize: Long

    #:
    uniqueId: Int
    dataTimeStamp: Time
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    dimension: Optional[Array[Dimension]]
    attribute: Optional[Array[NTAttribute]]


class NTAggregate(Struct):
    """Normative Type to compactly convey data.

    NTAggregate is the EPICS V4 Normative Type to compactly convey data which combines
    several measurements or observation. NTAggregate gives simple summary statistic
    bib:agg about the central tendency and dispersion of a set of data points.

    Use cases: for instance, an NTAggregate could be used to summarize the value of one
    beam position offset reading over some number of pulses (N). It also includes the
    time range of the sampled points, so it could be used for time domain rebasing.
    For instance, an FPGA sending data at 10KHz, and you want to display its output,
    but you don't want to display at the native rate.
    Also, it could be used for transmitting or storing compressed archive data.

    NTAggregate doesn't cover the shape of a distribution so it only reasonably helps
    you do symmetrical distributions (no skewness or kurtosis),
    and it doesn't include any help for indicating the extent of dependency on another
    variable (correlation).

    FUTURE: Use Generic number type (ScalarT) for value, dispersion, first,
    last, min, max

    FUTURE: Use the same metadata as for NTScalar, (eg. display, control, valueAlarm)

    FUTURE: Add skewness and kurtosis

    FUTURE: Make secondsPastEpoch, nanoseconds and userTag optional in Time
    """

    #: The center point of the observations, nominally the mean.
    value: Double

    #: Number of observations
    N: Long

    #: Dispersion of observations,nominally the RMS or standard deviation
    dispersion: Optional[Double]

    #: Initial observation value
    first: Optional[Double]

    #: Time of initial observation
    firstTimeStamp: Optional[Time]

    #: Final observation value
    last: Optional[Double]

    #: Time of final observation
    lastTimeStamp: Optional[Time]

    #: Highest value in the N observations
    max: Optional[Double]

    #: Lowest value in the N observations
    min: Optional[Double]

    descriptor: Optional[String]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]


if __name__ == "__main__":
    import doctest

    doctest.testmod()
