"""Timezone configuration from environment variables."""

from os import environ

import pandas as _pd

TIMEZONE = environ.get("TIMEZONE", "UTC")
TIMEZONE_DATATYPE = _pd.DatetimeTZDtype("ns", tz=TIMEZONE)


def timestamp(arg: None | str | int | _pd.Timestamp = None) -> _pd.Timestamp:
    """Parse time since unix epoch and localize or convert to environment timezone.

    Args:
        arg: Time to be parsed. Integers are interpreted as nanoseconds past
            epoch; strings and ``pandas.Timestamp`` values are localized to the
            environment time zone if no zone information is given. Defaults to
            the current time.

    Returns:
        pandas.Timestamp: Time in the timezone of the ``TIMEZONE`` environment
        variable if set, else UTC. The result is always nanosecond resolution
        regardless of the input's unit, so callers can rely on
        ``timestamp(x).value`` being a nanosecond count for every input type.
    """

    if arg is None:
        return _pd.Timestamp.now(tz=TIMEZONE).as_unit("ns")

    time = _pd.Timestamp(arg)

    if isinstance(arg, int):
        time = time.tz_localize("utc")
        time = time.tz_convert(TIMEZONE)
        return time.as_unit("ns")

    if isinstance(arg, (_pd.Timestamp, str)):
        try:
            time = time.tz_localize(TIMEZONE)
        except TypeError:
            time = time.tz_convert(TIMEZONE)
        return time.as_unit("ns")
    raise TypeError(f"argument {arg} has incorrect type")


def seconds_to_timestamp(seconds: _pd.Series):
    """Convert a Series of epoch seconds into project-timezone timestamps."""
    result = (
        seconds.astype(int)
        .astype(_pd.DatetimeTZDtype("s", tz="utc"))  # type: ignore[arg-type]
        .astype(TIMEZONE_DATATYPE)
    )
    return result
