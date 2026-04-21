# pylint: disable=too-few-public-methods
"""Experimental alternative schema design for EPICS Normative Types.

This module is a work-in-progress exploration of a refactored type system for
:mod:`csml_data.schema`. It is **not** part of the public API and is not wired
into the conversion or archive layers — it lives under ``src/future/`` as a
sketch of where the schema layer could evolve.

Motivation
----------
The active schema (:mod:`csml_data.schema.datamodel` and
:mod:`csml_data.schema.normative_types`) models EPICS Normative Types as
``Struct`` subclasses where metadata fields (``Alarm``, ``Time``, ``Display``,
``Control``, …) are defined inline on each NT class. This prototype instead
separates three concerns:

1. **Primitive scalar types** — a richer hierarchy of concrete numeric classes
   (``Int8``/``UInt8`` … ``Float64``, ``Bool``, ``EnumIndex``) rooted in a
   common ``Number`` base, plus ``Str``, ``Category`` (unordered
   enum) and ``Enumeration`` (ordered enum). This replaces the single generic
   ``Scalar`` with a closed set of well-typed primitives that downstream
   conversion layers can dispatch on directly.

2. **Metadata structs** — every metadata block subclasses the marker
   :class:`Metadata` so it can be distinguished structurally from payload
   data. Metadata structs include ``Format``, ``NumberConstraints``,
   ``Display`` / ``NumberDisplay``, ``Severity`` / ``Status`` / ``Alarm``,
   ``AlarmLimit`` / ``AlarmLimits``, ``Timestamp``, ``Codec``, ``Dimension``
   and ``Aggregated`` (the payload shape used by ``NTAggregate``). They are
   parameterised on the value type where relevant
   (e.g. ``AlarmLimits[NumberT]``).

3. **PV metadata containers** — :class:`PVMetadata` and its subclasses
   (``ScalarMetadata``, ``NumberMetadata``, ``AttributeMetadata``,
   ``EnumMetadata``, ``TensorMetadata``, ``NDTensorMetadata``,
   ``MultiChannelMetadata``) bundle the
   static per-PV metadata that accompanies a value. Each NT class then
   becomes a thin composition of ``(data, metadata, alarm, timestamp,
   userTag)`` via the generic :class:`NTData` base:

   .. code-block:: python

       class NTData(Struct, Generic[DataWrapperT, PVMetadataT]):
           data: DataWrapperT
           metadata: PVMetadataT
           alarm: Optional[Alarm]
           timestamp: Optional[Timestamp]
           userTag: Optional[Int32]

   Concrete Normative Types are then one-liners:
   ``NTScalar``, ``NTNumber``, ``NTEnum``, ``NTCategory``, ``NTAttribute``,
   ``NTStruct``, ``NTAggregate``, ``NTTensor``, ``NTNDArray``, ``NTTable``,
   ``NTMultiChannel`` and the standalone ``NTURI``.

Relationship to the active schema
---------------------------------
This file re-uses primitives from :mod:`csml_data.schema.datamodel`
(``Struct``, ``Scalar``, ``Array``, ``DataWrapperT``,
``ScalarBaseT``) but defines its own ``ScalarT`` TypeVar and introduces a
parallel type hierarchy on top. There is currently no converter, no
``DataType`` introspection hook and no p4p or PyArrow mapping for these
classes.

Open questions (``TODO`` in the code)
-------------------------------------
* Whether ``Format`` should carry per-scalar-type choices.
* Whether ``NumberDisplay.decimals`` and ``NumberConstraints.step`` overlap.
* Conversion of unsigned ``secondsPastEpoch`` into :class:`Timestamp`.
* How to extract ``NTTable.labels`` (``Array[Str]``) from docstrings.
* Whether ``Codec.name`` should be a required ``Str`` (empty = no codec,
  matching the v4 spec) or remain ``Optional[Str]``.

Intentionally absent types
--------------------------
* ``Enum`` (the active schema's ``Enum(Struct)`` with ``index`` /
  ``choices`` fields) is replaced by :class:`Category` and
  :class:`Enumeration`, which encode the choices directly as
  ``enum.Enum`` members so the index-to-label mapping is part of the
  type definition rather than runtime data.
* ``NTMatrix`` is subsumed by ``NTTensor`` with ``len(shape) == 2``.
* ``NTNameValue`` can be represented as an ``NTStruct`` whose struct type
  is created dynamically at runtime via
  :func:`~csml_data.schema.data_type.type_struct`.

Status
------
Experimental, unused by the rest of the package. Safe to change freely; do
not import from production code.
"""

