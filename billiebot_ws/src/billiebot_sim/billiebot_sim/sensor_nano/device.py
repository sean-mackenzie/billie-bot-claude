"""Sensor Nano device simulator: firmware model + synthetic sources + boot, transport and faults.

Two kinds of record loss are kept distinct, because the host must tell them apart (SW §12.4, §14.6):
  * a FIRMWARE sample failure (imu_read_failure, reinit_pause, or a value outside a firmware gate)
    forms no record and consumes NO sequence number: the host sees a rate deficit, never a gap;
  * a TRANSPORT loss (sequence_gap) drops a record the firmware formed, so its sequence number is
    missing at the host: a discontinuity.

Faults (SW §31.4):
  crc_error               mode payload (default: one digit of the payload changed) or crc (the CRC digits
                          changed): the record arrives with a CRC mismatch; its sequence number was consumed
  sequence_gap            the formed record is lost in transport (one record per application)
  reset                   device reset (one-shot): silent boot, then seq 0, micros 0 and the boot `S` record
  reinit_pause            the BNO055 stops answering until the firmware's bounded re-initialization: >= 25
                          failed IMU samples (no records, no seq), the 5 s cool-down, then begin() blocks about
                          1 s with no record of any type; recovers (default true) decides begin()'s result
  imu_read_failure        firmware IMU transaction failure per application; kind nack (default) or timeout
                          (timeout also counts i2c_errors)
  rate_change             record I|M|B|P|S, period_us: that schedule runs at another period while active
  crc_self_check_failure  at every boot while active, the unframed line `E,crc16_self_check_failed` CR LF
  adc_out_of_range        value: the `B` record carries this mean instead (re-framed with a valid CRC); not
                          producible by the committed firmware's arithmetic beyond 1023 - a host input test
  adc_level               value: the `B` record carries this mean instead, as after a change of the pack voltage
  truncated               the formed record stops after `bytes` bytes (default: half of it), without its LF. The next record
                          continues the line: the host sees one damaged line and two missing sequence numbers
  interleaved             the formed record is mixed with the next one (one pair per application); both sequence numbers are lost.
                          mode insert (default): the next record in the middle of this one; alternate: byte by byte
  frozen_value            records (default all of I, M, B, P): measurement values hold their value at
                          activation while sequence numbers and time stamps keep advancing
  wrong_role              the port is a Motor Nano: it resets and then sends nothing (RevB only answers
                          requests, and this port's host sends none), at 57600 baud. A persistent device
                          substitution, like the Motor Nano's fault of the same name: it accepts no clear
"""

from __future__ import annotations

import random
from typing import Any

from ..device import SimDevice
from ..motor_nano.firmware import BAUDRATE as MOTOR_BAUD
from .firmware import BAUD, SensorNanoFirmware
from .framing import dtostrf, frame
from .sources import SyntheticSources

FIRMWARE_OPTIONS = ("loop_period_us", "setup_duration_us", "bno_begin_block_us", "bmp_begin_block_us",
                    "micros_offset_us", "seq_offset", "bno_present", "bmp_present")
MEASURED = ("I", "M", "B", "P")


class _FaultableSources:
    """Sources as the firmware sees them, with the frozen_value fault applied."""

    def __init__(self, base: SyntheticSources, device: "SensorNanoDevice"):
        self.base, self.device, self.snap = base, device, {}

    def _value(self, kind: str, fn, t_us: int):
        f = self.device.faults.active("frozen_value")
        if f is not None and kind in f.params.get("records", MEASURED):
            if kind not in self.snap:
                self.snap[kind] = fn(t_us)
                self.device.log.add("VALUE_FROZEN", record=kind)
            return self.snap[kind]
        self.snap.pop(kind, None)
        return fn(t_us)

    def imu(self, t_us):
        return self._value("I", self.base.imu, t_us)

    def mag(self, t_us):
        return self._value("M", self.base.mag, t_us)

    def baro(self, t_us):
        return self._value("P", self.base.baro, t_us)

    def adc(self, t_us):
        return self._value("B", self.base.adc, t_us)

    def adc_sum(self, first_us, n, period_us):
        f = self.device.faults.active("frozen_value")
        if f is not None and "B" in f.params.get("records", MEASURED):
            return n * self.adc(first_us)
        return self.base.adc_sum(first_us, n, period_us)

    @property
    def fusion_mode(self) -> int:
        return self.base.fusion_mode


