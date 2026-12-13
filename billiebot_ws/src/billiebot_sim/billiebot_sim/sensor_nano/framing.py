"""Sensor Nano record framing as the firmware emits it (SW §12.4; sensor_nano.ino emitRecord()).

    <TYPE>,<seq>,<t_us>,<fields...>*<CRC>\\n

CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, no reflection, no final XOR) over every byte before
'*', as four upper-case hexadecimal digits, then a single LF (Serial.write, not println). The boot
self-check failure line is the only CR LF line (Serial.println). This is an emitter written from the
firmware source; it does not import or copy the host parser of billiebot_sensor_tests, which the
tests use as an independent consumer.
"""

from __future__ import annotations

from ..cint import f32

CRC_CHECK_INPUT = b"123456789"
CRC_CHECK_VALUE = 0x29B1
SELF_CHECK_FAILURE_LINE = b"E,crc16_self_check_failed\r\n"
LINE_BUF_LEN = 160
_HEX = "0123456789ABCDEF"


def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def dtostrf(value: float, decimals: int) -> str:
    """dtostrf(value, 1, decimals) on an IEEE single-precision value.

    Fidelity note: the digits are those of correct rounding of the single-precision value; avr-libc's
    conversion routine is not reproduced bit for bit, so the last digit can differ in rare halfway
    cases. Field order, decimals, sign and framing are exact.
    """
    return f"{f32(value):.{decimals}f}"


def frame(payload: str) -> bytes:
    """Close a payload with '*', its CRC and LF, as emitRecord() does."""
    raw = payload.encode("ascii")
    if len(raw) + 6 >= LINE_BUF_LEN:
        raise ValueError("record longer than the firmware line buffer (emitRecord() would refuse it)")
    crc = crc16_ccitt_false(raw)
    return raw + b"*" + "".join(_HEX[(crc >> s) & 0xF] for s in (12, 8, 4, 0)).encode("ascii") + b"\n"
