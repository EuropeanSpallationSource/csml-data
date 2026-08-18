"""Decode EPICS Archiver Appliance protobuf responses into pandas DataFrames.

This module handles the full pipeline from raw archiver bytes to p4p-compliant
DataFrames: protobuf unescaping, record batch decoding via ptars, timestamp
reconstruction, and mapping of EPICS metadata fields to normative type columns.

Proto schema notes
------------------
Wire format decoding uses ``csml_data.archive._EPICSEvent_pb2``, which is
generated from the local :file:`_EPICSEvent.proto`. That local schema is a
proto3 port of the archiver's upstream proto2 definition at
https://github.com/archiver-appliance/epicsarchiverap/blob/master/src/proto/EPICSEvent.proto
(the PB storage format is described at
https://epicsarchiver.readthedocs.io/en/stable/developer/pb_pbraw.html) and
differs in the following ways:

* **Syntax.** Local file declares ``syntax = "proto3"``; upstream is proto2.
  As a consequence ``required`` / ``optional`` keywords are dropped locally
  (all scalar fields become implicitly optional with type-specific defaults)
  and the ``[default = 0]`` annotations on ``severity`` / ``status`` are
  elided — proto3 already defaults numeric scalars to ``0``.

* **Field-value collections.** Upstream defines a ``FieldValue { name, val }``
  message and uses ``repeated FieldValue fieldvalues`` on every event
  message and ``repeated FieldValue headers`` on ``PayloadInfo``. The
  local schema replaces both with ``map<string, string>`` fields, which wire-
  encode identically to a list of ``FieldValue`` entries but decode directly
  into Python ``dict``. Code in this module therefore reads ``fieldvalues``
  as a ``dict`` (see ``ArchiveChunk.dynamic_metadata``) rather than a
  list of sub-messages.

* **PayloadInfo unused slots.** Upstream keeps tag numbers 5–14 occupied
  by placeholder ``unused00..unused08`` ``double`` fields and ``unused09``
  ``string`` for backwards compatibility. The local schema omits those
  field declarations entirely and uses ``reserved 5 to 14;`` instead —
  wire compatibility is preserved (unknown tags are silently ignored by
  proto3 decoders), and the ``reserved`` clause makes accidentally
  re-assigning those tag numbers to a new field a compile-time error.

* **V4 userTag.** Present on ``V4GenericBytes`` in both versions; no
  divergence.

Because ``map<string, string>`` and ``repeated FieldValue`` share the same
wire format, the generated ``_pb2`` module can decode messages produced by
an upstream proto2 server without modification. If the upstream schema
gains new fields at tags ≥ 15 or on existing messages, the local schema
must be updated to keep parity.

TODO: decode V4 PVs into their specific normative types (``NTScalar``,
``NTScalarArray``, ``NTNDArray``, ``NTEnum``, ``NTTable``, ``NTMatrix``,
``NTMultiChannel``, ``NTAttribute``, ``NTAggregate``, ``NTURI``) instead of
treating them as opaque bytes. The archiver stores v4 data as a serialised
pvData structure inside ``V4GenericBytes.val``; decoding it requires p4p to
reconstruct the ``Value``, then routing through the existing p4p → pandas
pipeline in :mod:`csml_data.convert.p4p2pandas`.

TODO: investigate the ``sint32`` vs ``int16`` ambiguity in ``ScalarShort``
and ``VectorShort`` (see inline notes in ``_EPICSEvent.proto``). The proto
declares ``val`` as ``sint32`` for these messages, but EPICS DBR_SHORT is
16-bit — so the wire payload carries 32-bit-encoded integers whose
meaningful range is ``int16``. It's unclear whether the extra width is a
deliberate Java-side choice (protobuf lacks a native 16-bit type), archiver
legacy, or a bug that silently widens values on write-back. ``ArchiveChunk``
currently raises :exc:`NotImplementedError` for these payload types until
this is resolved.

TODO: support ``VectorEnum``. A waveform-of-enum value is a sequence of
enum indices with a shared set of choices, but numpy arrays can't hold
pandas ``Categorical`` values and pandas ``Categorical`` is 1-D only — so
there's no direct ``object``-free storage for a per-row array of
categoricals. ``ArchiveChunk`` currently raises :exc:`NotImplementedError`
for this payload type. Options to explore: (a) store as an ``Array[Int]``
column of indices plus a separate ``choices`` column, paralleling how
:class:`~csml_data.schema.normative_types.Enum` works in the normative
type system; (b) use a PyArrow ``list_<dictionary<string>>`` backing and
expose it as ``object``-dtype pandas; (c) defer until the v4 ``NTEnum``
waveform path exists (see above TODO) and route v3 enum waveforms through
the same machinery.

FUTURE: make optional metadata fields actually optional in the normative
type schema and p4p mapping, so absent values can be omitted from decoder
output rather than padded with nulls. For example
:class:`~csml_data.schema.normative_types.Time` declares ``userTag`` as a
required ``Int``, which forces every decoded row to carry a
``timeStamp.userTag`` column filled with ``0`` even when the archiver never
populated it; the same problem exists for other "rarely used" fields like
``Alarm.status`` sub-codes and the optional ``Display`` / ``Control``
blocks. The fix involves marking these fields ``Optional[T]`` in
:mod:`csml_data.schema.normative_types`, teaching
:mod:`csml_data.convert._p4p_types` to omit unset fields when building p4p
values, and updating the decoder to skip columns whose source field is
absent instead of materialising a null-only column.

TODO: verify how the archiver populates ``severity`` and ``status`` on
records returned by statistical processing operators (``mean``, ``std``,
``min``, ``max``, ``median``, ``variance``, ``count``, …) on
``get_archived_data``. For sample-based operators (``firstSample``,
``lastSample``, ``nth``) the bin record corresponds to a real sample so
its alarm fields are meaningful. For statistical operators the emitted
record is a synthesised value with no natural alarm state, and the
archiver userguide does not document what it places in these fields.
The most likely behaviour is ``severity = status = 0`` (NO_ALARM /
NO_STATUS), but this needs empirical verification (call
``get_archived_data(..., operator="mean_600")`` over a window known to
contain alarm events and inspect ``alarm.severity``) or a read of the
upstream Archiver Appliance post-processor source
(``org.epics.archiverappliance.retrieval.postprocessors``). Until
verified, the decoder passes whatever the archiver returns straight
through to the DataFrame, so callers should not rely on
``alarm.severity`` / ``alarm.status`` for aggregated bins.

TODO: handle value-type changes induced by processing operators on
``get_archived_data``. The archiver picks the protobuf payload
type to match the operator's output rather than the source PV — e.g.
``mean(enum_pv)`` returns ``ScalarDouble`` because the mean of enum
indices is a float, and ``min(int_pv)`` / ``max(int_pv)`` may also be
widened. The decoder maps the payload type to the ``value`` column
dtype and to ``self.value_type``, so an operator-induced type change
silently changes the DataFrame schema: enum PVs aggregated with
``mean`` lose their ``CategoricalDtype`` mapping, and the
``ENUM_*`` headers in ``ArchiveChunk.static_metadata`` are no
longer consulted because ``ArchiveChunk.name`` is no longer
``"ScalarEnum"``. The fix likely needs (a) per-operator semantic
classification (sample-preserving vs aggregating-numeric vs
counting-int) and (b) a way to either re-attach the original
categories on top of the returned numeric values where it makes
sense (``firstSample`` / ``lastSample`` / ``nth`` / ``min`` / ``max``
on an enum should plausibly stay categorical) or to surface a
warning when the type silently changes. Empirical verification
against a real archiver is needed first.
"""

