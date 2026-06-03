"""Canonical on-disk cache layout for archived PV data.

Pure string <-> object encoders shared by any consumer of the EPICS Archiver
cache, so a single layout is used across repositories. There is no I/O in this
module -- these helpers only encode and decode names.

The directory layout produced by these helpers is::

    <root>/<interval>/<operator>/<pv>.feather

where ``<interval>`` is :func:`interval2str` of the requested ``[begin, end]``
window and ``<pv>`` is the :func:`pv2file` encoding of the PV name. See
:func:`csml_data.archive.get_cached_data` for the reader/writer that uses it.

All modules support running their doctests directly, e.g.::

    python src/csml_data/cache_layout.py
"""

import pandas as _pd

from csml_data._environment import timestamp

#: Separator between the two timestamps of an interval directory name. A double
#: dash is used so it cannot be confused with the (absent) single dashes inside
#: an ISO 8601 *basic* timestamp.
INTERVAL_SEPARATOR = "--"

#: ISO 8601 basic format, UTC, second precision (e.g. ``20240924T000000Z``).
_ISO_BASIC = "%Y%m%dT%H%M%SZ"


def timestamp2str(t: _pd.Timestamp) -> str:
    """Encode a timestamp as integer nanoseconds since the Unix epoch.

    Args:
        t: Timestamp to encode; normalised via :func:`csml_data.timestamp`.

    Returns:
        str: The nanosecond count as a decimal string.

    >>> timestamp2str(timestamp(0))
    '0'
    """
    return str(timestamp(t).as_unit("ns").value)


def str2timestamp(s: str) -> _pd.Timestamp:
    """Decode an integer-nanoseconds string into a project-timezone timestamp.

    Args:
        s: A decimal string of nanoseconds since the Unix epoch.

    Returns:
        pandas.Timestamp: The decoded, timezone-aware timestamp.

    >>> str2timestamp("0") == timestamp(0)
    True
    """
    return timestamp(int(s))


def interval2str(begin: _pd.Timestamp, end: _pd.Timestamp) -> str:
    """Encode ``[begin, end]`` as an ISO 8601 basic UTC range.

    The format is ``YYYYMMDDThhmmssZ--YYYYMMDDThhmmssZ`` (UTC, second
    precision), e.g. ``20240924T000000Z--20250325T000000Z``. The double-dash
    :data:`INTERVAL_SEPARATOR` avoids ambiguity with the (absent) dashes inside
    a basic-format timestamp.

    Args:
        begin: Start of the interval; normalised via :func:`csml_data.timestamp`.
        end: End of the interval; normalised via :func:`csml_data.timestamp`.

    Returns:
        str: The encoded interval directory name.

    >>> interval2str(timestamp("2024-09-24T00:00:00Z"),
    ...              timestamp("2025-03-25T00:00:00Z"))
    '20240924T000000Z--20250325T000000Z'
    """
    begin_str = timestamp(begin).tz_convert("UTC").strftime(_ISO_BASIC)
    end_str = timestamp(end).tz_convert("UTC").strftime(_ISO_BASIC)
    return f"{begin_str}{INTERVAL_SEPARATOR}{end_str}"


def str2interval(interval: str) -> tuple[_pd.Timestamp, _pd.Timestamp]:
    """Decode an :func:`interval2str` string back to ``(begin, end)``.

    Args:
        interval: A directory name produced by :func:`interval2str`.

    Returns:
        tuple[pandas.Timestamp, pandas.Timestamp]: The decoded
        ``(begin, end)`` window in the project timezone.

    Raises:
        ValueError: If ``interval`` is not in the expected format. Cache
            discovery relies on this to skip foreign or legacy directory names.

    >>> begin, end = str2interval("20240924T000000Z--20250325T000000Z")
    >>> begin == timestamp("2024-09-24T00:00:00Z")
    True
    >>> str2interval("not-an-interval")
    Traceback (most recent call last):
        ...
    ValueError: not an interval directory name: 'not-an-interval'
    """
    parts = interval.split(INTERVAL_SEPARATOR)
    if len(parts) != 2:
        raise ValueError(f"not an interval directory name: {interval!r}")
    begin_str, end_str = parts
    try:
        begin = timestamp(_pd.Timestamp(begin_str))
        end = timestamp(_pd.Timestamp(end_str))
    except ValueError as exc:
        raise ValueError(
            f"not an interval directory name: {interval!r}"
        ) from exc
    return begin, end


def period2str(period: _pd.Timedelta) -> str:
    """Encode a period as an integer number of whole seconds.

    Args:
        period: The aggregation period to encode.

    Returns:
        str: The whole-second count as a decimal string.

    >>> period2str(_pd.Timedelta("10min"))
    '600'
    """
    return str(int(period.total_seconds()))


def str2period(s: str) -> _pd.Timedelta:
    """Decode an integer-seconds string into a :class:`pandas.Timedelta`.

    Args:
        s: A decimal string of whole seconds.

    Returns:
        pandas.Timedelta: The decoded period.

    >>> str2period("600")
    Timedelta('0 days 00:10:00')
    """
    return _pd.Timedelta(int(s), unit="s")


def pv2file(name: str) -> str:
    """Encode an EPICS PV name as a Feather filename.

    The encoding replaces ``:`` with ``__`` and ``-`` with ``_`` and appends a
    ``.feather`` suffix; it is reversed by :func:`file2pv`.

    Args:
        name: The EPICS PV name.

    Returns:
        str: A filesystem-safe Feather filename.

    >>> pv2file("LEBT-010:PBI-BCM-001:CHARGE")
    'LEBT_010__PBI_BCM_001__CHARGE.feather'
    """
    return name.replace(":", "__").replace("-", "_") + ".feather"


def file2pv(name: str) -> str:
    """Decode a Feather filename back to its EPICS PV name.

    Args:
        name: A filename produced by :func:`pv2file`.

    Returns:
        str: The original EPICS PV name.

    >>> file2pv("LEBT_010__PBI_BCM_001__CHARGE.feather")
    'LEBT-010:PBI-BCM-001:CHARGE'
    """
    return name.removesuffix(".feather").replace("__", ":").replace("_", "-")


if __name__ == "__main__":
    import doctest

    doctest.testmod()
