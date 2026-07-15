# Functional Requirements

## Overview

`csml_data` is a Python library that bridges EPICS control system data (via p4p) and Python data analysis tools (PyArrow, pandas). These requirements describe the functional capabilities the library shall provide.

## FR1 — Data Conversion: p4p to pandas

**FR1.1** The library shall convert a list of `p4p.Value` objects into a flat `pandas.DataFrame`.

**FR1.2** Nested struct fields shall be flattened to dot-separated column names (e.g., `alarm.severity`).

**FR1.3** EPICS `Time` structs (`secondsPastEpoch` + `nanoseconds`) shall be converted to pandas `DatetimeTZ` columns with UTC timezone and nanosecond precision.

**FR1.4** EPICS `Enum` structs (`index` + `choices`) shall be converted to pandas ordered `Categorical` columns.

**FR1.5** The resulting DataFrame shall be indexed by `timeStamp.value` when a timestamp field is present.

**FR1.6** By default, the conversion shall exclude the static metadata substructures (`descriptor`, `display`, `control`, `valueAlarm`) from the output; passing `include_metadata=True` shall include them. The per-measurement fields (`value`, `alarm`, `timeStamp`) shall always be converted.

**FR1.7** When a p4p structure carries metadata fields that do not match the normative schema, the library shall drop the smallest set of struct metadata fields needed to obtain a match — never `value` — convert the remainder, and log a warning naming the dropped fields, once per distinct structure per process.

**FR1.8** The conversion shall preserve the full merged state of each `p4p.Value` irrespective of the p4p change mask: a monitor delta update that marks only `value` as changed shall not lose the unmarked `alarm`, `timeStamp` or metadata contents.

*Covered by:* `tests.test_p4p2pandas.TestP4p2Dataframe`, `tests.test_p4p2pandas.TestMetadataDefault` (FR1.6, FR1.8), `tests.test_p4p2pandas.TestNonCompliantMetadata` (FR1.7).

## FR2 — Data Conversion: pandas to p4p

**FR2.1** The library shall convert a flat `pandas.DataFrame` back to a list of `p4p.Value` objects, reversing the operation in FR1.

**FR2.2** `DatetimeTZ` columns shall be split back into `secondsPastEpoch` and `nanoseconds` integer fields.

**FR2.3** `Categorical` columns shall be restored to `index` + `choices` encoding.

**FR2.4** Dot-separated column names shall be unflattened into nested struct hierarchies.

*Covered by:* `tests.test_p4p2pandas.TestDataframe2P4p`.

## FR3 — Time-Weighted Aggregation

**FR3.1** The library shall compute time-weighted statistics of a time series over fixed-width periods, producing one row per period. Each output row shall include `value` (mean), `dispersion` (standard deviation), `N` (number of value changes), `first` / `last` (first and last sample values), `min` / `max` (per-period extremes), and the timestamps and user tags of the first and last samples (`firstTimeStamp.value`, `firstTimeStamp.userTag`, `lastTimeStamp.value`, `lastTimeStamp.userTag`).

**FR3.2** The output shall conform to the EPICS `NTAggregate` schema, with `Time` substructs flattened to a single nanoseconds-since-epoch `value` and a `userTag`. The result shall be indexed by `timeStamp.value` at the end of each period; `timeStamp.userTag` shall be the time-weighted mean of the input's `userTag`.

**FR3.3** Resampling shall use forward-fill at period boundaries so that values carried over from a previous period contribute to the current period's weights.

**FR3.4** When `alarm.severity`, `alarm.status` and `alarm.message` columns are present in the input, the library shall aggregate them as: worst (maximum) `alarm.severity`; worst `alarm.status` among samples at the worst severity; and the unique `alarm.message` among samples at the worst severity and status (raising `ValueError` if the message changed during the period).

**FR3.5** When a `display.description` column is present, the library shall require it to be unique within each period and raise `ValueError` otherwise. The aggregated value is emitted as the `descriptor` column on the output (matching the EPICS `NTAggregate` schema).

**FR3.6** The aggregation function shall accept either (a) a `pandas.DataFrame` shaped like a flattened `NTScalar` time series (columns `value` and `timeStamp.userTag`, optionally `alarm.*` and `display.description`), or (b) a `pandas.Series` of floats (in which case `timeStamp.userTag` defaults to 0 and no metadata is aggregated).

