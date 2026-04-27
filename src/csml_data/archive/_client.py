"""read data and meta data from EPICS Archiver Appliance.

Datetime normalisation
----------------------
The Archiver Appliance returns timestamps in management-API JSON responses
as human-readable strings such as ``"Mar/08/2023 13:20:02 CET"`` or
``"Jan/12/2022 11:07:08 +01:00"``. pandas (and most Python tooling) can't
parse the named-zone form, so :func:`normalize_archiver_response` rewrites
matching string leaves in place to ISO 8601 via :func:`to_iso`.

Caveat: timezone abbreviations are inherently ambiguous (``CST`` could
mean US Central or China Standard, ``IST`` India / Ireland / Israel,
``BST`` British Summer or Bangladesh Standard). The conversion uses
``dateutil.tz.gettz``, which picks one canonical zone per abbreviation —
typically the US/European interpretation. For an archiver hosted in a
non-EU/US site this could resolve incorrectly; callers should disambiguate
from context if the input may carry the other meaning.

TODO: this is a client-side workaround for an archiver-appliance design
choice that pre-dates ISO 8601 being the obvious wire format. The proper
fix is upstream — have the appliance emit ISO 8601 with a numeric offset
in the management-API JSON responses (the protobuf retrieval path
already uses epoch-seconds + nanos, so this only affects the JSON
endpoints). Filing an upstream issue at the EPICS Archiver Appliance
project would let us drop ``to_iso`` / the regex guard once that lands.
"""

from __future__ import annotations

import doctest
import json
import re
from typing import Any, overload
from urllib import parse

import requests
from dateutil import parser as _date_parser
from dateutil import tz as _date_tz

PyScalar = str | bool | int | float


# Matches the archiver's datetime serialisation, e.g. "Mar/08/2023 13:20:02 CET"
# or "Jan/12/2022 11:07:08 +01:00". Scoped to leading-month-abbrev/dd/yyyy
# HH:MM:SS to avoid converting unrelated strings that happen to be
# date-parseable by ``dateutil`` (which is permissive enough to accept e.g.
# "12-3-456" as a year).
_ARCHIVER_DATETIME_RE = re.compile(r"^[A-Z][a-z]{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}\b")


# Fixed-offset fallback for DST abbreviations that aren't standalone IANA
# zones (the IANA database stores them as DST adjustments on a base zone,
# e.g. ``Europe/Berlin`` observes CEST in summer, so ``tz.gettz('CEST')``
# returns ``None``). Conflicting abbreviations (``CST``: US Central /
# China Standard; ``IST``: India/Ireland/Israel; ``BST``: British Summer /
# Bangladesh Standard) resolve to the US/European interpretation by
# convention — extend this mapping if the archiver lives in a region the
# defaults misrepresent.
_TZ_ABBREV_FALLBACK = {
    "CEST": 2 * 3600,
    "BST": 1 * 3600,
    "EDT": -4 * 3600,
    "PDT": -7 * 3600,
}


def _resolve_tz(name, offset):
    """``tzinfos`` callback for :func:`dateutil.parser.parse`.

    * Numeric offsets (``name is None``) are passed through unchanged so
      dateutil builds a fixed-offset tzinfo natively.
    * Named zones are looked up in the IANA tz database via
      ``dateutil.tz.gettz``.
    * DST abbreviations missing from IANA fall back to
      :data:`_TZ_ABBREV_FALLBACK`.
    """
    if name is None:
        return offset
    zone = _date_tz.gettz(name)
    if zone is not None:
        return zone
    return _TZ_ABBREV_FALLBACK.get(name)


def to_iso(s: str) -> str:
    """Parse a datetime string with a named timezone and return it in ISO 8601.

    Named zones are resolved via ``dateutil.tz.gettz`` (IANA tz database),
    with a small fallback for DST abbreviations that aren't standalone IANA
    zones — see :data:`_TZ_ABBREV_FALLBACK`. Numeric offsets pass through
    unchanged. The resulting timestamp keeps its original offset (no UTC
    normalisation).

    Caveat:
        Timezone abbreviations are inherently ambiguous — ``CST`` could mean
        US Central Standard (UTC-6) or China Standard Time (UTC+8); ``IST``
        could mean India, Ireland, or Israel; ``BST`` British Summer or
        Bangladesh Standard. The fallback table picks one interpretation per
        abbreviation (typically US/European). If the input may carry the
        other meaning, disambiguate from context before calling.

    Example:
        >>> to_iso("Mar/08/2023 13:20:02 CET")
        '2023-03-08T13:20:02+01:00'
        >>> to_iso("Jan/12/2022 11:07:08 +01:00")
        '2022-01-12T11:07:08+01:00'
        >>> to_iso("Apr/26/2026 10:04:17 CEST")
        '2026-04-26T10:04:17+02:00'
    """
    return _date_parser.parse(s, tzinfos=_resolve_tz).isoformat()


