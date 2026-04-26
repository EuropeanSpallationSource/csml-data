"""Tests for the archive module: decoding, ArchiveChunk, and get_archived_data."""

import unittest as ut
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

from csml_data.archive import _EPICSEvent_pb2
from csml_data.archive._client import normalize_archiver_response, to_iso
from csml_data.archive._decoder import (
    _CARRIAGE_RETURN,
    _ESCAPE,
    _NEW_LINE,
    ArchiveChunk,
    _decode_raw_response,
    _unescape_protobuf,
)


def _escape_protobuf(b: bytes) -> bytes:
    """Apply archiver escape sequences (reverse of _unescape_protobuf)."""
    b = b.replace(_ESCAPE, _ESCAPE + b"\x01")
    b = b.replace(_NEW_LINE, _ESCAPE + b"\x02")
    b = b.replace(_CARRIAGE_RETURN, _ESCAPE + b"\x03")
    return b


def _build_raw_response(payload_type, year, pvname, events, headers=None):
    """Build a synthetic archiver raw response from protobuf messages.

    Args:
        payload_type: Integer from PayloadType enum (e.g. 6 for SCALAR_DOUBLE).
        year: Year for the PayloadInfo header.
        pvname: PV name string.
        events: List of serialised protobuf event bytes.
        headers: Optional dict of metadata headers.

    Returns:
        Raw bytes mimicking an Archiver Appliance getData.raw response.
    """
    pi = _EPICSEvent_pb2.PayloadInfo()
    pi.type = payload_type
    pi.pvname = pvname
    pi.year = year
    if headers:
        for k, v in headers.items():
            pi.headers[k] = v

    parts = [_escape_protobuf(pi.SerializeToString())]
    for ev_bytes in events:
        parts.append(_escape_protobuf(ev_bytes))
    return b"\n".join(parts)


class TestUnescapeProtobuf(ut.TestCase):
    """Test the archiver escape/unescape logic."""

    def test_no_escapes(self):
        """Plain bytes pass through unchanged."""
        data = b"hello world"
        self.assertEqual(_unescape_protobuf(data), data)

    def test_unescape_newline(self):
        """Escaped newline (0x1b 0x02) is restored to 0x0a."""
        data = b"before" + _ESCAPE + b"\x02" + b"after"
        self.assertEqual(_unescape_protobuf(data), b"before\nafter")

    def test_unescape_carriage_return(self):
        """Escaped CR (0x1b 0x03) is restored to 0x0d."""
        data = b"before" + _ESCAPE + b"\x03" + b"after"
        self.assertEqual(_unescape_protobuf(data), b"before\rafter")

    def test_unescape_escape(self):
        """Escaped escape (0x1b 0x01) is restored to 0x1b."""
        data = b"before" + _ESCAPE + b"\x01" + b"after"
        self.assertEqual(_unescape_protobuf(data), b"before\x1bafter")

    def test_round_trip(self):
        """Escaping then unescaping recovers the original bytes."""
        original = b"\x1b\x0a\x0d mixed \x1b\x0a content"
        self.assertEqual(_unescape_protobuf(_escape_protobuf(original)), original)


