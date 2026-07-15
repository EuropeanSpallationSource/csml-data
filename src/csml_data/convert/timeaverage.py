"""Module for time integrated averages."""

import numpy as _np
import pandas as _pd

from csml_data.convert._arrow_types import flat_pandas_fields, to_arrow_type
from csml_data.schema.normative_types import (  # type: ignore
    Double,
    NTAggregate,
    NTScalar,
)

SEPARATOR = "."


def dtypes(schema, separator):
    """Map flattened ``schema`` field names to their pandas dtypes."""
    return {
        field.name: to_arrow_type(field.data_type).to_pandas_dtype()
        for field in flat_pandas_fields(schema, separator)
    }


DTYPES = dtypes(NTAggregate, SEPARATOR)
SCALAR_DTYPES = dtypes(NTScalar[Double], SEPARATOR)


# Flattened NTAggregate column names. The trailing block (SEVERITY..TAG) is
# common with NTScalar; DESCRIPTION is the NTScalar equivalent of DESCRIPTOR.
VALUE = "value"
N = "N"
STD = "dispersion"
FIRST_VALUE = "first"
FIRST_TIME = "firstTimeStamp.value"
FIRST_TAG = "firstTimeStamp.userTag"
LAST_VALUE = "last"
LAST_TIME = "lastTimeStamp.value"
LAST_TAG = "lastTimeStamp.userTag"
MAX = "max"
MIN = "min"
DESCRIPTOR = "descriptor"

SEVERITY = "alarm.severity"
STATUS = "alarm.status"
MESSAGE = "alarm.message"
TIME = "timeStamp.value"
TAG = "timeStamp.userTag"

DESCRIPTION = "display.description"

ALARM = (SEVERITY, STATUS, MESSAGE)

# Fail loudly if NTAggregate / NTScalar field names drift away from the
# constants above. The conversion logic below indexes columns by these names.
assert set(DTYPES) == {
    VALUE,
    N,
    STD,
    FIRST_VALUE,
    FIRST_TIME,
    FIRST_TAG,
    LAST_VALUE,
    LAST_TIME,
    LAST_TAG,
    MAX,
    MIN,
    DESCRIPTOR,
    SEVERITY,
    STATUS,
    MESSAGE,
    TIME,
    TAG,
}, f"NTAggregate flat field names changed: {set(DTYPES)}"
assert DESCRIPTION in SCALAR_DTYPES, (
    f"NTScalar no longer has {DESCRIPTION!r}: {set(SCALAR_DTYPES)}"
)


def _aggregate_static_metadata(__data: _pd.Series):
    _set = set(__data.ffill().bfill())
    if len(_set) > 1:
        raise ValueError(f"{__data=} changed during the period")
    [result] = _set
    return result


def _weight(__time: _pd.Series, period: _pd.Timedelta):
    period_start = __time.index.min()
    assert __time.index.max() == period_start
    period_end = period_start + period
    first_timestamp = __time.iloc[0]
    if period_start < first_timestamp:
        period_start = first_timestamp
        period = period_end - period_start
    x = (__time - period_start) / period
    x.iloc[0] = 0
    result = x.diff().shift(-1).fillna(1 - x.iloc[-1])
    return result


def _inner_aggregate_with_time(
    df: _pd.DataFrame, period: _pd.Timedelta, has_alarm: bool, has_description: bool
) -> _pd.Series:
    [index] = set(df.index)
    value = df[VALUE]
    time_ = df[TIME]
    tag = df[TAG]
    weight = _weight(time_, period)

    mean = _np.average(value, weights=weight)

    data = {
        VALUE: mean,
        N: len(value) - 1,
        STD: _np.sqrt(_np.average((value - mean).pow(2), weights=weight)),
        FIRST_VALUE: value.iloc[0],
        FIRST_TIME: time_.iloc[0],
        FIRST_TAG: tag.iloc[0],
        LAST_VALUE: value.iloc[-1],
        LAST_TIME: time_.iloc[-1],
        LAST_TAG: tag.iloc[-1],
        MAX: value.max(),
        MIN: value.min(),
    }

    if has_description:
        data[DESCRIPTOR] = _aggregate_static_metadata(df[DESCRIPTION])

    if has_alarm:
        severity = df[SEVERITY].max()
        data[SEVERITY] = severity
        df_severity = df[df[SEVERITY] == severity]
        status = df_severity[STATUS].max()
        data[STATUS] = status
        messages = df_severity.loc[df_severity[STATUS] == status, MESSAGE]
        data[MESSAGE] = _aggregate_static_metadata(messages)

    data[TIME] = index + period
    data[TAG] = _np.average(tag, weights=weight)

    return _pd.Series(data)


