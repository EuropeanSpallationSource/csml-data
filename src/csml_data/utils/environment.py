import json
from os import environ

import pandas as _pd

from csml_data.archive._archiver import ArchiveReader

TIMEZONE = environ.get("TIMEZONE", "UTC")
TIMEZONE_DATATYPE = _pd.DatetimeTZDtype("ns", tz=TIMEZONE)

ARCHIVER_MAPPING: dict[str, ArchiveReader] = {}

ARCHIVER_HOSTS: list[str] | None = (
    json.loads(environ["ARCHIVER_HOSTS"]) if "ARCHIVER_HOSTS" in environ else None
)


def timestamp(arg: None | str | int | _pd.Timestamp = None) -> _pd.Timestamp:
    """Parse time since unix epoch and localize or convert to environment timezone.

    Args:
        arg (arg: None | str | int | pandas.Timestamp): time to be parsed. Integer are
        interpreted as nanoseconds past epoch, strings and pandas.Timestamps as
        environment time zone if no zone information is given. Defaults to the current
        time.
    Retuns:
    pandas.Timestamp: time in timezone of the environment variable TIMEZON, if any,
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


def timestamp_from_seconds(seconds: _pd.Series):
    result = (
        seconds.astype(int)
        .astype(_pd.DatetimeTZDtype("s", tz="utc"))
        .astype(TIMEZONE_DATATYPE)
    )
    return result


def get_archiver(pv_or_host: str) -> ArchiveReader:
    if pv_or_host in ARCHIVER_MAPPING:
        return ARCHIVER_MAPPING[pv_or_host]
    if ARCHIVER_HOSTS is None or (pv_or_host in ARCHIVER_HOSTS):
        archiver = ArchiveReader(pv_or_host)
        ARCHIVER_MAPPING[pv_or_host] = archiver
        return archiver
    for host in ARCHIVER_HOSTS:
        archiver = get_archiver(host)
        status = archiver.get_pv_status(pv_or_host)[0]
        if status["status"] != "Not being archived":
            return archiver
    raise ValueError(f"Could not find archiver in {ARCHIVER_HOSTS}")
