"""Sensor Nano serial protocol, host side (SW §12.4, §14.4, §14.6; V2-IF-008; IF-SER-SN). No ROS.

The one decoder of the framed ASCII stream, used by sensor_nano_driver and by the bench analysis tools
(billiebot_sensor_tests.sensor_nano.protocol re-exports it). Moved from that package and made stricter:

  * the length limit applies to the raw line, before anything is stripped, and an overlong line is
    discarded through its line feed: its tail is never taken for a record;
  * nothing is stripped or repaired: white space, a sign on an unsigned number, an exponent, `nan`, an
    underscore or a lower-case CRC digit makes the line malformed;
  * values are checked against what the device can produce (ADC 0..1023, quaternion norm, calibration
    status 0..3, flags 0/1, and the measuring ranges of the sensor registers);
  * a fall of the device time is a counter wrap only when the elapsed time fits; otherwise it is a reset.

    <TYPE>,<seq>,<t_us>,<fields...>*<CRC>\n      CRC-16/CCITT-FALSE over the characters before '*'
    E,crc16_self_check_failed\r\n               the only unframed line (boot self-check failure)

Magnetometer values are microtesla on the wire; angular rates rad/s; accelerations m/s^2 with gravity.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Optional

CRC16_POLY = 0x1021
CRC16_INIT = 0xFFFF
#: Published check value of CRC-16/CCITT-FALSE; the firmware's boot self-check uses the same constant.
CRC16_CHECK_INPUT = b'123456789'
CRC16_CHECK_VALUE = 0x29B1
#: seq and micros() are both uint32 on the ATmega328P.
UINT32_MODULUS = 1 << 32
#: A forward sequence jump larger than this is a restart or another device, not lost records: at about
#: 68 records/s it would be more than four hours of continuous loss.
SEQ_RESTART_THRESHOLD = 1_000_000
#: Longest accepted raw line. The firmware's own line buffer holds 160 characters.
MAX_LINE_LENGTH = 512
RECORD_TYPES = ('I', 'B', 'P', 'M', 'S')
SELF_CHECK_FAILURE = 'E,crc16_self_check_failed'


class ProtocolError(ValueError):
    """Base class for every rejected line. Carries the offending text for the log."""

    def __init__(self, message: str, line: str = ''):
        super().__init__(message)
        self.line = line


class CrcError(ProtocolError):
    """Framing was intact but the checksum did not match -- corrupted in transit."""


class MalformedRecordError(ProtocolError):
    """Unknown type, wrong field count, unparseable number, or a non-finite value."""


class RangeError(MalformedRecordError):
    """Well formed, but a value the device cannot have produced."""


def crc16_ccitt_false(data: bytes) -> int:
    """CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, no input/output reflection, no final XOR.

    Byte-at-a-time so it reads the same as the firmware's crc16_update() helper.
    """
    crc = CRC16_INIT
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ CRC16_POLY) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


@dataclass(frozen=True)
class Record:
    """Fields common to every record type."""

    seq: int
    t_us: int


@dataclass(frozen=True)
class ImuRecord(Record):
    qw: float
    qx: float
    qy: float
    qz: float
    gx: float
    gy: float
    gz: float
    ax: float
    ay: float
    az: float
    cal_sys: int
    cal_gyr: int
    cal_acc: int
    cal_mag: int

    @property
    def quaternion(self) -> tuple:
        """(w, x, y, z), the BNO055 fusion quaternion in its native world frame.

        No axis remap is applied anywhere in firmware, parser or driver.
        """
        return (self.qw, self.qx, self.qy, self.qz)

    @property
    def angular_velocity(self) -> tuple:
        """(x, y, z) in rad/s."""
        return (self.gx, self.gy, self.gz)

    @property
    def linear_acceleration(self) -> tuple:
        """(x, y, z) in m/s^2, specific force *including* gravity."""
        return (self.ax, self.ay, self.az)


@dataclass(frozen=True)
class BatteryRecord(Record):
    #: Mean of the A0 samples accumulated since the previous battery record. Fractional
    #: because it is an average of 10-bit counts, so it can exceed 10-bit resolution.
    adc_mean: float


@dataclass(frozen=True)
class BarometerRecord(Record):
    pressure_pa: float
    temperature_c: float


@dataclass(frozen=True)
class MagnetometerRecord(Record):
    mx: float
    my: float
    mz: float

    @property
    def magnetic_field(self) -> tuple:
        """(x, y, z) in MICROTESLA, exactly as the firmware sent them.

        Not tesla: sensor_nano_driver applies the 1e-6 scale on the way to
        sensor_msgs/MagneticField. Do not "fix" that conversion to match a caller that
        assumed these were already tesla -- the wire unit is microtesla by design (see the
        module docstring).
        """
        return (self.mx, self.my, self.mz)


@dataclass(frozen=True)
class StatusRecord(Record):
    bno_ok: int
    bmp_ok: int
    fusion_mode: int
    i2c_errors: int
    imu_read_errors: int
    bmp_errors: int
    reinits: int
    imu_records_dropped: int


_UINT = re.compile(r'(?:0|[1-9][0-9]{0,9})\Z')
_DECIMAL = re.compile(r'-?(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,6})?\Z')
_CRC = re.compile(r'[0-9A-F]{4}\Z')

ADC_MAX = 1023.0
QUATERNION_NORM = (0.90, 1.10)          # the firmware's own acceptance window
# Full scale of the 16-bit sensor registers (16 LSB per deg/s, 100 LSB per m/s^2, 16 LSB per uT) and the
# firmware's plausibility window for the barometer: a value outside was not produced by the device.
GYRO_MAX, ACCEL_MAX, MAG_MAX = 35.75, 327.69, 2048.1
PRESSURE_RANGE, TEMPERATURE_RANGE = (30000.0, 110000.0), (-40.0, 85.0)


def _uint(upper: int):
    return (_UINT, int, 0, upper)


def _number(lower: float, upper: float):
    return (_DECIMAL, float, lower, upper)


_U16, _FLAG, _CAL = _uint(0xFFFF), _uint(1), _uint(3)
_UNIT, _GYRO = _number(-1.1, 1.1), _number(-GYRO_MAX, GYRO_MAX)
_ACCEL, _MAG = _number(-ACCEL_MAX, ACCEL_MAX), _number(-MAG_MAX, MAG_MAX)
#: type -> (dataclass, ((field, (grammar, converter, lowest, highest)), ...)) after the leading seq, t_us.
_SCHEMA = {
    'I': (ImuRecord, (
        ('qw', _UNIT), ('qx', _UNIT), ('qy', _UNIT), ('qz', _UNIT),
        ('gx', _GYRO), ('gy', _GYRO), ('gz', _GYRO),
        ('ax', _ACCEL), ('ay', _ACCEL), ('az', _ACCEL),
        ('cal_sys', _CAL), ('cal_gyr', _CAL), ('cal_acc', _CAL), ('cal_mag', _CAL))),
    'B': (BatteryRecord, (('adc_mean', _number(0.0, ADC_MAX)),)),
    'P': (BarometerRecord, (('pressure_pa', _number(*PRESSURE_RANGE)), ('temperature_c', _number(*TEMPERATURE_RANGE)))),
    'M': (MagnetometerRecord, (('mx', _MAG), ('my', _MAG), ('mz', _MAG))),
    'S': (StatusRecord, (
        ('bno_ok', _FLAG), ('bmp_ok', _FLAG), ('fusion_mode', _uint(0xFF)),
        ('i2c_errors', _U16), ('imu_read_errors', _U16), ('bmp_errors', _U16),
        ('reinits', _U16), ('imu_records_dropped', _U16))),
}
#: `S` counters that only a device reset can lower.
STATUS_COUNTERS = ('i2c_errors', 'imu_read_errors', 'bmp_errors', 'reinits', 'imu_records_dropped')


def _field(name: str, raw: str, rule: tuple, line: str):
    grammar, converter, lower, upper = rule
    if not grammar.match(raw):
        kind = 'an unsigned integer' if converter is int else 'a finite decimal number'
        raise MalformedRecordError(f'{name} is not {kind}: {raw[:24]!r}', line)
    value = converter(raw)
    if not lower <= value <= upper:
        raise RangeError(f'{name} is outside {lower:g}..{upper:g}: {raw}', line)
    return value


def record_type(record: Record) -> str:
    return next((k for k, (cls, _) in _SCHEMA.items() if type(record) is cls), '')


def is_self_check_failure(line: str) -> bool:
    """The boot self-check failure line, without its LF (the device ends it with CR LF)."""
    return line in (SELF_CHECK_FAILURE, SELF_CHECK_FAILURE + '\r')


def parse_line(line: str) -> Record:
    """Decode one line given without its LF. Raises CrcError, RangeError or MalformedRecordError."""
    if not line:
        raise MalformedRecordError('empty line', line)
    if not line.isascii():
        raise MalformedRecordError('line contains non-ASCII bytes', line)
    payload, sep, crc_text = line.rpartition('*')
    if not sep:
        raise MalformedRecordError('no CRC delimiter', line)
    if not _CRC.match(crc_text):
        raise MalformedRecordError(f'CRC field is not 4 hex digits: {crc_text[:12]!r}', line)
    actual = crc16_ccitt_false(payload.encode('ascii'))
    if actual != int(crc_text, 16):
        raise CrcError(f'CRC mismatch: got {actual:04X}, expected {crc_text}', line)
    parts = payload.split(',')
    if parts[0] not in _SCHEMA:
        raise MalformedRecordError(f'unknown record type {parts[0][:12]!r}', line)
    cls, spec = _SCHEMA[parts[0]]
    if len(parts) != 3 + len(spec):
        raise MalformedRecordError(f'{parts[0]} record has {len(parts)} fields, expected {3 + len(spec)}', line)
    values = {name: _field(f'{parts[0]}.{name}', raw, rule, line)
              for (name, rule), raw in zip((('seq', _uint(UINT32_MODULUS - 1)), ('t_us', _uint(UINT32_MODULUS - 1))) + spec,
                                           parts[1:])}
    record = cls(**values)
    if parts[0] == 'I':
        norm = math.sqrt(sum(q * q for q in record.quaternion))
        if not QUATERNION_NORM[0] <= norm <= QUATERNION_NORM[1]:
            raise RangeError(f'I quaternion norm {norm:.3f} is outside 0.90..1.10', line)
    return record


class SerialLineAssembler:
    """Byte chunks to complete lines (without LF, otherwise unchanged), with bounded storage.

    A line longer than `max_line_length` is dropped whole, whether or not its LF is in the same chunk,
    and counted once in `overlong_discards`. `discard_to_lf()` drops the rest of the current line, for
    use after bytes have been lost.
    """

    def __init__(self, max_line_length: int = MAX_LINE_LENGTH):
        self.max_line_length = max_line_length
        self._buffer = bytearray()
        self._skipping = False
        self.overlong_discards = 0

    def feed(self, chunk: bytes) -> list:
        lines = []
        *complete, rest = chunk.split(b'\n')
        for part in complete:
            self._append(part)
            if not self._skipping:
                lines.append(self._buffer.decode('ascii', errors='replace'))
            self.reset()
        self._append(rest)
        return lines

    def _append(self, part: bytes) -> None:
        if self._skipping:
            return
        if len(self._buffer) + len(part) > self.max_line_length:
            self._buffer.clear()
            self._skipping = True
            self.overlong_discards += 1
        else:
            self._buffer += part

    def discard_to_lf(self) -> None:
        self._buffer.clear()
        self._skipping = True

    def reset(self) -> None:
        self._buffer.clear()
        self._skipping = False


FIRST, NEXT, GAP, DUPLICATE, RESTART = 'FIRST', 'NEXT', 'GAP', 'DUPLICATE', 'RESTART'


class StreamStats:
    """Integrity counters and continuity of one Sensor Nano stream.

    `note_record` returns what the record's shared sequence number and device time say about it. RESTART
    means the device restarted (or is another one): the sequence went back or jumped implausibly far, the
    device time fell and a counter wrap does not explain it, or an `S` counter decreased. With the host
    receipt time given, a wrap is accepted when the device time elapsed modulo 2^32 fits the host time
    elapsed; without it, when it is less than WRAP_WINDOW_US.
    """

    WRAP_WINDOW_US = 10_000_000

    def __init__(self, seq_restart_threshold: int = SEQ_RESTART_THRESHOLD):
        self.seq_restart_threshold = seq_restart_threshold
        self.lines_total = 0
        self.records_ok = 0
        self.crc_errors = 0
        self.malformed_errors = 0
        self.type_counts = {t: 0 for t in RECORD_TYPES}
        self.sequence_gaps = 0
        self.records_missed = 0
        self.duplicate_sequences = 0
        self.stream_restarts = 0
        self.micros_rollovers = 0
        self._last: Optional[Record] = None
        self._last_host: Optional[float] = None
        self._last_status: Optional[StatusRecord] = None
        self._uptime_us = 0

    def note_crc_error(self) -> None:
        self.lines_total += 1
        self.crc_errors += 1

    def note_malformed(self) -> None:
        self.lines_total += 1
        self.malformed_errors += 1

    def note_record(self, record: Record, host_time: Optional[float] = None) -> str:
        """Account for one valid record; returns FIRST, NEXT, GAP, DUPLICATE or RESTART."""
        self.lines_total += 1
        self.records_ok += 1
        self.type_counts[record_type(record)] += 1
        last, last_host = self._last, self._last_host
        if last is None:
            event = FIRST
            self._uptime_us = record.t_us
        else:
            step = (record.seq - last.seq) % UINT32_MODULUS
            elapsed = (record.t_us - last.t_us) % UINT32_MODULUS
            if step == 0:
                self.duplicate_sequences += 1
                return DUPLICATE
            wrapped = record.t_us < last.t_us
            window = (self.WRAP_WINDOW_US if host_time is None or last_host is None
                      else 1.05e6 * max(0.0, host_time - last_host) + 2.0e6)
            if (step > self.seq_restart_threshold or (wrapped and elapsed > window)
                    or (isinstance(record, StatusRecord) and self._last_status is not None
                        and any(getattr(record, c) < getattr(self._last_status, c) for c in STATUS_COUNTERS))):
                event = RESTART
                self.stream_restarts += 1
                self._last_status = None
                self._uptime_us = record.t_us
            else:
                event = NEXT if step == 1 else GAP
                if event == GAP:
                    self.sequence_gaps += 1
                    self.records_missed += step - 1
                self.micros_rollovers += wrapped
                self._uptime_us += elapsed
        self._last, self._last_host = record, host_time
        if isinstance(record, StatusRecord):
            self._last_status = record
        return event

    @property
    def parse_error_count(self) -> int:
        return self.crc_errors + self.malformed_errors

    @property
    def parse_error_fraction(self) -> float:
        """Rejected fraction of all lines; 0.0 when nothing was received (a rate failure, gated elsewhere)."""
        return self.parse_error_count / self.lines_total if self.lines_total else 0.0

    @property
    def sequence_discontinuity_fraction(self) -> float:
        """Missed records as a fraction of the records that should have arrived."""
        expected = self.records_ok + self.records_missed
        return self.records_missed / expected if expected else 0.0

    @property
    def nano_uptime_us(self) -> int:
        """Device time since its last (re)start, unwrapped. Never an epoch time."""
        return self._uptime_us

    def to_dict(self) -> dict:
        return {k: (dict(v) if isinstance(v, dict) else v) for k, v in (
            (name, getattr(self, name)) for name in (
                'lines_total', 'records_ok', 'crc_errors', 'malformed_errors', 'parse_error_count',
                'parse_error_fraction', 'type_counts', 'sequence_gaps', 'records_missed',
                'sequence_discontinuity_fraction', 'duplicate_sequences', 'stream_restarts',
                'micros_rollovers', 'nano_uptime_us'))}
