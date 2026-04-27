Changelog
=========

All notable changes to ``csml_data`` are documented in this file.

The format is based on `Keep a Changelog <https://keepachangelog.com/en/1.1.0/>`_,
and this project adheres to `Semantic Versioning <https://semver.org/spec/v2.0.0.html>`_.

Unreleased
----------

0.3.0 — 2026-04-26
------------------

Added
~~~~~

- ``ArchiveReader`` is now re-exported from ``csml_data.archive``, giving
  it a stable public import path (``from csml_data.archive import
  ArchiveReader``) for direct access to the management-API endpoints.
- ``get_archiver`` is now re-exported from ``csml_data.archive`` so
  callers can resolve the appliance hosting a given PV without reaching
  into the underscored ``_environment`` module.
- ``to_iso`` ships with a small fallback table
  (``_TZ_ABBREV_FALLBACK``) covering DST abbreviations that aren't
  standalone IANA zones (``CEST``, ``BST``, ``EDT``, ``PDT``).

Fixed
~~~~~

- ``to_iso`` now works under any system timezone. Previously the
  ``tzinfos`` callback called ``dateutil.tz.gettz(None)`` for numeric
  offsets like ``+01:00``, which silently returned the local zone (UTC
  on most CI containers) and dropped the actual offset. Numeric offsets
  pass through unchanged; ``CEST``-style abbreviations resolve via the
  new fallback table.
- Updated Javadoc URLs in ``ArchiveReader`` docstrings to point at the
  upstream EPICS Archiver Appliance docs on Read the Docs (the previous
  URLs targeted ESS's internal mgmt UI and were unreachable from outside
  the network).

Changed
~~~~~~~

- The local protobuf source/output trio
  (``EPICSEvent.proto`` / ``EPICSEvent_pb2.py`` / ``.pyi``) is now
  prefixed with an underscore for visibility consistency with the rest
  of ``archive/``. The descriptor metadata inside the generated module
  was patched to keep ``DESCRIPTOR.name`` and class ``__module__`` in
  sync with the new filename.
- ``EPICSEvent_pb2`` is excluded from sphinx-apidoc API generation so
  protoc-generated message classes no longer appear in the published
  docs.

0.2.1 — 2026-04-26
------------------

Fixed
~~~~~

- Archiver management-API responses contained timestamp strings such as
  ``"Mar/08/2023 13:20:02 CET"`` that pandas could not parse. Such
  strings are now converted to ISO 8601 (named timezones resolved via
  ``dateutil.tz.gettz``) inside ``normalize_archiver_response``.

Changed
~~~~~~~

- Renamed the internal ``fix_json_incomplete_loads`` helper to
  ``normalize_archiver_response`` to reflect that it now handles both
  JSON-scalar coercion and datetime normalisation.
- ``python-dateutil`` is now a declared runtime dependency (it was
  transitively available via pandas).

Documented
~~~~~~~~~~

- TODOs on ``get_archived_data`` for two open questions when statistical
  operators (``mean``, ``std``, …) are used: how the archiver populates
  ``alarm.severity`` / ``alarm.status`` for synthesised bin records,
  and how operator-induced value-type changes (e.g. ``mean(enum_pv)``
  yielding ``float64``) interact with the schema's ``CategoricalDtype``.

0.2.0 — 2026-04-25
------------------

Added
~~~~~

- ``operator`` keyword on ``get_archived_data()`` for server-side
  processing on the EPICS Archiver Appliance — wraps the PV as
  ``"<operator>(<pv>)"`` so the archiver returns time-binned statistics
  (``mean``, ``min``, ``max``, ``std``, ``median``, ``count``, …) instead
  of raw samples. Bin width defaults to 900 s and can be overridden with
  an ``_<seconds>`` suffix (e.g. ``mean_3600``).
- ``.pre-commit-config.yaml`` mirroring the GitLab CI lint stage
  (``ruff``, ``mypy``, ``pylint``) plus standard hygiene hooks. Setup:
  ``pip install -r dev-requirements.txt && pre-commit install``.

Changed
~~~~~~~

- Documentation: install instructions clarified that GitLab API auth
  requires a token (not a login password); ``--no-index`` is *not*
  paired with ``--index-url`` because pip's ``--no-index`` overrides
  ``--index-url`` and disables the registry.
- Documentation: ``archiver_comparison`` updated — ``csml_data.archive``
  now matches ``py-epicsarchiver``'s server-side processing surface.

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
