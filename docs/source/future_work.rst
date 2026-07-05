Future Work
===========

This page collects the development directions of ``csml_data`` that are
**not actionable today** — because they depend on a change to the `EPICS
Normative Types specification
<https://docs.epics-controls.org/en/latest/pv-access/Normative-Types-Specification.html>`_,
on an upstream project (p4p, PyArrow, the EPICS Archiver Appliance), or on
a schema redesign that is still being explored.

Source-code convention
----------------------

Development notes in the source code carry one of two tags:

* ``TODO`` — actionable now: an investigation, verification, or enhancement
  that can be implemented in this codebase as it stands.  The open items
  are concentrated in the archive layer; see the module docstring of
  :mod:`csml_data.archive._decoder` for the current backlog.
* ``FUTURE`` — not actionable now: gated on a specification change, an
  upstream fix, or a redesign.  These notes preserve intent and context at
  the point in the code they concern, but they are not a backlog.

Schema evolution
----------------

Most ``FUTURE`` notes in :mod:`csml_data.schema.normative_types` describe
ways the schema could become stricter or more expressive: numeric-only
metadata separated from string scalars, enum-typed alarm severity and
status, optional ``Time`` fields, and an N-dimensional replacement for
``NTMatrix``.  These are consolidated and explored in depth in
:doc:`schema_roadmap`, with an experimental prototype in
``src/future/new_schema.py``.

Upstream-gated items
--------------------

Conversion layer
~~~~~~~~~~~~~~~~

* **Variant (union) columns in pandas.**  The schema and p4p type-code
  layers fully support variants, but PyArrow's ``dense_union`` cannot be
  converted to pandas (`arrow#31211
  <https://github.com/apache/arrow/issues/31211>`_) and ``pa.array()``
  does not accept union type hints (`arrow#19157
  <https://github.com/apache/arrow/issues/19157>`_); Parquet has no union
  logical type either (PARQUET-756).  Variant conversion stays confined to
  the Arrow/pandas step until PyArrow adds support.
* **Zero-copy scalar hand-off to p4p.**  ``p4p.Value`` does not accept
  numpy generic types (only ``ndarray`` for array data), so scalar data is
  copied and variant element types are erased on the way in.
* **Optional-list inconsistency in p4p.**  p4p yields ``[]`` rather than
  ``None`` for unset optional arrays (e.g. ``Optional[Array[String]]``);
  a workaround in :mod:`csml_data.convert.p4p2arrow` can be dropped once
  this is fixed upstream.

Archive layer
~~~~~~~~~~~~~

* **ISO 8601 timestamps in management-API responses.**  The Archiver
  Appliance emits timezone-abbreviation datetime strings in its JSON
  endpoints; :mod:`csml_data.archive._client` carries a client-side
  conversion that could be removed if the appliance adopted ISO 8601 with
  numeric offsets (an upstream issue is the concrete next step).
* **Truly optional metadata columns.**  Decoded DataFrames carry
  null-or-zero-filled columns (e.g. ``timeStamp.userTag``) because the
  normative type schema marks those fields required; making them optional
  is part of the schema evolution above.
