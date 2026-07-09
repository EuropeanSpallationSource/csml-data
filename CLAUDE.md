# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`csml_data` is a Python library that bridges EPICS control system data (via p4p) and Python data analysis tools (PyArrow, pandas). It defines a type system based on Python generics that models EPICS Normative Types, and provides bidirectional conversion between p4p, PyArrow, and pandas formats.

The public API is exported from `__init__.py`: `p4p2dataframe()`, `dataframe2p4p()`, `aggregate()`, `get_archived_data()`, `get_cached_data()`, `timestamp()`, and the `cache_layout` encoders (`timestamp2str`, `str2timestamp`, `interval2str`, `str2interval`, `period2str`, `str2period`, `pv2file`, `file2pv`).

## Build & Development Commands

```bash
# Setup (Python >=3.10)
python3.10 -m venv .venv --clear
source .venv/bin/activate
pip install -e .
pip install -r dev-requirements.txt

# Run all tests
python -m unittest

# Run a single test file
python -m unittest tests/test_schema.py

# Run a single test case
python -m unittest tests.test_schema.TestClassName.test_method

# Run doctests for any module (all modules support this)
python src/csml_data/schema/_utils.py
python src/csml_data/schema/data_type.py
python src/csml_data/schema/normative_types.py

# Lint
ruff check

# Type checking
mypy src

# Static analysis
pylint src

# Build docs
(cd docs/ && make clean html)
```

CI/CD is configured in `.gitlab-ci.yml` with lint, test, and docs stages.

## Architecture

### Package Layout

The codebase is organized into three subpackages matching the architectural layers:

```
src/csml_data/
├── __init__.py              # Public API: p4p2dataframe, dataframe2p4p, aggregate, get_archived_data, get_cached_data, timestamp, cache_layout encoders
├── _environment.py          # Timezone configuration (TIMEZONE, TIMEZONE_DATATYPE, timestamp)
├── cache_layout.py          # Pure encoders for the on-disk cache layout (timestamp/interval/period/pv <-> str)
├── py.typed
├── schema/                  # Layer 1: Type system
│   ├── __init__.py
│   ├── datamodel.py         # Base classes (Wrapper, Scalar, Array, Struct, Variant)
│   ├── _utils.py            # Type introspection helpers
│   ├── data_type.py         # DataType introspection & singleton cache
│   └── normative_types.py   # EPICS Normative Types (NTScalar, NTNDArray, etc.)
├── convert/                 # Layer 2: Format conversion
│   ├── __init__.py
│   ├── _p4p_types.py        # Schema ↔ p4p type codes
│   ├── _arrow_types.py      # Schema ↔ PyArrow types
│   ├── p4p2arrow.py         # ConvertorBase subclasses
│   ├── p4p2pandas.py        # p4p2dataframe / dataframe2p4p
│   └── timeaverage.py       # aggregate()
└── archive/                 # Layer 3: Archiver Appliance retrieval
    ├── __init__.py          # Exports get_archived_data, get_cached_data
    ├── _environment.py      # Archiver host discovery & connection management
    ├── _cache.py            # get_cached_data: time-windowed Feather cache (CSML_CACHE_PATH)
    ├── _client.py           # ArchiveReader HTTP client
    ├── _decoder.py          # Protobuf decode & ArchiveChunk class
    ├── _EPICSEvent_pb2.py   # Generated protobuf code
    ├── _EPICSEvent_pb2.pyi  # Type stub for generated protobuf code
    └── _EPICSEvent.proto    # Proto source
```

### Type System Layers

The core design is a three-layer type system that enables automatic conversion between formats:

1. **Schema layer** (`schema/`) — Python classes using generics and type hints to define data structures. Base classes: `Scalar`, `Array[ItemT]`, `Struct` (metaclass-driven field descriptors), `Variant` (union types). `normative_types.py` defines EPICS Normative Types (e.g., `NTScalar[ScalarT]`, `NTNDArray[NumberArrayT]`) as `Struct` subclasses with metadata fields (Alarm, Time, Display, Control).