def _trim_before_begin(
    df: _pd.DataFrame, begin: _pd.Timestamp, period: _pd.Timedelta
) -> _pd.DataFrame:
    """Trim samples at or before ``begin`` down to one zero-order-hold carrier.

    Samples at or before ``begin`` can never appear in the ``(begin, end]``
    result; all the resample and groupby work spent on them is discarded by
    the final slice, so the cost of :func:`aggregate` would scale with the
    age of the oldest sample instead of the size of the window (a single
    months-old sample creates months of throwaway buckets). Only the newest
    of them matters: it is the value in effect when the window opens — the
    same zero-order hold applied at ``end`` — so keep just that one. It is
    moved forward to just before the window (never earlier than its own
    timestamp, never past ``begin``, and never into a kept bucket) so the
    resample's forward-fill seeds the window from it exactly as it would
    have from the untrimmed input.

    Args:
        df: The input time series, sorted by its timestamp index.
        begin: Left edge of the requested window.
        period: Aggregation period.

    Returns:
        _pd.DataFrame: The trimmed time series; ``df`` itself if no sample
        lies at or before ``begin``.
    """
    if df.index[0] > begin:
        return df
    before = df.index <= begin
    carrier = df[before].iloc[[-1]]
    carrier_time = max(carrier.index[0], begin - period)
    carrier.index = _pd.DatetimeIndex([carrier_time], name=df.index.name)
    return _pd.concat([carrier, df[~before]])


def _as_epoch_ns(times) -> _np.ndarray:
    """Coerce ``times`` to an int64 nanoseconds-since-the-epoch array.

    Accepts integer arrays (taken as nanoseconds as-is), ``datetime64``
    arrays, and pandas ``DatetimeIndex`` (including timezone-aware).
    Pandas indexes are normalised to nanosecond resolution first — since
    pandas 2.0 ``asi8`` returns integers in the index's *native* unit, so a
    second-resolution index would otherwise be misread as nanoseconds.
    Floating-point input is rejected: float64 seconds at epoch magnitude
    quantise time to roughly 0.24 microseconds, which measurably degrades
    time-weighted means.
    """
    if hasattr(times, "asi8"):
        if hasattr(times, "as_unit"):
            times = times.as_unit("ns")
        return _np.asarray(times.asi8)
    arr = _np.asarray(times)
    if arr.dtype.kind == "M":
        return arr.astype("datetime64[ns]").astype(_np.int64)
    if arr.dtype.kind in "iu":
        return arr.astype(_np.int64, copy=False)
    raise TypeError(
        "times must be int64 nanoseconds since the epoch, datetime64, or a "
        f"DatetimeIndex; got dtype {arr.dtype}"
    )