from functools import cached_property

import numpy as np
import pandas as pd  # type: ignore
import pyarrow as pa  # type: ignore
from ptars import HandlerPool

from csml_data import _environment as env
from csml_data.archive import _environment as archive_env
from csml_data.archive import _EPICSEvent_pb2
from csml_data.archive._client import normalize_archiver_response

_PAYLOAD_TYPE_NAMES = [
    "ScalarString",
    "ScalarShort",
    "ScalarFloat",
    "ScalarEnum",
    "ScalarByte",
    "ScalarInt",
    "ScalarDouble",
    "VectorString",
    "VectorShort",
    "VectorFloat",
    "VectorEnum",
    "VectorChar",
    "VectorInt",
    "VectorDouble",
    "V4GenericBytes",
]
"""Protobuf message names indexed by ``PayloadInfo.type`` enum value."""

_ESCAPE = b"\x1b"
_NEW_LINE = b"\x0a"
_CARRIAGE_RETURN = b"\x0d"

_UNESCAPE_MAP = (
    (_ESCAPE + b"\x03", _CARRIAGE_RETURN),
    (_ESCAPE + b"\x02", _NEW_LINE),
    (_ESCAPE + b"\x01", _ESCAPE),
)


def _unescape_protobuf(b: bytes) -> bytes:
    """Remove the Archiver Appliance escape sequences from a protobuf line.

    The archiver escapes newline (0x0a), carriage return (0x0d), and escape
    (0x1b) bytes within serialised protobuf records so that newlines can be
    used as record delimiters in the raw response stream.

    Args:
        b: A single escaped protobuf record.

    Returns:
        The unescaped protobuf bytes.
    """
    for old, new in _UNESCAPE_MAP:
        b = b.replace(old, new)
    return bytes(b)