def _maybe_to_iso(s: str) -> str:
    """Convert ``s`` to ISO 8601 if it looks like an archiver datetime string.

    Falls back to returning ``s`` unchanged on regex miss or parse failure.
    """
    if _ARCHIVER_DATETIME_RE.match(s):
        try:
            return to_iso(s)
        except (ValueError, TypeError):
            return s
    return s


@overload
def normalize_archiver_response(item: list) -> list[PyScalar]: ...
@overload
def normalize_archiver_response(item: dict) -> dict[str, PyScalar]: ...
@overload
def normalize_archiver_response(item: str) -> PyScalar: ...
def normalize_archiver_response(item):
    """Recursively coerce string leaves that still hold JSON-encoded scalars.

    The EPICS Archiver Appliance JSON responses leave some fields as
    JSON-encoded strings (e.g. ``["1", "2", "false"]``) instead
    of decoding them into native JSON numbers, booleans, or arrays. This
    helper walks nested ``list`` / ``dict`` structures and attempts a second
    ``json.loads`` on each string leaf, returning the parsed value on
    success and the original string otherwise.

    String leaves that fail JSON decoding but match the archiver's
    ``Mmm/dd/yyyy HH:MM:SS <tz>`` datetime format (e.g.
    ``"Mar/08/2023 13:20:02 CET"``) are converted to ISO 8601 via
    :func:`to_iso` so downstream consumers (notably pandas) can parse them.

    Any ``%`` characters in string leaves are escaped as ``\\%`` before
    parsing, to sidestep a known archiver quirk where bare ``%`` confuses
    the JSON decoder.

    Args:
        item: A ``list``, ``dict``, or ``str`` to normalise. Lists and
            dicts are traversed recursively; strings are json-decoded in
            place when possible.

    Returns:
        The same shape as ``item``, with string leaves replaced by their
        decoded Python values where decoding succeeded.

    Example:
        >>> normalize_archiver_response({"n": "42", "flag": "true", "name": "pv1"})
        {'n': 42, 'flag': True, 'name': 'pv1'}
        >>> normalize_archiver_response(["1", "2.5", "not json"])
        [1, 2.5, 'not json']
        >>> normalize_archiver_response(
        ...     {"connectionLostAt": "Mar/08/2023 13:20:02 CET"}
        ... )
        {'connectionLostAt': '2023-03-08T13:20:02+01:00'}
    """
    if isinstance(item, list):
        return [normalize_archiver_response(i) for i in item]
    if isinstance(item, dict):
        return {k: normalize_archiver_response(v) for k, v in item.items()}
    try:
        return json.loads(item.replace("%", r"\%"))
    except json.JSONDecodeError:
        return _maybe_to_iso(item)


