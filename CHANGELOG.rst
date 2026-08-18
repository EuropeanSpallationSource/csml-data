Changelog
=========

All notable changes to ``csml_data`` are documented in this file.

The format is based on `Keep a Changelog <https://keepachangelog.com/en/1.1.0/>`_,
and this project adheres to `Semantic Versioning <https://semver.org/spec/v2.0.0.html>`_.

Unreleased
----------

Documentation
~~~~~~~~~~~~~

- Installation instructions now point at the ESS Artifactory ``ics-pypi``
  repository (via the ``pypi-virtual`` pip index, which needs no token);
  the GitLab Package Registry deploy-token walkthrough is removed. The
  release job's Twine credentials moved from ``.gitlab-ci.yml`` to
  group-level CI/CD variables.
- ESS-internal archiver hostnames and IP addresses in docstrings, doctests
  and the ``archived_data`` notebook replaced with public placeholder
  examples following the EPICS Archiver Appliance user guide
  (``archiver.slac.stanford.edu``); the ``EPICSEvent.proto`` provenance
  links now point at the upstream GitHub source. Done in preparation for
  the public GitHub mirror.
- README notes the read-only GitHub mirror at
  ``EuropeanSpallationSource/csml-data`` and that development stays on
  ESS GitLab.

0.6.2 — 2026-08-11
------------------

Added
~~~~~

- ``rebin()`` in ``csml_data.convert.timeaverage`` (exported at package
  level): vectorised time-weighted zero-order-hold means over arbitrary,
  caller-supplied bin edges — the value-only, numpy-in/numpy-out sibling of
  ``aggregate()`` for real-time and sliding-window use. Time arithmetic is
  int64 nanoseconds; uncovered bins yield ``NaN``. Agrees with
  ``aggregate()`` on any epoch-aligned grid (FR14).

Documentation
~~~~~~~~~~~~~

- ``requirements.md`` synchronised with released behaviour (metadata default
  and tolerance, delta-update preservation, ``aggregate`` window semantics
  and O(window) cost, resolution caching, cached retrieval) and given
  FR ↔ test-class traceability: every FR section now ends with a
  *Covered by:* line naming its covering test classes. The page is rendered
  in the Sphinx documentation.
