from typing import ClassVar, Generic, Optional, TypeVar

from csml_data._datamodel import Array, Basic, Struct

__all__ = [
    "Boolean",
    "Byte",
    "UByte",
    "Short",
    "UShort",
    "Int",
    "UInt",
    "Long",
    "ULong",
    "Float",
    "Double",
    "String",
    "Enum",
    "Time",
    "Alarm",
    "AlarmLimit",
    "Display",
    "Control",
    "NTAttribute",
    "NTScalar",
    "NTScalarArray",
    "NTEnum",
    "Codec",
    "Dimension",
    "NTNDArray",
    "NTMatrix",
    "NTURI",
    "NTMultiChannel",
    "NTNameValue",
]


class Boolean(Basic):
    """True or False."""

    key: ClassVar[str] = "?"


class Byte(Basic):
    """8 bit signed integer."""

    key: ClassVar[str] = "b"


class UByte(Basic):
    """8 bit unsigned integer."""

    key: ClassVar[str] = "B"


class Short(Basic):
    """16 bit signed integer."""

    key: ClassVar[str] = "h"


class UShort(Basic):
    """16 bit unsigned integer."""

    key: ClassVar[str] = "H"


class Int(Basic):
    """32 bit signed integer."""

    key: ClassVar[str] = "i"


class UInt(Basic):
    """32 bit unsigned integer."""

    key: ClassVar[str] = "I"


class Long(Basic):
    """64 bit signed integer."""

    key: ClassVar[str] = "l"


class ULong(Basic):
    """64 bit unsigned integer."""

    key: ClassVar[str] = "L"


class Float(Basic):
    """Single precision IEEE 754."""

    key: ClassVar[str] = "f"


class Double(Basic):
    """Double precision IEEE 754."""

    key: ClassVar[str] = "d"


class String(Basic):
    """UTF-8."""

    key: ClassVar[str] = "U"


# TODO: add half type (float16)
# TODO: drop ushort type (uint16)
# TODO: drop uint type (uint32)
# TODO: drop ulong type (uint64)

# https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#scalar-t


# https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#scalar-t-1


AnyBasic = TypeVar("AnyBasic", bound=Basic)
AnyStruct = TypeVar("AnyStruct", bound=Struct)


class Enum(Struct):
    """Enumeration field.

    Describes a value drawn from a given set of valid values also given in each.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#enum-t

    :param index: Index of the value of the enumeration in the array choices below
    :type index: Int
    :param choices: Labels for the valid values of the enumeration.
    :type choices: Array[String]

    TODO: Distinguish between ordered and not-ordered categorical types.
    TODO: Replace Int with Byte or Short.
    """

    key: ClassVar[str] = "enum_t"
    index: Int
    choices: Array[String]


# https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#enum-t-1.


class Time(Struct):
    """
    A point in time.

    Describing a time relative to midnight on January 1st, 1970 UTC.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#time-t

    :param secondsPastEpoch: Seconds since Jan 1, 1970 00:00:00 UTC.
    :type secondsPastEpoch: Long
    :param nanoseconds: Nanoseconds relative to the secondsPastEpoch field.
    :type nanoseconds: Int
    :param userTag: Interpretation is deliberately undefined.
    MAY be used by EPICS V4 agents in a user defined way.
    :type userTag: Int

    TODO: Make usertag optional (Optional\[Int\]).
    """

    key: ClassVar[str] = "time_t"
    secondsPastEpoch: Long
    nanoseconds: Int
    userTag: Int


class Alarm(Struct):
    """Process alarm.

    An alarm describes a diagnostic of the value of a control system process variable.
    It indicates essentially whether the associated value is good or bad,
    and whether agent systems should alert people to the status of the process.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#alarm-t

    :param severity: Defined as integer, but MUST be functionally interpreted as the
    enumeration {noAlarm, minorAlarm, majorAlarm, invalidAlarm, undefinedAlarm }
    :type severity: Int
    :param status: Functionally interpreted as the enumeration
    {noStatus, deviceStatus, driverStatus, recordStatus, dbStatus, confStatus,
    undefinedStatus, clientStatus } indexed from noStatus=0 bib:epicsrecref.
    :type status: Int
    :param message: A message string.
    :type message: String

    TODO: Use enumeration for severity and status.
    TODO: Check intepretation of status enumerations.
    """

    key: ClassVar[str] = "alarm_t"
    severity: Int
    status: Int
    message: String


