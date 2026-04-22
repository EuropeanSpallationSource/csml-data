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

    If ``pv_or_host`` is a known host in ``ARCHIVER_HOSTS`` it is used
    directly; otherwise each host is queried until one reports ownership
    of the PV.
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
