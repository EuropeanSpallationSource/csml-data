Changelog
=========

All notable changes to ``csml_data`` are documented in this file.

The format is based on `Keep a Changelog <https://keepachangelog.com/en/1.1.0/>`_,
and this project adheres to `Semantic Versioning <https://semver.org/spec/v2.0.0.html>`_.

Unreleased
----------

0.1.0 — 2026-04-25
------------------

Added
~~~~~

- ``archive`` subpackage: ``get_archived_data()`` retrieves and decodes
  protobuf streams from an EPICS Archiver Appliance into pandas DataFrames.
- Time-weighted aggregation via ``aggregate()`` producing
  NTAggregate-compatible DataFrames.
- Bidirectional conversion between p4p Values, PyArrow, and pandas through
  ``p4p2dataframe()`` / ``dataframe2p4p()``.
- Schema layer modelling EPICS Normative Types (``NTScalar``, ``NTNDArray``,
  ``NTEnum``, ``NTAggregate``, ``NTMatrix``, ``NTNameValue``, ``NTAttribute``,
  and union arrays) with introspection via the ``DataType`` system.
- ``py.typed`` marker for downstream type-checker support.
- Sphinx documentation: EPICS type comparison, archiver comparison, schema
  roadmap, notebooks, and API reference.

Changed
~~~~~~~

- Vectorised struct flattening, unflattening, and Arrow ↔ p4p conversion;
  reduced timestamp-conversion copies in ``p4p2pandas``.
- Column-oriented construction in ``ArchiveChunk`` and zero-copy numpy views
  for Arrow-to-p4p array conversion.
- Renamed ``ScalarArrayT`` / ``AnyScalarArray`` to ``NumberArrayT`` /
  ``AnyNumberArray``.
- Renamed ``_datamodel`` and ``_new_schema`` modules to drop the leading
  underscore.

Fixed
~~~~~

- GitLab CI: declared ``ptars`` and ``requests`` runtime dependencies, pinned
  jobs to docker runners, and resolved ruff/mypy/pylint drift across the
  pipeline.