class AlarmLimit(Struct, Generic[AnyBasic]):
    """Alarm boundaries.

    An alarmLimit gives the numeric intervals to be used for the high and low limit
    ranges of an associated value field. The specific value to which the alarmLimit
    refers is not specified in the alarmLimit structure.
    It is usually a value field that appears in the same structure as the alarm limit.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#alarmlimit-t

    :param active: Is alarming active? If no then alarms are not raised.
    If yes then the associated value is checked for alarm conditions.
    :type active: Boolean
    :param lowAlarmLimit: If value <= lowAlarmLimit the severity is lowAlarmSeverity.
    :type lowAlarmLimit: AnyBasic
    :param lowWarningSeverity: If value > lowAlarmLimit and <= lowWarningLimit
    then the severity is lowWarningSeverity.
    :type lowWarningLimit: AnyBasic
    :param highWarningLimit: If value is >= highWarningLimit and < highAlarmLimit
    then the severity is highWarningLimit.
    :type highWarningLimit: AnyBasic
    :param highAlarmLimit: If value is >= highAlarmLimit
    Then the severity is highAlarmSeverity.
    :type highAlarmLimit: AnyBasic
    :param lowAlarmSeverity: Severity for value that satisfies lowAlarmLimit.
    :type lowAlarmSeverity: Int
    :param lowWarningSeverity: Severity for value that satisfies lowWarningLimit.
    :type lowWarningSeverity: Int
    :param highWarningSeverity: Severity for value that satisfies highWarningLimit.
    :type highWarningSeverity: Int
    :param highAlarmSeverity: Severity for value that satisfies highAlarmLimit.
    :type highAlarmSeverity: Int
    :param hysteresis: When a value enters an alarm limit this is how much it must
    change before is it put into a lower severity state. This prevents alarm chatter.
    :type hysteresis: Byte


    TODO: Separate sub-fields for each of the four limits
    TODO: Add description for each alarm limit.
    TODO: Replace AnyBasic with any numeric.
    """

    key: ClassVar[str] = "structure"
    active: Boolean
    lowAlarmLimit: AnyBasic
    lowWarningLimit: AnyBasic
    highWarningLimit: AnyBasic
    highAlarmLimit: AnyBasic
    lowAlarmSeverity: Int
    lowWarningSeverity: Int
    highWarningSeverity: Int
    highAlarmSeverity: Int
    hysteresis: Byte


class Display(Struct, Generic[AnyBasic]):
    """Parameters for display.

    Describes some typical attributes of a numerical value that are of interest when
    displaying the value on a computer screen or similar medium. The units field
    SHOULD contain a string representation of the physical units for the value, if
    any. The description field SHOULD contain a short (one-line) description of what
    the value represents, such as can be used as a label in a display. The fields
    limitLow and limitHigh represent the range in between which the value should be
    presented as adjustable.

    Where an display_t structure instance is present in a Normative Type structure, it
    MUST be interpreted as referring to that Normative Type's field named “value”.
    Therefore it is only used in Normative Types that have a single numeric “value”
    field.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#display-t

    :param limitLow: The lower bound of range within which the value must be set, to
    be presented to a user.
    :type limitLow: AnyBasic
    :param limitHigh: The upper bound of range within which the value must be set, to
    be presented to a user.
    :type limitHigh: AnyBasic
    :param description: A textual summary of the variable that the value quantifies.
    :type description: String

    :param units: The units for the value field.
    :type units: String
    :param precision: Number of digits.
    :type units:Int
    :param form: specify formatting a value to be displayed. By default, a floating
    point number is formatted with the number of decimal points defined in the
    precision field. Formatting of an EPICS database record value can be configured by
    including eg. info(Q:form, “Hex”) in record definition. Choises are [Default,
    String,Binary,Decimal,Hex,Exponential,Engineering.
    :type form: Enum

    TODO: Use constraint field (ge:Optional[AnyNum], lt:Optional[AnyNum])
    TODO: unit instead of units.
    """

    key: ClassVar[str] = "structure"
    limitLow: AnyBasic
    limitHigh: AnyBasic
    description: String
    units: String
    precision: Int
    form: Enum


