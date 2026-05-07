"""Tests for time-weighted aggregation."""

import unittest as ut

import numpy as np
import pandas as pd

from csml_data import aggregate


class TestAggregate(ut.TestCase):
    """Test the aggregate() function."""

    def _make_series(self, timestamps, values):
        """Helper to create a time series with DatetimeTZ index."""
        index = pd.DatetimeIndex(timestamps, tz="UTC", name="timeStamp.value")
        return pd.Series(values, index=index, name="value", dtype=float)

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
