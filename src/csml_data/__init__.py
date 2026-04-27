"""Bridge EPICS control system data (p4p) and Python data analysis tools.

Public API:
    - :func:`csml_data.convert.p4p2pandas.p4p2dataframe`
      -- Convert p4p values to a pandas DataFrame.
    - :func:`csml_data.convert.p4p2pandas.dataframe2p4p`
      -- Convert a pandas DataFrame back to p4p values.
    - :func:`csml_data.convert.timeaverage.aggregate`
      -- Compute time-weighted statistics over periods.
    - :func:`csml_data.archive.get_archived_data`
      -- Retrieve historical data from an Archiver Appliance.
    - :func:`csml_data.archive.get_archiver`
      -- Resolve which Archiver Appliance hosts a given PV.
    - :class:`csml_data.archive.ArchiveReader`
      -- Low-level client for the Archiver Appliance management API.
"""

from csml_data.archive import (  # noqa: F401
    ArchiveReader,
    get_archived_data,
    get_archiver,
)
from csml_data.convert.p4p2pandas import dataframe2p4p, p4p2dataframe  # noqa: F401
from csml_data.convert.timeaverage import aggregate  # noqa: F401