def _decode_protobuf(payloads, descriptor):
    """Decode a list of serialised protobuf payloads into a PyArrow RecordBatch.

    Args:
        payloads: List of raw protobuf bytes, one per record.
        descriptor: The protobuf ``Descriptor`` for the message type.

    Returns:
        A ``pa.RecordBatch`` with one row per payload.
    """
    pool = HandlerPool([descriptor.file])
    handler = pool.get_for_message(descriptor)
    record_batch = handler.list_to_record_batch(payloads)
    return record_batch


MetadataValue = dict[str, str | float | int | bool]
"""Type alias for a single parsed metadata entry from archiver headers."""


class ArchiveChunk:
    """A decoded chunk of archived data from a single year partition.

    The Archiver Appliance returns data split by year boundaries, each with
    its own ``PayloadInfo`` header.  An ``ArchiveChunk`` wraps one such
    partition and provides lazy access to static/dynamic metadata, normative
    type column mapping, and connection-loss events.

    Attributes:
        data: DataFrame with value, alarm, and timestamp columns.
        fieldvalues: Per-row field metadata from the archiver (e.g. EGU changes).
        payloadinfo: The parsed ``PayloadInfo`` struct for this chunk.
        name: Protobuf message name (e.g. ``"ScalarDouble"``).
        scalar_type: NumPy dtype for the value column.
    """

    def __init__(
        self,
        data: pd.DataFrame,
        fieldvalues: pd.Series,
        payloadinfo: pa.StructArray,
        name: str,
        scalar_type: type[np.generic],
    ):
        self.data = data
        self.fieldvalues = fieldvalues
        self.payloadinfo = payloadinfo
        self.name = name
        self.scalar_type = scalar_type

        if self.name == "VectorEnum":
            raise NotImplementedError(
                "VectorEnum is not implemented because categorical data cannot be used "
                "in numpy arrays."
            )

        if self.name in ("ScalarShort", "VectorShort"):
            raise NotImplementedError(
                "Short datatype is not implemented. Field 'val' is defined as a sint32 "
                "in the proto file, but should be int16."
            )

    @classmethod
    def build_timestamp_index(cls, year, seconds, nanos):
        """Construct a timezone-aware timestamp index from archiver time fields.

        Args:
            year: Year from ``PayloadInfo``.
            seconds: Seconds into the year for each event.
            nanos: Sub-second nanoseconds for each event.

        Returns:
            A pandas DatetimeIndex named ``"timeStamp.value"``.
        """
        result = (
            pd.Timestamp(str(year), tz="UTC")
            + pd.to_timedelta(seconds, unit="s")
            + pd.to_timedelta(nanos, "ns")
        ).astype(env.TIMEZONE_DATATYPE)
        result.name = "timeStamp.value"
        return result

    @classmethod
    def from_record_batch(
        cls,
        batch: pa.RecordBatch,
        payloadinfo: pa.StructArray,
        name: str,
    ):
        """Create an ArchiveChunk from a decoded protobuf RecordBatch.

        Renames columns to p4p-compliant names, builds the timestamp index,
        extracts per-row field metadata, and converts enum values to
        categoricals.

        Args:
            batch: Decoded protobuf records as a PyArrow RecordBatch.
            payloadinfo: Parsed ``PayloadInfo`` struct for this chunk.
            name: Protobuf message name (e.g. ``"ScalarDouble"``).

        Returns:
            A new ``ArchiveChunk`` instance.
        """
        # Build the final DataFrame in one shot from selected columns,
        # avoiding repeated inplace mutations (drop/rename/pop/set_index).
        pandas_data = batch.to_pandas()

        timestamp = cls.build_timestamp_index(
            payloadinfo["year"],
            pandas_data["secondsintoyear"],
            pandas_data["nano"],
        )
        fieldvalues = pandas_data["fieldvalues"]

        n = len(pandas_data)
        columns = {
            "value": pandas_data["val"].values,
            "alarm.severity": pandas_data["severity"].values,
            "alarm.status": pandas_data["status"].values,
            "alarm.message": pd.array([""] * n, dtype="string"),
            "timeStamp.userTag": np.zeros(n, dtype=np.int32),
        }
        data = pd.DataFrame(columns, index=timestamp)

        arrow_type = batch.schema.field("val").type
        if isinstance(arrow_type, pa.ListType):
            arrow_type = arrow_type.value_type
        scalar_type = arrow_type.to_pandas_dtype()

        self = cls(data, fieldvalues, payloadinfo, name, scalar_type)
        if isinstance(self.value_type, pd.CategoricalDtype):
            self.data["value"] = pd.Categorical.from_codes(
                self.data["value"],  # type: ignore[arg-type]
                dtype=self.value_type,
            )

        return self

    def _resolve_metadata_key(self, key):
        """Look up a single metadata key, checking static then dynamic sources.

        For dynamic metadata, values are forward-filled; if all non-null values
        are identical, the scalar is returned instead of the series.

        Args:
            key: The EPICS field name (e.g. ``"EGU"``, ``"PREC"``).

        Returns:
            The metadata value, a forward-filled Series, or None if not found.
        """
        if key in self.static_metadata:
            return self.static_metadata[key]
        if key in self.dynamic_metadata:
            result = self.dynamic_metadata[key].ffill()
            one = result.dropna().drop_duplicates()
            if len(one) == 1:
                return one.iloc[0]
            return result
        return None

    def resolve_metadata(self, *args):
        """Resolve multiple metadata keys, filtering out NaN and None values.

        Args:
            *args: EPICS field names to resolve.

        Returns:
            Dict mapping field names to their resolved values.
        """
        result = ((k, self._resolve_metadata_key(k)) for k in args)
        return {
            k: v
            for k, v in result
            if not (isinstance(v, float) and np.isnan(v) or (v is None))
        }

    @cached_property
    def static_metadata(self) -> dict[str, MetadataValue]:
        """Metadata from the ``PayloadInfo`` headers (constant for the chunk)."""
        return {
            k: normalize_archiver_response(v) for k, v in self.payloadinfo["headers"]
        }

    @cached_property
    def dynamic_metadata(self) -> pd.DataFrame:
        """Per-event metadata from archiver field values (may vary per row).

        Built column-oriented: one list per field, then ``pd.DataFrame``
        from the column dict — avoids creating one Python dict per row.
        Rows with missing keys are filled with ``None``.
        """
        columns: dict[str, list] = {}
        for i, row in enumerate(self.fieldvalues):
            for k, v in row:
                col = columns.get(k)
                if col is None:
                    # First time seeing this key — backfill with None
                    col = [None] * i
                    columns[k] = col
                col.append(normalize_archiver_response(v))
            # Pad columns that didn't appear in this row
            for col in columns.values():
                if len(col) == i:
                    col.append(None)
        if not columns:
            return pd.DataFrame(index=self.data.index)
        return pd.DataFrame(columns, index=self.data.index)

    @cached_property
    def value_type(self):
        """The pandas dtype for the value column.

        Returns ``CategoricalDtype`` for ``ScalarEnum``, otherwise the NumPy
        scalar type inferred from the Arrow schema.
        """
        if self.name == "ScalarEnum":
            categories_keys = sorted(
                k for k in self.static_metadata if k.startswith("ENUM_")
            )
            categories = [self.static_metadata[k] for k in categories_keys]
            value_type = pd.CategoricalDtype(categories, ordered=True)
            return value_type
        return self.scalar_type

    DISPLAY_FORM_TYPE = pd.CategoricalDtype(
        categories=[
            "Default",
            "String",
            "Binary",
            "Decimal",
            "Hex",
            "Exponential",
            "Engineering",
        ],
        ordered=True,
    )
    """Ordered categorical type for the ``display.form`` field."""

    @cached_property
    def display_metadata(self):
        """Display metadata (limits, units, precision) as p4p-compliant columns.

        Returns:
            Dict of ``display.*`` column names to values, or empty dict if
            no display metadata is available.
        """
        metadata = self.resolve_metadata("PREC", "EGU", "LOPR", "HOPR", "DESC")
        if metadata:
            display = {
                "display.limitLow": self.scalar_type(metadata.get("LOPR", 0)),
                "display.limitHigh": self.scalar_type(metadata.get("HOPR", 0)),
                "display.description": metadata.get("DESC", ""),
                "display.units": metadata.get("EGU", ""),
                "display.precision": np.int32(metadata.get("PREC", 0)),  # type: ignore
                "display.form": self.DISPLAY_FORM_TYPE.categories[0],
            }
            return display
        return {}

    @cached_property
    def control_metadata(self):
        """Control metadata (drive limits) as p4p-compliant columns.

        Returns:
            Dict of ``control.*`` column names to values, or empty dict if
            no control metadata is available.
        """
        metadata = self.resolve_metadata("DRVL", "DRVH")
        if metadata:
            control = {
                "control.limitLow": self.scalar_type(metadata.get("DRVL", 0)),
                "control.limitHigh": self.scalar_type(metadata.get("DRVH", 0)),
                "control.minStep": self.scalar_type(0),
            }
            return control
        return {}

    @cached_property
    def alarm_metadata(self):
        """Value alarm metadata (thresholds, severities) as p4p-compliant columns.

        Returns:
            Dict of ``valueAlarm.*`` column names to values, or empty dict if
            no alarm metadata is available.
        """
        metadata = self.resolve_metadata("LOLO", "LOW", "HIGH", "HIHI")

        if metadata:
            value_alarm = {
                "valueAlarm.active": False,
                "valueAlarm.lowAlarmLimit": self.scalar_type(metadata.get("LOLO", 0)),
                "valueAlarm.lowWarningLimit": self.scalar_type(metadata.get("LOW", 0)),
                "valueAlarm.highWarningLimit": self.scalar_type(
                    metadata.get("HIGH", 0)
                ),
                "valueAlarm.highAlarmLimit": self.scalar_type(metadata.get("HIHI", 0)),
                "valueAlarm.lowAlarmSeverity": np.int32(0),
                "valueAlarm.lowWarningSeverity": np.int32(0),
                "valueAlarm.highWarningSeverity": np.int32(0),
                "valueAlarm.highAlarmSeverity": np.int32(0),
                "valueAlarm.hysteresis": np.float64(0),
            }
            return value_alarm
        return {}

    @cached_property
    def normative_type_metadata(self):
        """Combined display, control, and alarm metadata as p4p-compliant columns."""
        metadata = {}
        metadata.update(**self.display_metadata)
        metadata.update(**self.control_metadata)
        metadata.update(**self.alarm_metadata)
        return metadata

    @cached_property
    def lost_connections(self) -> pd.DataFrame | None:
        """Connection loss/regain timestamps extracted from dynamic metadata.

        Returns:
            DataFrame with ``lost_connection.from``, ``lost_connection.to``,
            and/or ``lost_connection.startup`` columns, or None if no
            connection events are present.
        """
        title = "lost_connection"
        series: list[pd.Series] = []
        # Chained astype beats pd.to_datetime here: int64 is reinterpreted as
        # datetime64[s,UTC] in-place, then a single pass scales to ns and
        # shifts tz. pandas-stubs only type DatetimeTZDtype's first arg as
        # "ns", so the "s"/"us"/"ms" literals need a type: ignore.
        if "cnxlostepsecs" in self.dynamic_metadata:
            start = (
                self.dynamic_metadata["cnxlostepsecs"]
                .astype(pd.DatetimeTZDtype("s", tz="UTC"))  # type: ignore[arg-type]
                .astype(env.TIMEZONE_DATATYPE)
            )
            start = start.rename(".".join([title, "from"]))
            series.append(start)

        if "cnxregainedepsecs" in self.dynamic_metadata:
            stop = (
                self.dynamic_metadata["cnxregainedepsecs"]
                .astype(pd.DatetimeTZDtype("s", tz="UTC"))  # type: ignore[arg-type]
                .astype(env.TIMEZONE_DATATYPE)
            )
            stop = stop.rename(".".join([title, "to"]))
            series.append(stop)

        if "startup" in self.dynamic_metadata:
            startup = self.dynamic_metadata["startup"]
            startup = startup.rename(".".join([title, "startup"]))
            series.append(startup)

        if len(series) > 1:
            result = pd.concat(series, axis=1)
            return result
        if len(series) == 1:
            return series[0].to_frame()
        return None

    def apply_normative_metadata(self):
        """Add normative type metadata columns to ``self.data`` in-place."""
        for c, v in self.normative_type_metadata.items():
            self.data[c] = v
        if "display.form" in self.data.columns:
            self.data["display.form"] = pd.Categorical(
                self.data["display.form"], dtype=self.DISPLAY_FORM_TYPE
            )

    def apply_lost_connections(self):
        """Add connection loss/regain columns to ``self.data`` in-place."""
        if self.lost_connections is None:
            return
        for c in self.lost_connections.columns:
            self.data[c] = self.lost_connections[c]


