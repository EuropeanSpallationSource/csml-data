"""Archiver Appliance host discovery and connection management."""

import json
from os import environ

from csml_data.archive._client import ArchiveReader

ARCHIVER_MAPPING: dict[str, ArchiveReader] = {}

ARCHIVER_HOSTS: list[str] | None = (
    json.loads(environ["ARCHIVER_HOSTS"]) if "ARCHIVER_HOSTS" in environ else None
)


def get_archiver(pv_or_host: str) -> ArchiveReader:
    """Return an ArchiveReader for a given PV or archiver hostname.

    Reads the ``ARCHIVER_HOSTS`` environment variable at import time --
    a JSON-encoded list of Archiver Appliance hostnames to query when
    resolving a PV. Example::

        ARCHIVER_HOSTS='[
            "archiver-01.slac.stanford.edu",
            "archiver-02.slac.stanford.edu"
        ]'

    If ``pv_or_host`` is itself one of the listed hosts (or ``ARCHIVER_HOSTS``
    is unset), an ``ArchiveReader`` is constructed directly. Otherwise each
    listed host is queried in turn until one reports ownership of the PV.

    Args:
        pv_or_host: Either an EPICS PV name or an Archiver Appliance hostname.

    Returns:
        ArchiveReader: A client for the appliance that hosts the PV (or for
        the named host).

    Raises:
        ValueError: If ``ARCHIVER_HOSTS`` is set and none of the listed
            appliances reports ownership of the PV.

    TODO: distinguish PV names from archiver hostnames by regex (e.g. EPICS
    PV names contain ``:`` and dashes, archiver hostnames look like FQDNs)
    instead of relying on membership in ``ARCHIVER_HOSTS``. With the current
    logic, a hostname that isn't in ``ARCHIVER_HOSTS`` is silently treated
    as a PV name and queried against every host in the list.
    """
    if pv_or_host in ARCHIVER_MAPPING:
        return ARCHIVER_MAPPING[pv_or_host]
    if ARCHIVER_HOSTS is None or (pv_or_host in ARCHIVER_HOSTS):
        archiver = ArchiveReader(pv_or_host)
        ARCHIVER_MAPPING[pv_or_host] = archiver
        return archiver
    for host in ARCHIVER_HOSTS:
        archiver = get_archiver(host)
        status = archiver.get_pv_status(pv_or_host)[0]
        if status["status"] != "Not being archived":
            return archiver
    raise ValueError(f"Could not find archiver in {ARCHIVER_HOSTS}")