class Control(Struct, Generic[AnyBasic]):
    """Control contraints.

    Describes a range, given by the interval (limitLow,limitHigh), within which it is
    expected some control software or hardware shall bind the control PV to which this
    Normative Type instance value field refers as well as a minimum step change of the
    control PV.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#control-t

    :param limitLow: The control low limit for the value field.
    :type limitLow: AnyBasic

    :param limitHigh: The control high limit for the value field.
    :type limitHigh: AnyBasic

    :param minStep: The minimum step change for the value field.
    :type minStep: AnyBasic

    TODO: Combine value field with control field.
    It is only used for numeric value field.
    TODO: Use generic type instead of double.
    TODO: Use constraint field (ge, lt, step)
    """

    key: ClassVar[str] = "structure"
    limitLow: AnyBasic
    limitHigh: AnyBasic
    minStep: AnyBasic


class NTAttribute(Struct, Generic[AnyBasic]):
    """
    EPICS V4 Normative Type for a named attribute of any type.

    It is is essentially a key-value pair which optionally can be tagged with
    additional strings. This allows, for example, a collection of attributes to be
    queried on the basis of attribute name or tags.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntattribute
    """

    key: ClassVar[str] = "epics:nt/NTAttribute:1.0"
    name: String
    value: AnyBasic
    tags: Optional[Array[String]]
    descriptor: Optional[String]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    sourceType: Optional[Int]
    source: Optional[String]


class NTScalar(Struct, Generic[AnyBasic]):
    """Normative Type that describes a single scalar value plus metadata.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntscalar

    TODO: Combine the value field with the display, control and valueAlarm, since
    field since these fields only applies to numeric types but scalar types can be
    both numerical and non-numerical.
    TODO: Add channel name as optional fiels.
    """

    key: ClassVar[str] = "epics:nt/NTScalar:1.0"
    value: AnyBasic
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    display: Optional[Display[AnyBasic]]
    control: Optional[Control[AnyBasic]]
    valueAlarm: Optional[AlarmLimit[AnyBasic]]


class NTScalarArray(Struct, Generic[AnyBasic]):
    """Normative Type that describes a single scalar value plus metadata.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntscalar

    TODO: Display and control only applies to numeric types but scalar types can be
    both numerical and non-numerical.
    """

    key: ClassVar[str] = "epics:nt/NTScalarArray:1.0"
    value: Array[AnyBasic]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    display: Optional[Display[AnyBasic]]
    control: Optional[Control[AnyBasic]]
    valueAlarm: Optional[AlarmLimit[AnyBasic]]


class NTEnum(Struct):
    """Normative Type that describes an enumeration.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntenum
    (a closed set of possible values each described by an n-tuple)
    """

    key: ClassVar[str] = "epics:nt/NTEnum:1.0"
    value: Enum
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    display: Optional[Display[Int]]
    control: Optional[Control[Int]]
    valueAlarm: Optional[AlarmLimit[Int]]


class Codec(Struct):
    """Information on the how the data in value encodes the N-dimensional array.

    :param name: Identifies the scheme by which the data in value is encoded, such as
    an algorithm used to compress the data. If it is not the empty string, the value
    of the codec.name field SHOULD be namespace qualified.
    :param type: String
    :param parameters: Contains any additional information required to interpret the
    data in value. The format and meaning of codec.parameters is codec.name-dependent.
    :type parameters: Basic
    """

    key: ClassVar[str] = "codec_t"
    name: String
    parameters: Basic