- Contributor guardrails codified in ``CLAUDE.md`` ("Requirements Contract &
  Test Governance") and summarised in the README: behaviour changes update
  the FR, its named test classes and the changelog together; documented
  defaults only change as breaking changes; every bug fix carries a
  regression test that fails on the pre-fix code.
- Docs and notebooks are now guarded: the Sphinx build re-executes all
  three example notebooks (stored outputs cleared) and a notebook
  execution error fails the build instead of rendering a traceback into
  the published pages. ``archived_data.ipynb`` runs offline from real
  archiver snapshots recorded on 2026-07-09 and bundled under
  ``docs/source/notebooks/snapshots/``; deleting a snapshot file
  re-records it against a live Archiver Appliance. Documented in
  ``CLAUDE.md`` ("Docs & notebooks") together with the rule to keep
  documentation pages and the ``csml_data/__init__.py`` Public API
  docstring in step with behaviour.

Fixed
~~~~~

- ``p4p2dataframe.ipynb`` had been broken since the 0.6.0 metadata-exclusion
  default (it read ``display.form`` from the converted frame); it now passes
  ``include_metadata=True`` and explains the default. Caught by the new
  execution guardrail.

0.6.1 — 2026-07-09
------------------

Fixed
~~~~~

Both fixes were diagnosed by Eskil Olofsson on ESS's real-time *epicsml*
pipeline (27 PVs on a 30 s period) and ported from his
``fix/cache-p4p-type-resolution`` branch.

- ``p4p2dataframe()`` silently lost unmarked fields from monitor delta
  updates whenever it rebuilt values: assigning a sub-``Value`` into a new
  ``p4p.Value`` copies only its *changed-marked* fields. Since 0.6.0 the
  rebuild runs for every metadata-bearing PV (metadata pruning), so a delta
  update marking only ``value`` zeroed ``alarm`` and ``timeStamp`` — the
  index collapsed to the epoch. Fields are now materialised as plain dicts,
  carrying the full merged state regardless of the change mask.
- ``aggregate(begin=)`` cost scaled with the age of the oldest input sample
  instead of the window size: every bucket from the oldest sample to ``end``
  was resampled and group-aggregated, then discarded by the final slice. A
  single months-old sample from a rarely-updating PV cost seconds per call
  (up to 12 s per 30 s window in the epicsml pipeline). Samples at or before
  ``begin`` now collapse to a single zero-order-hold carrier just before the
  window, with the resample's bucket-grid anchor pinned so the output is
  unchanged (verified property-testing old vs new on randomised inputs,
  including grid-anchor-sensitive periods).

0.6.0 — 2026-07-09
------------------

Changed
~~~~~~~

- **Breaking:** ``p4p2dataframe()`` no longer extracts the static channel
  metadata substructures (``descriptor``, ``display``, ``control``,
  ``valueAlarm``) into columns by default — this metadata describes the
  channel configuration, not the measurement, so there is no point
  converting the same metadata for every measurement. Pass
  ``include_metadata=True`` for the previous behaviour. The
  per-measurement fields (``value``, ``alarm``, ``timeStamp``) are always
  converted, matching ``get_archived_data()``, whose ``include_metadata``
  already defaulted to False.
- The non-compliant-metadata tolerance introduced in 0.5.2 is now only
  reachable with ``include_metadata=True`` (by default the offending
  substructures are excluded before matching, so no warning is logged),
  and its warning is logged once per distinct structure per process
  rather than once per call.

Fixed
~~~~~

- The 0.5.2 tolerance for non-compliant metadata made ``p4p2dataframe()``
  far too slow for online use: schema matching walks the whole schema
  tree, and for a non-compliant PV every call repeated one failing
  exhaustive search plus a combinatorial search over metadata field
  subsets (163 ms per call, capping a monitor loop at ~6 Hz; 32.5 ms even
  for compliant structures). Schema resolution is now cached per distinct
  p4p type, so the search runs once per structure per process; conversion
  takes ~0.7 ms per call by default (~1.4 ms with
  ``include_metadata=True``).

0.5.2 — 2026-07-06
------------------

Fixed
~~~~~

- ``p4p2dataframe()`` failed with ``ValueError: schema not found`` for PVs
  whose metadata substructures violate the Normative Types specification,
  as served by some real-world IOCs — e.g. a byte ``valueAlarm.hysteresis``
  on a double PV (pvData-based IOCs), or float ``control`` limits on a
  double PV. Schema matching remains strict; ``p4p2dataframe()`` now
  removes the smallest set of non-compliant metadata substructures (never
  the primary ``value``) from the conversion and logs a warning naming
  them, so the offending IOC can be reported and fixed. Structures that
  match no schema even after removal still raise ``ValueError``.
- Ambiguous type-variable substitutions during schema matching (e.g. mixed
  numeric types across ``ScalarT``-parameterised fields) leaked
  ``KeyError: ~ScalarT`` instead of raising the documented ``ValueError``.

0.5.1 — 2026-07-02
------------------

Fixed
~~~~~

- ``dataframe2p4p()`` raised ``ValueError: arrow_type=DataType(large_string)
  could not be parsed`` under pandas >= 3.0, whose default Arrow-backed
  string dtype reaches ``pa.Table.from_pandas`` as ``large_string``.
  ``large_string`` is now accepted as an alias for ``String`` when reading
  Arrow types; the emitted Arrow type is unchanged (``string``).

0.5.0 — 2026-05-29
------------------

Added
~~~~~

- ``csml_data.timestamp`` is now part of the public API (re-exported from
  the package root, previously only available as
  ``csml_data._environment.timestamp``).
- New ``csml_data.cache_layout`` module of pure encoders for the canonical
  on-disk cache layout: ``timestamp2str`` / ``str2timestamp``,
  ``interval2str`` / ``str2interval``, ``period2str`` / ``str2period``, and
  ``pv2file`` / ``file2pv``. All eight are re-exported from the package root.
- ``csml_data.archive.get_cached_data`` -- fetch a PV from the Archiver
  through a time-windowed Feather cache, with exact-match and
  covering-interval lookups and ``raw`` / ``aggregate_<seconds>`` /
  Archiver-side operator dispatch. The cache root is read from the
  ``CSML_CACHE_PATH`` environment variable or passed via ``root=``.

Changed
~~~~~~~

- ``aggregate()`` gained optional ``begin`` / ``end`` arguments. When given,
  the input is filled forward to ``end`` (EPICS zero-order-hold semantics)
  and the leading partial bucket before ``begin`` is dropped, so the result
  is half-open ``(begin, end]``. The result's index now always carries
  ``freq = period``. Calls without ``begin`` / ``end`` are unchanged except
  for the new ``freq``.
- ``timestamp()`` now pins every return value to nanosecond resolution
  (``.as_unit("ns")``), so a parsed string or tz-aware ``Timestamp`` no
  longer comes back at microsecond resolution and silently changes the scale
  of ``.to_numpy().astype(int)``.

Removed
~~~~~~~

- **Breaking (on-disk cache only).** The cache interval-directory name
  changed from a raw nanosecond pair (``<ns>-<ns>``) to ISO 8601 basic UTC
  with a double-dash separator (e.g. ``20240924T000000Z--20250325T000000Z``).
  Existing ``<ns>-<ns>`` directories are no longer recognised by the
  covering-cache search; **delete ``data_cache/`` (or your configured
  ``CSML_CACHE_PATH``) and re-fetch** to rebuild it in the new format. No
  migration script is provided.

0.4.1 — 2026-05-07
------------------

Fixed
~~~~~

- ``README.rst`` used the Sphinx-only ``:ref:`` role, which broke
  ``twine check`` (run via ``readme_renderer`` under plain docutils)
  on the release stage of tag ``v0.4.0``. Replaced with the named
  hyperlink target syntax ``pre-commit-hooks_`` -- valid in both
  Sphinx and plain docutils. Tag ``v0.4.0`` published nothing to
  the package registry; ``0.4.1`` is the first release on this
  release line.

0.4.0 — 2026-05-07
------------------

Added
~~~~~

- ``aggregate()`` now reduces metadata when present in the input:
  ``alarm.severity`` (worst severity), ``alarm.status`` (worst status
  among rows at the worst severity), ``alarm.message`` (unique-or-error
  among rows at the worst severity and status), and the input's
  ``display.description`` is reduced to the output's ``descriptor``
  (unique-or-error). Inputs without these columns continue to work
  unchanged.
- ``aggregate()`` accepts a flat ``DataFrame`` shaped like a flattened
  ``NTScalar`` time series in addition to the previous ``Series`` of
  floats. A ``Series`` input now defaults ``timeStamp.userTag`` to 0.
- ``flat_pandas_fields`` helper in ``csml_data.convert._arrow_types``
  flattens a struct schema into pandas-friendly columns, recursively
  substituting ``Time`` with the ``Index`` workaround (a single
  ``Nanoseconds`` value plus ``userTag``).
- ``StructType.flat_fields()`` method for a generic, type-agnostic
  flatten of nested struct fields with a configurable separator.

Changed
~~~~~~~

- **Breaking.** ``aggregate()``'s output column names now reflect the
  flattened ``NTAggregate`` shape: ``firstTimeStamp`` becomes
  ``firstTimeStamp.value`` and ``firstTimeStamp.userTag`` (likewise
  ``lastTimeStamp``); the result's index is named ``timeStamp.value``
  (was ``timeStamp``).
- **Breaking.** ``aggregate()`` no longer renames the caller's index
  in place. Callers must name their input index ``"timeStamp.value"``
  -- otherwise ``aggregate()`` raises rather than silently coercing.

Fixed
~~~~~

- ``NTAggregate.descriptor`` is now ``Optional[String]`` (was
  ``String``). Without this, a ``Series`` aggregated with no metadata
  could not round-trip via ``dataframe2p4p`` because no schema match
  with a missing ``descriptor`` exists. Brings ``NTAggregate`` in line
  with every other Normative Type in the codebase.
- ``AnyValue._type_var`` now references ``ValueT`` (was ``StructT``, a
  copy-paste error that made schema lookups for any value-typed variant
  fail).
- ``AnyNumberArray._type_var_tags`` now uses the correct attribute name
  (was ``_tags``, which the ``Variant`` base class never read).

Refactored
~~~~~~~~~~

- ``Index`` and ``Nanoseconds`` moved from
  ``csml_data.schema.normative_types`` to
  ``csml_data.convert._arrow_types``. They are pandas/arrow-specific
  workarounds, not part of the EPICS Normative Types schema layer.
- ``AnyStruct``, ``AnyValue`` and ``AnyNumberArray`` are declared
  classes rather than runtime products of ``type_variant()``, removing
  the ``schema -> normative_types -> schema`` circular import.
- Dropped the unused ``Fields.as_all_required``, ``_resolve`` and
  ``unflat`` helpers from ``csml_data.schema.data_type``.

Documented
~~~~~~~~~~

- ``aggregate()`` docstring describes the time-weighting model, the
  full set of output columns (data + metadata), the input shape
  contract (NTScalar-shaped ``DataFrame`` or ``Series``), and the
  ``"timeStamp.value"`` index naming requirement.
- ``time_average`` notebook split into Series and DataFrame examples,
  uses a seeded ``np.random`` and a fixed reference timestamp for
  reproducible outputs, and pins ``TIMEZONE`` so rendered dtypes are
  stable across machines.
- New comment on ``_to_categorical`` in ``p4p2pandas`` explains why
  ``pa.DictionaryArray`` is deliberately avoided: pyarrow can renumber
  dictionary indices during chunk unification, and EPICS enum indices
  are wire-protocol values with semantic meaning.
- New TODO on ``Index`` pointing at ``src/future/new_schema.py``: when
  the EPICS spec makes ``Time.nanoseconds`` and ``Time.userTag``
  optional, the ``Time -> Index`` fold can be pushed into the arrow
  layer and the ``_to_timestamp`` / ``_from_timestamp`` post-processing
  in ``p4p2pandas.py`` becomes redundant.
- ``requirements.md`` FR3 rewritten to cover the metadata aggregation,
  the flattened output column shape, the input forms (DataFrame and
  Series), and the index-naming contract.
- ``docs/source/conf.py`` pins ``TIMEZONE=UTC`` for the docs build so
  rendered notebook dtypes do not depend on the build host's shell
  environment.

0.3.2 — 2026-04-27
------------------

Fixed
~~~~~

- Single-line ``ARCHIVER_HOSTS='[...]'`` example in the
  ``get_archived_data`` and ``get_archiver`` docstrings exceeded the
  ruff E501 line length, breaking the lint stage on tag ``v0.3.1``.
  Reflowed as a multi-line JSON literal (still valid as both bash and
  JSON).

0.3.1 — 2026-04-27
------------------

Added
~~~~~

- ``ArchiveReader`` and ``get_archiver`` are now also re-exported at the
  top level (``from csml_data import ArchiveReader, get_archiver``).
  They remain available at ``csml_data.archive.*``.

Documented
~~~~~~~~~~

- API Reference page now opens with a four-bullet architectural
  overview (schema / DataType / convert / archive layers).
- Notebooks index page describes each tutorial in one paragraph.
- ``archived_data.ipynb`` carries a Setup cell that sets ``TIMEZONE``
  and ``ARCHIVER_HOSTS`` before the first import, plus a prerequisites
  callout in the intro markdown. Outputs re-recorded against the live
  ESS archiver.
- ``get_archived_data`` and ``get_archiver`` docstrings now document
  the ``ARCHIVER_HOSTS`` and ``TIMEZONE`` environment variables with
  format examples.
- README's contributor sections (Installation for developers, Test,
  Analyse, Python docstrings, Generate documentation) grouped under a
  ``For contributors`` h2; stale single-bullet ``Todo`` section removed.

