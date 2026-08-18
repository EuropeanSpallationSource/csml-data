Comparison with py-epicsarchiver
=================================

The ``csml_data.archive`` subpackage and
`py-epicsarchiver <https://gitlab.esss.lu.se/ics-software/py-epicsarchiver>`_
are both Python clients for the EPICS Archiver Appliance.  They share the same
fundamental approach — HTTP retrieval, protobuf decoding with identical
escape-byte handling, and pandas DataFrame output — but differ in scope and
integration.

.. note::

   The ``csml_data.archive`` subpackage is **experimental**.  Its API and
   behaviour may change.

.. contents:: On this page
   :local:
   :depth: 2

Common Ground
-------------

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * -
     - csml_data.archive
     - py-epicsarchiver
   * - Protocol
     - HTTP to Archiver Appliance
     - HTTP to Archiver Appliance
   * - Decoding
     - Protobuf (``EPICSEvent.proto``)
     - Protobuf (``EPICSEvent.proto``)
   * - Escape handling
     - ``_unescape_protobuf()``
     - ``unescape_bytes()`` — same logic
   * - Output
     - pandas DataFrame
     - pandas DataFrame
   * - HTTP library
     - ``requests``
     - ``requests`` + ``aiohttp`` (async)
   * - Python
     - >=3.10
     - >=3.10

Key Differences
---------------

.. list-table::
   :header-rows: 1
   :widths: 25 37 38

   * - Aspect
     - csml_data.archive
     - py-epicsarchiver
   * - Scope
     - Integrated subpackage within a conversion library
     - Standalone full-featured client with CLI
   * - Normative types
     - Maps metadata to NTScalar columns (display, control, alarm limits)
     - Flat events — no normative type awareness
   * - p4p integration
     - DataFrame is round-trippable to p4p Values via the convert layer
     - None
   * - PyArrow
     - Uses ``ptars`` for protobuf-to-Arrow conversion
     - No Arrow integration
   * - Async support
     - No
     - Yes (``AsyncArchiverRetrieval``)
   * - CLI
     - No
     - Yes (``epicsarchiver get``, ``epicsarchiver search``)
   * - Server-side processing
     - Pass-through via ``operator=`` parameter — any archiver operator
       (``mean``, ``min``, ``max``, ``std``, ``median``, ``count``, …)
       and bin width (e.g. ``mean_3600``)
     - 15+ preprocessors (MEAN, MAX, MIN, STD, etc.)
   * - Management API
     - ``ArchiveReader`` with ~17 methods
     - ``ArchiverMgmt`` with similar coverage
   * - Host discovery
     - Auto-discovers from ``ARCHIVER_HOSTS`` env var, caches PV-to-host
       mapping
     - Single host via constructor or ``EPICSARCHIVER_HOSTNAME`` env var
   * - Read from disk
     - No
     - Can read ``.pb`` files directly
   * - Distribution
     - Bundled with csml_data (ESS internal Artifactory, not public PyPI)
     - ESS internal Artifactory (not public PyPI)
   * - Timestamp precision
     - Nanosecond (via Arrow int64 to DatetimeTZ)
     - Nanosecond (via ``pd_timestamp``)
   * - Datetime string normalisation
     - Management-API datetime strings (e.g. ``Mar/08/2023 13:20:02 CET``)
       auto-normalised to ISO 8601, with named-zone abbreviations resolved
       via ``dateutil.tz`` so pandas can parse them
     - Passes archiver strings through unchanged
       (e.g. ``Apr/26/2026 10:05:00 CEST``); pandas cannot parse them

Summary
-------

**csml_data.archive** is designed for integration — it produces DataFrames
that are structurally compatible with live p4p data, so archived and live data
can be processed with the same pipeline.  The normative type metadata mapping
(display limits, control limits, alarm thresholds) is its distinguishing
feature.  This simplifies machine learning workflows in particular: training
data is retrieved from the archiver while inference data comes from the live
machine via the p4p interface, and both follow the same DataFrame schema.

**py-epicsarchiver** is a more complete standalone client with async support,
a CLI, and disk file reading, but it returns flat event data without normative
type structure.

They are complementary rather than competing: py-epicsarchiver is better suited
for ad-hoc data exploration, while csml_data.archive is designed for pipelines
where archived data must be interchangeable with live data.