def _decode_raw_response(
    content: bytes, include_metadata=False, include_lost_connections=False
) -> list[ArchiveChunk]:
    """Decode the raw bytes from an Archiver Appliance retrieval response.

    The response contains one or more year-partitioned chunks, each starting
    with a ``PayloadInfo`` header followed by event records, separated by
    double newlines.

    Args:
        content: Raw bytes from the archiver's ``getData.raw`` endpoint.
        include_metadata: If True, apply normative type metadata to each chunk.
        include_lost_connections: If True, apply connection loss columns.

    Returns:
        List of decoded ``ArchiveChunk`` objects.
    """
    batches: list[ArchiveChunk] = []
    for chunk in content.split(b"\n\n"):
        records = [_unescape_protobuf(line) for line in chunk.strip().split(b"\n")]
        payloadinfo_record = records.pop(0)
        if records:
            payloadinfo = _decode_protobuf(
                [payloadinfo_record], _EPICSEvent_pb2.PayloadInfo.DESCRIPTOR
            ).to_struct_array()[0]
            descriptor = getattr(
                _EPICSEvent_pb2, _PAYLOAD_TYPE_NAMES[payloadinfo["type"]]
            ).DESCRIPTOR
            decoded = _decode_protobuf(records, descriptor)
            batch = ArchiveChunk.from_record_batch(
                decoded,
                payloadinfo,
                descriptor.name,
            )
            if include_metadata:
                batch.apply_normative_metadata()
            if include_lost_connections:
                batch.apply_lost_connections()
            batches.append(batch)
    return batches