class TestDecodeRawResponse(ut.TestCase):
    """Test _decode_raw_response with synthetic protobuf data."""

    def _make_scalar_double_events(self, values):
        """Create serialised ScalarDouble events."""
        events = []
        for i, val in enumerate(values):
            ev = _EPICSEvent_pb2.ScalarDouble()
            ev.secondsintoyear = (i + 1) * 100
            ev.nano = 0
            ev.val = val
            events.append(ev.SerializeToString())
        return events

    def test_single_chunk(self):
        """A single chunk with two events decodes correctly."""
        events = self._make_scalar_double_events([3.14, 2.71])
        raw = _build_raw_response(6, 2024, "TEST:PV", events, {"EGU": "mm"})

        chunks = _decode_raw_response(raw)
        self.assertEqual(len(chunks), 1)
        chunk = chunks[0]
        self.assertEqual(chunk.name, "ScalarDouble")
        np.testing.assert_allclose(chunk.data["value"].tolist(), [3.14, 2.71])

    def test_multiple_chunks(self):
        """Two year partitions produce two chunks."""
        events_2024 = self._make_scalar_double_events([1.0])
        events_2025 = self._make_scalar_double_events([2.0])
        raw_2024 = _build_raw_response(6, 2024, "TEST:PV", events_2024)
        raw_2025 = _build_raw_response(6, 2025, "TEST:PV", events_2025)
        raw = raw_2024 + b"\n\n" + raw_2025

        chunks = _decode_raw_response(raw)
        self.assertEqual(len(chunks), 2)

    def test_empty_response(self):
        """Empty bytes produce no chunks."""
        chunks = _decode_raw_response(b"")
        self.assertEqual(len(chunks), 0)

    def test_include_metadata(self):
        """With include_metadata=True, display columns are added."""
        events = self._make_scalar_double_events([1.0])
        headers = {"EGU": "V", "PREC": "3", "LOPR": "0", "HOPR": "10"}
        raw = _build_raw_response(6, 2024, "TEST:PV", events, headers)

        chunks = _decode_raw_response(raw, include_metadata=True)
        chunk = chunks[0]
        self.assertIn("display.units", chunk.data.columns)
        self.assertEqual(chunk.data["display.units"].iloc[0], "V")


class TestArchiveChunk(ut.TestCase):
    """Test ArchiveChunk properties and methods."""

    def _make_chunk(self, values=(1.0, 2.0), headers=None):
        """Helper to create an ArchiveChunk from synthetic data."""
        events = []
        for i, val in enumerate(values):
            ev = _EPICSEvent_pb2.ScalarDouble()
            ev.secondsintoyear = (i + 1) * 3600
            ev.nano = 0
            ev.val = val
            events.append(ev.SerializeToString())
        raw = _build_raw_response(6, 2024, "TEST:PV", events, headers or {})
        chunks = _decode_raw_response(raw)
        return chunks[0]

    def test_timestamp_index(self):
        """Data should be indexed by timeStamp.value."""
        chunk = self._make_chunk()
        self.assertEqual(chunk.data.index.name, "timeStamp.value")
        self.assertTrue(isinstance(chunk.data.index.dtype, pd.DatetimeTZDtype))

    def test_alarm_columns(self):
        """Alarm columns should be present."""
        chunk = self._make_chunk()
        self.assertIn("alarm.severity", chunk.data.columns)
        self.assertIn("alarm.status", chunk.data.columns)
        self.assertIn("alarm.message", chunk.data.columns)

    def test_scalar_type(self):
        """ScalarDouble chunks should have float64 scalar type."""
        chunk = self._make_chunk()
        self.assertEqual(chunk.scalar_type, np.float64)

    def test_static_metadata(self):
        """Static metadata from headers is accessible."""
        chunk = self._make_chunk(headers={"EGU": "mA", "PREC": "2"})
        self.assertEqual(chunk.static_metadata["EGU"], "mA")
        self.assertEqual(chunk.static_metadata["PREC"], 2)

    def test_display_metadata(self):
        """Display metadata maps EPICS fields to p4p column names."""
        chunk = self._make_chunk(
            headers={"EGU": "V", "PREC": "3", "LOPR": "0", "HOPR": "100"}
        )
        display = chunk.display_metadata
        self.assertEqual(display["display.units"], "V")
        self.assertEqual(display["display.precision"], np.int32(3))
        self.assertAlmostEqual(float(display["display.limitHigh"]), 100.0)

    def test_control_metadata(self):
        """Control metadata maps DRVL/DRVH to p4p column names."""
        chunk = self._make_chunk(headers={"DRVL": "-10", "DRVH": "10"})
        control = chunk.control_metadata
        self.assertAlmostEqual(float(control["control.limitLow"]), -10.0)
        self.assertAlmostEqual(float(control["control.limitHigh"]), 10.0)

    def test_alarm_metadata(self):
        """Alarm metadata maps LOLO/LOW/HIGH/HIHI to p4p column names."""
        chunk = self._make_chunk(
            headers={"LOLO": "-100", "LOW": "-10", "HIGH": "10", "HIHI": "100"}
        )
        alarm = chunk.alarm_metadata
        self.assertAlmostEqual(float(alarm["valueAlarm.lowAlarmLimit"]), -100.0)
        self.assertAlmostEqual(float(alarm["valueAlarm.highAlarmLimit"]), 100.0)

    def test_no_metadata_returns_empty(self):
        """Without metadata headers, display/control/alarm return empty dicts."""
        chunk = self._make_chunk(headers={})
        self.assertEqual(chunk.display_metadata, {})
        self.assertEqual(chunk.control_metadata, {})
        self.assertEqual(chunk.alarm_metadata, {})

    def test_apply_normative_metadata(self):
        """apply_normative_metadata adds columns to data in-place."""
        chunk = self._make_chunk(
            headers={"EGU": "mm", "PREC": "1", "LOPR": "0", "HOPR": "50"}
        )
        cols_before = set(chunk.data.columns)
        chunk.apply_normative_metadata()
        cols_after = set(chunk.data.columns)
        self.assertTrue(cols_after > cols_before)
        self.assertIn("display.units", chunk.data.columns)

    def test_not_implemented_types(self):
        """VectorEnum and ScalarShort should raise NotImplementedError."""
        empty = pd.Series(dtype=object)
        with self.assertRaises(NotImplementedError):
            ArchiveChunk(
                pd.DataFrame(), empty, None, "VectorEnum", np.int32,
            )
        with self.assertRaises(NotImplementedError):
            ArchiveChunk(
                pd.DataFrame(), empty, None, "ScalarShort", np.int16,
            )


