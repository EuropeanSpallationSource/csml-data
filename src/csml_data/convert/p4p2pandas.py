"""Conversion between p4p and pandas.

Provides :func:`p4p2dataframe` and :func:`dataframe2p4p` for bidirectional
conversion.  The pipeline goes through PyArrow as an intermediate
representation (see :mod:`csml_data.convert.p4p2arrow`).

Copy-reduction notes:

* **Struct conversion** is column-oriented: each field is extracted across
  all rows into a single Arrow array, avoiding per-row dict creation.
* **Numeric array fields** from pvxs ``shared_array`` are passed to PyArrow
  as numpy views (zero-copy).
* **Timestamp conversion** combines ``secondsPastEpoch`` and
  ``nanoseconds`` into a single ``int64`` nanoseconds-since-epoch value
  before converting to ``DatetimeTZDtype``, eliminating intermediate
  datetime and timedelta Series.
* **Struct flattening/unflattening** operates on Arrow arrays (column-wise)
  rather than per-row dicts.
"""

import logging
from functools import lru_cache
from itertools import combinations

import numpy as _np
import p4p  # type: ignore
import pandas as _pd  # type: ignore
import pyarrow as _pa  # type: ignore

from csml_data import _environment as env
from csml_data.convert import _arrow_types, _p4p_types, p4p2arrow
from csml_data.schema.data_type import DataType
from csml_data.schema.normative_types import Enum, Time

SEPARATOR = "."
TIMESTAMP = "timeStamp"
INDEX = TIMESTAMP + SEPARATOR + "value"

_logger = logging.getLogger(__name__)


def _materialize(value):
    if isinstance(value, p4p.Value):
        return {k: _materialize(v) for k, v in value.items()}
    return value


@lru_cache(maxsize=None)
def _time_dtypes():
    return _pandas_dtype(DataType(Time))


@lru_cache(maxsize=None)
def _enum_dtypes():
    return _pandas_dtype(DataType(Enum))


METADATA_FIELDS = ("descriptor", "display", "control", "valueAlarm")
"""Static Normative Type metadata fields, excluded unless ``include_metadata``.

These describe the configuration of a channel (limits, units, precision,
description) rather than a measurement: they do not change from one value to
the next. ``value``, ``alarm`` and ``timeStamp`` are per-measurement and are
always converted.
"""


def p4p2dataframe(
    __value: list[p4p.Value], /, include_metadata: bool = False
) -> _pd.DataFrame:
    """Convert a list of p4p values to dataframe.

    Static metadata substructures (:data:`METADATA_FIELDS`: ``descriptor``,
    ``display``, ``control``, ``valueAlarm``) describe the channel rather
    than the measurement, so by default they are not extracted into columns —
    there is no point converting the same metadata for every measurement.
    Pass ``include_metadata=True`` to keep them.

    With ``include_metadata=True``, metadata substructures that violate the
    Normative Types specification (e.g. a byte ``valueAlarm.hysteresis`` on a
    double PV) do not match any schema. Rather than failing, the offending
    metadata fields are removed from the conversion and a warning is logged
    naming them, so that the non-compliant IOC can be reported and fixed. The
    primary ``value`` field is never removed.

    The schema resolution (including the search for removable metadata
    fields) is cached per distinct p4p type, so repeated conversions of the
    same structure — e.g. one call per monitor update in an online
    application — pay the search only once. Consequently the warning is
    logged once per distinct structure per process, not per call.

    Args:
        __value: List of pv values of the same type. If there are multiple
            types, the first type will be chosen.
        include_metadata: If True, extract the static metadata substructures
            into columns as well. Defaults to False.

    Raises:
        ValueError: If the values match no schema even after removing
            metadata fields.

    Returns:
        _pd.DataFrame: A flat dataframe, indexed by the timestamp.
    """
    if not __value:
        raise ValueError("expected a non-empty list of p4p.Value")
    original_type = __value[0].type()
    p4p_type = original_type
    if not include_metadata:
        p4p_type = _without_metadata_fields(p4p_type)
    data_type, reduced_type = _resolve_type(p4p_type)
    if reduced_type is not None:
        p4p_type = reduced_type
    if p4p_type is not original_type:
        # The matched schema still declares the dropped fields as optional
        # metadata, so the converter would pick them up from the values;
        # strip them by rebuilding the values against the pruned type.
        # Copy via plain dicts, not sub-Value objects: assigning a sub-Value
        # into a new p4p.Value copies only its *changed-marked* fields, so a
        # monitor delta update (where e.g. alarm.severity is unmarked) would
        # silently lose that data and leave defaults.  Reading fields
        # materializes the full merged state regardless of the change mask.
        kept = set(dict(p4p_type.items()))
        __value = [
            p4p.Value(
                p4p_type,
                {k: _materialize(v) for k, v in val.items() if k in kept},
            )
            for val in __value
        ]
    struct_convertor = p4p2arrow.converter[data_type]
    if not isinstance(struct_convertor, p4p2arrow.StructConverter):
        raise TypeError(
            f"expected a struct-typed p4p.Value (e.g. a Normative Type); "
            f"got {p4p_type.getID()!r}"
        )
    arrow_array = struct_convertor.p4p_list_to_arrow(__value)
    # Flatten nested structs to dot-separated columns at the Arrow level,
    # avoiding per-row dict creation.
    flat_arrow_array = _flatten_struct_array(arrow_array)
    table = _pa.Table.from_struct_array(flat_arrow_array)
    df = table.to_pandas()
    _to_timestamp(df)
    _to_categorical(df)
    if INDEX in df.columns:
        df.set_index(INDEX, inplace=True)

    return df