def rebin(times, values, edges) -> _np.ndarray:  # pylint: disable=too-many-locals
    """Time-weighted zero-order-hold means of a series over arbitrary bins.

    Each input sample is treated as the value held from its timestamp until
    the next sample supersedes it (zero-order hold — the EPICS sample
    validity convention, the same model :func:`aggregate` uses). The result
    for each bin ``(edges[k], edges[k+1]]`` is the time-weighted mean of
    that step function over the bin.

    This is the vectorised, value-only sibling of :func:`aggregate`: bin
    edges may lie anywhere (they are not tied to an epoch-aligned period
    grid), all bins are computed in one pass of array operations, and no
    ``NTAggregate`` statistics or alarm/metadata reduction is performed.
    Use :func:`aggregate` for those; use this for real-time or sliding
    windows, where the two agree on any epoch-aligned grid.

    Semantics:

    * A bin no sample precedes or overlaps comes back ``NaN`` (unknown).
    * A bin whose coverage starts inside it (the first-ever sample lands
      mid-bin) is normalised over the covered part only, matching
      :func:`aggregate`'s handling of a leading partial period.
    * A sample exactly on an edge takes effect from that instant, so it
      contributes to the following bin.
    * Of duplicate timestamps, the last sample wins (it superseded).

    Args:
        times: Sample timestamps, ascending — int64 nanoseconds since the
            epoch, ``datetime64``, or a ``DatetimeIndex``. Floats are
            rejected (see :func:`_as_epoch_ns`).
        values: Sample values, same length as ``times``.
        edges: The ``n + 1`` bin boundaries, strictly increasing, in the
            same accepted forms as ``times``.

    Returns:
        Float64 array of ``n`` time-weighted means, ``NaN`` where a bin has
        no coverage.

    Raises:
        TypeError: If ``times`` or ``edges`` are floating point.
        ValueError: If shapes are inconsistent, ``edges`` is not strictly
            increasing, or ``times`` is not sorted.

    Example:
        A PV reports 3.0 at t = 2 s and 8.0 at t = 13 s. Over the bin
        (0 s, 10 s] the held value is 3.0 for the covered 8 s, so the mean
        is 3.0. Over (10 s, 20 s] it is 3.0 for 3 s then 8.0 for 7 s, so
        the mean is (3.0 x 3 s + 8.0 x 7 s) / 10 s = 6.5:

        >>> import numpy as np
        >>> second = 10**9
        >>> rebin(
        ...     np.array([2, 13]) * second,
        ...     np.array([3.0, 8.0]),
        ...     np.array([0, 10, 20]) * second,
        ... )
        array([3. , 6.5])
    """
    sample_times = _as_epoch_ns(times)
    bin_edges = _as_epoch_ns(edges)
    sample_values = _np.asarray(values, dtype=_np.float64)

    if sample_times.ndim != 1 or sample_times.shape != sample_values.shape:
        raise ValueError(
            "times and values must be 1-D arrays of equal length; got "
            f"{sample_times.shape} and {sample_values.shape}"
        )
    if bin_edges.ndim != 1 or len(bin_edges) < 2:
        raise ValueError("edges must be a 1-D array of at least two boundaries")
    if _np.any(_np.diff(bin_edges) <= 0):
        raise ValueError("edges must be strictly increasing")
    if _np.any(_np.diff(sample_times) < 0):
        raise ValueError("times must be sorted ascending")

    n_bins = len(bin_edges) - 1
    if len(sample_times) == 0:
        return _np.full(n_bins, _np.nan)

    # Cut the timeline at every bin edge and every sample inside the window:
    # between consecutive cuts the held value is constant and the segment
    # lies in exactly one bin, so each segment contributes value x duration.
    inside = (sample_times > bin_edges[0]) & (sample_times < bin_edges[-1])
    cuts = _np.concatenate([bin_edges, sample_times[inside]])
    cuts.sort(kind="stable")
    starts = cuts[:-1]
    durations = _np.diff(cuts)

    sample_idx = _np.searchsorted(sample_times, starts, side="right") - 1
    covered = sample_idx >= 0
    segment_values = sample_values[_np.clip(sample_idx, 0, None)]
    segment_bins = _np.searchsorted(bin_edges, starts, side="right") - 1

    weights = durations.astype(_np.float64) * covered
    weight_per_bin = _np.bincount(segment_bins, weights=weights, minlength=n_bins)
    weighted_sum = _np.bincount(
        segment_bins, weights=weights * segment_values, minlength=n_bins
    )
    with _np.errstate(invalid="ignore"):
        return weighted_sum / weight_per_bin


