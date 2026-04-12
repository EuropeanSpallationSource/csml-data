Comparison with EPICS Base Types
=================================

This page compares the ``csml_data`` type system with the canonical EPICS
types defined in the `pvDataCPP <https://github.com/epics-base/pvDataCPP>`_
and `normativeTypesCPP <https://github.com/epics-base/normativeTypesCPP>`_
repositories, and identifies which differences originate from
`p4p <https://github.com/epics-base/p4p>`_ /
`pvxs <https://github.com/epics-base/pvxs>`_ rather than from ``csml_data``
itself.

.. contents:: On this page
   :local:
   :depth: 2

Scalar Types
------------

All 12 EPICS scalar types are covered by ``csml_data``.

.. list-table::
   :header-rows: 1
   :widths: 30 30 40

   * - EPICS pvData
     - csml_data
     - Notes
   * - ``pvBoolean``
     - :class:`~csml_data.schema.normative_types.Boolean`
     -
   * - ``pvByte`` (int8)
     - :class:`~csml_data.schema.normative_types.Byte`
     -
   * - ``pvShort`` (int16)
     - :class:`~csml_data.schema.normative_types.Short`
     -
   * - ``pvInt`` (int32)
     - :class:`~csml_data.schema.normative_types.Int`
     -
   * - ``pvLong`` (int64)
     - :class:`~csml_data.schema.normative_types.Long`
     -
   * - ``pvUByte`` (uint8)
     - :class:`~csml_data.schema.normative_types.UByte`
     -
   * - ``pvUShort`` (uint16)
     - :class:`~csml_data.schema.normative_types.UShort`
     -
   * - ``pvUInt`` (uint32)
     - :class:`~csml_data.schema.normative_types.UInt`
     -
   * - ``pvULong`` (uint64)
     - :class:`~csml_data.schema.normative_types.ULong`
     -
   * - ``pvFloat`` (float32)
     - :class:`~csml_data.schema.normative_types.Float`
     -
   * - ``pvDouble`` (float64)
     - :class:`~csml_data.schema.normative_types.Double`
     -
   * - ``pvString`` (UTF-8)
     - :class:`~csml_data.schema.normative_types.String`
     -

Fundamental Field Types
-----------------------

.. list-table::
   :header-rows: 1
   :widths: 25 25 50

   * - EPICS pvData
     - csml_data
     - Notes
   * - ``scalar``
     - :class:`~csml_data.schema._datamodel.Scalar`
     -
   * - ``scalarArray``
     - ``Array[T]`` (e.g. ``Array[Int]``)
     - Homogeneous array of a single scalar type.
   * - ``structure``
     - :class:`~csml_data.schema._datamodel.Struct`
     -
   * - ``union`` (named)
     - :class:`~csml_data.schema._datamodel.Variant`
     - Uses ``_type_var`` constraints to enumerate alternatives.
   * - ``union`` (variant/any)
     - ``AnyScalar``, ``AnyStruct``, ``AnyValue``
     - ``AnyScalar`` maps to p4p's ``"v"`` code (any scalar).
       ``AnyValue`` covers both scalars and structs. Named unions
       (``"U"``) cover typed alternatives. See
       :ref:`variant-union-precision`.
   * - ``structureArray``
     - ``Array[StructT]``
     - e.g. ``Array[Dimension]``, ``Array[NTAttribute]``.
   * - ``unionArray``
     - ``Array[ScalarT]``
     - Supported at the schema and p4p type-code layers (maps to ``"av"``).
       Arrow-to-pandas conversion is **not yet implemented** because PyArrow
       cannot convert ``dense_union`` to pandas (`arrow#31211
       <https://github.com/apache/arrow/issues/31211>`_). p4p's
       ``NTMultiChannel`` uses a concrete scalar array instead, so union
       arrays are not exercised by current NT types.

Standard Sub-Structures
-----------------------