def dataframe2p4p(__df: _pd.DataFrame, /) -> list[p4p.Value]:
    """Convert flattened pandas dataframe to p4p values.

    Args:
        __df: Pandas dataframe to be converted.

    Returns:
        list[p4p.Value]: A list of p4p Values matching the dataframe dtypes.
    """
    dataframe = _reset_index(__df)
    _from_categorical(dataframe)
    _from_timestamp(dataframe)
    table = _pa.Table.from_pandas(dataframe)
    struct_array = table.to_struct_array().combine_chunks()
    # Unflatten dot-separated columns into nested StructArrays at the Arrow
    # level, then convert the whole array to p4p Values column-wise.
    unflat_array = _unflatten_struct_array(struct_array)
    data_type = _arrow_types.from_arrow_type(unflat_array.type)
    convertor = p4p2arrow.converter[data_type]
    if not isinstance(convertor, p4p2arrow.StructConverter):
        raise TypeError(
            f"dataframe columns must describe a struct-typed value; got {data_type!r}"
        )
    return convertor.arrow_list_to_p4p(unflat_array)


def _freeze(__spec, /):
    """Recursively convert a p4p ``aspy()`` type spec to a hashable form."""
    if isinstance(__spec, (list, tuple)):
        return tuple(_freeze(s) for s in __spec)
    return __spec


def _without_metadata_fields(__type: p4p.Type, /) -> p4p.Type:
    """Remove the static metadata fields (:data:`METADATA_FIELDS`) from a type.

    Args:
        __type: A p4p struct type.

    Returns:
        p4p.Type: The type without static metadata fields; ``__type`` itself
        if none are present.
    """
    (_kind, id_, fields) = __type.aspy()
    kept = [(n, s) for n, s in fields if n not in METADATA_FIELDS]
    if len(kept) == len(fields):
        return __type
    return p4p.Type(kept, id_)


# Schema resolution cache, keyed by the frozen aspy() structure. Schema
# matching walks the whole Struct subclass tree (and the non-compliant
# fallback repeats that walk per candidate field subset), which is far too
# slow to repeat per call at monitor-update rates. A process sees only a
# handful of distinct p4p types, so the cache stays small. Failures are
# cached too: an unsalvageable structure raises quickly instead of
# re-running the search on every update.
_resolved_types: dict[tuple, "tuple[DataType, p4p.Type | None] | ValueError"] = {}


def _resolve_type(__type: p4p.Type, /) -> tuple[DataType, "p4p.Type | None"]:
    """Resolve a p4p type to its DataType, dropping non-compliant metadata.

    Args:
        __type: The p4p struct type to resolve.

    Raises:
        ValueError: If the type matches no schema even after removing
            metadata fields.

    Returns:
        tuple[DataType, p4p.Type | None]: The resolved data type, and the
        reduced p4p type if non-compliant metadata fields were dropped
        (None if the type matched as-is).
    """
    key = _freeze(__type.aspy())
    cached = _resolved_types.get(key)
    if cached is None:
        try:
            try:
                cached = (_p4p_types.from_p4p_type(__type), None)
            except ValueError:
                reduced, _ = _drop_noncompliant_fields(__type)
                cached = (_p4p_types.from_p4p_type(reduced), reduced)
        except ValueError as err:
            cached = err
        _resolved_types[key] = cached
    if isinstance(cached, ValueError):
        raise cached
    return cached


