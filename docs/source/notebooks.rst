Notebooks
=========

Tutorial notebooks demonstrating the main features of ``csml_data``. They
build on each other in the order below — start with ``p4p2dataframe`` if
you are new to the library.

:doc:`notebooks/p4p2dataframe`
    Round-trip live p4p Values to a pandas DataFrame and back via
    :func:`~csml_data.convert.p4p2pandas.p4p2dataframe` and
    :func:`~csml_data.convert.p4p2pandas.dataframe2p4p`.
    Walks through how nested struct fields are flattened to dot-separated
    columns and how Time / Enum metadata becomes pandas
    ``DatetimeTZ`` / ``Categorical`` dtypes.

:doc:`notebooks/time_average`
    Compute time-weighted mean, standard deviation, min, max, first/last
    samples and per-period change counts with
    :func:`~csml_data.convert.timeaverage.aggregate`. Time-weighting
    accounts for the irregular sample spacing typical of EPICS PVs (a
    value is valid from when it was measured until the next update).
    Accepts either a ``Series`` of floats or a flattened
    ``NTScalar``-shaped ``DataFrame``; in the latter case ``alarm.*`` and
    ``display.description`` metadata are aggregated alongside the data.
    Output conforms to the EPICS ``NTAggregate`` schema.

:doc:`notebooks/archived_data`
    Pull historical data from an EPICS Archiver Appliance via
    :func:`~csml_data.archive.get_archived_data`. The returned DataFrame
    has the same p4p-compliant column structure as live data, so the
    same analysis code works for both. Requires ``ARCHIVER_HOSTS`` to
    point at a reachable appliance.

.. toctree::
   :maxdepth: 1
   :hidden:

   notebooks/p4p2dataframe.ipynb
   notebooks/time_average.ipynb
   notebooks/archived_data.ipynb
