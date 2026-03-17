# pylint: disable=fixme
"""converts between p4p and pandas."""

import numpy as _np
import p4p  # type: ignore
import pandas as _pd  # type: ignore
import pyarrow as _pa  # type: ignore

from csml_data.convert import _arrow_types, _p4p_types, p4p2arrow
from csml_data.schema.data_type import DataType
from csml_data.schema.normative_types import Enum, Time
from csml_data import _environment as env

SEPARATOR = "."
TIMESTAMP = "timeStamp"
INDEX = TIMESTAMP + SEPARATOR + "value"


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
    flat_value = [_flat_value(a) for a in arrow_array]
    flat_type = _flat_type(arrow_array.type)
    flat_arrow_array = _pa.array(flat_value, flat_type)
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
    # dataframe.fillna(0, inplace=True)
    table = _pa.Table.from_pandas(dataframe)
    struct_array = table.to_struct_array()
    arrow_type = _unflat_type(struct_array.type)
    data_type = _arrow_types.from_arrow_type(arrow_type)
    convertor = p4p2arrow.converter[data_type]
    result = []
    for struct_scalar in struct_array:
        unflat_value = _unflat_value(struct_scalar)
        arrow_value = _pa.scalar(unflat_value, arrow_type)
        p4p_value = convertor.arrow_to_p4p(arrow_value)
        result.append(p4p_value)
    return result


def _reset_index(__df: _pd.DataFrame, /):
    if __df.index.name != INDEX:
        raise ValueError(f"{__df.index.name=} is not {INDEX}")
    df = __df.reset_index()
    index = df.pop(INDEX)
    user_tag_columns = tuple(c for c in df.columns if c.startswith(TIMESTAMP))
    if len(user_tag_columns) != 1:
        raise ValueError("could not find unique user tag column.")
    user_tag_column = user_tag_columns[0]
    user_tag_position = list(df.columns).index(user_tag_column)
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
    dtypes = _pandas_dtype(DataType(Time))
    names = _find_prefix(df, dtypes)
    for prefix, columns in names.items():
        position = list(df.columns).index(columns[0])
        time = (
            df.pop(columns[0]).astype(_pd.DatetimeTZDtype("s", "utc"))
            + _pd.to_timedelta(df.pop(columns[1]), "ns")
        ).astype(env.TIMEZONE_DATATYPE)
        column = _join_name(prefix, "value")
        df.insert(position, column=column, value=time)


def _from_timestamp(df: _pd.DataFrame):
    dtypes = _pandas_dtype(DataType(Time))
    values: tuple[_pd.Series, ...]
    columns = [c for c in df.columns if isinstance(df[c].dtype, _pd.DatetimeTZDtype)]
    for column in columns:
        prefix, name = _split_name(column)
        position = list(df.columns).index(column)
        timestamp = df.pop(column)
        values = timestamp.astype("int").divmod(1_000_000_000)  # type:ignore #BUG

        for value, (name, dtype) in reversed(
            tuple(zip(values, dtypes.items(), strict=False))
        ):
            c = _join_name(prefix, name)
            v = value.astype(dtype)
            df.insert(position, column=c, value=v)


def _to_categorical(df: _pd.DataFrame):
    dtypes = _pandas_dtype(DataType(Enum))
    choices: list[str]
    names = _find_prefix(df, dtypes)
    for prefix, columns in names.items():
        position = list(df.columns).index(columns[0])
        index = df.pop(columns[0])
        choices = df.pop(columns[1])[0]
        dtype = _pd.CategoricalDtype(choices, ordered=True)
        value = _pd.Categorical.from_codes(codes=index, dtype=dtype)  # type: ignore
        column = prefix
        df.insert(position, column=column, value=value)  # type: ignore


def _from_categorical(df: _pd.DataFrame):
    dtypes = _pandas_dtype(DataType(Enum))
    columns = [c for c in df.columns if isinstance(df[c].dtype, _pd.CategoricalDtype)]
    for column in columns:
        position = list(df.columns).index(column)
        value = df.pop(column)
        values = (
            _pd.Series(value.cat.codes),
            _pd.Series([_np.array(value.cat.categories)] * len(value)),
        )
        for value, (name, dtype) in reversed(
            tuple(zip(values, dtypes.items(), strict=True))
        ):
            c = _join_name(column, name)
            v = value.astype(dtype)
            df.insert(position, column=c, value=v)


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


def _unflat(data: _pa.Scalar) -> _pa.StructScalar:
    """BUG: Does not work correctly for display field?"""
    try:
        items = data.items()
    except AttributeError:
        return data
    values: dict[str, dict[str, _pa.Scalar] | _pa.Scalar] = {}
    sub_fields: dict[str, list[_pa.Field]] = {}
    for name, value in items:
        assert isinstance(name, str)
        assert isinstance(value, _pa.Scalar)
        d = _unflat(value)
        s = name.rsplit(".", maxsplit=1)
        if len(s) == 1:
            [prefix] = s
            values[prefix] = d
        elif len(s) == 2:
            prefix, n = s
            f = _pa.field(n, d.type, nullable=False)
            values.setdefault(prefix, {})[n] = d
            sub_fields.setdefault(prefix, []).append(f)
        else:
            raise ValueError(f"{name=} does not split correctly")
    fields: list[_pa.Field] = []
    for prefix, value in values.items():
        if isinstance(value, dict):
            type_ = _pa.struct(sub_fields[prefix])
            values[prefix] = _pa.scalar(value, type_)
            fields.append(_pa.field(prefix, type_, nullable=False))
        else:
            fields.append(_pa.field(prefix, value.type, nullable=False))
    struct_type = _pa.struct(fields)
    result = _pa.scalar(values, struct_type)
    return result