def _fetch_and_decode(
    pv: str,
    start: str | pd.Timestamp,
    stop: str | pd.Timestamp | None,
    include_metadata=False,
    include_lost_connection=False,
    host: str | None = None,
    operator: str | None = None,
):
    """Fetch raw data from the archiver and decode it into ArchiveChunks.

    Args:
        pv: PV name to retrieve.
        start: Start time (ISO string or Timestamp).
        stop: End time (ISO string or Timestamp).
        include_metadata: If True, apply normative type metadata.
        include_lost_connection: If True, apply connection loss columns.
        host: Archiver hostname override. If None, auto-discovered from PV.
        operator: Archiver-side processing operator (e.g. ``"mean_3600"``).
            When set, the PV is wrapped as ``"<operator>(<pv>)"`` so the
            archiver applies the operator before returning data.

    Returns:
        List of decoded ``ArchiveChunk`` objects.
    """
    begin = env.timestamp(start).isoformat()
    end = env.timestamp(stop).isoformat()
    archiver = archive_env.get_archiver(host or pv)

    if operator:
        pv = f"{operator}({pv})"
    raw_data = archiver.get_data_raw(
        pv, begin, end, fetchLatestMetadata="true", stream="true"
    )
    batches = _decode_raw_response(raw_data, include_metadata, include_lost_connection)

    return batches


