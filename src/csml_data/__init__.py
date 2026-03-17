"""Bridge EPICS control system data (p4p) and Python data analysis tools.

Public API:
    - :func:`p4p2dataframe` -- Convert p4p values to a pandas DataFrame.
    - :func:`dataframe2p4p` -- Convert a pandas DataFrame back to p4p values.
    - :func:`aggregate` -- Compute time-weighted statistics over periods.
    - :func:`get_archived_data` -- Retrieve historical data from an Archiver Appliance.
"""

from csml_data.archive import get_archived_data  # noqa: F401
from csml_data.convert.p4p2pandas import dataframe2p4p, p4p2dataframe  # noqa: F401
from csml_data.convert.timeaverage import aggregate  # noqa: F401