**FR3.7** The input's index shall be named `"timeStamp.value"`. The function shall not rename the caller's index.

**FR3.8** The aggregation function shall accept optional `begin` and `end` timestamps selecting a half-open `(begin, end]` window: the last sample shall be carried forward (zero-order hold) to `end`, any leading partial period (left edge before `begin`) shall be dropped, and the output's `index.freq` shall be set to the aggregation period.

**FR3.9** When `begin` is given, the cost of aggregation shall scale with the size of the window, not with the age of the oldest input sample: samples at or before `begin` shall collapse to a single zero-order-hold carrier seeding the window, the resampling bucket-grid anchor shall be preserved, and the output shall be identical to aggregating the untrimmed input.

*Covered by:* `tests.test_timeaverage.TestAggregate` (FR3.1–3.8), `tests.test_timeaverage.TestWindowTrim` (FR3.9).

## FR4 — EPICS Normative Type Support

The type system shall model the following EPICS Normative Types:

| Type | Description |
|------|-------------|
| `NTScalar[ScalarT]` | Single scalar value with metadata |
| `NTScalarArray[ScalarT]` | Array of scalars with metadata |
| `NTEnum` | Enumerated value with choices |
| `NTMatrix` | Row-major matrix with dimensions |
| `NTNDArray[NumberArrayT]` | N-dimensional array with codec and dimension info |
| `NTTable[StructT]` | Columnar table with labels |
| `NTNameValue[ScalarT]` | Key-value pairs |
| `NTAttribute` | Named attribute with variant value and provenance |
| `NTMultiChannel[ScalarT]` | Values from multiple PVs |
| `NTURI[StructT]` | PV Access URI with query parameters |
| `NTAggregate` | Statistical aggregation result |

*Covered by:* `tests.test_schema.TestSchema`; base datamodel classes: `tests.test_conversion_internals.TestDataWrapper`, `TestArray`, `TestStructField`, `TestVariantModel`.

## FR5 — Scalar Type Support

The library shall support bidirectional conversion for the following scalar types:

| Type | Size |
|------|------|
| `Boolean` | 1-bit |
| `Byte` / `UByte` | 8-bit signed / unsigned |
| `Short` / `UShort` | 16-bit signed / unsigned |
| `Int` / `UInt` | 32-bit signed / unsigned |
| `Long` / `ULong` | 64-bit signed / unsigned |
| `Float` | 32-bit IEEE 754 |
| `Double` | 64-bit IEEE 754 |
| `String` | UTF-8 |

*Covered by:* `tests.test_conversion_internals.TestArrowScalarMapping`, `TestP4pConversion`, `TestScalarConverter`.

## FR6 — Intermediate Arrow Representation

**FR6.1** The library shall convert between p4p types and PyArrow types as an intermediate step.

**FR6.2** `Array[ItemT]` shall map to `pa.list_()`, `Struct` to `pa.struct()`, and `Variant` to `pa.dense_union()`.

**FR6.3** Optional struct fields shall be represented as nullable Arrow fields.

**FR6.4** Union arrays (`Array[ScalarT]`) shall map to p4p's `"av"` type code and PyArrow `pa.list_(pa.dense_union(...))`. Arrow-to-pandas conversion for union types is deferred until PyArrow adds `dense_union` to pandas support (arrow#31211).

*Covered by:* `tests.test_p4p2arrow.Testp4p2arrow`, `tests.test_conversion_internals.TestArrayConverter`, `TestStructConverter`, `TestVariantConverter`, `TestConverterFactory`.

## FR7 — Type Introspection and Schema Discovery

**FR7.1** The `DataType` system shall provide singleton-cached introspection of schema types (`ScalarType`, `ArrayType`, `StructType`, `VariantType`).

**FR7.2** Schema matching shall use structural subtyping: a type is compatible if its fields are a superset of the required fields.

**FR7.3** Generic type parameters (e.g., `ScalarT` in `NTScalar[ScalarT]`) shall be automatically inferred during schema discovery.

**FR7.4** The library shall automatically identify the correct Normative Type schema from a `p4p.Type` definition.

**FR7.5** Variant types (`AnyScalar`, `AnyStruct`, `AnyValue`) shall represent union types. `AnyScalar` maps to p4p's `"v"` (any scalar), `AnyValue` covers both scalars and structs.