.. list-table::
   :header-rows: 1
   :widths: 15 20 65

   * - EPICS
     - csml_data
     - Differences
   * - ``alarm_t``
     - :class:`~csml_data.schema.normative_types.Alarm`
     - Identical fields.
   * - ``time_t``
     - :class:`~csml_data.schema.normative_types.Time`
     - Identical fields.
   * - ``enum_t``
     - :class:`~csml_data.schema.normative_types.Enum`
     - Identical fields.
   * - ``display_t``
     - :class:`~csml_data.schema.normative_types.Display`
     - Limits are **generic** (``Display[ScalarT]``) instead of fixed
       ``double`` -- **follows p4p/pvxs**, which also type limits to match
       the value type. Has ``precision`` and ``form`` instead of ``format``
       -- **follows p4p/pvxs** ``form=True`` mode. The spec defines only a
       ``format`` (printf-style) field.
   * - ``control_t``
     - :class:`~csml_data.schema.normative_types.Control`
     - Limits are **generic** (``Control[ScalarT]``) -- **follows p4p/pvxs**.
   * - ``alarmLimit_t``
     - :class:`~csml_data.schema.normative_types.AlarmLimit`
     - Limits are **generic** (``AlarmLimit[ScalarT]``) -- **follows
       p4p/pvxs**. ``hysteresis`` remains ``Double`` in both p4p/pvxs and
       csml_data.

Normative Types
---------------

Covered Types
~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 15 20 65

   * - EPICS NT
     - csml_data
     - Differences
   * - ``NTScalar``
     - :class:`~csml_data.schema.normative_types.NTScalar`
     - Adds ``valueAlarm`` (optional) -- **follows p4p/pvxs** which add this
       as a builder flag (not in normativeTypesCPP). Missing ``descriptor``
       -- **follows p4p/pvxs** which also omit it.
   * - ``NTScalarArray``
     - :class:`~csml_data.schema.normative_types.NTScalarArray`
     - Same as ``NTScalar``: ``valueAlarm`` added and ``descriptor`` missing,
       both **following p4p/pvxs**.
   * - ``NTEnum``
     - :class:`~csml_data.schema.normative_types.NTEnum`
     - Adds ``display``, ``control``, ``valueAlarm`` -- **follows p4p** which
       offers these as builder flags. Missing ``descriptor`` -- **follows
       p4p**. The normativeTypesCPP spec only defines ``descriptor``,
       ``alarm``, and ``timeStamp`` as optional fields.
   * - ``NTMatrix``
     - :class:`~csml_data.schema.normative_types.NTMatrix`
     -
   * - ``NTNameValue``
     - :class:`~csml_data.schema.normative_types.NTNameValue`
     -
   * - ``NTURI``
     - :class:`~csml_data.schema.normative_types.NTURI`
     -
   * - ``NTTable``
     - :class:`~csml_data.schema.normative_types.NTTable`
     -
   * - ``NTAttribute``
     - :class:`~csml_data.schema.normative_types.NTAttribute`
     - ``value`` is a variant union over all scalar types (matching p4p's
       ``"v"`` type code). The spec allows any pvData type, but p4p only
       carries scalars in practice. Includes ``sourceType`` and ``source`` as
       required -- **follows p4p/pvxs** which only expose ``NTAttribute``
       in the ``NTNDArrayAttribute`` form. Neither p4p nor pvxs provides
       a standalone ``NTAttribute`` class.
   * - ``NTNDArray``
     - :class:`~csml_data.schema.normative_types.NTNDArray`
     - Value is typed via the ``AnyScalarArray`` variant with matching tags.
       Missing top-level ``descriptor`` and ``display`` -- **follows
       p4p/pvxs** which also omit both.
   * - ``NTMultiChannel``
     - :class:`~csml_data.schema.normative_types.NTMultiChannel`
     - ``value`` is a parameterized ``Array[T]`` (e.g. ``Array[Double]``)
       instead of ``unionArray`` -- **follows p4p** which also uses a
       concrete scalar array. Includes ``isConnected`` -- **follows p4p**
       (not in normativeTypesCPP). pvxs does not implement
       ``NTMultiChannel``.
   * - ``NTAggregate``
     - :class:`~csml_data.schema.normative_types.NTAggregate`
     -

Missing Types
~~~~~~~~~~~~~

