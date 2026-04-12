"""Tests for p4p ↔ pandas round-trip conversion."""

import unittest as ut

import numpy as np
import p4p  # type: ignore
import p4p.nt  # type: ignore
import pandas as pd

from csml_data import dataframe2p4p, p4p2dataframe
from csml_data.convert.p4p2pandas import INDEX, SEPARATOR


class TestP4p2Dataframe(ut.TestCase):
    """Test p4p2dataframe conversion."""

    def test_ntscalar_double(self):
        """NTScalar[Double] values produce a DataFrame with expected columns."""
        nt = p4p.nt.NTScalar("d")
        values = [
            nt.wrap(1.5, timestamp=1_000_000_000.0),
            nt.wrap(2.7, timestamp=2_000_000_000.0),
        ]
        df = p4p2dataframe(values)

        # Index should be the timestamp
        self.assertEqual(df.index.name, INDEX)
        self.assertTrue(isinstance(df.index.dtype, pd.DatetimeTZDtype))

        # Should have a 'value' column with the scalar data
        self.assertIn("value", df.columns)
        np.testing.assert_allclose(df["value"].values, [1.5, 2.7])

    def test_ntscalar_int(self):
        """NTScalar[Int] values round-trip correctly."""
        nt = p4p.nt.NTScalar("i")
        values = [
            nt.wrap(42, timestamp=1_000_000_000.0),
            nt.wrap(-7, timestamp=2_000_000_000.0),
        ]
        df = p4p2dataframe(values)
        self.assertIn("value", df.columns)
        np.testing.assert_array_equal(df["value"].values, [42, -7])

    def test_ntscalar_string(self):
        """NTScalar[String] values produce string column."""
        nt = p4p.nt.NTScalar("s")
        values = [
            nt.wrap("hello", timestamp=1_000_000_000.0),
            nt.wrap("world", timestamp=2_000_000_000.0),
        ]
        df = p4p2dataframe(values)
        self.assertIn("value", df.columns)
        self.assertEqual(list(df["value"]), ["hello", "world"])

    def test_ntenum(self):
        """NTEnum values are converted to pandas Categorical."""
        nt_type = p4p.nt.NTEnum.buildType()
        choices = ["Off", "On", "Error"]
        values = [
            p4p.Value(nt_type, {
                "value": {"index": 0, "choices": choices},
                "timeStamp": {
                    "secondsPastEpoch": 1_000_000_000,
                    "nanoseconds": 0, "userTag": 0,
                },
            }),
            p4p.Value(nt_type, {
                "value": {"index": 1, "choices": choices},
                "timeStamp": {
                    "secondsPastEpoch": 2_000_000_000,
                    "nanoseconds": 0, "userTag": 0,
                },
            }),
        ]
        df = p4p2dataframe(values)
        # Enum should be converted to Categorical
        cat_cols = [
            c for c in df.columns
            if isinstance(df[c].dtype, pd.CategoricalDtype)
        ]
        self.assertTrue(len(cat_cols) > 0, "Expected at least one Categorical column")

    def test_timestamp_index_is_monotonic(self):
        """Timestamps should preserve ordering."""
        nt = p4p.nt.NTScalar("d")
        values = [
            nt.wrap(1.0, timestamp=1_000_000_000.0),
            nt.wrap(2.0, timestamp=2_000_000_000.0),
            nt.wrap(3.0, timestamp=3_000_000_000.0),
        ]
        df = p4p2dataframe(values)
        self.assertTrue(df.index.is_monotonic_increasing)

    def test_flattened_columns_use_dot_separator(self):
        """Nested struct fields should be flattened with dot separator."""
        nt = p4p.nt.NTScalar("d")
        values = [nt.wrap(1.0, timestamp=1_000_000_000.0)]
        df = p4p2dataframe(values)
        # Alarm fields should be flattened like alarm.severity, alarm.status, etc.
        alarm_cols = [c for c in df.columns if c.startswith("alarm" + SEPARATOR)]
        self.assertTrue(len(alarm_cols) > 0, "Expected flattened alarm columns")

    def test_empty_list_raises(self):
        """Empty input list should raise ValueError."""
        with self.assertRaises(ValueError):
            p4p2dataframe([])


