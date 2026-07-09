"""Tests for p4p ↔ pandas round-trip conversion."""

import unittest as ut

import numpy as np
import p4p  # type: ignore
import p4p.nt  # type: ignore
import pandas as pd

from csml_data import dataframe2p4p, p4p2dataframe
from csml_data.convert.p4p2pandas import INDEX, SEPARATOR, _resolved_types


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

    def test_round_trip_pandas3_string_dtype(self):
        """String columns round-trip under the pandas >= 3.0 string dtype.

        pandas >= 3.0 stores string columns in an Arrow-backed ``str`` dtype
        that ``pa.Table.from_pandas`` emits as ``large_string``. Regression
        test for ``from_arrow_type`` rejecting it with a ValueError.
        """
        try:
            # pandas 2.x: opt in to the pandas-3 string behaviour. On
            # pandas >= 3.0 the option is gone because it is the default.
            pd.set_option("future.infer_string", True)
            self.addCleanup(pd.set_option, "future.infer_string", False)
        except pd.errors.OptionError:
            pass
        nt = p4p.nt.NTScalar("s")
        original = [
            nt.wrap("hello", timestamp=1_000_000_000.0),
            nt.wrap("world", timestamp=2_000_000_000.0),
        ]
        df = p4p2dataframe(original)
        result = dataframe2p4p(df)

        self.assertEqual(len(result), len(original))
        for orig, res in zip(original, result, strict=True):
            self.assertEqual(orig["value"], res["value"])
            self.assertEqual(orig["alarm.message"], res["alarm.message"])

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


class _NTScalarFixtureMixin:
    """Shared NTScalar fixtures with a valueAlarm substructure."""

    LOGGER = "csml_data.convert.p4p2pandas"

    def setUp(self):
        # Resolution (and its warning) is cached per distinct p4p type; the
        # warning assertions below rely on seeing the first resolution.
        _resolved_types.clear()

    @staticmethod
    def _time_spec():
        return ("S", "time_t", [
            ("secondsPastEpoch", "l"),
            ("nanoseconds", "i"),
            ("userTag", "i"),
        ])

    @staticmethod
    def _time_value():
        return {"secondsPastEpoch": 1_000_000_000, "nanoseconds": 0, "userTag": 0}

    @classmethod
    def _value_alarm(cls, hysteresis_code, hysteresis_value):
        spec = ("S", "valueAlarm_t", [
            ("active", "?"),
            ("lowAlarmLimit", "d"),
            ("lowWarningLimit", "d"),
            ("highWarningLimit", "d"),
            ("highAlarmLimit", "d"),
            ("lowAlarmSeverity", "i"),
            ("lowWarningSeverity", "i"),
            ("highWarningSeverity", "i"),
            ("highAlarmSeverity", "i"),
            ("hysteresis", hysteresis_code),
        ])
        value = {
            "active": True,
            "lowAlarmLimit": -10.0, "lowWarningLimit": -5.0,
            "highWarningLimit": 5.0, "highAlarmLimit": 10.0,
            "lowAlarmSeverity": 2, "lowWarningSeverity": 1,
            "highWarningSeverity": 1, "highAlarmSeverity": 2,
            "hysteresis": hysteresis_value,
        }
        return spec, value

    @classmethod
    def _build(cls, hysteresis_code):
        alarm_spec, alarm_value = cls._value_alarm(hysteresis_code, 1)
        nt_type = p4p.Type([
            ("value", "d"),
            ("timeStamp", cls._time_spec()),
            ("valueAlarm", alarm_spec),
        ], id="epics:nt/NTScalar:1.0")
        return p4p.Value(nt_type, {
            "value": 1.5,
            "timeStamp": cls._time_value(),
            "valueAlarm": alarm_value,
        })