import enum
from typing import (
    Generic,
    Optional,
    TypeVar,
)

__all__ = [
    # Primitives
    "Str",
    "Number",
    "NumberT",
    "EnumIndex",
    "Bool",
    "Int8",
    "UInt8",
    "Int16",
    "UInt16",
    "Int32",
    "UInt32",
    "Int64",
    "UInt64",
    "Float4E2M1",
    "Float8E4M3",
    "Float8E5M2",
    "Float16",
    "BFloat16",
    "Float32",
    "Float64",
    # Enums
    "EnumMetaclass",
    "Category",
    "Enumeration",
    # TypeVars
    "ScalarT",
    "StructT",
    # Metadata structs
    "Metadata",
    "Format",
    "NumberConstraints",
    "Display",
    "NumberDisplay",
    "Severity",
    "Status",
    "Alarm",
    "AlarmLimit",
    "AlarmLimits",
    "Timestamp",
    "Codec",
    "Dimension",
    "Aggregated",
    # PV metadata
    "PVMetadata",
    "PVMetadataT",
    "ScalarMetadata",
    "NumberMetadata",
    "AttributeMetadata",
    "EnumMetadata",
    "TensorMetadata",
    "NDTensorMetadata",
    "MultiChannelMetadata",
    # Normative Types
    "NTData",
    "NTScalar",
    "NTNumber",
    "NTEnum",
    "NTCategory",
    "NTAttribute",
    "NTStruct",
    "NTAggregate",
    "NTTensor",
    "NTNDArray",
    "NTTable",
    "NTMultiChannel",
    "NTURI",
]

from csml_data.schema.datamodel import (
    Array,
    DataWrapperT,
    Scalar,
    ScalarBaseT,
    Struct,
)

#: Any scalar type — local definition to avoid coupling to normative_types.
ScalarT = TypeVar("ScalarT", bound=Scalar)


class Str(Scalar):
    """UTF-8 string scalar.

    Marker subclass of :class:`Scalar` so converters can dispatch on
    ``isinstance(t, Str)`` instead of inspecting type parameters.
    """


#### Numbers
class Number(Scalar):
    """Common base for every numeric scalar in the prototype.

    All concrete numeric primitives (``Int8`` … ``Float64``, ``Bool``,
    ``EnumIndex``) inherit from this so that numeric metadata blocks
    (:class:`NumberConstraints`, :class:`NumberDisplay`, :class:`AlarmLimits`)
    can be parameterised on a single bound (:data:`NumberT`).
    """


NumberT = TypeVar("NumberT", bound=Number)


class EnumIndex(Number):
    """Unsigned integer index used as the underlying storage of an enum.

    Sized to fit a single byte (0–255), matching EPICS enum index width,
    so that enum values can participate in numeric alarm-limit comparisons.
    """


class Bool(Number):
    """Boolean value.

    Modelled as a :class:`Number` (rather than its own root) so that boolean
    PVs can re-use the same alarm/display metadata machinery as numeric PVs.
    """


class Int8(Number):
    """8-bit signed integer (-128 … 127)."""


class UInt8(Number):
    """8-bit unsigned integer (0 … 255)."""


class Int16(Number):
    """16-bit signed integer (-32768 … 32767)."""


class UInt16(Number):
    """16-bit unsigned integer (0 … 65535)."""


class Int32(Number):
    """32-bit signed integer."""


class UInt32(Number):
    """32-bit unsigned integer."""


class Int64(Number):
    """64-bit signed integer."""


class UInt64(Number):
    """64-bit unsigned integer."""