2. **DataType layer** (`schema/data_type.py`) — Introspection system that wraps schemas into `DataType` objects (`ScalarType`, `ArrayType`, `StructType`, `VariantType`). Each has `Fields` for structural comparison, subtype checking (`>=`), and schema discovery (`find_schema`). `DataType` uses a singleton cache (`_members`). Factory functions `type_variant()` and `type_struct()` create new types dynamically.

3. **Conversion layer** (`convert/`) — Bidirectional mappings: schema types to/from p4p type codes (e.g., `Double` ↔ `"d"`) and PyArrow types (e.g., `Double` ↔ `pa.float64()`). `p4p2arrow.py` provides `ConvertorBase` subclasses (`ScalarConvertor`, `ArrayConvertor`, `StructConvertor`, `VariantConvertor`) accessed through the `convertor` factory singleton.

### Data Flow

- **p4p → pandas**: `p4p2dataframe()` in `convert/p4p2pandas.py` — identifies p4p type (resolution cached per distinct type; static metadata substructures `descriptor`/`display`/`control`/`valueAlarm` excluded unless `include_metadata=True`) → converts to arrow struct array → flattens nested structs to dot-separated column names → converts Time fields to DatetimeTZ and Enum fields to pandas Categorical → sets timestamp index
- **pandas → p4p**: `dataframe2p4p()` reverses the process — restores categoricals/timestamps → unflattens column names → converts back through arrow to p4p Values
- **Time resampling**: `aggregate()` in `convert/timeaverage.py` — computes time-weighted mean/std over periods, producing NTAggregate-compatible DataFrames. Optional `begin`/`end` give half-open `(begin, end]` semantics (fill-forward to `end`, drop the leading partial bucket) and set `index.freq`
- **Archiver → pandas**: `get_archived_data()` in `archive/_decoder.py` — fetches raw protobuf data from EPICS Archiver Appliance → decodes into `ArchiveChunk` objects → maps EPICS metadata to normative type columns → returns pandas DataFrame
- **Cached Archiver → pandas**: `get_cached_data()` in `archive/_cache.py` — wraps `get_archived_data()` with a time-windowed Feather cache under `CSML_CACHE_PATH` (layout `<root>/<interval>/<operator>/<pv>.feather` via `cache_layout`). Exact-match and covering-interval lookups; `raw` / `aggregate_<seconds>` / Archiver-side operator dispatch

### Key Conventions

**Struct and field system:**
- `Struct` fields are defined as class annotations; the `_StructMetaclass` converts them to `_StructField` descriptors automatically
- `Optional[T]` on struct fields means the field is nullable/omittable
- `Variant` types associate a `TypeVar` with a set of allowed types; the `_type_var` class variable links them

**Schema matching and type introspection:**
- Schema matching uses structural subtyping: `Fields.__ge__` checks if one set of fields accepts another
- `schema/_utils.py` provides type introspection helpers (get_type_hints with TypeVar substitution, parameter extraction from generic classes)
- `py.typed` PEP 561 marker is included for downstream type checking support

**Environment configuration:**
- `_environment.py` (root): timezone settings from `TIMEZONE` env var (defaults to UTC)
- `archive/_environment.py`: archiver host discovery from `ARCHIVER_HOSTS` env var (JSON list)
- `archive/_cache.py`: cache root from `CSML_CACHE_PATH` env var (overridable per call via `root=`)

### Test Coverage