*Covered by:* `tests.test_data_type.TestFunc`, `tests.test_data_type.TestDataType`, `tests.test_schema.TestSchema` (FR7.4), `tests.test_conversion_internals.TestP4pTypeGuards`, `tests.test_utils.TestUtils` (FR7.3).

## FR8 — Metadata Structs

The library shall support the following EPICS metadata structs as optional fields on Normative Types:

- **Alarm**: severity, status, message
- **Time**: secondsPastEpoch, nanoseconds, userTag
- **Display[ScalarT]**: limits, description, units, precision, form
- **Control[ScalarT]**: limits, minStep
- **AlarmLimit[ScalarT]**: thresholds, hysteresis, severity levels

*Covered by:* `tests.test_schema.TestSchema`, `tests.test_p4p2pandas.TestMetadataDefault`, `tests.test_p4p2pandas.TestNonCompliantMetadata`.

## FR9 — Performance: Copy Avoidance

**FR9.1** The p4p-to-Arrow conversion shall use column-oriented extraction (one Arrow array per struct field) rather than per-row dict conversion, avoiding N×M intermediate Python dict entries.

**FR9.2** Numeric array fields backed by pvxs `shared_array` shall be passed to PyArrow as numpy views without copying.

**FR9.3** The Arrow-to-p4p conversion shall extract numeric array fields from Arrow buffers as zero-copy numpy views via `to_numpy(zero_copy_only=True)` and pass them directly to p4p. String arrays shall fall back to `.as_py()`.

**FR9.4** Timestamp conversion shall combine `secondsPastEpoch` and `nanoseconds` into a single `int64` nanoseconds-since-epoch value before converting to `DatetimeTZDtype`, avoiding intermediate datetime and timedelta Series.

**FR9.5** p4p type resolution in `p4p2dataframe()` — schema matching, metadata pruning and the non-compliance warning — shall be computed once per distinct p4p structure and cached, keyed on the structure definition rather than object identity.

**FR9.6** `aggregate()` with a `begin` window shall do work proportional to the window size (see FR3.9).

*Covered by:* `tests.test_p4p2pandas.TestNonCompliantMetadata` (FR9.5, via the cache-gated once-per-structure warning), `tests.test_timeaverage.TestWindowTrim` (FR9.6). FR9.1–9.4 are exercised indirectly by the `tests.test_p4p2arrow.Testp4p2arrow` round-trips; dedicated zero-copy assertions are a known gap.

## FR10 — Optional Field Handling

**FR10.1** Struct fields annotated as `Optional[T]` shall be omittable in p4p output.

**FR10.2** Missing optional fields in p4p input shall be handled gracefully with defaults.

**FR10.3** `None` and empty-list values shall be stripped from p4p output via `drop_none()`.

*Covered by:* `tests.test_conversion_internals.TestStructConverter`, `tests.test_p4p2arrow.Testp4p2arrow`, `tests.test_schema.TestSchema`.

## FR11 — Archived Data Retrieval

**FR11.1** The library shall retrieve historical data from an EPICS Archiver Appliance given a PV name, start time, and stop time.

**FR11.2** The returned data shall be a pandas DataFrame with the same p4p-compliant column structure as live data (value, alarm, timeStamp fields), indexed by `timeStamp.value`.

**FR11.3** The library shall decode the Archiver Appliance's protobuf binary format (EPICS Event protocol buffers) into record batches.

**FR11.4** The library shall support all Archiver Appliance payload types: `ScalarString`, `ScalarFloat`, `ScalarEnum`, `ScalarByte`, `ScalarInt`, `ScalarDouble`, `VectorString`, `VectorFloat`, `VectorChar`, `VectorInt`, `VectorDouble`, and `V4GenericBytes`.

**FR11.5** When `include_metadata=True`, the library shall map EPICS metadata fields (PREC, EGU, LOPR, HOPR, DESC, DRVL, DRVH, LOLO, LOW, HIGH, HIHI) to normative type columns (display, control, valueAlarm).

**FR11.6** When `include_lost_connection=True`, the library shall include connection loss/regain timestamps and startup events as additional columns.

**FR11.7** `ScalarEnum` PVs shall be converted to pandas ordered `Categorical` columns using the archived enum labels.