class Float16(Number):
    """Half-precision IEEE 754 floating point (FP16).

    1 sign bit, 5 exponent bits, 10 mantissa bits. Common in machine-learning
    inference and mixed-precision training on GPUs.
    """


class BFloat16(Number):
    """Brain floating point (bfloat16, BF16).

    1 sign bit, 8 exponent bits, 7 mantissa bits. Shares Float32's exponent
    range but with reduced precision; widely used in deep-learning training
    on TPUs and modern GPUs where the larger dynamic range avoids overflow
    issues that FP16 suffers from.
    """


class Float8E4M3(Number):
    """8-bit float with 4-bit exponent and 3-bit mantissa (FP8 E4M3).

    Higher precision, lower range. Typically used for weights and
    activations in FP8-quantised ML models. Follows the OCP / IEEE P3109
    "E4M3" convention.
    """


class Float8E5M2(Number):
    """8-bit float with 5-bit exponent and 2-bit mantissa (FP8 E5M2).

    Larger dynamic range, lower precision than E4M3. Typically used for
    gradients in FP8 training. Follows the OCP / IEEE P3109 "E5M2"
    convention.
    """


class Float4E2M1(Number):
    """4-bit float with 2-bit exponent and 1-bit mantissa (FP4 E2M1).

    Emerging format used by NVIDIA Blackwell and similar hardware for
    extreme-low-precision inference and training. Follows the OCP
    microscaling (MX) "E2M1" convention.
    """


class Float32(Number):
    """Single-precision IEEE 754 floating point."""


class Float64(Number):
    """Double-precision IEEE 754 floating point."""


class EnumMetaclass(enum.EnumMeta):
    """Metaclass that lets :class:`Category` / :class:`Enumeration` subclasses
    be instantiated the same way as a plain :class:`enum.Enum`, while
    defaulting the auto-numbering ``start`` to ``0`` instead of the stdlib's
    ``1``.

    The ``start=0`` default matches EPICS enum semantics (indices are
    zero-based) so that ``Enumeration("Foo", "A B C")`` assigns
    ``A = 0, B = 1, C = 2`` out of the box.
    """

    def __call__(  # pylint: disable=too-many-arguments
        cls,
        value,
        names=None,
        *,
        module=None,
        qualname=None,
        type=None,  # pylint: disable=redefined-builtin
        start=0,
    ):
        return super().__call__(
            value,
            names,  # type: ignore
            module=module,
            qualname=qualname,
            type=type,
            start=start,
        )


class Category(EnumIndex, enum.Enum, metaclass=EnumMetaclass):
    """Unordered enumeration of named choices.

    Replaces the ``Enum`` struct from the active schema
    (:class:`~csml_data.schema.normative_types.Enum`), which stores an
    ``index: Int`` plus ``choices: Array[String]`` as two separate fields.
    Here the choices are encoded directly as enum members, so the mapping
    between index and label is part of the type definition rather than
    runtime data. Subclass ``Category`` (or :class:`Enumeration` for an
    ordered variant) to define concrete choice sets.

    Backed by an :class:`EnumIndex` so each member has an integer value, but
    the choices have no inherent ordering — comparisons between members are
    intentionally not meaningful. Use :class:`Enumeration` when an ordering
    exists.
    """

    def __repr__(self) -> str:
        return enum.Enum.__repr__(self)


class Enumeration(Category):  # pylint: disable=too-many-ancestors
    """Ordered enumeration of named choices.

    Adds an ordering relation on top of :class:`Category` so that members
    can be compared (e.g. for alarm-severity propagation).
    """


StructT = TypeVar("StructT", bound=Struct)


# Metadata ###############################################################
class Metadata:
    """Marker mixin identifying a class as metadata rather than payload data.

    Used by converters and introspection helpers to distinguish the static
    descriptor blocks (display, alarm, timestamp, …) from the actual PV
    value. Has no fields and no behaviour of its own.
    """


