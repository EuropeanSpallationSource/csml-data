"""Timezone configuration from environment variables."""

from os import environ

import pandas as _pd

TIMEZONE = environ.get("TIMEZONE", "UTC")
TIMEZONE_DATATYPE = _pd.DatetimeTZDtype("ns", tz=TIMEZONE)


def timestamp(arg: None | str | int | _pd.Timestamp = None) -> _pd.Timestamp:
    """Parse time since unix epoch and localize or convert to environment timezone.

    Args:
        arg (arg: None | str | int | pandas.Timestamp): time to be parsed. Integer are
        interpreted as nanoseconds past epoch, strings and pandas.Timestamps as
        environment time zone if no zone information is given. Defaults to the current
        time.
    Retuns:
    pandas.Timestamp: time in timezone of the environment variable TIMEZONE, if any,
    else UTC.
    """

    if arg is None:
        return _pd.Timestamp.now(tz=TIMEZONE)

    time = _pd.Timestamp(arg)

    if isinstance(arg, int):
        time = time.tz_localize("utc")
        time = time.tz_convert(TIMEZONE)
        return time

    if isinstance(arg, (_pd.Timestamp, str)):
        try:
            time = time.tz_localize(TIMEZONE)
        except TypeError:
            time = time.tz_convert(TIMEZONE)
        return time
    raise TypeError(f"argument {arg} has incorrect type")


def seconds_to_timestamp(seconds: _pd.Series):
    """Convert a Series of epoch seconds into project-timezone timestamps."""
    result = (
        seconds.astype(int)
        .astype(_pd.DatetimeTZDtype("s", tz="utc"))  # type: ignore[arg-type]
        .astype(TIMEZONE_DATATYPE)
    )
    return result
