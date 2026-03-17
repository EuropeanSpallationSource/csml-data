from functools import cached_property

import numpy as np
import pandas as pd  # type: ignore
import pyarrow as pa  # type: ignore
from ptars import HandlerPool

from csml_data.archive import EPICSEvent_pb2
from csml_data.archive._client import fix_json_incomplete_loads
from csml_data import _environment as env
from csml_data.archive import _environment as archive_env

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

_ESCAPE = b"\x1b"
_NEW_LINE = b"\x0a"
_CARRIAGE_RETURN = b"\x0d"

_UNESCAPE_MAP = (
    (_ESCAPE + b"\x03", _CARRIAGE_RETURN),
    (_ESCAPE + b"\x02", _NEW_LINE),
    (_ESCAPE + b"\x01", _ESCAPE),
)


def _unescape_protobuf(b: bytes) -> bytes:
    for old, new in _UNESCAPE_MAP:
        b = b.replace(old, new)
    return bytes(b)


def _decode_protobuf(payloads, descriptor):
    pool = HandlerPool([descriptor.file])
    handler = pool.get_for_message(descriptor)
    record_batch = handler.list_to_record_batch(payloads)
    return record_batch


MetadataValue = dict[str, str | float | int | bool]


class ArchiveChunk:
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
        result = (
            pd.Timestamp(str(year), tz="UTC")
            + pd.to_timedelta(seconds, unit="s")
            + pd.to_timedelta(nanos, "ns")
        ).astype(env.TIMEZONE_DATATYPE)
        result.name = "timeStamp.value"
        return result

    @classmethod
    def from_record_batch(cls, batch: pa.RecordBatch, payloadinfo: pa.StructArray, name: str):
        data = batch.to_pandas()

        data.drop(["fieldactualchange", "repeatcount"], axis=1, inplace=True)
        data.rename(
            columns={
                "val": "value",
                "severity": "alarm.severity",
                "status": "alarm.status",
            },
            inplace=True,
        )
        data["alarm.message"] = ""
        data["timeStamp.userTag"] = np.int32(0)

        timestamp = cls.build_timestamp_index(
            payloadinfo["year"],
            data.pop("secondsintoyear"),
            data.pop("nano"),
        )

        data.set_index(timestamp, inplace=True)

        fieldvalues = data.pop("fieldvalues")

        arrow_type = batch.schema.field("val").type
        if isinstance(arrow_type, pa.ListType):
            arrow_type = arrow_type.value_type
        scalar_type = arrow_type.to_pandas_dtype()

        self = cls(data, fieldvalues, payloadinfo, name, scalar_type)
        if isinstance(self.value_type, pd.CategoricalDtype):
            self.data["value"] = pd.Categorical.from_codes(
                self.data["value"], dtype=self.value_type
            )

        return self

    def _resolve_metadata_key(self, key):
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
        result = ((k, self._resolve_metadata_key(k)) for k in args)
        return {
            k: v
            for k, v in result
            if not (isinstance(v, float) and np.isnan(v) or (v is None))
        }

    @cached_property
    def static_metadata(self) -> dict[str, MetadataValue]:
        return {k: fix_json_incomplete_loads(v) for k, v in self.payloadinfo["headers"]}

    @cached_property
    def dynamic_metadata(self) -> pd.DataFrame:
        records = [
            {k: fix_json_incomplete_loads(v) for k, v in row}
            for row in self.fieldvalues
        ]
        return pd.DataFrame.from_records(records, index=self.data.index)

    @cached_property
    def value_type(self):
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

    @cached_property
    def display_metadata(self):
        metadata = self.resolve_metadata("PREC", "EGU", "LOPR", "HOPR", "DESC")
        if metadata:
            display = {
                "display.limitLow": self.scalar_type(metadata.get("LOPR", 0)),
                "display.limitHigh": self.scalar_type(metadata.get("HOPR", 0)),
                "display.description": metadata.get("DESC", ""),
                "display.units": metadata.get("EGU", ""),
                "display.precision": np.int32(metadata.get("PREC", 0)),
                "display.form": self.DISPLAY_FORM_TYPE.categories[0],
            }
            return display
        return {}

    @cached_property
    def control_metadata(self):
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
        metadata = {}
        metadata.update(**self.display_metadata)
        metadata.update(**self.control_metadata)
        metadata.update(**self.alarm_metadata)
        return metadata

    @cached_property
    def lost_connections(self):
        title = "lost_connection"
        series: list[pd.Series] = []
        if "cnxlostepsecs" in self.dynamic_metadata:
            start = (
                self.dynamic_metadata["cnxlostepsecs"]
                .astype(pd.DatetimeTZDtype("s", tz="UTC"))
                .astype(env.TIMEZONE_DATATYPE)
            )
            start = start.rename(".".join([title, "from"]))
            series.append(start)

        if "cnxregainedepsecs" in self.dynamic_metadata:
            stop = (
                self.dynamic_metadata["cnxregainedepsecs"]
                .astype(pd.DatetimeTZDtype("s", tz="UTC"))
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
        for c, v in self.normative_type_metadata.items():
            self.data[c] = v
        if "display.form" in self.data.columns:
            self.data["display.form"] = pd.Categorical(
                self.data["display.form"], dtype=self.DISPLAY_FORM_TYPE
            )

    def apply_lost_connections(self):
        if self.lost_connections is None:
            return
        for c in self.lost_connections.columns:
            self.data[c] = self.lost_connections[c]


def _decode_raw_response(
    content: bytes, include_metadata=False, include_lost_connections=False
) -> list[ArchiveChunk]:
    batches: list[ArchiveChunk] = []
    for chunk in content.split(b"\n\n"):
        records = [_unescape_protobuf(line) for line in chunk.strip().split(b"\n")]
        payloadinfo_record = records.pop(0)
        if records:
            payloadinfo = _decode_protobuf(
                [payloadinfo_record], EPICSEvent_pb2.PayloadInfo.DESCRIPTOR
            ).to_struct_array()[0]
            descriptor = getattr(
                EPICSEvent_pb2, _PAYLOAD_TYPE_NAMES[payloadinfo["type"]]
            ).DESCRIPTOR
            decoded = _decode_protobuf(records, descriptor)
            batch = ArchiveChunk.from_record_batch(decoded, payloadinfo, descriptor.name)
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
):
    begin = env.timestamp(start).isoformat()
    end = env.timestamp(stop).isoformat()
    archiver = archive_env.get_archiver(host or pv)

    # metadata = "true" if include_lost_connection or include_metadata else "false"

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
):
    """Retrieve p4p compliant data from the archiver."""
    batches = _fetch_and_decode(
        pv, start, stop, include_metadata, include_lost_connection, host
    )

    if not batches:
        return pd.DataFrame()

    frames = [batch.data for batch in batches]

    if len(frames) > 1:
        return pd.concat(frames, axis=0)
    return frames[0]