class Format(Metadata, Category):  # pylint: disable='too-many-ancestors'
    """Display format selector for an EPICS record value.

    Mirrors the choices that may be configured on a database record via
    ``info(Q:form, "Hex")`` and friends, so that clients know how to
    render the value.

    .. todo:: Consider offering different choice sets per scalar datatype
       — ``HEX`` / ``BINARY`` are nonsensical for floating point values.
    """

    DEFAULT = 0
    STRING = 1
    BINARY = 2
    DECIMAL = 3
    HEX = 4
    EXPONENTIAL = 5
    ENGINEERING = 6


class NumberConstraints(Metadata, Struct, Generic[NumberT]):
    """Range constraints for a numeric value.

    Replaces the active schema's ``Control`` (writable range + step) and
    ``Display`` limit fields (displayable range) with a single reusable
    structure. Used in two roles:

    * As ``NumberMetadata.constraint`` — the range within which a client
      may write to the PV (replacing ``Control``).
    * As ``NumberDisplay.range`` — the range within which the value should
      be presented to a user (replacing ``Display.limitLow`` /
      ``Display.limitHigh``).

    Parameterised on the underlying number type so the bounds are
    type-checked against the value.
    """

    minimum: Optional[NumberT] = None
    maximum: Optional[NumberT] = None
    step: Optional[NumberT] = None


class Display(Metadata, Struct, Generic[ScalarT]):
    """Generic display hints for a scalar value.

    Only carries a :class:`Format` selector. Numeric PVs use the richer
    :class:`NumberDisplay` subclass instead.
    """

    format: Optional[Format] = None


class NumberDisplay(Display[NumberT], Generic[NumberT]):
    """Display hints specific to numeric values.

    Extends :class:`Display` with an engineering ``unit``, a presentation
    ``range`` (:class:`NumberConstraints`) and a ``decimals`` count for
    formatting.
    """

    #: Range within which the value must be set or to be presented to a user.
    range: Optional[NumberConstraints[NumberT]] = None

    #: Engineering unit for the value field.
    unit: Optional[Str] = None

    #: Number of decimals for formatting.
    #: .. todo:: Clarify overlap with ``range.step`` — both constrain precision.
    decimals: Optional[UInt8] = None


class Severity(Metadata, Enumeration):  # pylint: disable='too-many-ancestors'
    """EPICS alarm severity levels, ordered from no-alarm to invalid.

    Ordered (an :class:`Enumeration`) because severities have a natural
    ranking used by alarm propagation.
    """

    NO_ALARM = 0
    MINOR = 1
    MAJOR = 2
    INVALID = 3


class Status(Metadata, Category):  # pylint: disable='too-many-ancestors'
    """EPICS alarm status — the source/category that raised the alarm.

    Unordered (a :class:`Category`) because status values are independent
    labels rather than ranked levels.
    """

    OK = 0
    DEVICE = 1
    DRIVER = 2
    RECORD = 3
    DB = 4
    CONF = 5
    UNDEFINED = 6
    CLIENT = 7


class Alarm(Metadata, Struct):
    """Process alarm event.

    Records the current alarm state of a PV as a severity/status pair
    plus a free-form message. Used both as a standalone snapshot (on
    :class:`NTData`) and as the base for :class:`AlarmLimit`.
    """

    severity: Severity
    status: Optional[Status]
    message: Optional[Str]


class AlarmLimit(Alarm, Generic[NumberT]):
    """A single alarm boundary: an :class:`Alarm` with a numeric threshold.

    When the PV value crosses ``threshold``, the alarm described by the
    inherited ``severity`` / ``status`` / ``message`` fields is raised.
    Four of these are composed into :class:`AlarmLimits`.
    """

    threshold: NumberT


