Schema Roadmap
==============

The current normative type schema in ``csml_data.schema.normative_types``
provides a working foundation for bidirectional conversion between p4p,
PyArrow, and pandas.  However, several design limitations motivate further
development.  An experimental prototype in ``future._new_schema`` explores
an alternative approach.

Current Limitations
-------------------

Type Safety Gaps
~~~~~~~~~~~~~~~~

* **No distinction between numeric and string scalars.**
  ``NTScalar`` bundles numeric-only metadata (``Display``, ``Control``,
  ``AlarmLimit``) with the scalar value, even when the value type is
  ``String``.  This means a string scalar carries fields like display
  limits that have no meaning for it.

* **Alarm fields use raw integers.**
  ``Alarm.severity`` and ``Alarm.status`` are stored as ``Int`` instead
  of proper enumerations, losing type safety and readability.

* **Enum conflates type and runtime data.**
  The ``Enum`` struct mixes the enum type definition with a runtime
  index-to-choices mapping, making it harder to reason about statically.

Incomplete Type Coverage
~~~~~~~~~~~~~~~~~~~~~~~~

* Missing half-precision float type.
* ``NTMatrix`` is hardcoded to ``Double`` and two-dimensional arrays only.
* ``Time.nanoseconds`` and ``Time.userTag`` should be optional but are
  required.
* ``NTURI`` has an ordering issue: the required ``path`` field comes after
  the optional ``authority`` field.

Composability Issues
~~~~~~~~~~~~~~~~~~~~

* **Metadata coupling.**
  Display, control, and alarm-limit metadata is applied inline to generic
  scalar types, rather than being dispatched based on whether the value
  type is numeric.

* **NTMultiChannel duplication.**
  ``NTMultiChannel`` duplicates per-channel alarm, time, and severity
  fields as parallel arrays instead of composing ``NTScalar`` instances.

* **AlarmLimit granularity.**
  ``AlarmLimit`` needs separate sub-fields for each limit boundary.

Proposed Design (``future._new_schema``)
-----------------------------------------

The experimental prototype in ``src/future/_new_schema.py`` addresses the
above issues with three key changes.

Closed Numeric Type Hierarchy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The generic ``Scalar`` base is replaced with concrete primitive types
(``Bool``, ``Int8``/``UInt8`` through ``Int64``/``UInt64``, ``Float32``,
``Float64``, ``EnumIndex``), all inheriting from a ``Number`` base class.
``Str`` is a separate marker subclass.  This enables type-safe dispatch:
numeric metadata can be constrained to ``Number`` subtypes at the type
level.

Metadata Segregation
~~~~~~~~~~~~~~~~~~~~

A ``Metadata`` marker class distinguishes static descriptors from payload
data.  Specialised metadata structs are introduced:

* ``NumberConstraints`` and ``NumberDisplay`` — apply only to numeric types.
* ``AlarmLimits[NumberT]`` — generic over the number type.
* ``Timestamp``, ``Codec``, ``Dimension``, ``Aggregated`` — shared across
  types where applicable.

Uniform Composition via ``NTData``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Every normative type becomes a thin wrapper around a generic base::

   class NTData(Struct, Generic[DataWrapperT, PVMetadataT]):
       data: DataWrapperT
       metadata: PVMetadataT
       alarm: Optional[Alarm]
       timestamp: Optional[Timestamp]
       userTag: Optional[Int32]

The metadata type parameter varies with the data type:

* ``NTScalar[String]`` carries ``ScalarMetadata`` (no numeric constraints).
* ``NTNumber[Float64]`` carries ``NumberMetadata`` (with alarm limits).
* ``NTArray[Float64]`` carries ``TensorMetadata`` (with shape and mask).
* ``NTNDArray`` carries ``NDTensorMetadata`` (with codec, dimensions,
  attributes).

Additional improvements:

* ``NTMatrix`` is generalised into ``NTArray`` supporting N-dimensional
  tensors.
* ``Category`` and ``Enumeration`` encode choices as enum members rather
  than runtime data.
* ``NTMultiChannel`` uses a single ``MultiChannelMetadata`` with parallel
  arrays instead of duplicated fields.

Status
------

The prototype in ``future._new_schema`` is experimental.  It has no
converter implementation, no p4p or PyArrow mapping, and no production
integration.  It is intentionally uncoupled from the active codebase to
allow free exploration of the design space.
