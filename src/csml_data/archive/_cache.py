"""Time-windowed on-disk cache for archived PV data.

Wraps :func:`csml_data.archive.get_archived_data` with a Feather cache laid out
according to :mod:`csml_data.cache_layout`. A request whose ``[begin, end]`` is
fully contained in a previously cached interval is served from that cache --
sliced rather than re-fetched -- so overlapping windows reuse a single fetch.

The cache root is read once at import time from the ``CSML_CACHE_PATH``
environment variable (mirroring how :mod:`csml_data.archive._environment` reads
``ARCHIVER_HOSTS``); it can be overridden per call with the ``root`` argument.
"""

import os
from pathlib import Path

import pandas as _pd

from csml_data._environment import timestamp
from csml_data.archive._decoder import get_archived_data
from csml_data.cache_layout import interval2str, pv2file, str2interval, str2period
from csml_data.convert.timeaverage import aggregate

#: Default cache root, read from the ``CSML_CACHE_PATH`` environment variable at
#: import time. ``None`` when unset, in which case callers must pass ``root=``.
CACHE_PATH: Path | None = (
    Path(os.environ["CSML_CACHE_PATH"]) if "CSML_CACHE_PATH" in os.environ else None
)


def _pv_path(
    root: Path, begin: _pd.Timestamp, end: _pd.Timestamp, operator: str, pv: str
) -> Path:
    """Return the Feather path for one PV/operator over an exact ``[begin, end]``."""
    return root / interval2str(begin, end) / operator / pv2file(pv)


def _find_covering_cache(
    root: Path, begin: _pd.Timestamp, end: _pd.Timestamp, operator: str, pv: str
) -> Path | None:
    """Return a cached Feather whose interval fully contains ``[begin, end]``.

    Lazy: parses only directory names until a containing interval is found and
    the per-PV file exists, then returns immediately. Directory names that are
    not valid intervals (legacy or foreign) are skipped via the
    :func:`~csml_data.cache_layout.str2interval` ``ValueError``. Returns
    ``None`` if no covering cache is found.
    """
    if not root.exists():
        return None
    pv_file = pv2file(pv)
    for child in root.iterdir():
        if not child.is_dir():
            continue
        try:
            cached_begin, cached_end = str2interval(child.name)
        except ValueError:
            continue
        if cached_begin <= begin and cached_end >= end:
            candidate = child / operator / pv_file
            if candidate.exists():
                return candidate
    return None


def get_cached_data(
    pv: str,
    begin: str | int | _pd.Timestamp,
    end: str | int | _pd.Timestamp | None,
    operator: str = "raw",
    force_fetch: bool = False,
    save_pv: bool = True,
    root: Path | None = None,
) -> _pd.DataFrame:
    """Fetch a single PV from the Archiver (or the on-disk cache) as a DataFrame.

    Three operator paths are supported:

    * ``"raw"`` -- pass through to
      :func:`csml_data.archive.get_archived_data` and cache the unprocessed
      series.
    * ``"aggregate_<seconds>"`` -- fetch the raw series via this same function
      (so it is cached once and reused across operators), then apply
      :func:`csml_data.aggregate` with a ``<seconds>`` period. The result
      carries time-weighted mean, dispersion, first/last, min/max etc., and is
      more correct for irregularly-sampled archived data than the Archiver's
      server-side ``mean``. The window ``[begin, end]`` is passed to
      ``aggregate``, which fills forward to ``end`` and drops the leading
      partial bucket (half-open ``(begin, end]`` semantics).
    * any other string -- forwarded as ``operator=`` to
      ``get_archived_data`` (e.g. ``"mean_600"``, ``"std_600"``).

    Cached results land at
    ``<root>/<interval>/<operator>/<pv>.feather``. A request whose
    ``[begin, end]`` is fully contained in a previously cached interval is
    served from that cache via :func:`_find_covering_cache` -- the cached frame
    is sliced (including the last row strictly before ``begin``, mirroring the
    Archiver's own one-before-begin behaviour) rather than re-fetched, and no
    new directory is written.

    Args:
        pv: EPICS PV name.
        begin: Start of the interval. Strings and ``pd.Timestamp`` are
            localized via :func:`csml_data.timestamp`; ints are nanoseconds
            since epoch.
        end: End of the interval; ``None`` means "now" via
            :func:`csml_data.timestamp`.
        operator: ``"raw"``, ``"aggregate_<seconds>"``, or any Archiver-side
            operator string.
        force_fetch: Skip both cache checks and refetch from the Archiver.
        save_pv: Persist a fresh Archiver fetch / aggregate to Feather. Has no
            effect when serving from a covering-interval slice (which is never
            re-saved, to avoid cache duplication).
        root: Cache root directory. Falls back to the ``CSML_CACHE_PATH``
            environment variable; a :class:`ValueError` is raised if neither is
            set.

    Returns:
        pd.DataFrame: The result for ``pv`` over ``[begin, end]``.

    Raises:
        ValueError: If no cache root is configured.
    """
    root = root or CACHE_PATH
    if root is None:
        raise ValueError("cache root unset: set CSML_CACHE_PATH or pass root=")

    begin = timestamp(begin)
    end = timestamp(end)

    path = _pv_path(root, begin, end, operator, pv)
    if path.exists() and not force_fetch:
        print(f"Using saved dataset from {path}")
        data = _pd.read_feather(path)
        if operator.startswith("aggregate_"):
            # Feather does not preserve index.freq; re-attach it so a cached
            # aggregate is identical to a freshly computed one.
            data.index.freq = str2period(  # type: ignore[attr-defined]
                operator.removeprefix("aggregate_")
            )
        return data

    if not force_fetch:
        cached_path = _find_covering_cache(root, begin, end, operator, pv)
        if cached_path is not None:
            existing_data = _pd.read_feather(cached_path)
            print(f"Using sliced cache from {cached_path} for [{begin}, {end}]")
            # Include the last row strictly before begin so the window starts
            # from a defined value (matches the Archiver's own one-before-begin
            # behaviour on raw fetches).
            pos = int(existing_data.index.searchsorted(begin, side="left"))
            start_pos = max(0, pos - 1)
            return existing_data.iloc[start_pos:].loc[:end]

    if operator == "raw":
        print(f"Fetching new data from the Archiver for {pv=}")
        data = get_archived_data(pv, begin, end)
    elif operator.startswith("aggregate_"):
        raw_data = get_cached_data(pv, begin, end, "raw", force_fetch, save_pv, root)
        print(f"Aggregate {pv=}")
        period = str2period(operator.removeprefix("aggregate_"))
        data = aggregate(raw_data, period, begin=begin, end=end)
    else:
        print(f"Fetching new data from the Archiver for {pv=} with {operator=}")
        data = get_archived_data(pv, begin, end, operator=operator)

    if save_pv:
        path.parent.mkdir(parents=True, exist_ok=True)
        data.to_feather(path)
        print(f"New data saved at {path}")
    return data
