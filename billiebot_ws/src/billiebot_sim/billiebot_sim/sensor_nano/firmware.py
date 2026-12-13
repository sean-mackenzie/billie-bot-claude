"""Sensor Nano firmware model (SW §12.4, IF-SER-SN).

Behavioural authority: `firmware/sensor_nano/sensor_nano.ino` and its README. Device to host only:
the firmware reads no serial input, so bytes written to it are ignored.

Reproduced from the source:
  * setup(): BNO055 and BMP280 begin() (duration configurable), the CRC self-check (an unframed
    `E,crc16_self_check_failed` CR LF line when it fails), every schedule armed at micros(), then one
    `S` record - the first record after a reset, with seq 0;
  * loop(): one battery ADC sample per pass; then IMU, magnetometer, battery, barometer and status in
    that order, each on unsigned elapsed-micros() arithmetic; the IMU schedule accumulates
    (`last += period`, with the catch-up guard that counts missed periods in imu_records_dropped and
    resynchronizes) while the other four re-arm to `now`; then the bounded re-initialization;
  * record formation: one uint32 sequence counter shared by every type, consumed only when a record
    is formed (beginRecord); a failed IMU transaction or a quaternion norm outside 0.90-1.10 drops
    the whole sample, consumes NO sequence number and counts imu_read_errors; `M` only while bno_ok;
    `B` only when at least one sample was accumulated, as the mean of every sample since the previous
    `B`; `P` only while bmp_ok and inside the plausibility window, otherwise counted in bmp_errors;
  * IMU conversions in single precision: quaternion / 2^14, gyro / 16 * DEG_TO_RAD, acceleration / 100;
    magnetometer / 16 (getVector); decimals 5, 4, 3, 3, 1 (pressure), 2 (temperature), 2 (ADC);
  * status `fusion_mode` read back with getMode(): when the BNO055 does not answer, Adafruit read8()
    returns its own register address, 0x3D (61), which is what the firmware then reports;
  * re-initialization after 25 consecutive failures, at most once per 5 s (measured from the previous
    attempt, initially 0, so not before micros() reaches 5 s after a reset) and at most 20 times;
    begin() blocks (about 1 s for the BNO055, configurable) and NO record of any type is formed
    meanwhile; afterwards the IMU, magnetometer and barometer schedules are re-armed, the battery and
    status schedules are not (so each fires once immediately);
  * uint16 counters saturate at 0xFFFF and uint8 consecutive-failure counters at 0xFF.

Model resolution and limitations: loop() passes are modelled on a fixed period (`loop_period_us`,
synthetic default 250 us) rather than from instruction timing, so `t_us` values are quantized to
that period; Serial.write() back-pressure on the schedule is not modelled; I2C transactions are
modelled only as succeeding or failing (NACK, or time-out which also counts i2c_errors).

Test presets (not firmware behaviour, recorded as TEST_PRESET events): `micros_offset_us` and
`seq_offset` start the first boot's counters at a given value so that uint32 rollover can be tested
without simulating 71.6 minutes or 2^32 records. A reset always restarts both at 0.
"""

from __future__ import annotations

import math
from typing import Callable

from ..cint import f32, u32
from ..events import EventLog
from .framing import SELF_CHECK_FAILURE_LINE, dtostrf, frame
from .sources import SyntheticSources

BAUD = 115200
PERIODS_US = {"I": 20_000, "M": 100_000, "B": 200_000, "P": 500_000, "S": 1_000_000}
FAILURES_BEFORE_REINIT = 25
REINIT_COOLDOWN_US = 5_000_000
MAX_REINIT_ATTEMPTS = 20
QUAT_NORM_MIN, QUAT_NORM_MAX = 0.90, 1.10
PRESSURE_MIN_PA, PRESSURE_MAX_PA = 30000.0, 110000.0
TEMPERATURE_MIN_C, TEMPERATURE_MAX_C = -40.0, 85.0
DEG_TO_RAD = f32(0.017453292519943295769236907684886)
OPR_MODE_ADDR = 0x3D

# (record type, bytes) tuples with the firmware time (us since reset, unwrapped) of formation.
Emission = tuple[int, str, bytes]


