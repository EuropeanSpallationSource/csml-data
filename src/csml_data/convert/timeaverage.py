"""Module for time integrated averages."""

import numpy as _np
import pandas as _pd  # type: ignore


def _inner_aggregate(df: _pd.DataFrame, period: _pd.Timedelta) -> _pd.Series:
    period_start = df.index.min()
    assert df.index.max() == period_start
    period_end = period_start + period
    timestamp = df.pop("timeStamp")
    first_timestamp = timestamp.iloc[0]
    if period_start < first_timestamp:
        period_start = first_timestamp
        period = period_end - period_start
    x = (timestamp - period_start) / period
    x.iloc[0] = 0
    weight = x.diff().shift(-1).fillna(1 - x.iloc[-1])

    value = df.pop("value")
    mean = _np.average(value, weights=weight)
    std = _np.sqrt(_np.average((value - mean).pow(2), weights=weight))

    data = {
        "value": mean,
        "N": len(value) - 1,
        "dispersion": std,
        "first": value.iloc[0],
        "firstTimeStamp": first_timestamp,
        "last": value.iloc[-1],
        "lastTimeStamp": timestamp.iloc[-1],
        "max": value.max(),
        "min": value.min(),
        "timeStamp": period_end,
    }
    return _pd.Series(data)


def aggregate(time_series: _pd.Series, period: _pd.Timedelta) -> _pd.DataFrame:
    """Calculate time integrated mean and standard deviation.

    Args:
        time_series: Time series with ``pd.DateTimeIndex`` as index and float
            as data type.
        period: Sample period.

    Returns:
        _pd.DataFrame: Table with aggregated data for each period. Indexed by
        the timestamp at the end of each period, with the following columns:

        * ``value`` -- time averaged value
        * ``N`` -- number of changes
        * ``dispersion`` -- time averaged standard deviation
        * ``first`` -- first value in each period
        * ``firstTimeStamp`` -- timestamp for first value
        * ``last`` -- last value in each period
        * ``lastTimeStamp`` -- timestamp for last value
        * ``max`` -- maximum value in each period
        * ``min`` -- minimum value in each period

    TODO: aggregate metadata (alarm, descriptor, etc.)
    """

    index = _pd.Index(time_series.index, name="index")
    timestamp = index.to_series(name="timeStamp")
    df = _pd.concat([time_series, timestamp], axis=1)
    df.set_index(index, inplace=True)

    # Add datapoints at beginning of each period
    periodic_time_series = df.resample(period, closed="left").ffill().dropna()
    df = _pd.concat([periodic_time_series, df], axis=0).sort_index()

    # Set index to beginning of periods
    floored_index = df.index.floor(period)  # type: ignore
    df.set_index(floored_index, inplace=True)

    aggregated = df.groupby("index", observed=True).apply(
        _inner_aggregate,
        period=period,  # type : ignore
    )
    aggregated.set_index("timeStamp", inplace=True)
    return aggregated  # type: ignore
