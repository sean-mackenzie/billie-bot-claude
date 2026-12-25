"""Sensor Nano protocol for the bench analysis tools: the production decoder, re-exported.

The decoder lives in billiebot_base.sensor_protocol (moved in INC-3, issue #43). This module only keeps
the import path of the bench tools and tests, and `build_line`, which hand-builds a stimulus line. It is
not an independent check of the decoder: those are the known-answer frames in billiebot_base/test and
the frame checks of the simulator and E2 tests.
"""

from collections.abc import Sequence

from billiebot_base.sensor_protocol import (  # noqa: F401 - re-exported
    CRC16_CHECK_INPUT,
    CRC16_CHECK_VALUE,
    CRC16_INIT,
    CRC16_POLY,
    RECORD_TYPES,
    SEQ_RESTART_THRESHOLD,
    UINT32_MODULUS,
    BarometerRecord,
    BatteryRecord,
    CrcError,
    ImuRecord,
    MagnetometerRecord,
    MalformedRecordError,
    ProtocolError,
    RangeError,
    Record,
    SerialLineAssembler,
    StatusRecord,
    StreamStats,
    crc16_ccitt_false,
    parse_line,
)


def build_line(record_type: str, fields: Sequence) -> str:
    """A payload plus its CRC suffix, without the line feed."""
    payload = ','.join([record_type] + [str(f) for f in fields])
    return f"{payload}*{crc16_ccitt_false(payload.encode('ascii')):04X}"