class SensorNanoFirmware:
    def __init__(self, log: EventLog, sources: SyntheticSources | None = None, *, loop_period_us: int = 250,
                 setup_duration_us: int = 900_000, bno_begin_block_us: int = 1_000_000,
                 bmp_begin_block_us: int = 100_000, micros_offset_us: int = 0, seq_offset: int = 0,
                 bno_present: bool = True, bmp_present: bool = True):
        if loop_period_us <= 0:
            raise ValueError("loop period must be positive")
        self.log = log
        self.sources = sources or SyntheticSources()
        self.L = loop_period_us
        self.setup_duration_us = setup_duration_us
        self.bno_begin_block_us = bno_begin_block_us
        self.bmp_begin_block_us = bmp_begin_block_us
        self.bno_present = bno_present
        self.bmp_present = bmp_present
        self.periods = dict(PERIODS_US)
        # Hooks set by the device (faults). Defaults: every transaction succeeds, self-check passes.
        self.imu_transaction: Callable[[], tuple[bool, bool]] = lambda: (True, False)  # (ok, timed_out)
        self.bno_begin: Callable[[bool], bool] = lambda during_setup: self.bno_present
        self.crc_self_check_ok: Callable[[], bool] = lambda: True
        self._presets = (micros_offset_us, seq_offset)
        self._first_boot = True

    # -------------------------------------------------------------------------------- time
    def micros(self) -> int:
        return u32(self.t + self.micros_offset)

    def _elapsed(self, last: int) -> int:
        return u32(self.micros() - last)

    # ------------------------------------------------------------------------------- setup
    def power_on(self) -> list[Emission]:
        self.t = 0
        if self._first_boot:
            self.micros_offset, self.seq = self._presets
            if any(self._presets):
                self.log.add("TEST_PRESET", micros_offset_us=self.micros_offset, seq_offset=self.seq,
                             note="test control, not firmware behaviour; a reset restarts both at 0")
            self._first_boot = False
        else:
            self.micros_offset, self.seq = 0, 0
        self.adc_acc = 0
        self.adc_samples = 0
        self.i2c_errors = self.imu_read_errors = self.bmp_errors = self.reinits = self.imu_records_dropped = 0
        self.bno_consecutive = self.bmp_consecutive = 0
        self.last_reinit = 0
        self.bno_responsive = self.bno_present
        # setup()
        self.t = self.setup_duration_us
        self.bno_ok = 1 if self.bno_begin(True) else 0
        self.bno_responsive = bool(self.bno_ok)
        self.bmp_ok = 1 if self.bmp_present else 0
        out: list[Emission] = []
        if not self.crc_self_check_ok():
            out.append((self.t, "E", SELF_CHECK_FAILURE_LINE))
        now = self.micros()
        self.last = {k: now for k in self.periods}
        out.append(self._status(now))
        self.anchor = self.t - self.L  # the first loop() pass starts right after setup()
        return out

    # -------------------------------------------------------------------------------- loop
    def _due_in(self, key: str) -> int:
        e = self._elapsed(self.last[key])
        return max(0, self.periods[key] - e)

    def _next_due(self) -> int | None:
        t0 = self.anchor
        save, self.t = self.t, t0
        try:
            dues = [t0 + self._due_in(k) for k in self.periods]
            if self.reinits < MAX_REINIT_ATTEMPTS and (self.bno_consecutive >= FAILURES_BEFORE_REINIT
                                                       or self.bmp_consecutive >= FAILURES_BEFORE_REINIT):
                dues.append(t0 + max(0, REINIT_COOLDOWN_US - self._elapsed(self.last_reinit)))
        finally:
            self.t = save
        return min(dues)

    def run_until(self, t_end: int) -> list[Emission]:
        """Execute every loop() pass up to firmware time t_end (us since reset)."""
        out: list[Emission] = []
        while True:
            due = self._next_due()
            k = max(1, -(-(due - self.anchor) // self.L))
            t_iter = self.anchor + k * self.L
            if t_iter > t_end:
                return out
            if k > 1:
                self._accumulate(self.anchor + self.L, k - 1)
            self.t = self.anchor = t_iter
            out += self._iteration()

    def _accumulate(self, first: int, n: int) -> None:
        total = self.sources.adc_sum(first, n, self.L)
        self.adc_acc = u32(self.adc_acc + total)
        self.adc_samples = min(0xFFFF, self.adc_samples + n)

    def _iteration(self) -> list[Emission]:
        out: list[Emission] = []
        now = self.micros()
        self._accumulate(self.t, 1)
        P = self.periods
        if u32(now - self.last["I"]) >= P["I"]:
            self.last["I"] = u32(self.last["I"] + P["I"])
            if u32(now - self.last["I"]) >= P["I"]:
                missed = u32(now - self.last["I"]) // P["I"]
                if self.imu_records_dropped + missed < 0xFFFF:
                    self.imu_records_dropped += missed
                self.last["I"] = now
            out += self._imu(now)
        if u32(now - self.last["M"]) >= P["M"]:
            self.last["M"] = now
            out += self._mag(now)
        if u32(now - self.last["B"]) >= P["B"]:
            self.last["B"] = now
            out += self._battery(now)
        if u32(now - self.last["P"]) >= P["P"]:
            self.last["P"] = now
            out += self._baro(now)
        if u32(now - self.last["S"]) >= P["S"]:
            self.last["S"] = now
            out.append(self._status(now))
        self._maybe_reinitialize(now)
        return out

    # ------------------------------------------------------------------------------ records
    def _begin(self, type_: str, t_us: int) -> str:
        payload = f"{type_},{self.seq},{t_us}"
        self.seq = u32(self.seq + 1)
        return payload

    def _emit(self, type_: str, payload: str) -> Emission:
        return (self.t, type_, frame(payload))

    def _note_bno_failure(self) -> None:
        if self.imu_read_errors < 0xFFFF:
            self.imu_read_errors += 1
        if self.bno_consecutive < 0xFF:
            self.bno_consecutive += 1
        self.bno_ok = 0

    def _imu(self, now: int) -> list[Emission]:
        ok, timed_out = self.imu_transaction()
        if timed_out and self.i2c_errors < 0xFFFF:
            self.i2c_errors += 1
        if not ok:
            self.bno_responsive = False
            self._note_bno_failure()
            self.log.add("SAMPLE_FAILED", record="I", reason="transaction", seq_consumed=False, t_us=now)
            return []
        self.bno_responsive = True
        raw = self.sources.imu(self.t)
        q = [f32(v / 16384.0) for v in raw.quat]
        norm = f32(math.sqrt(f32(sum(f32(c * c) for c in q))))
        if not (QUAT_NORM_MIN <= norm <= QUAT_NORM_MAX):
            self._note_bno_failure()
            self.log.add("SAMPLE_FAILED", record="I", reason="quaternion norm", norm=norm, seq_consumed=False, t_us=now)
            return []
        g = [f32(f32(v / 16.0) * DEG_TO_RAD) for v in raw.gyro]
        a = [f32(v / 100.0) for v in raw.accel]
        cal = ((raw.calib >> 6) & 3, (raw.calib >> 4) & 3, (raw.calib >> 2) & 3, raw.calib & 3)
        self.bno_consecutive = 0
        self.bno_ok = 1
        fields = [dtostrf(v, 5) for v in q] + [dtostrf(v, 4) for v in g] + [dtostrf(v, 3) for v in a]
        return [self._emit("I", ",".join([self._begin("I", now)] + fields + [str(c) for c in cal]))]

    def _mag(self, now: int) -> list[Emission]:
        if not self.bno_ok:
            return []
        m = [f32(v / 16.0) for v in self.sources.mag(self.t)]
        return [self._emit("M", ",".join([self._begin("M", now)] + [dtostrf(v, 3) for v in m]))]

    def _battery(self, now: int) -> list[Emission]:
        if self.adc_samples == 0:
            return []
        mean = f32(f32(float(self.adc_acc)) / f32(float(self.adc_samples)))
        self.adc_acc, self.adc_samples = 0, 0
        return [self._emit("B", f"{self._begin('B', now)},{dtostrf(mean, 2)}")]

    def _baro(self, now: int) -> list[Emission]:
        if not self.bmp_ok:
            return []
        p, temp = (f32(v) for v in self.sources.baro(self.t))
        if not (PRESSURE_MIN_PA <= p <= PRESSURE_MAX_PA and TEMPERATURE_MIN_C <= temp <= TEMPERATURE_MAX_C):
            if self.bmp_errors < 0xFFFF:
                self.bmp_errors += 1
            if self.bmp_consecutive < 0xFF:
                self.bmp_consecutive += 1
            self.log.add("SAMPLE_FAILED", record="P", reason="plausibility", seq_consumed=False, t_us=now)
            return []
        self.bmp_consecutive = 0
        return [self._emit("P", f"{self._begin('P', now)},{dtostrf(p, 1)},{dtostrf(temp, 2)}")]

    def _status(self, now: int) -> Emission:
        mode = self.sources.fusion_mode if self.bno_responsive else OPR_MODE_ADDR
        vals = (self.bno_ok, self.bmp_ok, mode, self.i2c_errors, self.imu_read_errors, self.bmp_errors,
                self.reinits, self.imu_records_dropped)
        return self._emit("S", ",".join([self._begin("S", now)] + [str(v) for v in vals]))

    # ----------------------------------------------------------------------- re-initialization
    def _maybe_reinitialize(self, now: int) -> None:
        if self.reinits >= MAX_REINIT_ATTEMPTS:
            return
        if u32(now - self.last_reinit) < REINIT_COOLDOWN_US:
            return
        bno_dead = self.bno_consecutive >= FAILURES_BEFORE_REINIT
        bmp_dead = self.bmp_consecutive >= FAILURES_BEFORE_REINIT
        if not (bno_dead or bmp_dead):
            return
        self.last_reinit = now
        self.reinits += 1
        block = 0
        if bno_dead:
            self.bno_ok = 1 if self.bno_begin(False) else 0
            self.bno_responsive = bool(self.bno_ok)
            self.bno_consecutive = 0
            block += self.bno_begin_block_us
        if bmp_dead:
            self.bmp_ok = 1 if self.bmp_present else 0
            self.bmp_consecutive = 0
            block += self.bmp_begin_block_us
        self.log.add("REINITIALIZATION", attempt=self.reinits, bno=bno_dead, bmp=bmp_dead, blocked_us=block,
                     bno_ok=self.bno_ok, bmp_ok=self.bmp_ok)
        self.t += block
        after = self.micros()
        self.last["I"] = self.last["M"] = self.last["P"] = after
        self.anchor = self.t - self.L