class AlarmLimits(Metadata, Struct, Generic[NumberT]):
    """Alarm threshold configuration for a numeric PV.

    Bundles four :class:`AlarmLimit` boundaries (low alarm, low warning,
    high warning, high alarm) with a ``priority`` ranking and a
    ``hysteresis`` dead-band to prevent alarm chatter.
    """

    #: Alarm evaluation priority — higher values are evaluated first when
    #: multiple PVs compete for operator attention.
    priority: Int32

    #: If value <= lowAlarmLimit the severity is lowAlarmSeverity.
    lowAlarmLimit: Optional[AlarmLimit[NumberT]]

    #: If value > lowAlarmLimit and <= lowWarningLimit then the severity is
    #: lowWarningSeverity.
    lowWarningLimit: Optional[AlarmLimit[NumberT]]

    #: If value is >= highWarningLimit and < highAlarmLimit then the severity is
    #: highWarningLimit.
    highWarningLimit: Optional[AlarmLimit[NumberT]]

    #:  If value is >= highAlarmLimit then the severity is highAlarmSeverity.
    highAlarmLimit: Optional[AlarmLimit[NumberT]]

    #: When a value enters an alarm limit this is how much it must change before is it
    #:  put into a lower severity state. This prevents alarm chatter.
    #: If this value is None, then it defaults to the value constraint.
    hysteresis: Optional[NumberT]


class Timestamp(Metadata, Struct):
    """A point in time, expressed as the EPICS ``time_t`` structure.

    Stores a time relative to the Unix epoch (midnight on 1 January 1970
    UTC) as a seconds + nanoseconds pair. See the EPICS spec at
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#time-t.

    .. todo:: ``secondsPastEpoch`` is currently typed as :class:`Int64` but
       the upstream spec uses an unsigned 64-bit value. Verify that the
       conversion path handles values past 2^63 correctly.
    """

    #: Seconds since Jan 1, 1970 00:00:00 UTC.
    secondsPastEpoch: Int64

    #: Nanoseconds relative to the secondsPastEpoch field.
    nanoseconds: Optional[Int32]


class Codec(Metadata, Struct, Generic[ScalarT]):
    """Encoding/compression scheme used to pack an N-dimensional array.

    Names the algorithm (e.g. a compression codec) used to encode the
    bytes in the array's ``value`` field, plus any parameters that codec
    needs to interpret them. See
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#image-data-and-codec.
    """

    #: Identifies the scheme by which the data in value is encoded, such as an algorithm
    #: used to compress the data. If it is not the empty string, the value of the
    #: codec.name field SHOULD be namespace qualified.
    #: .. todo:: The spec uses empty-string for "no codec". Decide whether to use a
    #:    required ``Str`` (empty = none) or keep ``Optional`` (None = none).
    name: Optional[Str]

    #: Contains any additional information required to interpret the data in value.
    #: The format and meaning of codec.parameters is codec.name-dependent.
    parameters: Optional[ScalarT]


class Dimension(Metadata, Struct):
    """Description of one axis of a (possibly cropped, binned) N-D array.

    Carries the on-the-wire size, the offset and full size in the original
    data source, the binning factor and the orientation. One of these is
    attached per axis to an :class:`NDTensorMetadata`.

    See https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#dimensions.
    """

    #: The number of elements in this dimension of the array.
    size: Int32

    #: The offset in this dimension relative to the origin of the original data source.
    offset: Int32

    #: The number of elements in this dimension of the original data source.
    fullSize: Int32

    #: The binning (pixel summation, 1=no binning) in this dimension
    binning: Int32

    #: The orientation (false=normal, true=reversed) in this dimension relative to the
    #: original data source.
    reverse: Bool


class Aggregated(Struct, Generic[NumberT]):
    """Summary statistic over several observations of a numeric value.

    Payload shape used by ``NTAggregate``: a central value (nominally the
    mean), an optional dispersion (RMS / standard deviation), the sample
    count and the first/last/min/max samples with their timestamps. Used
    for time-domain rebasing of high-rate signals (e.g. summarising an
    FPGA's 10 kHz output for display) and for compressed archive storage.

    Limitations: only describes symmetric distributions — no skewness,
    kurtosis or cross-variable correlation.
    """

    #: The center point of the observations, nominally the mean.
    value: NumberT

    #: Number of observations
    N: Optional[UInt32]

    #: Dispersion of observations,nominally the RMS or standard deviation
    dispersion: Optional[NumberT]

    #: Initial observation value
    first: Optional[NumberT]

    #: Time of initial observation
    firstTimeStamp: Optional[Timestamp]

    #: Final observation value
    last: Optional[NumberT]

    #: Time of final observation
    lastTimeStamp: Optional[Timestamp]

    #: Highest value in the N observations
    max: Optional[NumberT]

    #: Lowest value in the N observations
    min: Optional[NumberT]