The following EPICS Normative Types are **not implemented** in ``csml_data``.
None of these are provided by p4p or pvxs either.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - EPICS NT
     - Description
   * - ``NTContinuum``
     - Continuous function: ``base`` (independent variable), ``value``
       (dependent variable), and ``units`` arrays.
   * - ``NTHistogram``
     - Histogram: ``ranges`` (N+1 bin edges) and ``value`` (bin counts).
   * - ``NTUnion``
     - Generic union wrapper around a single ``value`` union field.
   * - ``NTScalarMultiChannel``
     - Scalar-only multi-channel (same layout as ``NTMultiChannel`` but
       ``value`` is a plain scalar array instead of a union array).
       Effectively what ``NTMultiChannel`` already is in both p4p and
       csml_data, since both use a scalar array for the value field.

Origin of Differences
---------------------

Most differences between ``csml_data`` and the normativeTypesCPP spec
originate from p4p and pvxs, not from ``csml_data`` itself.  ``csml_data``
models its types to match the structures that p4p actually produces and
consumes, which is the pragmatic choice for interoperability.

Inherited from p4p / pvxs
~~~~~~~~~~~~~~~~~~~~~~~~~~

These differences exist because p4p and/or pvxs deviate from the
normativeTypesCPP reference implementation:

- **Generic display/control/alarmLimit limits** -- p4p and pvxs type the
  ``limitLow``/``limitHigh`` fields to match the value's scalar type rather
  than using fixed ``double``.
- **``precision`` + ``form`` instead of ``format``** -- p4p's ``form=True``
  builder flag replaces the printf-style ``format`` string with an integer
  ``precision`` and an ``enum_t`` ``form`` field. pvxs follows the same
  convention.
- **``valueAlarm`` on NTScalar/NTScalarArray** -- p4p and pvxs offer this
  as a builder option; normativeTypesCPP defines ``alarmLimit_t`` but does
  not include it in any NT builder.
- **``display``/``control``/``valueAlarm`` on NTEnum** -- p4p adds these as
  builder flags; normativeTypesCPP does not.
- **``descriptor`` missing from NTScalar, NTScalarArray, NTEnum** -- p4p
  and pvxs omit this field from their builders, even though
  normativeTypesCPP defines it as optional.
- **``NTAttribute`` always includes ``sourceType``/``source``** -- p4p and
  pvxs only expose ``NTAttribute`` in the ``NTNDArrayAttribute`` form (used
  inside ``NTNDArray``). Neither provides a standalone ``NTAttribute``
  without these fields.
- **``NTMultiChannel.value`` is a scalar array** -- p4p uses a scalar array
  type code (e.g. ``"ad"``); normativeTypesCPP uses a ``unionArray``.
  csml_data supports union arrays at the schema and p4p type-code layers
  (``Array[ScalarT]`` maps to ``"av"``), but ``NTMultiChannel`` follows
  p4p's concrete scalar array convention.
- **``NTMultiChannel.isConnected``** -- p4p always includes this field;
  normativeTypesCPP does not define it.
- **``NTNDArray`` missing top-level ``descriptor`` and ``display``** --
  p4p and pvxs omit both from their builders.
- **``alarm``/``timeStamp`` always present** -- p4p and pvxs always include
  these fields in their NT builders rather than making them optional.
  csml_data models them as ``Optional`` to allow structural subtyping.

.. _variant-union-precision:

Variant union precision
~~~~~~~~~~~~~~~~~~~~~~~

p4p's ``"v"`` type code is technically unconstrained at the C++ level (the
pvxs variant union can hold any pvData value), but in practice it only ever
carries scalar values — no Normative Type puts an array or struct into a
``"v"`` field.  csml_data's type system is more precise here:

- ``AnyScalar`` (maps to ``"v"``) — any scalar type.
- ``AnyValue`` — any scalar or struct (no p4p equivalent code).

If a field needed to hold an array or struct at runtime, a **named union**
(``"U"``) with explicit alternatives would be used — which csml_data already
supports via constrained ``TypeVar`` variants.  The absence of an
unconstrained ``DataWrapper``-level variant is therefore a deliberate
precision choice rather than a gap.
