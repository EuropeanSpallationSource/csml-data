"""Bridge EPICS control system data (p4p) and Python data analysis tools.

Public API:
    - :func:`csml_data.convert.p4p2pandas.p4p2dataframe`
      -- Convert p4p values to a pandas DataFrame (static metadata
      substructures excluded unless ``include_metadata=True``).
    - :func:`csml_data.convert.p4p2pandas.dataframe2p4p`
      -- Convert a pandas DataFrame back to p4p values.
    - :func:`csml_data.convert.timeaverage.aggregate`
      -- Compute time-weighted statistics over periods.
    - :func:`csml_data.convert.timeaverage.rebin`
      -- Vectorised time-weighted means over arbitrary bin edges
      (value-only, numpy in/out).
    - :func:`csml_data.archive.get_archived_data`
      -- Retrieve historical data from an Archiver Appliance.
    - :func:`csml_data.archive.get_cached_data`
      -- Retrieve archived data through a time-windowed on-disk cache.
    - :func:`csml_data.archive.get_archiver`
      -- Resolve which Archiver Appliance hosts a given PV.
    - :class:`csml_data.archive.ArchiveReader`
      -- Low-level client for the Archiver Appliance management API.
    - :func:`csml_data.timestamp`
      -- Parse a time and localize it to the project timezone (ns resolution).
    - :mod:`csml_data.cache_layout` encoders -- ``timestamp2str``,
      ``str2timestamp``, ``interval2str``, ``str2interval``, ``period2str``,
      ``str2period``, ``pv2file``, ``file2pv`` for the canonical on-disk
      cache layout.
"""

from csml_data._environment import timestamp  # noqa: F401
from csml_data.archive import (  # noqa: F401
    ArchiveReader,
    get_archived_data,
    get_archiver,
    get_cached_data,
)
from csml_data.cache_layout import (  # noqa: F401
    file2pv,
    interval2str,
    period2str,
    pv2file,
    str2interval,
    str2period,
    str2timestamp,
    timestamp2str,
)
from csml_data.convert.p4p2pandas import dataframe2p4p, p4p2dataframe  # noqa: F401
from csml_data.convert.timeaverage import aggregate, rebin  # noqa: F401

__all__ = [
    "ArchiveReader",
    "aggregate",
    "dataframe2p4p",
    "file2pv",
    "get_archived_data",
    "get_archiver",
    "get_cached_data",
    "interval2str",
    "p4p2dataframe",
    "period2str",
    "pv2file",
    "rebin",
    "str2interval",
    "str2period",
    "str2timestamp",
    "timestamp",
    "timestamp2str",
]