class TestGetArchivedData(ut.TestCase):
    """Test get_archived_data with mocked network calls."""

    def _make_raw_bytes(self):
        """Create synthetic raw archiver response bytes."""
        ev1 = _EPICSEvent_pb2.ScalarDouble(secondsintoyear=3600, val=42.0)
        ev2 = _EPICSEvent_pb2.ScalarDouble(secondsintoyear=7200, val=43.0)
        return _build_raw_response(
            6, 2024, "TEST:PV",
            [ev1.SerializeToString(), ev2.SerializeToString()],
            {"EGU": "mm"},
        )

    @patch("csml_data.archive._decoder.archive_env")
    def test_returns_dataframe(self, mock_archive_env):
        """get_archived_data returns a DataFrame with value column."""
        from csml_data import get_archived_data

        mock_archiver = MagicMock()
        mock_archiver.get_data_raw.return_value = self._make_raw_bytes()
        mock_archive_env.get_archiver.return_value = mock_archiver

        df = get_archived_data(
            "TEST:PV", "2024-01-01T00:00:00Z", "2024-01-01T03:00:00Z",
            host="fake-host",
        )

        self.assertIsInstance(df, pd.DataFrame)
        self.assertIn("value", df.columns)
        self.assertEqual(len(df), 2)
        np.testing.assert_allclose(df["value"].tolist(), [42.0, 43.0])

    @patch("csml_data.archive._decoder.archive_env")
    def test_empty_response_returns_empty_df(self, mock_archive_env):
        """Empty archiver response returns empty DataFrame."""
        from csml_data import get_archived_data

        mock_archiver = MagicMock()
        mock_archiver.get_data_raw.return_value = b""
        mock_archive_env.get_archiver.return_value = mock_archiver

        df = get_archived_data(
            "TEST:PV", "2024-01-01T00:00:00Z", "2024-01-01T03:00:00Z",
            host="fake-host",
        )

        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 0)

    @patch("csml_data.archive._decoder.archive_env")
    def test_include_metadata(self, mock_archive_env):
        """include_metadata=True adds display columns."""
        from csml_data import get_archived_data

        ev = _EPICSEvent_pb2.ScalarDouble(secondsintoyear=3600, val=1.0)
        raw = _build_raw_response(
            6, 2024, "TEST:PV", [ev.SerializeToString()],
            {"EGU": "V", "PREC": "2", "LOPR": "0", "HOPR": "10"},
        )
        mock_archiver = MagicMock()
        mock_archiver.get_data_raw.return_value = raw
        mock_archive_env.get_archiver.return_value = mock_archiver

        df = get_archived_data(
            "TEST:PV", "2024-01-01T00:00:00Z", "2024-01-01T02:00:00Z",
            include_metadata=True, host="fake-host",
        )

        self.assertIn("display.units", df.columns)
        self.assertEqual(df["display.units"].iloc[0], "V")

    @patch("csml_data.archive._decoder.archive_env")
    def test_operator_wraps_pv_name(self, mock_archive_env):
        """operator='mean_3600' wraps the PV as 'mean_3600(TEST:PV)' in the request."""
        from csml_data import get_archived_data

        mock_archiver = MagicMock()
        mock_archiver.get_data_raw.return_value = b""
        mock_archive_env.get_archiver.return_value = mock_archiver

        get_archived_data(
            "TEST:PV", "2024-01-01T00:00:00Z", "2024-01-01T03:00:00Z",
            operator="mean_3600", host="fake-host",
        )

        args, _ = mock_archiver.get_data_raw.call_args
        self.assertEqual(args[0], "mean_3600(TEST:PV)")

    @patch("csml_data.archive._decoder.archive_env")
    def test_no_operator_leaves_pv_name_unchanged(self, mock_archive_env):
        """Without operator, the PV passes through to get_data_raw verbatim."""
        from csml_data import get_archived_data

        mock_archiver = MagicMock()
        mock_archiver.get_data_raw.return_value = b""
        mock_archive_env.get_archiver.return_value = mock_archiver

        get_archived_data(
            "TEST:PV", "2024-01-01T00:00:00Z", "2024-01-01T03:00:00Z",
            host="fake-host",
        )

        args, _ = mock_archiver.get_data_raw.call_args
        self.assertEqual(args[0], "TEST:PV")


