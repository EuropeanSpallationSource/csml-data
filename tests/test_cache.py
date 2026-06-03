"""Tests for the time-windowed on-disk cache (get_cached_data)."""

import tempfile
import unittest as ut
from pathlib import Path
from unittest import mock

import pandas as pd

from csml_data import timestamp
from csml_data.archive import _cache
from csml_data.cache_layout import interval2str, pv2file


def _raw_frame(timestamps, values):
    """Build a get_archived_data-shaped frame indexed by timeStamp.value."""
    index = pd.DatetimeIndex(timestamps, tz="UTC", name="timeStamp.value")
    return pd.DataFrame({"value": values, "timeStamp.userTag": 0}, index=index)


class TestGetCachedData(ut.TestCase):
    """Exercise the cache lookup, slicing, and operator dispatch paths."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.pv = "LEBT-010:PBI-BCM-001:CHARGE"

    def tearDown(self):
        self._tmp.cleanup()

    def test_root_unset_raises(self):
        """No root argument and no CSML_CACHE_PATH raises a clear error."""
        with mock.patch.object(_cache, "CACHE_PATH", None), self.assertRaises(
            ValueError
        ):
            _cache.get_cached_data(self.pv, 0, 1_000_000_000)

    def test_fetch_and_save_then_exact_match(self):
        """A fresh fetch is persisted; a repeat hits the exact-match cache."""
        frame = _raw_frame(
            ["2024-01-01 00:00:00", "2024-01-01 01:00:00"], [1.0, 2.0]
        )
        with mock.patch.object(
            _cache, "get_archived_data", return_value=frame
        ) as fetch:
            begin, end = 0, 3_600_000_000_000
            first = _cache.get_cached_data(
                self.pv, begin, end, root=self.root
            )
            self.assertEqual(fetch.call_count, 1)
            # File landed at the ISO-format interval directory.
            interval = interval2str(timestamp(begin), timestamp(end))
            expected = self.root / interval / "raw" / pv2file(self.pv)
            self.assertTrue(expected.exists())

            second = _cache.get_cached_data(
                self.pv, begin, end, root=self.root
            )
            # No second fetch; served from the exact-match cache.
            self.assertEqual(fetch.call_count, 1)
            pd.testing.assert_frame_equal(first, second)

    def test_force_fetch_bypasses_cache(self):
        """force_fetch re-hits the Archiver even with a cached file present."""
        frame = _raw_frame(["2024-01-01 00:00:00"], [1.0])
        with mock.patch.object(
            _cache, "get_archived_data", return_value=frame
        ) as fetch:
            begin, end = 0, 3_600_000_000_000
            _cache.get_cached_data(self.pv, begin, end, root=self.root)
            _cache.get_cached_data(
                self.pv, begin, end, force_fetch=True, root=self.root
            )
            self.assertEqual(fetch.call_count, 2)

    def test_covering_cache_slice_includes_one_before_begin(self):
        """A sub-window is served from a covering cache, sliced one-before-begin."""
        # Cache a wide window 00:00..05:00 with hourly samples.
        wide = _raw_frame(
            [
                "2024-01-01 00:00:00",
                "2024-01-01 01:00:00",
                "2024-01-01 02:00:00",
                "2024-01-01 03:00:00",
                "2024-01-01 04:00:00",
                "2024-01-01 05:00:00",
            ],
            [0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
        )
        wide_begin = timestamp("2024-01-01T00:00:00Z")
        wide_end = timestamp("2024-01-01T05:00:00Z")
        with mock.patch.object(
            _cache, "get_archived_data", return_value=wide
        ) as fetch:
            _cache.get_cached_data(
                self.pv, wide_begin, wide_end, root=self.root
            )
            self.assertEqual(fetch.call_count, 1)

            # Request a strict sub-window 02:30..03:30; no new fetch.
            sub_begin = timestamp("2024-01-01T02:30:00Z")
            sub_end = timestamp("2024-01-01T03:30:00Z")
            result = _cache.get_cached_data(
                self.pv, sub_begin, sub_end, root=self.root
            )
            self.assertEqual(fetch.call_count, 1)

            # The slice includes the last row strictly before begin (02:00).
            self.assertEqual(result.index[0], timestamp("2024-01-01T02:00:00Z"))
            self.assertLessEqual(result.index[-1], sub_end)
            # The covering slice must not be re-saved as its own directory.
            sub_interval = interval2str(sub_begin, sub_end)
            self.assertFalse((self.root / sub_interval).exists())

    def test_aggregate_operator_passes_window(self):
        """aggregate_<seconds> fetches raw then calls aggregate with begin/end."""
        raw = _raw_frame(
            ["2024-01-01 00:00:00", "2024-01-01 00:30:00", "2024-01-01 01:30:00"],
            [1.0, 2.0, 3.0],
        )
        begin = timestamp("2024-01-01T00:00:00Z")
        end = timestamp("2024-01-01T02:00:00Z")
        sentinel = raw.iloc[:0]  # any frame; we only assert the call args
        with mock.patch.object(
            _cache, "get_archived_data", return_value=raw
        ), mock.patch.object(_cache, "aggregate", return_value=sentinel) as agg:
            _cache.get_cached_data(
                self.pv, begin, end, operator="aggregate_600", root=self.root
            )
            self.assertEqual(agg.call_count, 1)
            _, kwargs = agg.call_args
            self.assertEqual(kwargs["begin"], begin)
            self.assertEqual(kwargs["end"], end)
            self.assertEqual(agg.call_args[0][1], pd.Timedelta("600s"))


if __name__ == "__main__":
    ut.main()