class TestDataframe2P4p(ut.TestCase):
    """Test dataframe2p4p conversion."""

    def test_round_trip_ntscalar_double(self):
        """NTScalar[Double] round-trips through DataFrame and back."""
        nt = p4p.nt.NTScalar("d")
        original = [
            nt.wrap(1.5, timestamp=1_000_000_000.0),
            nt.wrap(2.7, timestamp=2_000_000_000.0),
        ]
        df = p4p2dataframe(original)
        result = dataframe2p4p(df)

        self.assertEqual(len(result), len(original))
        for orig, res in zip(original, result, strict=True):
            self.assertAlmostEqual(orig["value"], res["value"], places=5)

    def test_round_trip_ntscalar_int(self):
        """NTScalar[Int] round-trips through DataFrame and back."""
        nt = p4p.nt.NTScalar("i")
        original = [
            nt.wrap(42, timestamp=1_000_000_000.0),
            nt.wrap(-7, timestamp=2_000_000_000.0),
        ]
        df = p4p2dataframe(original)
        result = dataframe2p4p(df)

        self.assertEqual(len(result), len(original))
        for orig, res in zip(original, result, strict=True):
            self.assertEqual(orig["value"], res["value"])

    def test_round_trip_ntenum(self):
        """NTEnum round-trips through DataFrame and back."""
        nt_type = p4p.nt.NTEnum.buildType()
        choices = ["Off", "On", "Error"]
        original = [
            p4p.Value(nt_type, {
                "value": {"index": 0, "choices": choices},
                "timeStamp": {
                    "secondsPastEpoch": 1_000_000_000,
                    "nanoseconds": 0, "userTag": 0,
                },
            }),
            p4p.Value(nt_type, {
                "value": {"index": 1, "choices": choices},
                "timeStamp": {
                    "secondsPastEpoch": 2_000_000_000,
                    "nanoseconds": 0, "userTag": 0,
                },
            }),
        ]
        df = p4p2dataframe(original)
        result = dataframe2p4p(df)

        self.assertEqual(len(result), len(original))
        for orig, res in zip(original, result, strict=True):
            self.assertEqual(
                orig["value.index"], res["value.index"],
            )

    def test_round_trip_preserves_timestamps(self):
        """Timestamps survive the round-trip."""
        nt = p4p.nt.NTScalar("d")
        original = [
            nt.wrap(1.0, timestamp=1_000_000_000.0),
            nt.wrap(2.0, timestamp=2_000_000_000.5),
        ]
        df = p4p2dataframe(original)
        result = dataframe2p4p(df)

        for orig, res in zip(original, result, strict=True):
            self.assertEqual(
                orig["timeStamp.secondsPastEpoch"],
                res["timeStamp.secondsPastEpoch"],
            )

    def test_round_trip_preserves_alarm(self):
        """Alarm fields survive the round-trip."""
        nt = p4p.nt.NTScalar("d")
        original = [nt.wrap(1.0, timestamp=1_000_000_000.0)]
        df = p4p2dataframe(original)
        result = dataframe2p4p(df)

        self.assertEqual(
            original[0]["alarm.severity"],
            result[0]["alarm.severity"],
        )
        self.assertEqual(
            original[0]["alarm.status"],
            result[0]["alarm.status"],
        )

    def test_wrong_index_raises(self):
        """DataFrame without the expected index name should raise ValueError."""
        df = pd.DataFrame({"value": [1, 2]}, index=pd.Index([0, 1], name="wrong"))
        with self.assertRaises(ValueError):
            dataframe2p4p(df)


class TestHelpers(ut.TestCase):
    """Test helper functions in p4p2pandas module."""

    def test_flat_unflat_type_round_trip(self):
        """Flattening then unflattening a struct type preserves field names."""
        import pyarrow as pa

        from csml_data.convert.p4p2pandas import _flat_type, _unflat_type

        inner = pa.struct([
            pa.field("x", pa.float64()),
            pa.field("y", pa.int32()),
        ])
        outer = pa.struct([
            pa.field("top", pa.float64()),
            pa.field("nested", inner),
        ])

        flat = _flat_type(outer)
        # Flat type should have no nested structs
        for field in flat:
            self.assertNotIsInstance(field.type, pa.StructType)

        unflat = _unflat_type(flat)
        # Should recover the nested structure
        self.assertEqual(len(unflat), 2)
        field_names = [f.name for f in unflat]
        self.assertIn("top", field_names)
        self.assertIn("nested", field_names)

    def test_flat_unflat_value_round_trip(self):
        """Flattening then unflattening values preserves data."""
        import pyarrow as pa

        from csml_data.convert.p4p2pandas import _flat_value, _unflat_value

        inner = pa.struct([
            pa.field("a", pa.int32()),
            pa.field("b", pa.float64()),
        ])
        outer = pa.struct([
            pa.field("x", pa.int32()),
            pa.field("sub", inner),
        ])
        scalar = pa.scalar({"x": 1, "sub": {"a": 2, "b": 3.0}}, outer)

        flat = _flat_value(scalar)
        self.assertIn("sub.a", flat)
        self.assertIn("sub.b", flat)

        unflat = _unflat_value(flat)
        self.assertEqual(unflat["x"].as_py(), 1)
        self.assertEqual(unflat["sub"]["a"].as_py(), 2)
        self.assertAlmostEqual(unflat["sub"]["b"].as_py(), 3.0)