**FR11.8** The library shall automatically discover which archiver host serves a given PV by querying the hosts listed in the `ARCHIVER_HOSTS` environment variable.

**FR11.9** `get_cached_data()` shall wrap archived-data retrieval with a time-windowed Feather cache rooted at the `CSML_CACHE_PATH` directory (overridable per call), serving exact-match and covering-interval lookups from disk, and dispatching on operator: `raw` (pass-through), `aggregate_<seconds>` (local time-weighted aggregation of the cached raw series), or any other string as an Archiver-side operator.

**FR11.10** Cache file and directory names shall be produced by the reversible `cache_layout` encoders (`timestamp2str`/`str2timestamp`, `interval2str`/`str2interval`, `period2str`/`str2period`, `pv2file`/`file2pv`).

*Covered by:* `tests.test_archive.TestUnescapeProtobuf` (FR11.3), `TestDecodeRawResponse` (FR11.3–11.4), `TestArchiveChunk`, `TestGetArchivedData` (FR11.1–11.2, FR11.5–11.7), `TestArchiverDatetimeConversion`, `tests.test_archive_environment.TestGetArchiver` (FR11.8), `tests.test_cache.TestGetCachedData` (FR11.9), `tests.test_cache_layout.TestTimestampString`, `TestIntervalString`, `TestPeriodString`, `TestPVFile` (FR11.10).

## FR12 — Archiver Appliance Management API

**FR12.1** The library shall provide an `ArchiveReader` client for the EPICS Archiver Appliance Management and Retrieval APIs.

**FR12.2** The client shall support querying PV status, PV details, type info, appliance info, and cluster topology.

**FR12.3** The client shall support listing PVs by glob pattern or regex, and reporting on event rates, storage rates, dropped events, lost connections, silent PVs, and disconnected PVs.

**FR12.4** The client shall support retrieving data in both JSON and raw (protobuf) formats with configurable time ranges and metadata options.

*Covered by:* `tests.test_archive_environment.TestGetArchiver` (client construction), `tests.test_archive.TestGetArchivedData` (retrieval endpoint, mocked HTTP). The management and reporting endpoints (FR12.2–12.3) currently have no dedicated tests — a known gap.

## FR13 — Environment

**FR13.1** The library shall require Python >= 3.10.

**FR13.2** Runtime dependencies: `p4p`, `pyarrow`, `pandas`, `matplotlib`, `typing_extensions`, `requests`, `protobuf`, `ptars`.

**FR13.3** The `TIMEZONE` environment variable shall configure the timezone for all timestamp conversions (defaults to UTC).

**FR13.4** The `ARCHIVER_HOSTS` environment variable (JSON list of hostnames) shall configure archiver appliance connectivity. The library shall function without it when archiver features are not used.

**FR13.5** The `CSML_CACHE_PATH` environment variable shall configure the cache root for `get_cached_data()` (overridable per call via `root=`). The library shall function without it when cached retrieval is not used.

*Covered by:* `tests.test_environment.TestTimestamp`, `TestSecondsToTimestamp` (FR13.3), `tests.test_archive_environment.TestGetArchiver` (FR13.4), `tests.test_cache.TestGetCachedData` (FR13.5).

## FR14 — Vectorised Time-Weighted Re-binning

**FR14.1** The library shall compute time-weighted zero-order-hold means of a scalar time series over caller-supplied bin edges, producing one mean per bin `(edges[k], edges[k+1]]`. Edges may lie anywhere; they are not restricted to an epoch-aligned period grid.

**FR14.2** All bins shall be computed in vectorised array operations (no per-bin interpreted loop), with time arithmetic performed on int64 nanoseconds since the epoch. Floating-point time input shall be rejected, since float64 seconds at epoch magnitude quantise time to approximately 0.24 microseconds and measurably degrade the means.

**FR14.3** A bin with no coverage (no sample at or before any part of it) shall yield `NaN`. A bin whose coverage begins inside it (the first-ever sample falls mid-bin) shall be normalised over the covered part only. A sample lying exactly on an edge shall take effect from that instant, contributing to the following bin.

**FR14.4** On any epoch-aligned grid, the re-binned means shall agree with the FR3 aggregation's `value` column to within floating-point noise.

*Covered by:* `tests.test_timeaverage.TestRebin` (FR14.1–14.4).
