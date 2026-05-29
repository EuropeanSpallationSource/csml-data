"""Tests for time-weighted aggregation."""

import unittest as ut

import numpy as np
import pandas as pd

from csml_data import aggregate, dataframe2p4p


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
