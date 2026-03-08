# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`csml_data` is a Python library that bridges EPICS control system data (via p4p) and Python data analysis tools (PyArrow, pandas). It defines a type system based on Python generics that models EPICS Normative Types, and provides bidirectional conversion between p4p, PyArrow, and pandas formats.

The public API is three functions exported from `__init__.py`: `p4p2dataframe()`, `dataframe2p4p()`, and `aggregate()`.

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
python src/csml_data/_utils.py
python src/csml_data/data_type.py
python src/csml_data/schema.py

# Lint
ruff check

# Type checking
mypy src

# Static analysis
pylint src

# Generate API docs
sphinx-apidoc -f -o docs/source src/csml_data

# Build docs
(cd docs/ && make clean html)
```

CI/CD is configured in `.gitlab-ci.yml` with lint, test, and docs stages.

## Architecture

### Type System Layers

The core design is a three-layer type system that enables automatic conversion between formats:

1. **Schema layer** (`_datamodel.py`, `schema.py`) — Python classes using generics and type hints to define data structures. Base classes: `Scalar`, `Array[ItemT]`, `Struct` (metaclass-driven field descriptors), `Variant` (union types). `schema.py` defines EPICS Normative Types (e.g., `NTScalar[ScalarT]`, `NTNDArray[ScalarArrayT]`) as `Struct` subclasses with metadata fields (Alarm, Time, Display, Control).

2. **DataType layer** (`data_type.py`) — Introspection system that wraps schemas into `DataType` objects (`ScalarType`, `ArrayType`, `StructType`, `VariantType`). Each has `Fields` for structural comparison, subtype checking (`>=`), and schema discovery (`find_schema`). `DataType` uses a singleton cache (`_members`). Factory functions `type_variant()` and `type_struct()` create new types dynamically.

3. **Conversion layer** (`_p4p_types.py`, `_arrow_types.py`, `p4p2arrow.py`) — Bidirectional mappings: schema types to/from p4p type codes (e.g., `Double` ↔ `"d"`) and PyArrow types (e.g., `Double` ↔ `pa.float64()`). `p4p2arrow.py` provides `ConvertorBase` subclasses (`ScalarConvertor`, `ArrayConvertor`, `StructConvertor`, `VariantConvertor`) accessed through the `convertor` factory singleton.

### Data Flow

- **p4p → pandas**: `p4p2dataframe()` in `p4p2pandas.py` — identifies p4p type → converts to arrow struct array → flattens nested structs to dot-separated column names → converts Time fields to DatetimeTZ and Enum fields to pandas Categorical → sets timestamp index
- **pandas → p4p**: `dataframe2p4p()` reverses the process — restores categoricals/timestamps → unflattens column names → converts back through arrow to p4p Values
- **Time resampling**: `aggregate()` in `timeaverage.py` — computes time-weighted mean/std over periods, producing NTAggregate-compatible DataFrames

### Key Conventions

**Struct and field system:**
- `Struct` fields are defined as class annotations; the `_StructMetaclass` converts them to `_StructField` descriptors automatically
- `Optional[T]` on struct fields means the field is nullable/omittable
- `Variant` types associate a `TypeVar` with a set of allowed types; the `_type_var` class variable links them

**Schema matching and type introspection:**
- Schema matching uses structural subtyping: `Fields.__ge__` checks if one set of fields accepts another
- `_utils.py` provides type introspection helpers (get_type_hints with TypeVar substitution, parameter extraction from generic classes)
- `py.typed` PEP 561 marker is included for downstream type checking support

### Test Coverage

Unit tests (`tests/`) cover:
- `test_schema.py` — p4p type → DataType → schema round-trip for all Normative Types
- `test_data_type.py` — singleton caching, schema discovery, dynamic type creation
- `test_p4p2arrow.py` — bidirectional p4p ↔ Arrow conversion
- `test_utils.py` — type introspection utilities

Not yet covered by unit tests:
- `p4p2pandas.py` — the main user-facing `p4p2dataframe()` / `dataframe2p4p()` functions
- `timeaverage.py` — the `aggregate()` function

### Dependency Setup

Runtime dependencies are pinned in `requirements.txt` (e.g., `p4p==4.2.1`, `pyarrow==21.0.0`) and loaded dynamically by `pyproject.toml` via `dynamic = ["dependencies"]`. This keeps versions in one place while using setuptools for packaging.

### Docstring Style

Google style docstrings. All modules include `doctest.testmod()` at the bottom — run any module directly (e.g., `python src/csml_data/<module>.py`) to execute its doctests.

## Notes

- `src/future/` (untracked) contains experimental code (`_new_schema.py`) exploring an alternative ABC-based schema design. Not part of the active codebase.