class TestNonCompliantMetadata(_NTScalarFixtureMixin, ut.TestCase):
    """Non-compliant metadata substructures are dropped with a warning.

    Real IOCs disagree on the type of valueAlarm.hysteresis: p4p builds it
    as double, while pvData-based IOCs send byte. Schema matching stays
    strict; p4p2dataframe removes the offending metadata from the
    conversion and logs a warning naming it, so the IOC can be reported.

    Metadata is only converted on request, so these tests pass
    ``include_metadata=True``; by default the offending substructures are
    never inspected at all (see TestMetadataDefault).
    """

    def test_byte_hysteresis_drops_value_alarm(self):
        """A byte hysteresis on a double PV drops valueAlarm and warns."""
        with self.assertLogs(self.LOGGER, level="WARNING") as logs:
            df = p4p2dataframe([self._build("b")], include_metadata=True)
        self.assertEqual(len(logs.output), 1)
        self.assertIn("valueAlarm", logs.output[0])
        # the offending metadata is gone, the primary data is intact
        self.assertFalse([c for c in df.columns if c.startswith("valueAlarm")])
        self.assertEqual(df["value"].iloc[0], 1.5)
        self.assertEqual(df.index.name, INDEX)

    def test_compliant_value_alarm_is_kept(self):
        """A compliant double hysteresis converts without warnings."""
        with self.assertNoLogs(self.LOGGER, level="WARNING"):
            df = p4p2dataframe([self._build("d")], include_metadata=True)
        self.assertIn("valueAlarm.hysteresis", df.columns)
        self.assertEqual(df["valueAlarm.hysteresis"].iloc[0], 1.0)

    def test_mixed_numeric_control_drops_control(self):
        """Float control limits on a double PV drop control and warn."""
        nt_type = p4p.Type([
            ("value", "d"),
            ("timeStamp", self._time_spec()),
            ("control", ("S", "control_t", [
                ("limitLow", "f"),
                ("limitHigh", "f"),
                ("minStep", "d"),
            ])),
        ], id="epics:nt/NTScalar:1.0")
        value = p4p.Value(nt_type, {
            "value": 1.5,
            "timeStamp": self._time_value(),
            "control": {"limitLow": 0.0, "limitHigh": 10.0, "minStep": 0.0},
        })
        with self.assertLogs(self.LOGGER, level="WARNING") as logs:
            df = p4p2dataframe([value], include_metadata=True)
        self.assertIn("control", logs.output[0])
        self.assertFalse([c for c in df.columns if c.startswith("control")])
        self.assertEqual(df["value"].iloc[0], 1.5)

    def test_two_noncompliant_fields_drop_both(self):
        """Two broken metadata substructures are both dropped."""
        alarm_spec, alarm_value = self._value_alarm("b", 1)
        nt_type = p4p.Type([
            ("value", "d"),
            ("timeStamp", self._time_spec()),
            ("control", ("S", "control_t", [
                ("limitLow", "f"),
                ("limitHigh", "f"),
                ("minStep", "d"),
            ])),
            ("valueAlarm", alarm_spec),
        ], id="epics:nt/NTScalar:1.0")
        value = p4p.Value(nt_type, {
            "value": 1.5,
            "timeStamp": self._time_value(),
            "control": {"limitLow": 0.0, "limitHigh": 10.0, "minStep": 0.0},
            "valueAlarm": alarm_value,
        })
        with self.assertLogs(self.LOGGER, level="WARNING") as logs:
            df = p4p2dataframe([value], include_metadata=True)
        self.assertIn("control", logs.output[0])
        self.assertIn("valueAlarm", logs.output[0])
        self.assertEqual(
            [c for c in df.columns if SEPARATOR not in c], ["value"]
        )

    def test_unsalvageable_structure_raises(self):
        """A structure that matches nothing even after drops raises ValueError."""
        nt_type = p4p.Type([("foo", "i"), ("bar", "s")], id="epics:nt/NTScalar:1.0")
        value = p4p.Value(nt_type, {"foo": 1, "bar": "x"})
        with self.assertRaisesRegex(ValueError, "no removal of metadata fields"):
            p4p2dataframe([value])
        # the failure is cached and raised again on repeated calls
        with self.assertRaisesRegex(ValueError, "no removal of metadata fields"):
            p4p2dataframe([value])

    def test_repeated_conversion_warns_once(self):
        """Resolution is cached per type: repeated calls drop without re-warning.

        Online applications convert the same structure once per monitor
        update; the drop-search must not re-run (nor the warning repeat)
        on every call.
        """
        with self.assertLogs(self.LOGGER, level="WARNING") as logs:
            p4p2dataframe([self._build("b")], include_metadata=True)
        self.assertEqual(len(logs.output), 1)
        with self.assertNoLogs(self.LOGGER, level="WARNING"):
            df = p4p2dataframe([self._build("b")], include_metadata=True)
        self.assertFalse([c for c in df.columns if c.startswith("valueAlarm")])
        self.assertEqual(df["value"].iloc[0], 1.5)