class Dimension(Struct):
    """
    The number of elements in this dimension of the array.


    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#dimensions

    :param size: The number of elements in this dimension of the array.
    :param offset: The offset in this dimension relative to the origin of the original
    data source.
    :param fullSize:The number of elements in this dimension of the the original data
    source.
    :param binning: The binning (pixel summation, 1=no binning) in this dimension
    relative to original data source source.
    :param reverse: The orientation (false=normal, true=reversed) in this dimension
    relative to the original data source source.
    """

    key: ClassVar[str] = "dimension_t"
    size: Int
    offset: Int
    fullSize: Int
    binning: Int
    reverse: Boolean


class NTNDArray(Struct, Generic[AnyBasic]):
    """Normative Type designed to encode data from detectors and cameras.

    Especially for areaDetector applications. The type is heavily modeled on
    areaDetector's NDArray class. One NTNDArray gives one frame.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntndarray

    :param value: The value stored as an array.
    :type value: Array[AnyBasic]
    :param codec: Describes how the N-dimensional scalar array is represented.
    :type codec: Codec
    """

    key: ClassVar[str] = "epics:nt/NTNDArray:1.0"
    value: Array[AnyBasic]
    codec: Codec
    compressedSize: Long
    uncompressedSize: Long
    uniqueId: Int
    dataTimeStamp: Time
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    dimension: Optional[Array[Dimension]]
    attribute: Optional[Array[NTAttribute]]


class NTTable(Struct, Generic[AnyStruct]):
    key: ClassVar[str] = "epics:nt/NTTable:1.0"
    labels: Array[String]
    value: AnyStruct
    descriptor: Optional[String]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]


class NTMatrix(Struct, Generic[AnyBasic]):
    """EPICS V4 Normative Type used to define a matrix, specifically a 2-dimensional
    array of real numbers.

    :param value: Numerical data comprising the matrix. The value is given as a single
    array of doubles. When value holds the data of a matrix, rather than a vector,
    then the data MUST be laid out in “row major order”; that is, all the elements of
    the first row, then all the elements of the second row, and so on. For instance,
    where NTMatrix represented a 6x6 matrix, element (1,2) of the matrix would be in
    the 2nd element of value, and element (3,4) would be in the 16th element.
    :type value: Array[AnyBasic]
    :param dim: indicates the dimensions of the matrix. If dim is not present, value
    MUST be interpreted as a vector, of length equal to the number of elements of
    value. If dim is present, then it must have 1 or 2 elements; its one element value
    or both elements values MUST be > 0, and the number of elements in value MUST be
    equal to the product of the elements of dim. If dim is present and contains a
    single element, then the NTMatrix MUST be interpreted as describing a vector. A
    dim] of 2 elements describes a matrix, where the first element of dim gives the
    number of rows, and the second element of dim gives the number columns. If dim is
    present and contains 2 elements, of which the first is unity, and the second is
    not (therefore is >1) then the NTMatrix MUST be interpreted as describing a row
    vector. If dim is present as contains 2 elements, of which the second is unity,
    and the first is not (therefore is >1) then the NTMatrix MUST be interpreted as
    describing a column vector.
    :param dim: Array[Int]

    TODO: Rename class to NTTensor and allow other dimensions than 2.
    TODO: Make dim Optional.
    TODO: Rename dim to shape to be compatible with e.g. numpy.
    TODO: Use generic type instead of double to allow for any scalar datatype.
    """

    value: Array[AnyBasic]
    dim: Array[Int]
    descriptor: Optional[String]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    display: Optional[Display]
    control: Optional[Control]