def aggregate(
    time_series: _pd.DataFrame | _pd.Series,
    period: _pd.Timedelta,
    begin: _pd.Timestamp | None = None,
    end: _pd.Timestamp | None = None,
) -> _pd.DataFrame:
    """Aggregate a time series into fixed-width periods.

    Each input row is treated as the value held from its timestamp until the
    next change (zero-order hold). Before grouping, the series is resampled
    so that every period starts with a forward-filled sample at its left
    boundary; this ensures values carried over from a previous period
    contribute to the current period's weights.

    Within each period, samples are weighted by the fraction of the period
    they were in effect for (the time until the next sample, or until the
    period end for the last sample). Aggregations are then computed as
    follows:

    Data columns (always present):

    * ``value`` -- time-weighted mean of ``value``
    * ``N`` -- number of value changes in the period (``len(samples) - 1``)
    * ``dispersion`` -- time-weighted standard deviation of ``value``
    * ``first`` / ``last`` -- first and last ``value`` observed in the period
    * ``firstTimeStamp.value`` / ``firstTimeStamp.userTag`` -- timestamp and
      user tag of the first sample
    * ``lastTimeStamp.value`` / ``lastTimeStamp.userTag`` -- timestamp and
      user tag of the last sample
    * ``max`` / ``min`` -- extremes of ``value`` in the period
    * ``timeStamp.value`` (index) -- end of the period
    * ``timeStamp.userTag`` -- time-weighted mean of ``userTag``

    Metadata columns (aggregated only if present in the input):

    * ``descriptor`` -- the unique value seen in the period; raises
      ``ValueError`` if the descriptor changed
    * ``alarm.severity`` -- the worst (maximum) severity in the period
    * ``alarm.status`` -- the worst status among samples at the worst
      severity
    * ``alarm.message`` -- the unique message among samples at the worst
      severity and status; raises ``ValueError`` if the message changed

    Args:
        time_series: A ``DataFrame`` shaped like a flattened ``NTScalar``
            time series (columns ``value`` and ``timeStamp.userTag``,
            optionally the ``alarm.*`` and ``display.description`` columns);
            or a ``Series`` of floats, in which case ``timeStamp.userTag``
            defaults to 0 and metadata is not aggregated. The output
            ``descriptor`` column is reduced from the input
            ``display.description``. **The index must be a timestamp index
            named ``"timeStamp.value"``** -- the function does not rename
            it for you, and the inner aggregation indexes by that exact
            column name after a ``reset_index``.
        period: Aggregation period.
        begin: Optional left edge of the requested window. When given, the
            result is half-open ``(begin, end]``: the leading partial bucket
            -- the period whose left edge is strictly before ``begin`` and
            whose right edge is the first period boundary after ``begin`` --
            is dropped, because its time-weighted average would be incomplete.
            When ``None`` (the default), no leading bucket is dropped and the
            full input is aggregated.
        end: Optional right edge of the requested window. When given and later
            than the last sample, the input is extended to ``end`` with a copy
            of the last row before bucketing. This follows EPICS sample
            validity -- a sample is valid until the next one supersedes it, so
            the last archived value remains the PV's current value through
            ``end`` -- and ensures the final bucket covers the full window
            even when the PV is in steady state across the window's tail.

            .. warning::

               When data is genuinely missing (the PV stopped reporting well
               before ``end``), this synthetic constant segment from the last
               sample to ``end`` biases the final time-weighted bucket toward
               the last seen value. Until the Archiver Appliance exposes real
               missing-value markers, this fill-forward is the least-bad
               default.

    Returns:
        _pd.DataFrame: One row per period, indexed by ``timeStamp.value``
        at the end of each period, with ``index.freq`` set to ``period``.

    FUTURE: Add datatype for value, first, last, max and min as parameter
        instead of float64. Requires modification of NTAggregate.
    """

    if isinstance(time_series, _pd.Series):
        df = time_series.to_frame(name="value")
        df[TAG] = 0

    else:
        df = time_series

    # Fill forward to `end`: an EPICS sample is valid until the next one
    # supersedes it, so the last archived value holds through `end`. Extending
    # the frame here makes the final bucket cover the full requested window.
    # (See the docstring warning about genuinely missing data.)
    if end is not None and end > df.index[-1]:
        df = df.copy()
        df.loc[end] = df.iloc[-1]

    # The resample below anchors its buckets to midnight of the first
    # sample's day (pandas' default origin). Remember that anchor before
    # trimming so the bucket grid — and therefore the output — is unchanged
    # by the trim.
    origin = df.index[0].normalize()

    if begin is not None:
        df = _trim_before_begin(df, begin, period)

    # Add datapoints at beginning of each period
    periodic_time_series = (
        df.resample(period, closed="left", origin=origin).ffill().dropna()
    )
    df = _pd.concat([periodic_time_series, df], axis=0).sort_index()

    # Set index to beginning of periods
    floored_index = df.index.floor(period)  # type: ignore
    floored_index.name = "index"
    df.reset_index(inplace=True)
    df.set_index(floored_index, inplace=True)

    has_alarm = set(ALARM).issubset(df.columns)
    has_description = DESCRIPTION in df

    aggregated = df.groupby("index", observed=True).apply(
        _inner_aggregate_with_time,
        period=period,  # type : ignore
        has_alarm=has_alarm,
        has_description=has_description,
    )
    aggregated.set_index(TIME, inplace=True)

    output_dtypes = {
        name: dtype for name, dtype in DTYPES.items() if name in aggregated
    }
    result = aggregated.astype(output_dtypes)

    # Drop the leading partial bucket so the result is half-open (begin, end]:
    # the output index holds period *ends*, so keeping ends >= begin + period
    # discards any period whose left edge is strictly before `begin`.
    if begin is not None:
        result = result.loc[begin + period : end]

    # Attach the period as the index frequency. Done last, since the slice
    # above can drop freq metadata.
    result.index.freq = period  # type: ignore[attr-defined]
    return result


if __name__ == "__main__":
    import doctest

    doctest.testmod()