class ArchiveReader:  # pylint: disable=too-many-public-methods
    """Read raw data and meta data from EPICS Archiver Appliance.

    Implements GET requests from the Management API and User Guide.
    Outputs json object.

    Args:
        hostname (str): EPICS Archiver Appliance hostname.
        port (int, optional): EPICS Archiver Appliance management port.
            Defaults to 17665.

    >>> archiver = ArchiveReader("archiver.slac.stanford.edu")
    >>> archiver
    ArchiveReader(archiver.slac.stanford.edu:17665)

    """

    def __init__(self, hostname: str, port: int = 17665):
        """Construct

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu")
        >>> archiver
        ArchiveReader(archiver.slac.stanford.edu:17665)

        """
        self.hostname = hostname
        self.port = port
        self.session = requests.Session()

    def __repr__(self):
        """Represent the class."""
        return f"{self.__class__.__name__}({self.hostname}:{self.port})"

    @property
    def _management_url(self) -> str:
        """URL to the business processes pertaining to the management webapp.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu")
        >>> archiver._management_url
        'http://archiver.slac.stanford.edu:17665/mgmt/bpl/'

        """
        return f"http://{self.hostname}:{self.port}/mgmt/bpl/"

    @property
    def _data_url(self) -> str:
        """EPICS Archiver Appliance data retrieval url.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> archiver._data_url # doctest: +SKIP
        'http://192.0.2.16:17668/retrieval/data/getData'

        """
        return self.get_appliance_info()["dataRetrievalURL"] + "/data/getData"

    def _json_fixed_request(self, endpoint: str, **kwargs) -> Any:
        result = self._json_request(endpoint, **kwargs)
        fixed_result = normalize_archiver_response(result)
        return fixed_result

    def _json_request(self, endpoint: str, **kwargs) -> Any:
        """Send a GET request to the given endpoint.

        Args:
            endpoint (str): API endpoint (relative or absolute).
            **kwargs: Optional arguments to be sent.

        Returns:
            Any: The JSON-decoded response data.
        """
        response = self._request(endpoint, **kwargs)
        result = response.json()
        return result

    def _request(self, endpoint: str, **kwargs) -> requests.Response:
        """Send a GET request to the given endpoint.

        Args:
            endpoint (str): API endpoint (relative or absolute).
            **kwargs: Optional arguments to be sent.

        Returns:
            requests.Response: The response object.
        """
        url = parse.urljoin(self._management_url, endpoint.lstrip("/"))
        response = self.session.request("GET", url, **kwargs)
        response.raise_for_status()
        return response

    def _get_all_aliases_action(self) -> dict[str, str]:
        """Get all the aliases in the cluster and the PV names they are mapped to.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetAllAliasesAction.html
        """
        return self._json_fixed_request("/getAllAliasesAction")

    def get_all_pvs(
        self, pv_name: str | None = None, regex: str | None = None, limit=500
    ) -> list[str]:
        """Get all the PVs in the cluster.

        WARNING: this call can return millions of PVs.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetAllPVs.html

        Args:
            pv_name: PV name that can contain a glob wildcard.
            regex: Java regex wildcard. Defaults to None.
            limit: Maximum number of matched PV names returned. Defaults to 500.

        Returns:
            list[str]: All PV names in the cluster that match ``pv_name`` or
            ``regex``.

        Example:
            >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
            >>> archiver.get_all_pvs(pv_name = "RFQ*", limit=3) # doctest: +SKIP
            ['RFQ-010:AF-CONN', 'RFQ-010:CPU-CONN', 'RFQ-010:Ctrl-IOC-01:ACCESS']
        """
        return self._json_fixed_request(
            "/getAllPVs", params={"pv": pv_name, "regex": regex, "limit": limit}
        )

    def get_appliance_info(self) -> dict[str, str]:
        """Get the appliance information.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetApplianceInfo.html

        Returns:
            dict[str, str]: EPICS Archiver Appliance information.

        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pprint(archiver.get_appliance_info()) # doctest: +SKIP
        {'clusterInetPort': '192.0.2.16:16670',
         'dataRetrievalURL': 'http://192.0.2.16:17668/retrieval',
         'engineURL': 'http://192.0.2.16:17666/engine/bpl',
         'etlURL': 'http://192.0.2.16:17667/etl/bpl',
         'identity': 'archiver-01',
         'mgmtURL': 'http://192.0.2.16:17665/mgmt/bpl',
         'retrievalURL': 'http://192.0.2.16:17668/retrieval/bpl',
         'version': 'Archiver Appliance Version '
         '0.0.1_SNAPSHOT_15-November-2018T10-27-25'}

        """
        return self._json_fixed_request("/getApplianceInfo")

    def get_appliances_in_cluster(self) -> list[dict[str, str]]:
        """Get information for all active appliances in the cluster.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetAppliancesInCluster.html

        Returns:
            list[dict]: Information for all active appliances in the cluster.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> appliances = archiver.get_appliances_in_cluster() # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pprint(appliances) # doctest: +SKIP
        [{'clusterInetPort': '192.0.2.16:16670',
          'dataRetrievalURL': 'http://192.0.2.16:17668/retrieval',
          'engineURL': 'http://192.0.2.16:17666/engine/bpl',
          'etlURL': 'http://192.0.2.16:17667/etl/bpl',
          'identity': 'archiver-01',
          'mgmtURL': 'http://192.0.2.16:17665/mgmt/bpl',
          'retrievalURL': 'http://192.0.2.16:17668/retrieval/bpl'},
         {'clusterInetPort': '192.0.2.17:16670',
          'dataRetrievalURL': 'http://192.0.2.17:17668/retrieval',
          'engineURL': 'http://192.0.2.17:17666/engine/bpl',
          'etlURL': 'http://192.0.2.17:17667/etl/bpl',
          'identity': 'archiver-02',
          'mgmtURL': 'http://192.0.2.17:17665/mgmt/bpl',
          'retrievalURL': 'http://192.0.2.17:17668/retrieval/bpl'}]

        """
        return self._json_fixed_request("/getAppliancesInCluster")

    def get_archived_waveforms(self) -> list[dict[str, PyScalar]]:
        """Get all waveform PVs that are currently being archived.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/WaveformPVsAction.html

        Returns:
            list[dict]: Waveform PVs that are currently being archived.

        Example:
            >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
            >>> from pprint import pprint # doctest: +SKIP
            >>> waveforms = archiver.get_archived_waveforms() # doctest: +SKIP
            >>> len(waveforms) # doctest: +SKIP
            9971
            >>> pprint(waveforms[0]) # doctest: +SKIP
            {'elementCount': 256,
             'pvName': 'MEBT-010:PBI-BPM-007:SA-HDF1-FileTemplate_RBV',
             'samplingmethod': 'MONITOR',
             'samplingperiod': 1.0}
        """
        return self._json_fixed_request("/getArchivedWaveforms")

    def get_data_json(
        self, pv_name: str, begin: str, end: str, **kwargs
    ) -> list[dict[str, dict]]:
        """Get archived data.

        Args:
            pv_name: Name of the PV.
            begin: Start time, ISO 8601 (``yyyy-mm-ddTHH:MM:SS+HH:MM``,
                ``yyyy-mm-ddTHH:MM:SS-HH:MM``, or ``yyyy-mm-ddTHH:MM:SSZ``).
            end: End time in the same format as begin.

        Keyword Args:
            fetchLatestMetadata: If ``"true"``, an extra call is made to the
                engine to get the latest values of the various fields (DESC,
                HIHI etc).
            retiredPVTemplate: If specified, the PVTypeInfo for the PV
                specified in this parameter is used as a template for PVs
                that do not exist in the system. Intended for legacy PVs.
            timeranges: Get data for a sequence of time ranges, specified as
                a comma-separated list of ISO 8601 strings.
            donotchunk: Skip HTTP chunking of the response.
            ca_count: Passed to an external ChannelArchiver as the count
                parameter. Defaults to ``"100000"``.
            ca_how: Passed to an external ChannelArchiver as the how
                parameter. Defaults to ``"0"`` (raw data).

        Returns:
            list[dict[str, dict]]: List of dicts with ``"data"`` and ``"meta"`` keys.

        Example:
            >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
            >>> from pprint import pprint # doctest: +SKIP
            >>> data = archiver.get_data_json( # doctest: +SKIP
            ... 'CWM-CWS03:WtrC-TT-020:Tmp',
            ... begin='2021-11-01T09:00:00+01:00',
            ... end='2021-11-01T09:05:00+01:00',
            ... fetchLatestMetadata = 'true')
            >>> pprint(data[0]["data"]) # doctest: +SKIP
            [{'nanos': 187731174,
              'secs': 1614157068,
              'severity': 0,
              'status': 0,
              'val': 25.476707458496094}]
            >>> pprint(data[0]["meta"]) # doctest: +SKIP
            {'PREC': '0', 'name': 'CWM-CWS03:WtrC-TT-020:Tmp'}
        """
        params = {
            "pv": pv_name,
            "from": begin,
            "to": end,
        }
        params.update(kwargs)
        path = ".".join([self._data_url, "json"])
        data = self._json_request(path, params=params)
        return data

    def get_data_raw(self, pv_name: str, begin: str, end: str, **kwargs) -> bytes:
        """Get archived data in bytes.

        Args:
            pv_name: Name of the PV.
            begin: Start time, ISO 8601 (``yyyy-mm-ddTHH:MM:SS+HH:MM``,
                ``yyyy-mm-ddTHH:MM:SS-HH:MM``, or ``yyyy-mm-ddTHH:MM:SSZ``).
            end: End time in the same format as begin.

        Keyword Args:
            fetchLatestMetadata: If ``"true"``, an extra call is made to the
                engine to get the latest values of the various fields (DESC,
                HIHI etc).
            retiredPVTemplate: If specified, the PVTypeInfo for the PV
                specified in this parameter is used as a template for PVs
                that do not exist in the system. Intended for legacy PVs.
            timeranges: Get data for a sequence of time ranges, specified as
                a comma-separated list of ISO 8601 strings.
            donotchunk: Skip HTTP chunking of the response.
            ca_count: Passed to an external ChannelArchiver as the count
                parameter. Defaults to ``"100000"``.
            ca_how: Passed to an external ChannelArchiver as the how
                parameter. Defaults to ``"0"`` (raw data).

        Returns:
            bytes: The raw data from the data retrieval endpoint.
        """

        params = {
            "pv": pv_name,
            "from": begin,
            "to": end,
        }
        params.update(kwargs)

        path = ".".join([self._data_url, "raw"])
        request = self._request(path, params=params)
        content: bytes = request.content
        return content

    def get_currently_disconnected_pvs(self) -> list[dict]:
        """Get PVs that are currently disconnected.

        Javadoc:
            https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/CurrentlyDisconnectedPVs.html

        Returns:
            list[dict]: PVs that are currently disconnected.

        Example:
            >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
            >>> from pprint import pprint # doctest: +SKIP
            >>> pvs = archiver.get_currently_disconnected_pvs() # doctest: +SKIP
            >>> len(pvs) # doctest: +SKIP
            70301
            >>> pprint(pvs[0]) # doctest: +SKIP
            {'commandThreadID': '0',
             'connectionLostAt': '2022-01-12T11:07:08+01:00',
             'hostName': 'ioc01.example.org',
             'instance': 'archiver-01',
             'internalState': 'Disconnected Searches: 9370',
             'lastKnownEvent': '2022-01-11T15:44:56+01:00',
             'noConnectionAsOfEpochSecs': 1641982028,
             'pvName': 'MEBT-010:PBI-BPM-007:BM-TR2-FirmwareVersion_RBV'}
        """
        return self._json_fixed_request("/getCurrentlyDisconnectedPVs")

    def get_event_rate_report(self, limit: int = 500) -> list:
        """Get PVs sorted by descending event rate.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/EventRateReport.html

        Args:
            limit (int, optional): Limit this report to this many PVs per
                appliance in the cluster. Defaults to 500.

        Returns:
            list: PVs sorted by descending event rate.

        .. code-block:: python

            >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
            >>> from pprint import pprint # doctest: +SKIP
            >>> eventrate = archiver.get_event_rate_report(limit=1) # doctest: +SKIP
            >>> pprint(eventrate) # doctest: +SKIP
            [{'eventRate': 17.200530136821254,
              'pvName': 'LEBT-010:PBI-FC-001:RepellerTemp-R'},
             {'eventRate': 14.399567177689688,
              'pvName': 'TS2-010RFC:RFS-DIG-202:FreqSampMeas'}]

        """
        return self._json_fixed_request("/getEventRateReport", params={"limit": limit})

    def get_lost_connections_report(self, limit: int = 500) -> list[dict]:
        """Get number of times PVs lost/reestablished connections.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/LostConnectionsReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list[dict]: PVs sorted by number of times lost/reestablished
                connections to the IOC hosting the PV.

        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> from pprint import pprint  # doctest: +SKIP
        >>> pvs = archiver.get_lost_connections_report(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'currentlyConnected': 'Yes',
          'instance': 'archiver-01',
          'lostConnections': '79',
          'pvName': 'TD-M:Ctrl-SCE-1:Seq-Sts'},
         {'currentlyConnected': 'Yes',
          'instance': 'archiver-02',
          'lostConnections': '19',
          'pvName': 'MBL-020RFC:RFS-VacPS-120:I'}]

        """
        return self._json_fixed_request(
            "/getLostConnectionsReport", params={"limit": limit}
        )

    def _get_matching_pvs_for_this_appliance(
        self, pv_name: str = "", regex: str = "", limit: int = 500
    ) -> list[str]:
        """Get matching PVs for this appliance.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetMatchingPVsForAppliance.html

        Note this call can return millions of PV names.

        Args:
            pv_name (str, optional): Name of PV that can contain a glob wildcard.
                Defaults to ``""``.
            regex (str, optional): Java regex wildcard. Defaults to ``""``.
            limit (int, optional): Maximum number of matched pv_names returned.
                Defaults to 500.

        Returns:
            list[str]: Matching pv_names for this appliance. If both ``pv_name``
                and ``regex`` are specified, only ``pv_name`` is applied. If
                neither is specified, an empty list is returned.


        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> archiver.get_matching_pvs_for_this_appliance(
        ...    pv_name ="RFQ*", limit=3,
        ... ) # doctest: +SKIP
        ['RFQ-010:RFS-DIG-101:AI9-Lbl',
         'RFQ-010:RFS-DIG-102:CtrlIn-Q',
         'RFQ-010:RFS-DIG-102:CtrlIn-I']

        """
        return self._json_fixed_request(
            "/getMatchingPVsForThisAppliance",
            params={"pv": pv_name, "regex": regex, "limit": limit},
        )

    def get_meta_gets(self) -> list:
        """Get PVs that are currently in METAINFO_REQUESTED state.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/MetaGetsAction.html

        Returns:
            list: PVs currently in METAINFO_REQUESTED state in the archive
                workflow.

        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_meta_gets() # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        []

        """
        return self._json_fixed_request("/getMetaGets")

    def get_never_connected_pvs(self) -> list:
        """Get a list of PVs that have never connected.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/NeverConnectedPVsAction.html

        Returns:
            list: PVs that have never connected.

        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_never_connected_pvs() # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        []

        """
        return self._json_fixed_request("/getNeverConnectedPVs")

    def _get_paused_pvs_report(self, limit: int = 500) -> list:
        """Get PVs that are currently paused.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/PausedPVsReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list: PVs that are currently paused.

        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver._get_paused_pvs_report(limit = 1) # doctest: +SKIP
        >>> len(pvs) # doctest: +SKIP
        466

        """
        return self._json_fixed_request("/getPausedPVsReport", params={"limit": limit})

    def get_pv_details(self, pv_name: str) -> list[dict[str, str]]:
        """Get detailed information about a PV.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/PVDetails.html

        Args:
            pv_name (str): The name of the PV.

        Returns:
            list[dict[str, str]]: Detailed statistics for a PV.

        >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> details = archiver.get_pv_details('CWM-CWS03:WtrC-TT-020:Tmp')
        ...     # doctest: +SKIP
        >>> pprint(details) # doctest: +SKIP
        [{'name': 'PV Name', 'source': 'mgmt', 'value': 'CWM-CWS03:WtrC-TT-020:Tmp'},
         {'name': 'Instance archiving PV', 'source': 'mgmt', 'value': 'archiver-01'},
         {'name': 'Archival params creation time:',
          'source': 'mgmt',
          'value': 'Jan/17/2019 10:02:14 +01:00'},
         {'name': 'Archival params modification time:',
          'source': 'mgmt',
          'value': 'Feb/24/2021 14:09:42 +01:00'},
         {'name': 'Archiver DBR type (from typeinfo):',
          'source': 'mgmt',
          'value': 'DBR_SCALAR_DOUBLE'},
         {'name': 'Is this a scalar:', 'source': 'mgmt', 'value': 'Yes'},
         {'name': 'Number of elements:', 'source': 'mgmt', 'value': '1'},
         {'name': 'Precision:', 'source': 'mgmt', 'value': '0.0'},
         {'name': 'Units:', 'source': 'mgmt', 'value': ''},
         {'name': 'Is this PV paused:', 'source': 'mgmt', 'value': 'Yes'},
         {'name': 'Sampling method:', 'source': 'mgmt', 'value': 'MONITOR'},
         {'name': 'Sampling period:', 'source': 'mgmt', 'value': '0.07'},
         {'name': 'Are we using PVAccess?', 'source': 'mgmt', 'value': 'No'},
         {'name': 'Extra info - MDEL:', 'source': 'mgmt', 'value': '-1.0'},
         {'name': 'Extra info - ADEL:', 'source': 'mgmt', 'value': '0.0'},
         {'name': 'Extra info - SCAN:', 'source': 'mgmt', 'value': 'I/O Intr'},
         {'name': 'Extra info - RTYP:', 'source': 'mgmt', 'value': 'ai'},
         {'name': 'Archive Fields',
          'source': 'mgmt',
          'value': 'EGU,HIHI,HIGH,ADEL,LOW,LOLO,LOPR,HOPR'},
         {'name': 'Open channels', 'source': 'pv', 'value': '0'}]

        """
        return self._json_fixed_request("/getPVDetails", params={"pv": pv_name})

    def get_pv_status(self, pv_name) -> list[dict]:
        """Get the status of a PV.

        Args:
            pv_name (str): Name(s) of PV for which the status is to be
                determined. Can be a glob wildcard or multiple PVs as a
                comma-separated list.

        Returns:
            list[dict]: Dictionaries with the status of matching PVs. If a PV
                is not being archived, you get back a JSON object with a status
                string of "Not being archived."

        .. code-block:: python

            >>> archiver = ArchiveReader('archiver.slac.stanford.edu') # doctest: +SKIP
            >>> from pprint import pprint # doctest: +SKIP
            >>> pv = 'CWM-CWS03:WtrC-TT-020:Tmp'  # doctest: +SKIP
            >>> pprint(archiver.get_pv_status(pv))  # doctest: +SKIP
            [{'appliance': 'archiver-01',
              'pvName': 'CWM-CWS03:WtrC-TT-020:Tmp',
              'pvNameOnly': 'CWM-CWS03:WtrC-TT-020:Tmp',
              'status': 'Paused'}]

        """
        return self._json_fixed_request("/getPVStatus", params={"pv": pv_name})

    def get_pv_type_info(self, pv_name: str) -> dict[str, PyScalar]:
        """Get the various archiving parameters for a PV.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetPVTypeInfo.html

        Args:
            pv_name (str): Name of the PV.

        Returns:
            dict[str, str]: Information about the PV type.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pv = 'CWM-CWS03:WtrC-TT-020:Tmp'  # doctest: +SKIP
        >>> data = archiver.get_pv_type_info(pv)  # doctest: +SKIP
        >>> pprint(data) # doctest: +SKIP
        {'DBRType': 'DBR_SCALAR_DOUBLE',
         'applianceIdentity': 'archiver-01',
         'archiveFields': ['EGU',
                           'HIHI',
                           'HIGH',
                           'ADEL',
                           'LOW',
                           'LOLO',
                           'LOPR',
                           'HOPR'],
         'chunkKey': 'CWM/CWS03/WtrC/TT/020/Tmp:',
         'computedBytesPerEvent': '18',
         'computedEventRate': '0.6666667',
         'computedStorageRate': '12.516666',
         'creationTime': '2019-01-17T09:02:14.574Z',
            ...
         'elementCount': '1',
         'extraFields': {'ADEL': '0.0',
                         'MDEL': '-1.0',
                         'NAME': 'CWM-CWS03:WtrC-TT-020:Tmp',
                         'RTYP': 'ai',
                         'SCAN': 'I/O Intr'},
         'hasReducedDataSet': 'false',
         'hostName': 'ioc02.example.org',
         'lowerAlarmLimit': 'NaN',
         'lowerCtrlLimit': '0.0',
         'lowerDisplayLimit': '0.0',
         'lowerWarningLimit': 'NaN',
         'modificationTime': '2021-02-24T13:09:42.633Z',
         'paused': 'true',
         'policyName': 'default',
         'precision': '0.0',
         'pvName': 'CWM-CWS03:WtrC-TT-020:Tmp',
         'samplingMethod': 'MONITOR',
         'samplingPeriod': '0.07',
         'scalar': 'true',
         'units': '',
         'upperAlarmLimit': 'NaN',
         'upperCtrlLimit': '0.0',
         'upperDisplayLimit': '0.0',
         'upperWarningLimit': 'NaN',
         'useDBEProperties': 'false',
         'usePVAccess': 'false',
         'userSpecifiedEventRate': '0.0'}

        """
        return self._json_fixed_request("/getPVTypeInfo", params={"pv": pv_name})

    def get_pvs_by_dropped_events_buffer(self, limit: int = 500) -> list:
        """Get number of times events were lost for PVs because of buffer overflow.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/DroppedEventsBufferOverflowReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list: PVs sorted by number of events lost because of buffer
                overflows.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_pvs_by_dropped_events_buffer(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'eventsDropped': '27980856',
          'pvName': 'LEBT-010:PBI-FC-001:RepellerTemp-R'},
         {'eventsDropped': '220464117',
          'pvName': 'TS2-010RFC:RFS-DIG-201:FreqSampMeas'}]

        """
        return self._json_fixed_request(
            "/getPVsByDroppedEventsBuffer", params={"limit": limit}
        )

    def get_pvs_by_dropped_events_timestamp(self, limit: int = 500) -> list:
        """Get number of times events were lost for PVs because of incorrect timestamps.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/DroppedEventsTimestampReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list: PVs sorted by number of lost events due to incorrect
                timestamps.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_pvs_by_dropped_events_timestamp(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'eventsDropped': '104', 'pvName': 'MPSVac:Ctrl-IOC-01:DiagClkFlag'},
         {'eventsDropped': '11', 'pvName': 'MBL-020RFC:RFS-VacPS-220:I'}]

        """
        return self._json_fixed_request(
            "/getPVsByDroppedEventsTimestamp", params={"limit": limit}
        )

    def get_dropped_events_type_change(self, limit: int = 500) -> list:
        """Get number of lost events for PVs due to type changes.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/DroppedEventsTypeChangeReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list: PVs sorted by number of lost events due to changes in the
                type of the underlying PV. Does not include paused PVs.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_dropped_events_type_change(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'eventsDropped': '30', 'pvName': 'RFQ-010:RFS-Mod-001:ForcedOff-RB'},
        {'eventsDropped': '2', 'pvName': 'KG-GTA:ODH-PLC-01:SW_Checksum'}]

        """
        return self._json_fixed_request(
            "/getPVsByDroppedEventsTypeChange", params={"limit": limit}
        )

    def get_recently_added_pvs(self, limit: int = 500) -> list[dict[str, PyScalar]]:
        """Get PVs sorted by descending PVTypeInfo creation timestamp.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/RecentlyAddedPVs.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list[dict]: PVs sorted by descending PVTypeInfo creation timestamp.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu")
        >>> from pprint import pprint
        >>> pvs = archiver.get_recently_added_pvs(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'creationTime': 'Dec/08/2021 16:03:55 +01:00',
          'instance': 'archiver-01',
          'pvName': 'MEBT-010:Vac-VPI-50000:IonCurR'},
         {'creationTime': 'Jan/10/2022 18:14:06 +01:00',
          'instance': 'archiver-02',
          'pvName': 'TS2-010CRM:Cryo-LT-002:LvlR'}]
        """
        return self._json_fixed_request("/getRecentlyAddedPVs", params={"limit": limit})

    def get_recently_modified_pvs(self, limit: int = 500) -> list[dict[str, str]]:
        """Get PVs sorted by descending PVTypeInfo modification timestamp.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/RecentlyChangedPVs.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list: PVs sorted by descending PVTypeInfo modification timestamp.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu")
        >>> from pprint import pprint
        >>> pvs = archiver.get_recently_modified_pvs(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'instance': 'archiver-01',
          'modificationTime': 'Feb/22/2019 10:21:43 +01:00',
          'pvName': 'LEBT-010:PBI-FC-001:AMC31-AOI11-ArrayData'},
        {'instance': 'archiver-02',
         'modificationTime': 'Nov/06/2019 14:51:36 +01:00',
         'pvName': 'TS2-010RFC:RFS01:Body-233:TE'}]
        """
        return self._json_fixed_request(
            "/getRecentlyModifiedPVs", params={"limit": limit}
        )

    def get_silent_pvs(self, limit: int = 500) -> list[dict[str, PyScalar]]:
        """Get timestamp of the last event received of PVs.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/SilentPVReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance
                in the cluster. Defaults to 500.

        Returns:
            list[dict]: PVs sorted by the timestamp of the last event received
                (descending).

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_silent_pvs(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'instance': 'archiver-01',
          'lastKnownEvent': 'Never',
          'pvName': ...},
         {'instance': 'archiver-02',
          'lastKnownEvent': 'Never',
          'pvName': ...}]

        """
        return self._json_fixed_request("/getSilentPVsReport", params={"limit": limit})

    def get_storage_rate_report(self, limit: int = 500) -> list[dict[str, PyScalar]]:
        """Get PVs sorted by descending storage rate.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/StorageRateReport.html

        Args:
            limit (int, optional): Maximum number of PVs reported per appliance.
                Defaults to 500.

        Returns:
            list[dict]: A report on PVs based on their storage rates.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> pvs = archiver.get_storage_rate_report(limit=1) # doctest: +SKIP
        >>> pprint(pvs) # doctest: +SKIP
        [{'pvName': 'LEBT-010:PBI-FC-001:TRC2-ArrayData-Comp',
          'storageRate_GBperYear': '2863.9619511724436',
          'storageRate_KBperHour': '342817.55330052465',
          'storageRate_MBperDay': '8034.786405481047'},
         {'pvName': 'TS2-010RFC:RFS-DIG-201:FreqSampMeas',
          'storageRate_GBperYear': '8.377073118442944',
          'storageRate_KBperHour': '1002.739477425163',
          'storageRate_MBperDay': '23.50170650215226'}]

        """
        return self._json_fixed_request(
            "/getStorageRateReport", params={"limit": limit}
        )

    def get_stores_for_pv(self, pv_name: str) -> list[str]:
        """Get the names and definitions of the data stores for this PV.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetStoresForPV.html

        Every store in a PV's typeinfo is expected to have a name - this is
        typically "name=STS" or something similar.

        Args:
            pv_name (str): Name of the PV.

        Returns:
            list[str]: Names of all the stores for a PV.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> pv = "RFQ-010:Ctrl-IOC-01:ACCESS"  # doctest: +SKIP
        >>> archiver.get_stores_for_pv(pv_name=pv)  # doctest: +SKIP
        ['STS', 'MTS', 'LTS']

        """
        return self._json_fixed_request("/getStoresForPV", params={"pv": pv_name})

    def _get_time_span(self) -> dict:
        """Get archiving time span.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/reports/TimeSpanReport.html

        Returns:
            dict: Time span between first added PV to last known timestamp
                (if available), paused or not.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu")
        >>> timespan = archiver.get_time_span() # doctest: +SKIP
        >>> len(timespan) # doctest: +SKIP
        151138

        """
        return self._json_fixed_request("/getTimeSpanReport")

    def get_versions(self, appliance_id: str) -> dict[str, str]:
        """Get the versions of the various components for this appliance.

        Javadoc: https://epicsarchiver.readthedocs.io/en/latest/_static/javadoc/org/epics/archiverappliance/mgmt/bpl/GetVersions.html

        Args:
            appliance_id (str): The identity of the appliance. This is the same
                string as the identity element in the appliances.xml that
                identifies this appliance.

        Returns:
            dict[str, str]: Versions of the various components.

        >>> archiver = ArchiveReader("archiver.slac.stanford.edu") # doctest: +SKIP
        >>> from pprint import pprint # doctest: +SKIP
        >>> versions = archiver.get_versions("archiver-01") # doctest: +SKIP
        >>> pprint(versions) # doctest: +SKIP
        {'engine_version': 'Archiver Appliance Version '
                           '0.0.1_SNAPSHOT_15-November-2018T10-27-25',
        'etl_version': 'Archiver Appliance Version '
                       '0.0.1_SNAPSHOT_15-November-2018T10-27-25',
        'mgmt_version': 'Archiver Appliance Version '
                       '0.0.1_SNAPSHOT_15-November-2018T10-27-25',
        'retrieval_version': 'Archiver Appliance Version '
                       '0.0.1_SNAPSHOT_15-November-2018T10-27-25'}

        """
        return self._json_fixed_request("/getVersions", params={"id": appliance_id})


if __name__ == "__main__":
    doctest.testmod()