Unit tests (`tests/`) cover:
- `test_schema.py` — p4p type → DataType → schema round-trip for all Normative Types
- `test_data_type.py` — singleton caching, schema discovery, dynamic type creation
- `test_p4p2arrow.py` — bidirectional p4p ↔ Arrow conversion
- `test_utils.py` — type introspection utilities
- `test_p4p2pandas.py` — `p4p2dataframe()` / `dataframe2p4p()` round-trips, flattening helpers, enum/timestamp handling, metadata default/opt-in (`TestMetadataDefault`, incl. delta-update change-mask preservation), non-compliant metadata dropping (`TestNonCompliantMetadata`)
- `test_timeaverage.py` — `aggregate()` time-weighted mean/std, output columns, multi-period behaviour, `begin`/`end` window semantics and `index.freq`, window-trim / O(window) regression (`TestWindowTrim`)
- `test_cache_layout.py` — `cache_layout` encoders round-trip; ISO interval format; legacy/foreign name rejection
- `test_cache.py` — `get_cached_data()` exact-match / covering-slice / operator dispatch with mocked fetch and a temp cache root
- `test_archive.py` — `_unescape_protobuf`, `_decode_raw_response`, `ArchiveChunk` properties/metadata, `get_archived_data()` with mocked HTTP
- `test_environment.py` — root timezone configuration and `timestamp()` ns-resolution pinning
- `test_archive_environment.py` — archiver host discovery and connection management
- `test_conversion_internals.py` — internal conversion helpers (`_p4p_types`, `_arrow_types`)

The authoritative FR ↔ test-class mapping is the *Covered by:* line ending each FR section in `requirements.md`.

### Dependency Setup

Runtime dependencies are pinned in `requirements.txt` (e.g., `p4p==4.2.1`, `pyarrow==21.0.0`) and loaded dynamically by `pyproject.toml` via `dynamic = ["dependencies"]`. This keeps versions in one place while using setuptools for packaging.

### Docstring Style

Google style docstrings. All modules include `doctest.testmod()` at the bottom — run any module directly (e.g., `python src/csml_data/schema/<module>.py`) to execute its doctests.

## Requirements Contract & Test Governance

`requirements.md` (repo root, rendered in the Sphinx docs) is the functional
contract for this library. Keep it, the tests, and the code in lockstep:

- **Behaviour change** ⇒ the same commit series must update: the affected FR
  text in `requirements.md`, the test classes named on that FR's
  *Covered by:* line (or a new class added to it), and `CHANGELOG.rst`.
- **Changing a documented default** (e.g. `include_metadata=False`) is a
  breaking change ⇒ conventional-commit `!` marker, a breaking-change note in
  `CHANGELOG.rst`, and a **minor** version bump while the library is < 1.0.
- **Every bug fix** adds or extends a test class that fails on the pre-fix
  code; its docstring references the FR it protects (e.g. "Regression test
  for FR3.9").
- Prose (CHANGELOG, docs, FR text) uses British English and ISO 8601 dates
  (YYYY-MM-DD).

### Docs & notebooks

- **Behaviour change** ⇒ update the affected documentation pages
  (`docs/source/*.rst`) in the same commit series. Autodoc API pages and
  doctests track the code automatically; prose pages do not.
- **Changing the re-exports in `csml_data/__init__.py`** ⇒ update the
  Public API list in its module docstring too — it is rendered verbatim on
  the API documentation page.
- **All example notebooks are executed by the docs build** (execution errors
  fail the build), so keep their code cells free of stored outputs.
  `archived_data.ipynb` runs offline from real archiver snapshots bundled
  under `docs/source/notebooks/snapshots/`; when the archive APIs or the
  demonstrated PVs change, re-record a snapshot by deleting its `.feather`
  file and re-running the notebook with `ARCHIVER_HOSTS` set and network
  access to the archivers (keep snapshots small — the waveform window is a
  few seconds for that reason).

### Test conventions

- stdlib `unittest`, imported as `ut`; one class per subject:
  `class Test<Subject>(ut.TestCase)`.
- One-line docstring on every test class and method (classes may add a longer
  rationale paragraph below the one-liner).
- Shared fixtures are underscore-prefixed mixins placed **before**
  `ut.TestCase` in the MRO (see `_NTScalarFixtureMixin` in
  `tests/test_p4p2pandas.py`).
- When a test asserts cache-gated behaviour (e.g. the once-per-structure
  non-compliance warning), `setUp` must clear the module-level cache
  (`_resolved_types.clear()`).
- The FR ↔ test-class mapping lives in `requirements.md` as the
  *Covered by:* line ending each FR section; keep those lines current when
  adding, renaming, or removing test classes.

## Notes

- `src/future/` contains experimental code (`future_schema.py`) exploring an alternative ABC-based schema design. Not part of the active codebase.