def _drop_noncompliant_fields(
    __type: p4p.Type, /
) -> tuple[p4p.Type, tuple[str, ...]]:
    """Find the smallest set of metadata fields whose removal makes the type match.

    Candidates are struct-typed fields other than ``value`` (the metadata
    substructures: ``valueAlarm``, ``display``, ``control``, ...). Subsets are
    tried in increasing size, so no more metadata is removed than necessary.
    A warning is logged naming the removed fields.

    TODO: Rather than dropping a non-compliant metadata field, cast its
    values to the schema-declared types where the cast is lossless (numeric
    widening, e.g. a byte ``hysteresis`` to ``Double``), so that otherwise
    valid metadata such as alarm limits is preserved. Drop only when no
    lossless cast exists (e.g. a double arriving where the schema declares
    ``Byte``), and keep the warning in both cases — the IOC is still
    non-compliant.

    Args:
        __type: A p4p struct type that does not match any schema.

    Raises:
        ValueError: If no removal of metadata fields makes the type match.

    Returns:
        tuple[p4p.Type, tuple[str, ...]]: The reduced p4p type and the names
        of the removed fields.
    """
    (_kind, id_, fields) = __type.aspy()
    candidates = [
        name
        for name, spec in fields
        if name != "value" and isinstance(spec, tuple) and spec[0] == "S"
    ]
    for r in range(1, len(candidates) + 1):
        for combo in combinations(candidates, r):
            reduced = p4p.Type([(n, s) for n, s in fields if n not in combo], id_)
            try:
                _p4p_types.from_p4p_type(reduced)
            except ValueError:
                continue
            _logger.warning(
                "dropping non-compliant metadata field(s) %s from %s: "
                "the structure does not match any Normative Type schema; "
                "the IOC serving it should be reported and fixed",
                ", ".join(combo),
                id_ or "structure",
            )
            return reduced, combo
    raise ValueError(
        f"no removal of metadata fields makes {id_ or 'structure'} match a schema"
    )


def _reset_index(__df: _pd.DataFrame, /):
    if __df.index.name != INDEX:
        raise ValueError(f"{__df.index.name=} is not {INDEX}")
    df = __df.reset_index()
    index = df.pop(INDEX)
    user_tag_columns = tuple(c for c in df.columns if c.startswith(TIMESTAMP))
    if len(user_tag_columns) != 1:
        raise ValueError("could not find unique user tag column.")
    user_tag_column = user_tag_columns[0]
    user_tag_position = int(df.columns.get_loc(user_tag_column))  # type: ignore[arg-type]
    df.insert(user_tag_position, INDEX, index)
    return df


def _pandas_dtype(data_type: DataType):
    return {
        f.name: f.type.to_pandas_dtype() for f in _arrow_types.to_arrow_type(data_type)
    }


def _join_name(name: str | None, key: str):
    if name is None:
        return key
    return ".".join([name, key])


def _split_name(name: str):
    s = name.rsplit(".", maxsplit=1)
    if len(s) == 1:
        return (None, s[0])
    left, right = s
    return left, right


def _find_prefix(df: _pd.DataFrame, dtypes: dict[str, type]):
    df_dtypes: dict[str | None, list] = {}
    df_names: dict[str | None, list] = {}
    for column, dtype in df.dtypes.items():
        prefix, name = _split_name(str(column))
        df_dtypes.setdefault(prefix, []).append((name, dtype))
        df_names.setdefault(prefix, []).append(column)
    dtypes_items = tuple(dtypes.items())
    result = {
        k: tuple(df_names[k])
        for k, items in df_dtypes.items()
        if tuple(items) == dtypes_items
    }
    return result


def _to_timestamp(df):
    dtypes = _time_dtypes()
    names = _find_prefix(df, dtypes)
    for prefix, columns in names.items():
        position = int(df.columns.get_loc(columns[0]))  # type: ignore[arg-type]
        # Combine seconds and nanoseconds into a single int64 nanoseconds-
        # since-epoch value, then convert to datetime once — avoids the
        # intermediate datetime[s,UTC] and timedelta Series.
        total_ns = df.pop(columns[0]) * 1_000_000_000 + df.pop(columns[1])
        time = total_ns.astype(env.TIMEZONE_DATATYPE)
        column = _join_name(prefix, "value")
        df.insert(position, column=column, value=time)


def _from_timestamp(df: _pd.DataFrame):
    dtypes = _time_dtypes()
    dtype_keys = list(dtypes.keys())
    dtype_values = list(dtypes.values())
    columns = [c for c in df.columns if isinstance(df[c].dtype, _pd.DatetimeTZDtype)]
    for column in columns:
        prefix, _name = _split_name(column)
        position = int(df.columns.get_loc(column))  # type: ignore[arg-type]
        total_ns = df.pop(column).astype("int64")
        seconds = total_ns // 1_000_000_000
        nanoseconds = (total_ns % 1_000_000_000).astype(dtype_values[1])
        # Insert in reverse order so position stays correct
        c_ns = _join_name(prefix, dtype_keys[1])
        c_sec = _join_name(prefix, dtype_keys[0])
        df.insert(position, column=c_ns, value=nanoseconds)
        df.insert(position, column=c_sec, value=seconds)