class TestMetadataDefault(_NTScalarFixtureMixin, ut.TestCase):
    """Static metadata is excluded from the conversion by default.

    Channel metadata (descriptor, display, control, valueAlarm) does not
    change per measurement, so there is no point extracting the same
    metadata for each one; it is only converted with include_metadata=True.
    """

    def test_default_excludes_metadata_columns(self):
        """Compliant valueAlarm is not extracted without include_metadata."""
        df = p4p2dataframe([self._build("d")])
        self.assertFalse([c for c in df.columns if c.startswith("valueAlarm")])
        self.assertEqual(df["value"].iloc[0], 1.5)
        self.assertEqual(df.index.name, INDEX)

    def test_default_skips_noncompliant_metadata_silently(self):
        """Non-compliant valueAlarm is never inspected without include_metadata.

        The offending substructure is excluded up front, so the conversion
        succeeds without the drop-search and without a warning.
        """
        with self.assertNoLogs(self.LOGGER, level="WARNING"):
            df = p4p2dataframe([self._build("b")])
        self.assertFalse([c for c in df.columns if c.startswith("valueAlarm")])
        self.assertEqual(df["value"].iloc[0], 1.5)

    def test_alarm_and_timestamp_are_kept(self):
        """Per-measurement fields (value, alarm, timeStamp) always convert."""
        nt = p4p.nt.NTScalar("d", valueAlarm=True, display=True, control=True)
        value = nt.wrap(1.5, timestamp=1_000_000_000.0)
        df = p4p2dataframe([value])
        self.assertIn("value", df.columns)
        self.assertTrue([c for c in df.columns if c.startswith("alarm.")])
        self.assertEqual(df.index.name, INDEX)
        for metadata in ("descriptor", "display", "control", "valueAlarm"):
            self.assertFalse([c for c in df.columns if c.startswith(metadata)])

    def test_delta_update_keeps_unmarked_fields(self):
        """A monitor delta update must not lose unmarked per-measurement data.

        Regression test for FR1.8.

        The metadata-pruning rebuild copies the surviving fields into a new
        p4p.Value; copied as sub-Value objects, only *changed-marked* fields
        survive, so a delta update marking just ``value`` silently zeroed
        alarm and timeStamp (the index collapsed to the epoch). Fields are
        materialized as plain dicts instead, which carries the full merged
        state regardless of the change mask.
        """
        nt = p4p.nt.NTScalar("d", valueAlarm=True)
        value = nt.wrap(1.5, timestamp=1_234_567_890.0)
        value["alarm.severity"] = 2
        value["alarm.message"] = "HIGH"
        value.unmark()
        value.mark("value")
        df = p4p2dataframe([value])
        self.assertEqual(df["alarm.severity"].iloc[0], 2)
        self.assertEqual(df["alarm.message"].iloc[0], "HIGH")
        self.assertEqual(df.index[0].value, 1_234_567_890 * 10**9)

    def test_delta_update_keeps_unmarked_fields_with_metadata(self):
        """The non-compliant drop rebuild preserves unmarked fields too (FR1.8)."""
        value = self._build("b")
        value.unmark()
        value.mark("value")
        with self.assertLogs(self.LOGGER, level="WARNING"):
            df = p4p2dataframe([value], include_metadata=True)
        self.assertEqual(df["value"].iloc[0], 1.5)
        self.assertEqual(
            df.index[0].value, self._time_value()["secondsPastEpoch"] * 10**9
        )

    def test_include_metadata_keeps_display_and_control(self):
        """include_metadata=True extracts the metadata substructures.

        form=True is needed for p4p to build the full display_t (with
        precision and form); without it the display substructure does not
        match the schema and is dropped as non-compliant.
        """
        nt = p4p.nt.NTScalar(
            "d", valueAlarm=True, display=True, control=True, form=True
        )
        value = nt.wrap(1.5, timestamp=1_000_000_000.0)
        # nt.wrap leaves the form choices empty; a real IOC populates them
        value["display.form.choices"] = ["Default", "String"]
        df = p4p2dataframe([value], include_metadata=True)
        self.assertIn("display.units", df.columns)
        self.assertIn("control.limitHigh", df.columns)
        self.assertIn("valueAlarm.hysteresis", df.columns)