## PV Metadata ################################################################


class PVMetadata(Metadata, Struct, Generic[DataWrapperT]):
    """Common base for the static per-PV metadata block.

    Holds the fields shared by every concrete metadata flavour: an optional
    ``pv_name`` and ``connected`` flag (used by ``NTMultiChannel``) and a
    free-form ``description`` carried by several Normative Types. The
    payload type is carried by the ``DataWrapperT`` generic parameter and
    can be recovered at runtime via ``get_args()`` / ``get_type_hints()``.

    Subclasses extend this with type-specific blocks (display, alarm limits,
    array shape, codec, …).
    """

    #: PV name of the channel (used by ``NTMultiChannel``).
    pv_name: Optional[Str]

    #: Short human-readable description (used by ``NTAttribute``,
    #: ``NTMultiChannel``, ``NTAggregate``).
    description: Optional[Str]

    #: Whether the channel is currently connected (used by ``NTMultiChannel``).
    connected: Optional[Bool]


PVMetadataT = TypeVar("PVMetadataT", bound=PVMetadata)


class ScalarMetadata(PVMetadata[ScalarT], Generic[ScalarT]):
    """PV metadata for a plain scalar value (non-numeric, non-enum).

    Adds only a :class:`Display` block on top of the common ``PVMetadata``
    fields. Used by generic ``NTScalar`` instances whose payload is e.g. a
    string.
    """

    display: Optional[Display[ScalarT]]


class NumberMetadata(PVMetadata[NumberT], Generic[NumberT]):
    """PV metadata for a numeric value.

    Extends ``PVMetadata`` with:

    * ``constraint`` — writable range / step (renamed from the v4 ``control``
      field for clarity).
    * ``display`` — number-specific display hints (unit, decimals, range).
    * ``alarm_limits`` — the low/high warning and alarm thresholds.
    """

    constraint: Optional[NumberConstraints[NumberT]]  # renamed from control
    display: Optional[NumberDisplay[NumberT]]
    alarm_limits: Optional[AlarmLimits[NumberT]]


class AttributeMetadata(PVMetadata[ScalarBaseT], Generic[ScalarBaseT]):
    """PV metadata for an ``NTAttribute`` payload.

    Carries a required ``name`` plus optional ``tags``, ``sourceType`` and
    ``source`` fields that ``NDArray`` attaches to attributes embedded in
    frames.
    """

    name: Str  # for NTAttribute and NTNamedValue

    #: For NTAttribute: Additional tags that an attribute can carry.
    tags: Optional[Array[Str]]

    #: Numeric code identifying the attribute's origin (e.g. driver, plugin).
    #: .. todo:: Consider replacing with an :class:`Enumeration` subclass.
    sourceType: Optional[Int32]

    #: Name of the PV or plugin instance that produced this attribute.
    source: Optional[Str]


class EnumMetadata(PVMetadata[Enumeration]):
    """PV metadata for an enum-valued PV.

    Alarm limits are expressed over the underlying :class:`EnumIndex` so that
    they can be compared numerically against the selected choice.
    """

    alarm_limits: Optional[AlarmLimits[EnumIndex]]


class TensorMetadata(PVMetadata[ScalarBaseT], Generic[ScalarBaseT]):
    """PV metadata for an N-dimensional array (tensor) payload.

    Adds an optional ``shape`` (logical dimensions of the flat array — e.g.
    length 1 for a vector, length 2 for a matrix) and a per-element ``mask``
    for marking invalid / missing samples. This subsumes the active schema's
    ``NTMatrix`` as the special case where ``len(shape) == 2``.
    """

    shape: Optional[Array[Int32]]
    mask: Optional[Array[Bool]]