Changed
~~~~~~~

- The ``csml_data.archive`` API page now renders only the public
  surface plus a single "Implementation notes and known issues"
  subsection drawn from the ``_decoder`` and ``_client`` module
  docstrings. The previous full automodule listings exposed private
  helpers (``to_iso``, ``normalize_archiver_response``,
  ``ArchiveChunk``, ``MetadataValue``) and duplicated every public
  symbol at its underscored origin path.
- TypeVar annotations in parameter signatures render as the bare name
  (``ScalarT``) instead of the full ``TypeVar('ScalarT', bound=Scalar)``
  expansion.
- ``modules.rst`` (the ``sphinx-apidoc`` wrapper page) dropped from the
  toctree; ``csml_data.rst`` is referenced directly from
  ``index.rst``. The ``sphinx-apidoc`` step is removed from the README,
  CLAUDE.md, and the GitLab CI pages job.

Fixed
~~~~~

- Numerous Google-style docstring misparses (Napoleon was treating
  English wrap-text as type annotations) across ``p4p2dataframe``,
  ``aggregate``, ``get_data_json`` / ``get_data_raw``, and the schema
  helpers.
- ``dataframe2p4p`` migrated from Sphinx-style ``:param:`` to
  Google-style ``Args:`` for consistency.
- ``(int, optional)`` Napoleon syntax stripped from 14
  ``ArchiveReader`` methods that produced spurious ``optional``
  cross-reference warnings.
- ``Time.secondsPastEpoch`` field comment reworded so docutils stops
  parsing the embedded date as type references.
- ``sphinx_autodoc_typehints``' duplicate ``:rtype:`` injection
  disabled (``typehints_document_rtype = False``); it confused the
  field-list parser when a ``:param`` body wrapped onto a continuation
  starting with an inline literal.
- ``archived_data.ipynb`` excluded from notebook execution under
  ``sphinx-build`` so a missing archiver no longer fails the build.

Both default and nitpicky (``sphinx-build -n``) builds now produce
zero warnings.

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
