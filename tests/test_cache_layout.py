"""Tests for the canonical on-disk cache layout encoders."""

import unittest as ut

import pandas as pd

from csml_data import timestamp
from csml_data.cache_layout import (
    file2pv,
    interval2str,
    period2str,
    pv2file,
    str2interval,
    str2period,
    str2timestamp,
    timestamp2str,
)


class TestTimestampString(ut.TestCase):
    """timestamp2str / str2timestamp round-trip via ns-since-epoch."""

    def test_round_trip(self):
        t = timestamp("2024-09-24T12:34:56")
        self.assertEqual(str2timestamp(timestamp2str(t)), t)

    def test_encodes_nanoseconds(self):
        self.assertEqual(timestamp2str(timestamp(0)), "0")
        self.assertEqual(timestamp2str(timestamp(1_000_000_000)), "1000000000")


class TestIntervalString(ut.TestCase):
    """interval2str / str2interval use ISO 8601 basic UTC with a double dash."""

    def test_exact_format(self):
        begin = timestamp("2024-09-24T00:00:00Z")
        end = timestamp("2025-03-25T00:00:00Z")
        self.assertEqual(
            interval2str(begin, end), "20240924T000000Z--20250325T000000Z"
        )

    def test_round_trip_second_precision(self):
        begin = timestamp("2024-09-24T01:02:03Z")
        end = timestamp("2025-03-25T04:05:06Z")
        decoded_begin, decoded_end = str2interval(interval2str(begin, end))
        self.assertEqual(decoded_begin, begin)
        self.assertEqual(decoded_end, end)

    def test_rejects_operator_name(self):
        """A non-interval directory name (e.g. an operator) raises ValueError."""
        with self.assertRaises(ValueError):
            str2interval("raw")

    def test_rejects_legacy_ns_pair(self):
        """The old ``<ns>-<ns>`` format is no longer a valid interval name."""
        with self.assertRaises(ValueError):
            str2interval("1727136000000000000-1742860800000000000")


class TestPeriodString(ut.TestCase):
    """period2str / str2period round-trip via integer seconds."""

    def test_round_trip(self):
        period = pd.Timedelta("10min")
        self.assertEqual(str2period(period2str(period)), period)

    def test_encodes_seconds(self):
        self.assertEqual(period2str(pd.Timedelta("10min")), "600")


class TestPVFile(ut.TestCase):
    """pv2file / file2pv round-trip EPICS PV names."""

    def test_round_trip(self):
        pv = "LEBT-010:PBI-BCM-001:CHARGE"
        self.assertEqual(file2pv(pv2file(pv)), pv)

    def test_encoding(self):
        self.assertEqual(
            pv2file("LEBT-010:PBI-BCM-001:CHARGE"),
            "LEBT_010__PBI_BCM_001__CHARGE.feather",
        )


if __name__ == "__main__":
    ut.main()