class NDTensorMetadata(PVMetadata[Array[NumberT]], Generic[NumberT]):
    """Per-frame metadata for an ``NTNDArray`` (detector / camera image).

    Carries everything needed to interpret the raw pixel array: the
    :class:`Codec` used to encode/compress it, the compressed and
    uncompressed byte sizes, a monotonic ``uniqueId`` (frame counter),
    the data-acquisition timestamp, the logical :class:`Dimension` layout
    and any attached :class:`NTAttribute` values.

    Modelled on areaDetector's ``NDArray`` class. See
    https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#ntndarray.
    """

    #: Describes how the N-dimensional scalar array is represented.
    codec: Codec

    #: The size of the data in bytes after any compression or other encoding. The value
    #: MUST be equal to the product of the length of the scalar array field stored in
    #: the value field and the size of the scalar
    #: type in bytes (i.e. 1, 2, 4 or 8 for signed or unsigned byte, short, int or long
    #: respectively, 1 for boolean, 4 for float and 8 for double).
    compressedSize: Int32

    #: The size of the data in bytes before any compression or other encoding. The value
    #: MUST be equal to the product of the value of the size field of each element in
    #: the structure array dimension field (described below) and the size in bytes of
    #: the scalar type of the scalar array represented by value. If the number of
    #: elements of the dimension field is 0 the value of the uncompressedSize MUST be 0.
    uncompressedSize: Int32

    #: Monotonically increasing frame counter assigned by the data source.
    uniqueId: Int32
    dataTimeStamp: Timestamp
    dimension: Optional[Array[Dimension]]
    attribute: Optional[Array["NTAttribute"]]  # or Optional[tuple[MetaAttribute,...]]?


class MultiChannelMetadata(PVMetadata[Array[ScalarT]], Generic[ScalarT]):
    """Per-channel state for an ``NTMultiChannel``, stored as parallel arrays.

    Each array has one element per channel, all the same length as the
    ``NTData.data`` value array. This flat layout maps directly to Arrow
    columns without nested-struct flattening.
    """

    #: Name of each channel (PV name).
    channelName: Array[Str]

    #: Alarm severity of each channel.
    channelSeverity: Optional[Array[EnumIndex]]

    #: Alarm status of each channel.
    channelStatus: Optional[Array[EnumIndex]]

    #: Alarm message of each channel.
    channelMessage: Optional[Array[Str]]

    #: Timestamp of each channel's most recent update.
    channelTimestamp: Optional[Array[Timestamp]]

    #: User tag of each channel.
    channelUserTag: Optional[Array[Int32]]

    #: Connection state of each channel.
    channelConnected: Optional[Array[Bool]]


### NTData #######################################################################


class NTData(Struct, Generic[DataWrapperT, PVMetadataT]):
    """Generic base for every Normative Type in this prototype.

    Every concrete NT is a ``(data, metadata, alarm, timestamp, userTag)``
    tuple, parameterised on the payload wrapper type (``DataWrapperT``) and
    the static PV metadata type (``PVMetadataT``). This replaces the inline
    metadata fields used by the active schema with a uniform composition,
    so that converters only need to dispatch on one shape.
    """

    #: The primary PV value, wrapped in ``DataWrapperT``.
    data: DataWrapperT

    #: Static per-PV metadata (display hints, alarm limits, codec, …).
    metadata: PVMetadataT
    alarm: Optional[Alarm]
    timestamp: Optional[Timestamp]
    #: Interpretation is deliberately undefined.
    #: MAY be used by EPICS V4 agents in a user defined way.
    userTag: Optional[Int32]


class NTScalar(NTData[ScalarT, ScalarMetadata[ScalarT]], Generic[ScalarT]):
    """Scalar PV — any non-numeric scalar value (e.g. string) with display hints."""


class NTNumber(NTData[NumberT, NumberMetadata[NumberT]], Generic[NumberT]):
    """Numeric PV with range, display and alarm-limit metadata.

    Split out from :class:`NTScalar` so that the richer numeric metadata is
    only carried by PVs whose value is actually a :class:`Number`.
    """


class NTEnum(NTData[Enumeration, EnumMetadata]):
    """Ordered enumeration PV (``NTEnum``) with alarm limits over the index."""