class SensorNanoDevice(SimDevice):
    role = "sensor_nano"
    baud = BAUD
    fault_params = {
        "crc_error": {"mode"},
        "sequence_gap": set(),
        "reset": {"boot_silent_ms"},
        "reinit_pause": {"recovers"},
        "imu_read_failure": {"kind"},
        "rate_change": {"record", "period_us"},
        "crc_self_check_failure": set(),
        "adc_out_of_range": {"value"},
        "adc_level": {"value"},
        "truncated": {"bytes"},
        "interleaved": {"mode"},
        "frozen_value": {"records"},
        "wrong_role": set(),
    }
    one_shot = frozenset({"reset"})
    fault_triggers = ("at_us", "at_signal", "at_record")
    # State faults are only queried, never applied: a count could not clear them. reinit_pause ends by
    # re-initialization (recovers: true) or after a duration.
    fault_clears = {"rate_change": ("duration_us",), "crc_self_check_failure": ("duration_us",),
                    "frozen_value": ("duration_us",), "reinit_pause": ("duration_us",), "wrong_role": ()}

    def __init__(self, config: dict[str, Any] | None = None, faults: list[dict[str, Any]] | None = None,
                 seed: int = 0):
        cfg = dict(config or {})
        fw_opts = {k: cfg.pop(k) for k in FIRMWARE_OPTIONS if k in cfg}
        src = SyntheticSources(**(cfg.pop("sources", {}) or {}))
        super().__init__(cfg, faults, seed)
        if self.config:
            raise ValueError(f"sensor_nano: unknown configuration keys {sorted(self.config)}")
        self.fw = SensorNanoFirmware(self.log, _FaultableSources(src, self), **fw_opts)
        self.fw.imu_transaction = self._imu_transaction
        self.fw.bno_begin = self._bno_begin
        self.fw.crc_self_check_ok = lambda: self.faults.active("crc_self_check_failure") is None
        self.records_formed = 0
        self._nominal_periods = dict(self.fw.periods)
        self.impostor = False
        self._held: tuple[bytes, str, int, str] | None = None        # first record of an interleaved pair
        self.power_on()

    @property
    def effective_baud(self) -> int:
        return MOTOR_BAUD if self.impostor else BAUD

    def _counters(self) -> dict[str, int]:
        return {"records": self.records_formed}

    # -------------------------------------------------------------------------- firmware hooks
    def _imu_transaction(self) -> tuple[bool, bool]:
        if self.faults.active("reinit_pause") is not None:
            return False, False
        f = self.faults.apply("imu_read_failure")
        if f is not None:
            return False, f.params.get("kind", "nack") == "timeout"
        return True, False

    def _bno_begin(self, during_setup: bool) -> bool:
        f = self.faults.active("reinit_pause")
        if f is None or during_setup:
            return self.fw.bno_present
        recovers = bool(f.params.get("recovers", True))
        if recovers:
            self.faults.apply("reinit_pause")
            self.faults.clear(f, "recovered by re-initialization")
        return recovers and self.fw.bno_present

    def _fault_hooks(self) -> None:
        spec = self.faults.apply("reset")  # the specification applied now, with its own parameters
        if spec is not None:
            saved = self.boot_silent_us
            if "boot_silent_ms" in spec.params:
                self.boot_silent_us = int(spec.params["boot_silent_ms"]) * 1000
            self.reset("fault")
            self.boot_silent_us = saved
        if not self.impostor and self.faults.active("wrong_role") is not None:
            self.impostor = True
            self.log.add("WRONG_ROLE", note="this port now carries a Motor Nano (57600 baud, silent unless asked)")
            self.reset("wrong_role_device")
            self._check_baud()
        periods = dict(self._nominal_periods)
        rc = self.faults.active("rate_change")
        if rc is not None:
            periods[rc.params["record"]] = int(rc.params["period_us"])
        if periods != self.fw.periods:
            self.log.add("RATE_CHANGED", periods=periods)
            self.fw.periods = periods

    # ----------------------------------------------------------------------------- device hooks
    def _on_app_start(self) -> None:
        self._held = None
        if self.impostor:
            return
        for fw_t, kind, data in self.fw.power_on():
            self._record(kind, data, self.app_start_us + fw_t)

    def _run_ms(self, t_us: int) -> None:
        if self.impostor:
            return
        for fw_t, kind, data in self.fw.run_until(t_us - self.app_start_us):
            self._record(kind, data, self.app_start_us + fw_t)

    def _on_rx(self, data: bytes) -> None:
        self.log.add("RX_IGNORED", bytes=len(data), reason="the Sensor Nano firmware reads no serial input")

    def _record(self, kind: str, data: bytes, t_us: int) -> None:
        if kind == "E":
            self.log.add("SELF_CHECK_FAILURE_LINE")
            self._send(data, t_us)
            return
        self.records_formed += 1
        # Time triggers follow the simulation clock, never a record's own time stamp: the records of
        # setup() are formed at application start with time stamps up to 900 ms ahead (INC2-F04).
        self.faults.update(self.clock.now_us(), **self._counters())
        seq = int(data.split(b",", 2)[1])
        if self.faults.apply("sequence_gap") is not None:
            self.log.add("RECORD_LOST_IN_TRANSPORT", record=kind, seq=seq)
            return
        if kind == "B":
            for name, default in (("adc_level", 400.0), ("adc_out_of_range", 1100.0)):
                f = self.faults.apply(name)
                if f is not None:
                    value = f.params.get("value", default)
                    payload = data.split(b"*", 1)[0].decode("ascii").rsplit(",", 1)[0]
                    data = frame(f"{payload},{dtostrf(float(value), 2)}")
                    self.log.add(f"{name.upper()}_INJECTED", seq=seq, value=value)
        f = self.faults.apply("crc_error")
        if f is not None:
            data = self._corrupt(data, f.params.get("mode", "payload"), f.applied)
            self.log.add("CRC_ERROR_INJECTED", record=kind, seq=seq, mode=f.params.get("mode", "payload"))
        if self._held is not None:
            first, kind1, seq1, mode = self._held
            self._held = None
            self.log.add("RECORDS_INTERLEAVED", records=[kind1, kind], seqs=[seq1, seq], mode=mode)
            self._send(self._interleave(first, data, mode), t_us)
            return
        if (f := self.faults.apply("interleaved")) is not None:
            self._held = data, kind, seq, f.params.get("mode", "insert")
            return
        if (f := self.faults.apply("truncated")) is not None:
            data = data[:min(int(f.params.get("bytes", len(data) // 2)), len(data) - 1)]
            self.log.add("RECORD_TRUNCATED", record=kind, seq=seq, bytes=len(data))
        self._send(data, t_us)

    @staticmethod
    def _interleave(a: bytes, b: bytes, mode: str) -> bytes:
        if mode == "insert":
            return a[:len(a) // 2] + b + a[len(a) // 2:]
        if mode == "alternate":
            n = min(len(a), len(b))
            return bytes(x for pair in zip(a, b) for x in pair) + a[n:] + b[n:]
        raise ValueError(f"interleaved: unknown mode {mode!r}")

    def _corrupt(self, data: bytes, mode: str, n: int) -> bytes:
        rng = random.Random(f"{self.seed}:crc_error:{n}")
        b = bytearray(data)
        star = data.index(b"*")
        if mode == "crc":
            i = star + 1 + rng.randrange(4)
            b[i] = ord("0") if b[i] != ord("0") else ord("1")
        elif mode == "payload":
            digits = [i for i in range(data.index(b",") + 1, star) if 48 <= b[i] <= 57]
            i = rng.choice(digits)
            b[i] = 48 + (b[i] - 48 + 1 + rng.randrange(9)) % 10
        else:
            raise ValueError(f"crc_error: unknown mode {mode!r}")
        return bytes(b)