class TestArchiverDatetimeConversion(ut.TestCase):
    """Archiver-datetime → ISO 8601 normalisation in ``normalize_archiver_response``."""

    def test_to_iso_named_zone(self):
        """Named timezone abbreviations resolve via the IANA tz database."""
        self.assertEqual(
            to_iso("Mar/08/2023 13:20:02 CET"), "2023-03-08T13:20:02+01:00"
        )

    def test_to_iso_numeric_offset(self):
        """Numeric offsets pass through unchanged."""
        self.assertEqual(
            to_iso("Jan/12/2022 11:07:08 +01:00"), "2022-01-12T11:07:08+01:00"
        )

    def test_fix_json_converts_archiver_datetime(self):
        """Archiver-format datetimes nested in dicts are converted to ISO 8601."""
        result = normalize_archiver_response(
            {"connectionLostAt": "Mar/08/2023 13:20:02 CET"}
        )
        self.assertEqual(result["connectionLostAt"], "2023-03-08T13:20:02+01:00")

    def test_fix_json_leaves_non_datetime_strings_alone(self):
        """Strings that don't match the archiver datetime regex are unchanged."""
        result = normalize_archiver_response(
            {"hostName": "ioc01.example.org"}
        )
        self.assertEqual(result["hostName"], "ioc01.example.org")

    def test_fix_json_still_decodes_json_scalars(self):
        """JSON-encoded scalars still decode (datetime path is fallback only)."""
        result = normalize_archiver_response(
            {"noConnectionAsOfEpochSecs": "1641982028", "flag": "true"}
        )
        self.assertEqual(result["noConnectionAsOfEpochSecs"], 1641982028)
        self.assertTrue(result["flag"])

    def test_pv_details_real_world_values(self):
        """Coverage for representative values from a real get_pv_details response.

        Sourced from a py-epicsarchiver query that exposed both CET and CEST
        timestamps and the ``'Never'`` / ``'None so far'`` sentinel strings.
        Locks in that the regex guard accepts both DST forms and that the
        sentinels stay as opaque strings (callers compare them by equality).
        """
        cases = [
            ("Mar/08/2023 13:20:02 CET", "2023-03-08T13:20:02+01:00"),
            ("Apr/26/2026 10:04:17 CEST", "2026-04-26T10:04:17+02:00"),
            ("Never", "Never"),
            ("None so far", "None so far"),
        ]
        for input_value, expected in cases:
            with self.subTest(value=input_value):
                result = normalize_archiver_response({"v": input_value})
                self.assertEqual(result["v"], expected)