# Enum is round-tripped via the explicit (index, choices) representation rather
# than pa.DictionaryArray. pyarrow can renumber dictionary indices during chunk
# unification (combine_chunks, unify_dictionaries), and EPICS enum indices are
# wire-protocol values with semantic meaning (e.g. 0=OFF, 1=ON) -- any
# renumbering would silently corrupt the data.
def _to_categorical(df: _pd.DataFrame):
    dtypes = _enum_dtypes()
    choices: list[str]
    names = _find_prefix(df, dtypes)
    for prefix, columns in names.items():
        position = int(df.columns.get_loc(columns[0]))  # type: ignore[arg-type]
        index = df.pop(columns[0])
        choices = df.pop(columns[1])[0]
        dtype = _pd.CategoricalDtype(choices, ordered=True)
        value = _pd.Categorical.from_codes(codes=index, dtype=dtype)  # type: ignore
        column = prefix
        df.insert(position, column=column, value=value)  # type: ignore


def _from_categorical(df: _pd.DataFrame):
    dtypes = _enum_dtypes()
    columns = [c for c in df.columns if isinstance(df[c].dtype, _pd.CategoricalDtype)]
    for column in columns:
        position = int(df.columns.get_loc(column))  # type: ignore[arg-type]
        value = df.pop(column)
        categories = _np.array(value.cat.categories)
        codes = _pd.Series(value.cat.codes)
        # Build a single categories array repeated for all rows, rather than
        # creating a list of N identical numpy array references.
        choices = _pd.array([categories] * len(value), dtype=object)
        dtype_items = list(dtypes.items())
        # Insert in reverse order so position stays correct
        c_choices = _join_name(column, dtype_items[1][0])
        c_index = _join_name(column, dtype_items[0][0])
        choices_series = _pd.Series(choices).astype(dtype_items[1][1])
        df.insert(position, column=c_choices, value=choices_series)
        df.insert(position, column=c_index, value=codes.astype(dtype_items[0][1]))


# ---------------------------------------------------------------------------
# Arrow-level struct flattening / unflattening
# ---------------------------------------------------------------------------


def _flatten_struct_array(struct_array: _pa.StructArray) -> _pa.StructArray:
    """Flatten nested StructArray to a flat StructArray with dot-separated names.

    Operates on Arrow arrays (column-wise) instead of per-row dicts.
    ``pa.StructArray.flatten()`` propagates parent null bitmaps to children.
    """
    arrays: list[_pa.Array] = []
    fields: list[_pa.Field] = []
    _collect_flat_columns(struct_array, "", False, arrays, fields)
    return _pa.StructArray.from_arrays(arrays, fields=fields)


def _collect_flat_columns(
    struct_array: _pa.StructArray,
    prefix: str,
    parent_nullable: bool,
    arrays: list[_pa.Array],
    fields: list[_pa.Field],
):
    """Recursively collect leaf arrays with dot-separated names."""
    # flatten() propagates this struct's null bitmap to its children
    children = struct_array.flatten()
    for i, child in enumerate(children):
        field = struct_array.type.field(i)
        name = f"{prefix}.{field.name}" if prefix else field.name
        nullable = field.nullable or parent_nullable
        if isinstance(field.type, _pa.StructType):
            _collect_flat_columns(child, name, nullable, arrays, fields)
        else:
            arrays.append(child)
            fields.append(_pa.field(name, field.type, nullable))


def _unflatten_struct_array(struct_array: _pa.StructArray) -> _pa.StructArray:
    """Group dot-separated columns into nested StructArrays.

    Operates on Arrow arrays (column-wise) instead of per-row dicts.
    """
    top_arrays: list[_pa.Array] = []
    top_fields: list[_pa.Field] = []
    groups: dict[str, tuple[list[str], list[_pa.Array], list[_pa.Field]]] = {}

    for i in range(struct_array.type.num_fields):
        field = struct_array.type.field(i)
        child = struct_array.field(i)
        parts = field.name.split(".", maxsplit=1)
        if len(parts) == 1:
            top_arrays.append(child)
            top_fields.append(_pa.field(field.name, field.type, nullable=False))
        else:
            prefix, suffix = parts
            if prefix not in groups:
                groups[prefix] = ([], [], [])
            names, arrs, flds = groups[prefix]
            names.append(suffix)
            arrs.append(child)
            flds.append(_pa.field(suffix, field.type, nullable=False))

    for prefix, (_names, arrs, flds) in groups.items():
        sub_struct = _pa.StructArray.from_arrays(arrs, fields=flds)
        # Recurse for deeper nesting (e.g., "a.b.c")
        sub_struct = _unflatten_struct_array(sub_struct)
        top_arrays.append(sub_struct)
        top_fields.append(_pa.field(prefix, sub_struct.type, nullable=False))

    return _pa.StructArray.from_arrays(top_arrays, fields=top_fields)