class NTURI(Struct, Generic[AnyStruct]):
    """Uniform Resource Indentifier

    NTURI is the EPICS V4 Normative Type that describes a Uniform Resource Identifier
    (URI) bib:uri. Specifically, NTURI carries the four parts of a “Generic URI”, as
    described in bib:uri as the subset of URI that share a common syntax for
    representing hierarchical relationships within the namespace. As such, NTURI is
    intended to be able to encode any generic URI scheme's data. However, NTURI's
    primary purpose in the context of EPICS, is to offer a well formed and standard
    compliant way that EPICS agents can make a request for an identified resource from
    a channel, especially an EPICS V4 RPC channel. See ChannelRPC.

    The “pva” scheme is introduced here for EPICS V4 interactions. The pva scheme
    implies but does not require use of the pvAccess protocol. A scheme description
    for Channel Access (implying the ca protocol) will be added later. What follows is
    a description of the syntax and semantics for the pva scheme.

    Zero or more pvData Fields whose type are not defined until runtime, may be added
    to an NTURI by an agent creating an NTURI. This is the mechanism by which complex
    data may be sent to a channel. For instance a table of magnet setpoints.

    TODO: Required field *path* comes after optional field authority, which is not
    allowed.
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#nturi

    :param scheme: The scheme name must be given. For the pva scheme, the scheme name
    is “pva”. The pva scheme implies but does not require use of the pvAccess protocol.
    :type scheme: String
    :param authority: If given, then the IP name or address of an EPICS network
    pvAccess or channel access server.
    :type authority: Optional[String]
    :param path: The path gives the channel from which data is being requested.
    :type path: String
    :param query: A name value system for passing parameters. The types of the
    argument value MUST be drawn from the following restricted set of scalar types:
    double, int, or string.
    :type query: Optional[AnyStruct]
    """

    key: ClassVar[str] = "epics:nt/NTURI:1.0"
    scheme: String
    authority: Optional[String]
    path: String
    query: Optional[AnyStruct]


class NTMultiChannel(Struct, Generic[AnyBasic]):
    """
    TODO: Fix inconsistency of optional fields between p4p and nt for
    severity, status, message, secondsPastEpoch, nanoseconds, userTag and isConnected.
    TODO: Replace value with array of NTScalar and remove fields after timeStamp.
    """

    key: ClassVar[str] = "epics:nt/NTMultiChannel:1.0"
    value: Array[AnyBasic]
    channelName: Array[String]
    descriptor: Optional[String]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]
    severity: Optional[Array[Int]]
    status: Optional[Array[Int]]
    message: Optional[Array[String]]
    secondsPastEpoch: Optional[Array[Long]]
    nanoseconds: Optional[Array[Int]]
    userTag: Optional[Array[Int]]
    isConnected: Optional[Array[Boolean]]


class NTNameValue(Struct, Generic[AnyBasic]):
    """Normative Type that describes a system of name and scalar values.

    Each name (or “key”) in the array of names, MUST be interpreted as being
    associated with its same indexed element of the value array.

    Use cases: In a school, a single NTNamedValue might describe the grades from a
    number of classes for one student.

    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntnamevalue

    :param name: The keys associated with the valuefield. Each element
    ofnameidentifies the same indexed element of thevalue` field, using a string label.
    :type name: Array[String]
    :param value: The data values, each element of which is associated with the
    correspondingly indexed element of the name field.
    :type value:
    """

    name: Array[String]
    value: Array[AnyBasic]
    descriptor: Optional[String]
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]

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

    :param value: The center point of the observations, nominally the mean.
    :type value: Double                 
    :param N: Number of observations
    :type N: Long
    :param dispersion: Dispersion of observations, 
        nominally the RMS or standard deviation
    :type dispersion: Optional[Double] 
    :param first: Initial observation value
    :type first: Optional[Double]
    :param firstTimeStamp: Time of initial observation
    :type firstTimeStamp: Optional[Time]
    :param last: Final observation value
    :type last: Optional[Double]
    :param lastTimeStamp: Time of final observation
    :type lastTimeStamp: Optional[Time]
    :param max: Highest value in the N observations
    :type max: Optional[Double]
    :param min: Lowest value in the N observations
    :type min: Optional[Double]
    :parameter descritpor: 
    :type descriptor: String
    :parameter alarm: 
    :type alarm: Optional[Alarm]
    :parameter timeStamp: 
    :type timeStamp: Optional[Time]
    """

    value:Double
    N:Long
    dispersion:Optional[Double]
    first:Optional[Double]
    firstTimeStamp:Optional[Time]
    last:Optional[Double]
    lastTimeStamp:Optional[Time]
    max: Optional[Double]
    min: Optional[Double]
    descriptor: String
    alarm: Optional[Alarm]
    timeStamp: Optional[Time]


    


if __name__ == "__main__":
    import doctest

    doctest.testmod()
