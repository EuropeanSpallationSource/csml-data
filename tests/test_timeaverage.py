"""Tests for time-weighted aggregation."""

import unittest as ut

import numpy as np
import pandas as pd

from csml_data import aggregate, dataframe2p4p, rebin


class TestAggregate(ut.TestCase):
    """Test the aggregate() function."""

    def _make_series(self, timestamps, values):
        """Helper to create a time series with DatetimeTZ index."""
        index = pd.DatetimeIndex(timestamps, tz="UTC", name="timeStamp.value")
        return pd.Series(values, index=index, name="value", dtype=float)

    def _make_dataframe(self, timestamps, values, extra_columns=None):
        """Helper to create an NTAggregate-shaped DataFrame."""
        index = pd.DatetimeIndex(timestamps, tz="UTC", name="timeStamp.value")
        df = pd.DataFrame({"value": values, "timeStamp.userTag": 0}, index=index)
        if extra_columns:
            for k, v in extra_columns.items():
                df[k] = v
        return df

    def test_constant_value(self):
        """Constant signal: mean equals constant, zero dispersion."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00",
             "2024-01-01 00:59:59"],
            [5.0, 5.0, 5.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        self.assertGreaterEqual(len(result), 1)
        np.testing.assert_allclose(result["value"].iloc[0], 5.0)
        np.testing.assert_allclose(result["dispersion"].iloc[0], 0.0, atol=1e-10)

    def test_step_function(self):
        """Step from 0 to 10 at midpoint should give mean ≈ 5."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00",
             "2024-01-01 00:59:59"],
            [0.0, 10.0, 0.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        self.assertGreaterEqual(len(result), 1)
        # First half: 0, second half: 10 → mean ≈ 5
        np.testing.assert_allclose(result["value"].iloc[0], 5.0, atol=0.1)

    def test_output_columns(self):
        """Aggregated DataFrame should have expected columns."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 01:00:00"],
            [1.0, 2.0, 3.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        expected_cols = {
            "value", "N", "dispersion",
            "first", "firstTimeStamp.value", "firstTimeStamp.userTag",
            "last", "lastTimeStamp.value", "lastTimeStamp.userTag",
            "max", "min",
        }
        self.assertTrue(expected_cols.issubset(set(result.columns)))

    def test_min_max(self):
        """Min and max should reflect actual extremes in the period."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:20:00",
             "2024-01-01 00:40:00", "2024-01-01 01:00:00"],
            [3.0, 1.0, 7.0, 4.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        self.assertEqual(result["min"].iloc[0], 1.0)
        self.assertEqual(result["max"].iloc[0], 7.0)

    def test_first_last(self):
        """First and last values should match the period boundaries."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 01:00:00"],
            [10.0, 20.0, 30.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        self.assertEqual(result["first"].iloc[0], 10.0)
        self.assertEqual(result["last"].iloc[0], 20.0)

    def test_multiple_periods(self):
        """Data spanning multiple periods should produce multiple rows."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00",
             "2024-01-01 01:00:00", "2024-01-01 01:30:00",
             "2024-01-01 01:59:59"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        self.assertEqual(len(result), 2)

    def test_timestamp_index(self):
        """Result should be indexed by timeStamp at period end."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 01:00:00"],
            [1.0, 2.0, 3.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        self.assertEqual(result.index.name, "timeStamp.value")

    def test_n_counts_changes(self):
        """N should count the number of value changes (len - 1) in the period."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:15:00",
             "2024-01-01 00:30:00", "2024-01-01 00:45:00",
             "2024-01-01 01:00:00"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))

        # 4 data points in the period (plus the forward-filled boundary point)
        # N = len(value) - 1
        self.assertGreaterEqual(result["N"].iloc[0], 3)

    def test_dataframe_with_metadata(self):
        """DataFrame input aggregates alarm.* and display.description columns.

        Input columns are NTScalar-shaped (``alarm.*`` and
        ``display.description``); the aggregated output is NTAggregate-shaped
        (``alarm.*`` unchanged, ``display.description`` reduced to
        ``descriptor``).
        """
        df = self._make_dataframe(
            ["2024-01-01 00:00:00", "2024-01-01 00:20:00", "2024-01-01 00:40:00"],
            [1.0, 2.0, 3.0],
            extra_columns={
                "alarm.severity": [0, 1, 0],
                "alarm.status": [0, 2, 0],
                "alarm.message": ["ok", "warn", "ok"],
                "display.description": ["sensor", "sensor", "sensor"],
            },
        )
        result = aggregate(df, pd.Timedelta("1h"))

        self.assertEqual(len(result), 1)
        # Worst severity in the period
        self.assertEqual(result["alarm.severity"].iloc[0], 1)
        # Worst status among rows at the worst severity
        self.assertEqual(result["alarm.status"].iloc[0], 2)
        # Unique message at the worst severity and status
        self.assertEqual(result["alarm.message"].iloc[0], "warn")
        # Unique descriptor (NTAggregate's "descriptor" reduced from NTScalar's
        # "display.description")
        self.assertEqual(result["descriptor"].iloc[0], "sensor")

    def test_descriptor_changed_raises(self):
        """A display.description that changes during the period must raise."""
        df = self._make_dataframe(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 00:59:59"],
            [1.0, 2.0, 3.0],
            extra_columns={"display.description": ["before", "after", "after"]},
        )
        with self.assertRaises(ValueError):
            aggregate(df, pd.Timedelta("1h"))

    def test_alarm_message_changed_raises(self):
        """alarm.message must be unique within the worst severity+status group."""
        df = self._make_dataframe(
            ["2024-01-01 00:00:00", "2024-01-01 00:20:00", "2024-01-01 00:40:00"],
            [1.0, 2.0, 3.0],
            extra_columns={
                "alarm.severity": [2, 2, 2],
                "alarm.status": [1, 1, 1],
                "alarm.message": ["a", "b", "c"],
            },
        )
        with self.assertRaises(ValueError):
            aggregate(df, pd.Timedelta("1h"))

    def test_freq_is_set(self):
        """The result index carries the aggregation period as its freq."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00",
             "2024-01-01 01:00:00", "2024-01-01 01:30:00",
             "2024-01-01 01:59:59"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))
        self.assertEqual(result.index.freq, pd.tseries.frequencies.to_offset("1h"))

    def test_no_window_matches_legacy(self):
        """Without begin/end the result is unchanged bar the new freq."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00",
             "2024-01-01 01:00:00", "2024-01-01 01:30:00",
             "2024-01-01 01:59:59"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
        )
        result = aggregate(ts, pd.Timedelta("1h"))
        # Same two buckets as before begin/end existed; nothing dropped.
        self.assertEqual(len(result), 2)

    def test_fill_forward_to_end(self):
        """end beyond the last sample adds a final bucket holding the last value."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 00:59:00"],
            [1.0, 2.0, 7.0],
        )
        period = pd.Timedelta("1h")
        end = pd.Timestamp("2024-01-01 02:30:00", tz="UTC")
        result = aggregate(ts, period, end=end)

        # Without fill-forward only the 00:00-01:00 bucket would exist; the
        # held value of 7.0 must now carry through the 01:00-02:00 bucket.
        held_bucket = pd.Timestamp("2024-01-01 02:00:00", tz="UTC")
        self.assertIn(held_bucket, result.index)
        np.testing.assert_allclose(result.loc[held_bucket, "value"], 7.0)

    def test_drops_leading_partial_bucket(self):
        """begin mid-period drops the leading partial bucket (half-open)."""
        ts = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00",
             "2024-01-01 01:00:00", "2024-01-01 01:30:00",
             "2024-01-01 01:59:59"],
            [1.0, 2.0, 3.0, 4.0, 5.0],
        )
        period = pd.Timedelta("1h")
        begin = pd.Timestamp("2024-01-01 00:30:00", tz="UTC")
        result = aggregate(ts, period, begin=begin)

        # The 00:00-01:00 bucket (left edge < begin) is dropped; the first row
        # is the first period boundary strictly after begin.
        self.assertTrue((result.index > begin).all())
        self.assertEqual(result.index[0], pd.Timestamp("2024-01-01 02:00:00", tz="UTC"))

    def test_round_trip_aggregated_series_via_p4p(self):
        """aggregate(Series) output round-trips via dataframe2p4p.

        Regression test for the previously-required ``descriptor`` field on
        ``NTAggregate`` -- a metadata-free aggregated Series otherwise failed
        to match the ``NTAggregate`` schema.
        """
        series = self._make_series(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 01:00:00"],
            [1.0, 2.0, 3.0],
        )
        aggregated = aggregate(series, pd.Timedelta("1h"))
        p4p_values = dataframe2p4p(aggregated)
        self.assertGreaterEqual(len(p4p_values), 1)


class TestWindowTrim(ut.TestCase):
    """Samples at or before ``begin`` collapse to one zero-order-hold carrier.

    Regression tests for FR3.9 / FR9.6: aggregate(begin=) cost scaled with the
    age of the oldest input sample instead of the window size: a single stale sample
    from a rarely-updating PV created throwaway buckets from its timestamp to
    ``end`` (12 s per 30 s-window call in ESS's epicsml pipeline). The trim
    must not change the output: the newest stale sample is the value in
    effect when the window opens.
    """

    @staticmethod
    def _frame(timestamps, values):
        index = pd.DatetimeIndex(timestamps, tz="UTC", name="timeStamp.value")
        return pd.DataFrame(
            {"value": values, "timeStamp.userTag": 0}, index=index
        )

    def test_stale_sample_carries_into_window(self):
        """A days-old sample seeds the window via zero-order hold."""
        begin = pd.Timestamp("2024-01-10 12:00:00", tz="UTC")
        period = pd.Timedelta("30s")
        end = begin + 2 * period
        df = self._frame(["2024-01-03 07:11:22"], [5.0])
        result = aggregate(df, period, begin=begin, end=end)
        self.assertEqual(len(result), 2)
        np.testing.assert_allclose(result["value"], [5.0, 5.0])
        self.assertEqual(result.index[0], begin + period)
        self.assertEqual(result.index.freq, period)

    def test_stale_age_does_not_change_output(self):
        """The output is identical however old the pre-window sample is."""
        begin = pd.Timestamp("2024-01-10 12:00:00", tz="UTC")
        period = pd.Timedelta("30s")
        end = begin + 3 * period
        inside = ["2024-01-10 12:00:10", "2024-01-10 12:01:05"]
        results = [
            aggregate(
                self._frame([stale] + inside, [1.0, 3.0, 7.0]),
                period,
                begin=begin,
                end=end,
            )
            for stale in ("2024-01-10 11:59:59", "2023-11-01 00:00:00")
        ]
        pd.testing.assert_frame_equal(results[0], results[1])
        # First bucket: 1.0 for 10 s, then 3.0 for 20 s -> 7/3.
        np.testing.assert_allclose(results[0]["value"].iloc[0], 7.0 / 3.0)

    def test_stale_sample_cost_is_window_bound(self):
        """A months-old sample must not create months of throwaway buckets.

        Before the trim this case built ~2.6 million one-second buckets and
        took tens of seconds; trimmed, it is a two-row problem. The generous
        wall-clock bound only fails on that pathological behaviour.
        """
        import time as _time

        begin = pd.Timestamp("2024-01-10 12:00:00", tz="UTC")
        period = pd.Timedelta("1s")
        end = begin + 30 * period
        df = self._frame(
            ["2023-10-01 00:00:00", "2024-01-10 12:00:15"], [1.0, 2.0]
        )
        t0 = _time.perf_counter()
        result = aggregate(df, period, begin=begin, end=end)
        elapsed = _time.perf_counter() - t0
        self.assertEqual(len(result), 30)
        self.assertLess(elapsed, 5.0)


class TestRebin(ut.TestCase):
    """Test the rebin() function (FR14)."""

    SECOND = 10**9
    # Exactly on a 30 s epoch grid, so aggregate() and rebin() bins coincide.
    T0 = 56_666_666 * 30 * 10**9

    def _random_series(self, rate_hz, duration_s, seed):
        """Random-walk samples starting 120 s before T0, as (ns, values)."""
        rng = np.random.default_rng(seed)
        n = max(int(duration_s * rate_hz), 3)
        offsets = np.sort(rng.uniform(-120.0, duration_s, n))
        times_ns = self.T0 + (offsets * 1e9).astype(np.int64)
        values = 20.0 + np.cumsum(rng.normal(0.0, 0.05, n))
        return times_ns, values

    def _reference(self, times_ns, values, edges_ns, period_ns):
        """aggregate()'s value column over the same bins.

        aggregate() only bins on the epoch-aligned grid, so off-grid edges
        are handled by shifting the input by the phase and shifting back.
        """
        phase_ns = int(edges_ns[0]) % period_ns
        index = pd.DatetimeIndex(times_ns - phase_ns, tz="UTC",
                                 name="timeStamp.value")
        series = pd.Series(values, index=index, name="value", dtype=float)
        result = aggregate(
            series,
            pd.Timedelta(period_ns, "ns"),
            begin=pd.Timestamp(int(edges_ns[0]) - phase_ns, unit="ns", tz="UTC"),
            end=pd.Timestamp(int(edges_ns[-1]) - phase_ns, unit="ns", tz="UTC"),
        )
        return result["value"].to_numpy()

    def test_agrees_with_aggregate_across_rates_and_phases(self):
        """FR14.4: matches aggregate() on- and off-grid, sparse and dense.

        0.05 Hz leaves most bins without a fresh sample (pure carry-forward),
        14 Hz is a busy PV; phases include non-integer seconds.
        """
        period_ns = 30 * self.SECOND
        for rate in (0.05, 0.8, 14.0):
            times_ns, values = self._random_series(rate, 1000.0, seed=int(rate * 20))
            for phase_s in (0.0, 7.3, 13.0, 29.9):
                with self.subTest(rate=rate, phase=phase_s):
                    end_ns = self.T0 + 900 * self.SECOND + round(phase_s * 1e9)
                    edges = end_ns - period_ns * np.arange(30, -1, -1)
                    result = rebin(times_ns, values, edges)
                    expected = self._reference(times_ns, values, edges, period_ns)
                    self.assertEqual(len(expected), 30)
                    np.testing.assert_allclose(result, expected,
                                               rtol=0.0, atol=1e-12)

    def test_single_stale_sample_covers_every_bin(self):
        """A sample far before the window holds through all bins (ZOH)."""
        edges = self.T0 + 30 * self.SECOND * np.arange(0, 31)
        result = rebin(np.array([self.T0 - 3600 * self.SECOND]),
                       np.array([7.5]), edges)
        np.testing.assert_allclose(result, np.full(30, 7.5))

    def test_first_sample_mid_window_yields_leading_nans(self):
        """FR14.3: bins before the first-ever sample are unknown, not zero."""
        edges = self.T0 + 30 * self.SECOND * np.arange(0, 31)
        first = self.T0 + 445 * self.SECOND  # inside bin 14 (0-based)
        result = rebin(np.array([first]), np.array([3.0]), edges)
        self.assertTrue(np.isnan(result[:14]).all())
        np.testing.assert_allclose(result[14:], np.full(16, 3.0))

    def test_no_samples_yields_all_nan(self):
        edges = self.T0 + 30 * self.SECOND * np.arange(0, 31)
        result = rebin(np.array([], dtype=np.int64), np.array([]), edges)
        self.assertTrue(np.isnan(result).all())

    def test_sample_on_edge_affects_following_bin(self):
        """FR14.3: a sample exactly on an edge belongs to the next bin."""
        edges = np.array([0, 10, 20]) * self.SECOND
        result = rebin(np.array([10 * self.SECOND]), np.array([5.0]), edges)
        self.assertTrue(np.isnan(result[0]))
        np.testing.assert_allclose(result[1], 5.0)

    def test_duplicate_timestamp_last_sample_wins(self):
        """Of two samples at the same instant, the later one superseded."""
        edges = np.array([0, 10]) * self.SECOND
        result = rebin(np.array([2, 2]) * self.SECOND,
                       np.array([1.0, 9.0]), edges)
        np.testing.assert_allclose(result, [9.0])

    def test_datetime_inputs_match_int64_ns(self):
        """datetime64 arrays and DatetimeIndex give identical results."""
        times_ns, values = self._random_series(2.0, 100.0, seed=1)
        edges_ns = self.T0 + 10 * self.SECOND * np.arange(0, 11)
        expected = rebin(times_ns, values, edges_ns)
        as_dt64 = times_ns.astype("datetime64[ns]")
        as_index = pd.DatetimeIndex(times_ns, tz="UTC")
        np.testing.assert_array_equal(rebin(as_dt64, values, edges_ns), expected)
        np.testing.assert_array_equal(rebin(as_index, values, edges_ns), expected)

    def test_non_nanosecond_datetime_index_normalised(self):
        """A second-resolution DatetimeIndex must not be misread as ns.

        Since pandas 2.0 ``asi8`` returns the index's *native* unit, so a
        ``datetime64[s]`` index (e.g. built from ``Timestamp(x, unit="s")``)
        yields epoch seconds — 1e9 off — unless normalised first.
        """
        edges_ns = self.T0 + 10 * self.SECOND * np.arange(0, 3)
        # as_unit("s") pins the resolution on pandas 2.x too, where sequence
        # inference upcasts a second-unit Timestamp to nanoseconds.
        times_s = pd.DatetimeIndex(
            [pd.Timestamp(self.T0 // self.SECOND - 100, unit="s", tz="UTC")]
        ).as_unit("s")
        self.assertEqual(str(times_s.dtype), "datetime64[s, UTC]")
        result = rebin(times_s, np.array([4.2]), edges_ns)
        np.testing.assert_allclose(result, [4.2, 4.2])

    def test_float_times_rejected(self):
        """FR14.2: float64 seconds silently lose sub-microsecond precision."""
        edges = np.array([0, 10]) * self.SECOND
        with self.assertRaises(TypeError):
            rebin(np.array([2.0]), np.array([1.0]), edges)
        with self.assertRaises(TypeError):
            rebin(np.array([2 * self.SECOND]), np.array([1.0]),
                  np.array([0.0, 10.0]))

    def test_invalid_inputs_rejected(self):
        second = self.SECOND
        with self.assertRaises(ValueError):  # unsorted times
            rebin(np.array([3, 1]) * second, np.array([1.0, 2.0]),
                  np.array([0, 10]) * second)
        with self.assertRaises(ValueError):  # non-increasing edges
            rebin(np.array([1]) * second, np.array([1.0]),
                  np.array([10, 10]) * second)
        with self.assertRaises(ValueError):  # length mismatch
            rebin(np.array([1]) * second, np.array([1.0, 2.0]),
                  np.array([0, 10]) * second)
