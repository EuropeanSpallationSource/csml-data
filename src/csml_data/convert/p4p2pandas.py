# pylint: disable=fixme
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

# Cached dtype dicts — these are constants derived from fixed schemas.
_TIME_DTYPES = None
_ENUM_DTYPES = None


def _time_dtypes():
    global _TIME_DTYPES  # noqa: PLW0603
    if _TIME_DTYPES is None:
        _TIME_DTYPES = _pandas_dtype(DataType(Time))
    return _TIME_DTYPES


def _enum_dtypes():
    global _ENUM_DTYPES  # noqa: PLW0603
    if _ENUM_DTYPES is None:
        _ENUM_DTYPES = _pandas_dtype(DataType(Enum))
    return _ENUM_DTYPES


def p4p2dataframe(__value: list[p4p.Value]) -> _pd.DataFrame:
    """Convert a list of p4p values to dataframe.

    Args:
        __value (list[p4p.Value]): list of pv values of the same type.
        If there are multiple types, the first type will be chosen.

    Returns:
       _pd.DataFrame: A flat dataframe, index by the timestamp.

    """
    if not __value:
        raise ValueError("expected a non-empty list of p4p.Value")
    p4p_type = __value[0].type()
    data_type = _p4p_types.from_p4p_type(p4p_type)
    struct_convertor = p4p2arrow.converter[data_type]
    assert isinstance(struct_convertor, p4p2arrow.StructConverter)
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

    :param dataframe: pandas dataframe to be converted
    :type dataframe: _pd.DataFrame
    :return: A process variable maching the dataframe dtypes.
    :rtype: list[p4p.Value]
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
    assert isinstance(convertor, p4p2arrow.StructConverter)
    return convertor.arrow_list_to_p4p(unflat_array)


def _reset_index(__df: _pd.DataFrame, /):
    if __df.index.name != INDEX:
        raise ValueError(f"{__df.index.name=} is not {INDEX}")
    df = __df.reset_index()
    index = df.pop(INDEX)
    user_tag_columns = tuple(c for c in df.columns if c.startswith(TIMESTAMP))
    if len(user_tag_columns) != 1:
        raise ValueError("could not find unique user tag column.")
    user_tag_column = user_tag_columns[0]
    user_tag_position = df.columns.get_loc(user_tag_column)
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
        position = df.columns.get_loc(columns[0])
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
        position = df.columns.get_loc(column)
        total_ns = df.pop(column).astype("int64")
        seconds = total_ns // 1_000_000_000
        nanoseconds = (total_ns % 1_000_000_000).astype(dtype_values[1])
        # Insert in reverse order so position stays correct
        c_ns = _join_name(prefix, dtype_keys[1])
        c_sec = _join_name(prefix, dtype_keys[0])
        df.insert(position, column=c_ns, value=nanoseconds)
        df.insert(position, column=c_sec, value=seconds)


def _to_categorical(df: _pd.DataFrame):
    dtypes = _enum_dtypes()
    choices: list[str]
    names = _find_prefix(df, dtypes)
    for prefix, columns in names.items():
        position = df.columns.get_loc(columns[0])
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
        position = df.columns.get_loc(column)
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
        df.insert(position, column=c_choices, value=_pd.Series(choices).astype(dtype_items[1][1]))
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

    for prefix, (names, arrs, flds) in groups.items():
        sub_struct = _pa.StructArray.from_arrays(arrs, fields=flds)
        # Recurse for deeper nesting (e.g., "a.b.c")
        sub_struct = _unflatten_struct_array(sub_struct)
        top_arrays.append(sub_struct)
        top_fields.append(_pa.field(prefix, sub_struct.type, nullable=False))

    return _pa.StructArray.from_arrays(top_arrays, fields=top_fields)


# ---------------------------------------------------------------------------
# Per-scalar helpers (kept for tests and external use)
# ---------------------------------------------------------------------------


def _flat_name_value_pair(name: str, value: _pa.Scalar):
    if isinstance(value, _pa.StructScalar):
        for n, v in _flat_name_value_pair_from_value(value):
            yield (".".join((name, n)), v)
    else:
        yield (name, value)


def _flat_name_value_pair_from_value(value: _pa.StructScalar):
    for n, v in value.items():
        yield from _flat_name_value_pair(n, v)


def _flat_value(data: _pa.Scalar):
    if isinstance(data, _pa.StructScalar):
        value = dict(_flat_name_value_pair_from_value(data))
        return value
    return data


def _unflat_value(__value: dict):
    mapping: dict[str, dict] = {}
    result = {}
    for name, value in __value.items():
        s = name.split(".", maxsplit=1)
        if len(s) == 1:
            result[name] = value
        else:
            prefix, name = s
            mapping.setdefault(prefix, {})[name] = value

    for prefix, value in mapping.items():
        unflat_value = _unflat_value(value)
        result[prefix] = unflat_value
    return result


# Keep old type helpers for backward compatibility

def _flat_fields(field: _pa.Field):
    if isinstance(field.type, _pa.StructType):
        name = field.name
        for f in _flat_fields_from_type(field.type):
            subfield = _pa.field(
                ".".join((name, f.name)), f.type, (f.nullable or field.nullable)
            )
            yield subfield
    else:
        yield field


def _flat_fields_from_type(dtype: _pa.StructType):
    for field in dtype.fields:
        yield from _flat_fields(field)


def _flat_type(dtype: _pa.DataType):
    if isinstance(dtype, _pa.StructType):
        fields = list(_flat_fields_from_type(dtype))
        flat_type = _pa.struct(fields)
        return flat_type
    return dtype


def _unflat_type(dtype: _pa.DataType):
    field_map: dict[str, list[_pa.Field]] = {}
    result = []
    for field in dtype.fields:
        s = field.name.split(".", maxsplit=1)
        if len(s) == 1:
            f = f = _pa.field(field.name, field.type, nullable=False)
            result.append(f)
        else:
            prefix, name = s
            f = _pa.field(name, field.type, nullable=False)
            field_map.setdefault(prefix, []).append(f)

    for prefix, fields in field_map.items():
        type_ = _pa.struct(fields)
        unflat_type = _unflat_type(type_)
        result.append(_pa.field(prefix, unflat_type, nullable=False))
    struct_type = _pa.struct(result)
    return struct_type
