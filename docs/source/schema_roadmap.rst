Schema Roadmap
==============

The current normative type schema in ``csml_data.schema.normative_types``
provides a working foundation for bidirectional conversion between p4p,
PyArrow, and pandas.  However, several design limitations motivate further
development.  An experimental prototype in ``future.new_schema`` explores
an alternative approach.

Why Python Type Hints
---------------------

The `EPICS V4 Normative Types
<https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html>`_
(see also the `ntCPP reference
<https://epics-docs-dev2.readthedocs.io/en/latest/normative-types/ntCPP.html>`_)
are defined as nested p4p / pvData structures.  Working with them directly
means reading ``Value`` objects whose field names, nullability, and element
dtypes are only visible at runtime.  By re-expressing the same structures as
Python classes with type hints, ``csml_data`` gains:

* **Visibility in the editor.**  Fields and their types appear in IDE
  autocompletion, hover tooltips, and "go to definition" — a user writing
  ``nt.value`` or ``nt.alarm.severity`` sees the structure without opening
  the spec.
* **Static verification.**  Tools like ``mypy`` and ``pyright`` check that
  constructed values match the Normative Type shape, catching missing or
  misnamed fields before runtime.
* **Generic element types.**  Parameterised types such as
  ``NTScalar[Double]`` or ``NTNDArray[Array[Float]]`` keep the element dtype
  in the type system, so downstream conversions to PyArrow or pandas can be
  driven by introspection instead of string tags.
* **Single source of truth.**  The same class declarations drive p4p
  type-code generation, PyArrow schema generation, and docstring / Sphinx
  API docs — keeping code, schema, and documentation in sync.
* **Structural subtyping.**  :mod:`csml_data.schema.data_type` uses these
  annotations to compute :class:`~csml_data.schema.data_type.Fields`
  objects, which in turn power schema-matching: a p4p ``Value`` is
  identified as an ``NTScalar[Double]`` by checking that its fields are a
  superset of the declared ones.

These are the properties the current schema already delivers.  The roadmap
below targets the places where the **current** type hints are still too
loose (e.g. numeric metadata applied to string scalars) or too rigid (e.g.
``NTMatrix`` fixed to ``Double`` and two dimensions) to exploit them fully.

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

* Missing half-precision (FP16) and emerging low-precision float formats
  (BFloat16, FP8 E4M3/E5M2, FP4 E2M1) commonly used in modern machine
  learning training and inference.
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

Proposed Design (``future.new_schema``)
-----------------------------------------

The experimental prototype in ``src/future/new_schema.py`` addresses the
above issues with three key changes.

Closed Numeric Type Hierarchy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The generic ``Scalar`` base is replaced with concrete primitive types,
all inheriting from a ``Number`` base class:

* **Integers:** ``Int8`` / ``UInt8`` through ``Int64`` / ``UInt64``.
* **Standard floats:** ``Float32`` and ``Float64`` (IEEE 754 single and
  double precision).
* **ML-oriented low-precision floats:** ``Float16`` (FP16),
  ``BFloat16`` (brain float — FP32 exponent range with 7-bit mantissa,
  widely used in deep-learning training on TPUs and modern GPUs),
  ``Float8E4M3`` and ``Float8E5M2`` (OCP / IEEE P3109 FP8 formats for
  weights/activations and gradients respectively), and ``Float4E2M1``
  (the emerging FP4 format used by NVIDIA Blackwell and similar
  hardware).
* **Boolean / enum index:** ``Bool`` and ``EnumIndex``.

``Str`` is a separate marker subclass.  This enables type-safe dispatch:
numeric metadata can be constrained to ``Number`` subtypes at the type
level, and the expanded float hierarchy makes the schema usable for
machine-learning workloads where low-precision formats dominate.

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

The prototype in ``future.new_schema`` is experimental.  It has no
converter implementation, no p4p or PyArrow mapping, and no production
integration.  It is intentionally uncoupled from the active codebase to
allow free exploration of the design space.
