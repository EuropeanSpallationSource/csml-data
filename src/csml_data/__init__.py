"""Bridge EPICS control system data (p4p) and Python data analysis tools.

Public API:
    - :func:`csml_data.convert.p4p2pandas.p4p2dataframe` -- Convert p4p values to a pandas DataFrame.
    - :func:`csml_data.convert.p4p2pandas.dataframe2p4p` -- Convert a pandas DataFrame back to p4p values.
    - :func:`csml_data.convert.timeaverage.aggregate` -- Compute time-weighted statistics over periods.
    - :func:`csml_data.archive.get_archived_data` -- Retrieve historical data from an Archiver Appliance.
"""

from csml_data.archive import get_archived_data  # noqa: F401
from csml_data.convert.p4p2pandas import dataframe2p4p, p4p2dataframe  # noqa: F401
from csml_data.convert.timeaverage import aggregate  # noqa: F401