def get_archived_data(
    pv: str,
    start: str | pd.Timestamp,
    stop: str | pd.Timestamp | None,
    include_metadata=False,
    include_lost_connection=False,
    host: str | None = None,
    operator: str | None = None,
):
    """Retrieve archived data from an EPICS Archiver Appliance as a DataFrame.

    Fetches protobuf-encoded data for the given PV and time range, decodes it,
    and returns a pandas DataFrame with p4p-compliant column names indexed by
    ``timeStamp.value``.

    Two environment variables, read at import time, configure connectivity
    and timestamp handling:

    * ``ARCHIVER_HOSTS`` -- JSON-encoded list of Archiver Appliance hostnames
      to query when ``host`` is not set. Without it, callers must pass
      ``host=`` explicitly. Example::

          ARCHIVER_HOSTS='[
              "archiver-01.slac.stanford.edu",
              "archiver-02.slac.stanford.edu"
          ]'

    * ``TIMEZONE`` -- IANA timezone name used when localising returned
      timestamps (defaults to ``UTC``). Set this to your site's timezone
      (e.g. ``Europe/Stockholm``) so DataFrame timestamps render in local
      time.

    Args:
        pv: PV name to retrieve.
        start: Start time as ISO 8601 string or pandas Timestamp.
        stop: End time as ISO 8601 string or pandas Timestamp.
        include_metadata: If True, add display, control, and alarm columns
            derived from EPICS metadata fields (PREC, EGU, LOPR, etc.).
        include_lost_connection: If True, add columns for connection
            loss/regain timestamps and IOC startup events.
        host: Archiver hostname. If None, the archiver is auto-discovered
            by querying hosts in the ``ARCHIVER_HOSTS`` environment variable.
        operator: Optional Archiver Appliance processing operator. When set,
            the PV is wrapped as ``"<operator>(<pv>)"`` so the archiver
            performs the operation server-side before returning data.
            Statistical operators bin samples by epoch-seconds integer
            division; the bin width defaults to 900 seconds (15 minutes) and
            can be overridden with an ``_<seconds>`` suffix (e.g.
            ``"mean_3600"`` bins by hour). Supported operators include:

            * sparsification — ``firstSample``, ``lastSample``,
              ``firstFill``, ``lastFill``, ``nth``;
            * summary statistics — ``mean``, ``median``, ``min``, ``max``,
              ``std``, ``variance``, ``popvariance``, ``count``, ``ncount``;
            * distribution shape — ``jitter``, ``kurtosis``, ``skewness``;
            * outlier handling — ``ignoreflyers``, ``flyers``.

            See the EPICS Archiver Appliance userguide section "Processing
            of data" for the full list and exact semantics.

            .. note::

               The ``alarm.severity`` and ``alarm.status`` columns are
               populated from the archiver's response verbatim. For
               sample-based operators (``firstSample``, ``lastSample``,
               ``nth``) they reflect the actual sample's alarm state; for
               statistical operators (``mean``, ``std``, …) the archiver
               returns synthesised records and the meaning of these
               fields is not currently verified.

               Aggregating operators may also change the value's dtype
               relative to the underlying PV — e.g. ``mean(enum_pv)``
               returns ``float64`` rather than the enum's
               ``CategoricalDtype``, because the archiver picks the
               payload type to match the operator's output. The
               decoder preserves whatever type the archiver sends.

               See the module-level TODOs in
               :mod:`csml_data.archive._decoder` for the open
               investigation on both points.

    Returns:
        A pandas DataFrame with value, alarm, and timestamp columns.
        Returns an empty DataFrame if no data is available.
    """
    batches = _fetch_and_decode(
        pv, start, stop, include_metadata, include_lost_connection, host, operator
    )

    if not batches:
        return pd.DataFrame()

    frames = [batch.data for batch in batches]

    if len(frames) > 1:
        return pd.concat(frames, axis=0)
    return frames[0]