class NTCategory(NTData[Category, PVMetadata[Category]]):
    """Unordered enumeration PV — no ordering, so no alarm limits."""


class NTAttribute(NTData[ScalarT, AttributeMetadata[ScalarT]], Generic[ScalarT]):
    """Named, tagged attribute value — the ``NTAttribute`` Normative Type."""


class NTStruct(NTData[StructT, PVMetadata[StructT]], Generic[StructT]):
    """PV whose payload is an arbitrary user-defined :class:`Struct`.

    The struct type can be defined statically (as a class with annotations)
    or created dynamically at runtime via
    :func:`~csml_data.schema.data_type.type_struct`. This subsumes the
    active schema's ``NTNameValue`` — a key-value pair list is simply an
    ``NTStruct`` whose fields are the keys::

        from csml_data.schema.data_type import type_struct

        MyKV = type_struct("MyKV", fields={"x": Float64, "y": Float64})
        # use as NTStruct[MyKV]
    """


class NTAggregate(NTStruct[Aggregated[NumberT]], Generic[NumberT]):
    """``NTAggregate`` — a summary statistic (mean, dispersion, min/max, …)
    computed over several observations. See :class:`Aggregated` for the
    payload shape."""


class NTTensor(
    NTData[Array[ScalarBaseT], TensorMetadata[ScalarBaseT]], Generic[ScalarBaseT]
):
    """N-dimensional array (tensor) PV with optional ``shape`` and ``mask``.

    Generalises vectors (``shape`` length 1), matrices (length 2) and
    higher-rank tensors. Replaces both ``NTScalarArray`` and ``NTMatrix``
    from the active schema.
    """


class NTNDArray(NTData[Array[NumberT], NDTensorMetadata[NumberT]], Generic[NumberT]):
    """N-dimensional numeric array frame — the ``NTNDArray`` Normative Type,
    carrying codec, dimensions and attached attributes via
    :class:`NDTensorMetadata`."""


class NTTable(NTTensor[StructT], Generic[StructT]):
    """Column-oriented table: an array of rows where each row is a ``Struct``.

    .. todo:: Recover the missing ``labels`` (``Array[Str]``) field from the
       upstream spec — possibly by parsing it out of the struct docstring.
    """


class NTMultiChannel(
    NTData[Array[ScalarT], MultiChannelMetadata[ScalarT]], Generic[ScalarT]
):
    """Aggregated values from multiple PV channels.

    The ``data`` field is an ``Array[ScalarT]`` with one element per channel.
    Per-channel state (name, alarm, timestamp, connection) is carried as
    parallel arrays in :class:`MultiChannelMetadata`, all the same length.
    The top-level ``alarm`` / ``timestamp`` on :class:`NTData` represent
    the aggregate state of the whole collection.
    """


class NTURI(Struct, Generic[StructT]):  # type: ignore
    """Generic URI used to address an EPICS V4 channel or RPC endpoint.

    Carries the four parts of a generic URI (``scheme``, ``authority``,
    ``path``, ``query``). Its primary purpose in EPICS is to give agents
    a well-formed, standards-compliant way to request a named resource
    from a channel — typically an EPICS V4 RPC channel.

    The ``pva`` scheme defined here implies (but does not require) the
    pvAccess protocol; a ``ca`` scheme for Channel Access is reserved for
    later. The ``query`` field is parameterised on a user-defined
    :class:`Struct` so callers can attach arbitrary typed arguments
    (e.g. a table of magnet setpoints).

    See https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html#nturi.
    """

    #: The scheme name must be given. For the pva scheme, the scheme name
    #: is “pva”. The pva scheme implies but does not require use of the pvAccess
    #: protocol
    scheme: Str

    #: If given, then the IP name or address of an EPICS network
    #: pvAccess or channel access server.
    authority: Optional[Str]

    #: The path gives the channel from which data is being requested.
    path: Str

    #: A name value system for passing parameters. The types of the
    #: argument value MUST be drawn from the following restricted set of scalar types:
    #: double, int, or string.
    query: Optional[StructT]  # type: ignore


if __name__ == "__main__":
    import doctest

    doctest.testmod()
