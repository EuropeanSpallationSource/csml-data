"""Tests for timezone configuration and timestamp utilities."""

import unittest as ut

import pandas as pd

from csml_data._environment import TIMEZONE, seconds_to_timestamp, timestamp


class TestTimestamp(ut.TestCase):
    """Test the timestamp() parsing function."""

    def test_none_returns_now(self):
        """None input returns the current time."""
        result = timestamp(None)
        self.assertIsInstance(result, pd.Timestamp)
        self.assertIsNotNone(result.tzinfo)

    def test_integer_nanoseconds(self):
        """Integer input is interpreted as nanoseconds past epoch."""
        # 1 second past epoch = 1_000_000_000 nanoseconds
        result = timestamp(1_000_000_000)
        self.assertIsInstance(result, pd.Timestamp)
        self.assertEqual(result.year, 1970)
        self.assertEqual(result.second, 1)

    def test_string_input(self):
        """String input is parsed and localized to TIMEZONE."""
        result = timestamp("2024-01-15 12:00:00")
        self.assertIsInstance(result, pd.Timestamp)
        self.assertIsNotNone(result.tzinfo)

    def test_string_with_tz(self):
        """String with timezone info is converted to TIMEZONE."""
        result = timestamp("2024-01-15T12:00:00+01:00")
        self.assertIsInstance(result, pd.Timestamp)
        self.assertEqual(str(result.tz), TIMEZONE)

    def test_timestamp_input(self):
        """pandas Timestamp input is localized/converted to TIMEZONE."""
        ts = pd.Timestamp("2024-01-15 12:00:00")
        result = timestamp(ts)
        self.assertIsInstance(result, pd.Timestamp)
        self.assertEqual(str(result.tz), TIMEZONE)

    def test_timestamp_with_tz_input(self):
        """Timezone-aware Timestamp is converted to TIMEZONE."""
        ts = pd.Timestamp("2024-01-15 12:00:00", tz="US/Eastern")
        result = timestamp(ts)
        self.assertEqual(str(result.tz), TIMEZONE)

    def test_invalid_type_raises(self):
        """Non-supported types raise TypeError."""
        with self.assertRaises(TypeError):
            timestamp(3.14)  # type: ignore[arg-type]

    def test_nanosecond_resolution(self):
        """Every input type returns a nanosecond-resolution Timestamp.

        pandas 2.x preserves the input's unit, so a tz-aware Timestamp or a
        parsed string could otherwise come back at microsecond resolution and
        silently change scale in ``.to_numpy().astype(int)``.
        """
        cases = [
            1_000_000_000,  # Python int (nanoseconds past epoch)
            pd.Timestamp("2024-01-15 12:00:00"),  # naive Timestamp
            pd.Timestamp("2024-01-15 12:00:00", tz="US/Eastern"),  # tz-aware
            "2024-01-15T12:00:00",  # ISO string
        ]
        for arg in cases:
            with self.subTest(arg=arg):
                self.assertEqual(timestamp(arg).unit, "ns")


class TestSecondsToTimestamp(ut.TestCase):
    """Test the seconds_to_timestamp() function."""

    def test_converts_seconds_series(self):
        """Integer seconds are converted to timezone-aware timestamps."""
        seconds = pd.Series([0, 1_000_000_000, 1_700_000_000])
        result = seconds_to_timestamp(seconds)
        self.assertTrue(isinstance(result.dtype, pd.DatetimeTZDtype))
        # First value is epoch
        self.assertEqual(result.iloc[0].year, 1970)

    def test_preserves_length(self):
        """Output series has the same length as input."""
        seconds = pd.Series([0, 100, 200])
        result = seconds_to_timestamp(seconds)
        self.assertEqual(len(result), 3)
