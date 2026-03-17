"""Tests for archive host discovery and connection management."""

import unittest as ut
from unittest.mock import MagicMock, patch

from csml_data.archive._client import ArchiveReader


class TestGetArchiver(ut.TestCase):
    """Test get_archiver() with mocked network."""

    def setUp(self):
        """Reset the mapping before each test."""
        # Import fresh each time so we can patch module-level state
        import csml_data.archive._environment as env_mod

        self._env_mod = env_mod
        self._original_mapping = env_mod.ARCHIVER_MAPPING.copy()
        env_mod.ARCHIVER_MAPPING.clear()

    def tearDown(self):
        self._env_mod.ARCHIVER_MAPPING.clear()
        self._env_mod.ARCHIVER_MAPPING.update(self._original_mapping)

    @patch("csml_data.archive._environment.ARCHIVER_HOSTS", None)
    def test_no_hosts_creates_reader_from_arg(self):
        """When ARCHIVER_HOSTS is None, any string creates an ArchiveReader."""
        result = self._env_mod.get_archiver("my-host.example.com")
        self.assertIsInstance(result, ArchiveReader)
        self.assertIn("my-host.example.com", self._env_mod.ARCHIVER_MAPPING)

    @patch("csml_data.archive._environment.ARCHIVER_HOSTS", None)
    def test_cached_reader_returned(self):
        """Second call for the same key returns the cached reader."""
        r1 = self._env_mod.get_archiver("host-a")
        r2 = self._env_mod.get_archiver("host-a")
        self.assertIs(r1, r2)

    @patch("csml_data.archive._environment.ARCHIVER_HOSTS", ["host-a", "host-b"])
    def test_host_in_list_creates_reader(self):
        """If pv_or_host is one of the known hosts, create reader directly."""
        result = self._env_mod.get_archiver("host-a")
        self.assertIsInstance(result, ArchiveReader)

    @patch("csml_data.archive._environment.ARCHIVER_HOSTS", ["host-a", "host-b"])
    def test_pv_found_on_first_host(self):
        """PV lookup finds it on the first host."""
        mock_reader = MagicMock(spec=ArchiveReader)
        mock_reader.get_pv_status.return_value = [{"status": "Being archived"}]

        # Pre-populate the mapping so get_archiver("host-a") returns mock
        self._env_mod.ARCHIVER_MAPPING["host-a"] = mock_reader

        result = self._env_mod.get_archiver("TEST:PV:001")
        self.assertIs(result, mock_reader)
        mock_reader.get_pv_status.assert_called_once_with("TEST:PV:001")

    @patch("csml_data.archive._environment.ARCHIVER_HOSTS", ["host-a", "host-b"])
    def test_pv_found_on_second_host(self):
        """PV not on first host, found on second."""
        mock_a = MagicMock(spec=ArchiveReader)
        mock_a.get_pv_status.return_value = [{"status": "Not being archived"}]

        mock_b = MagicMock(spec=ArchiveReader)
        mock_b.get_pv_status.return_value = [{"status": "Being archived"}]

        self._env_mod.ARCHIVER_MAPPING["host-a"] = mock_a
        self._env_mod.ARCHIVER_MAPPING["host-b"] = mock_b

        result = self._env_mod.get_archiver("TEST:PV:002")
        self.assertIs(result, mock_b)

    @patch("csml_data.archive._environment.ARCHIVER_HOSTS", ["host-a"])
    def test_pv_not_found_raises(self):
        """ValueError raised when no host archives the PV."""
        mock_a = MagicMock(spec=ArchiveReader)
        mock_a.get_pv_status.return_value = [{"status": "Not being archived"}]
        self._env_mod.ARCHIVER_MAPPING["host-a"] = mock_a

        with self.assertRaises(ValueError):
            self._env_mod.get_archiver("UNKNOWN:PV")


if __name__ == "__main__":
    ut.main()
