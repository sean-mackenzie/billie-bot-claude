"""Motor Nano device simulator: RevB firmware model + synthetic wheels + boot, transport and faults.

Separation kept explicit (assignment §5.1):
  * command acknowledgement   the reply bytes (`OK`, values) - written to the host, subject to reply faults;
  * controller output         `controller_output()`: what the firmware drives onto the L298N inputs per
                              wheel (signed PWM in 1/255) or None while undriven (reset, bootloader,
                              before the first auto-stop pass);
  * encoder movement          the synthetic wheel model integrating that output into counts.
An `OK` says only that the firmware parsed the command (SW §12.3, HF-18).

Faults (SW §31.4), selected and scheduled by faults.FaultSchedule:
  no_reply                the reply to a command is not sent (the command has executed); request: only for this
                          command text, for example `m 0 0`
  late_reply              delay_ms (default 300): the reply leaves that much later; later replies queue behind it
  corrupted_reply         mode bitflip (default; index, bit), truncate (CR LF removed, merging lines) or garbage
  torn_encoder_count      the `e` reply shows a torn 32-bit read of one wheel (wheel left|right, step +-1,
                          split_bytes 1..3 low bytes read before the interrupt; optional preset count as a
                          recorded TEST_PRESET to place the count at a byte boundary)
  reset                   reset during operation (one-shot unless a clear is given); boot_silent_ms override; request: once
                          triggered, only when the next command of this text has been executed, for example `e`: what is
                          still in the UART 1 ms later is lost, of `1000 1000` and CR LF the second half
  wrong_role              the port is a Sensor Nano: it resets, then streams Sensor Nano records at 115200 baud
                          and ignores input; a client at 57600 receives noise. A persistent device
                          substitution: another device is on the port, and nothing in either firmware turns
                          it back into a Motor Nano, so the fault accepts no clear (scenario validation
                          refuses one) and the event history never reports a recovery
  reversed_feedback_sign  wheel left|right|both: encoder counts run opposite to the drive, so the firmware
                          PID is in positive feedback and saturates at MAX_PWM (runaway)
  wheel_stall             wheel left|right|both: the wheel is held; the bridge output has no effect on it
  external_motion         wheel left|right|both, counts_per_s (required, signed): the wheel turns at this speed
                          whatever the bridge output is: pushed while inhibited, or faster than its target
"""

from __future__ import annotations

import random
from typing import Any

from ..cint import wrap32
from ..device import BOOT, SimDevice
from ..sensor_nano.firmware import BAUD as SENSOR_BAUD, SensorNanoFirmware
from .firmware import BAUDRATE, LEFT, RIGHT, MotorNanoFirmware
from .wheel import SyntheticWheel

WHEELS = {"left": (LEFT,), "right": (RIGHT,), "both": (LEFT, RIGHT)}
FIRMWARE_OPTIONS = ("analog_read_value", "digital_read_value", "ping_block_ms", "trace_frames")


class MotorNanoDevice(SimDevice):
    role = "motor_nano"
    baud = BAUDRATE
    fault_params = {
        "no_reply": {"request"},
        "late_reply": {"delay_ms"},
        "corrupted_reply": {"mode", "index", "bit"},
        "torn_encoder_count": {"wheel", "preset", "step", "split_bytes"},
        "reset": {"boot_silent_ms", "request"},
        "wrong_role": set(),
        "reversed_feedback_sign": {"wheel"},
        "wheel_stall": {"wheel"},
        "external_motion": {"wheel", "counts_per_s"},
    }
    one_shot = frozenset({"reset"})
    fault_triggers = ("at_us", "at_signal", "at_command", "at_frame", "at_moving_frame", "after_reset_us", "after_no_reply_us")
    # State faults are only queried, never applied: a count could not clear them.
    fault_clears = {**dict.fromkeys(("reversed_feedback_sign", "wheel_stall", "external_motion"), ("duration_us",)), "wrong_role": ()}

    def __init__(self, config: dict[str, Any] | None = None, faults: list[dict[str, Any]] | None = None,
                 seed: int = 0):
        cfg = dict(config or {})
        fw_opts = {k: cfg.pop(k) for k in FIRMWARE_OPTIONS if k in cfg}
        wheel_opts = cfg.pop("wheel", {}) or {}
        super().__init__(cfg, faults, seed)
        if self.config:
            raise ValueError(f"motor_nano: unknown configuration keys {sorted(self.config)}")
        for s in self.faults.specs:
            if s.fault == "external_motion" and not isinstance(s.params.get("counts_per_s"), (int, float)):
                raise ValueError("external_motion: counts_per_s must be given as a number")
        self.fw = MotorNanoFirmware(self.log, **fw_opts)
        self.fw.encoder_report_hook = self._torn_read
        self.wheels = [SyntheticWheel(**wheel_opts), SyntheticWheel(**wheel_opts)]
        self.impostor: SensorNanoFirmware | None = None
        self._reset_due = False                                      # the request a reset waits for has been executed
        self._fault_reset_us: int | None = None                      # the latest reset by a fault
        self._no_reply_us: int | None = None                         # the latest reply kept back by a fault
        self.power_on()

    # ----------------------------------------------------------------------------- outputs
    def controller_output(self) -> list[int | None]:
        """Per wheel: the signed PWM the firmware drives, or None while the inputs are undriven."""
        if self.state == BOOT or self.impostor is not None:
            return [None, None]
        return [None if d is None else d.signed_pwm for d in self.fw.drive]

    @property
    def encoder_counts(self) -> list[int]:
        return list(self.fw.enc)

    @property
    def unmodeled_commands(self) -> list[dict[str, Any]]:
        """Generic pin commands received: their physical effect is not simulated (see firmware.py)."""
        return [e.as_dict() for e in self.log.of_kind("UNMODELED_SIDE_EFFECT")]

    @property
    def effective_baud(self) -> int:
        return SENSOR_BAUD if self.impostor is not None else BAUDRATE

    def _counters(self) -> dict[str, int]:
        n = {"commands": self.fw.commands, "frames": self.fw.frames, "moving_frames": self.fw.moving_frames}
        since = {"after_reset_us": self._fault_reset_us, "after_no_reply_us": self._no_reply_us}
        return {**n, **{k: self.clock.now_us() - t for k, t in since.items() if t is not None}}

    # ---------------------------------------------------------------------- device hooks
    def _fault_hooks(self) -> None:
        spec = self.faults.active("reset")
        if spec is not None and ("request" not in spec.params or self._reset_due):
            spec, self._reset_due = self.faults.apply("reset"), False  # the specification applied now, with its own parameters
            saved = self.boot_silent_us
            if "boot_silent_ms" in spec.params:
                self.boot_silent_us = int(spec.params["boot_silent_ms"]) * 1000
            self.reset("fault")
            self._fault_reset_us = self.clock.now_us()
            self.boot_silent_us = saved
        if self.impostor is None and self.faults.active("wrong_role") is not None:
            self.impostor = SensorNanoFirmware(self.log)
            self.log.add("WRONG_ROLE", note="this port now carries a Sensor Nano (115200 baud, output only)")
            self.reset("wrong_role_device")
            self._check_baud()
        rev = self.faults.active("reversed_feedback_sign")
        reversed_ = WHEELS[rev.params.get("wheel", "both")] if rev else ()
        push, stall = self.faults.active("external_motion"), self.faults.active("wheel_stall")
        pushed = WHEELS[push.params.get("wheel", "both")] if push else ()
        stalled = WHEELS[stall.params.get("wheel", "both")] if stall else ()
        for i, w in enumerate(self.wheels):
            w.sign = -1 if i in reversed_ else 1
            w.imposed = float(push.params["counts_per_s"]) if i in pushed else 0.0 if i in stalled else None

    def _on_app_start(self) -> None:
        if self.impostor is not None:
            for fw_t, _, data in self.impostor.power_on():
                self._send(data, self.app_start_us + fw_t)
            return
        self.fw.power_on()
        out = self.fw.loop_pass()  # the first loop() pass at millis() == 0
        if out:
            self._reply(out, self.app_start_us)

    def _boot_ms(self, t_us: int) -> None:
        for w in self.wheels:
            w.step_ms(None)  # inputs undriven: no drive; counts are not kept by the bootloader

    def _run_ms(self, t_us: int) -> None:
        if self.impostor is not None:
            for fw_t, _, data in self.impostor.run_until(t_us - self.app_start_us):
                self._send(data, self.app_start_us + fw_t)
            return
        drive = self.controller_output()
        for i, w in enumerate(self.wheels):
            delta = w.step_ms(drive[i])
            if delta:
                self.fw.add_counts(i, delta)
        self.fw.millis = (t_us - self.app_start_us) // 1000
        out = self.fw.loop_pass()
        if out:
            self._reply(out, t_us)

    def _on_rx(self, data: bytes) -> None:
        if self.impostor is not None:
            self.log.add("RX_IGNORED", bytes=len(data), reason="Sensor Nano firmware reads no serial input")
            return
        self.fw.receive(data)

    # ------------------------------------------------------------------------------ faults
    def _reply(self, out: bytes, t_us: int) -> None:
        lines, rest = [], out
        while rest:
            i = rest.find(b"\r\n")
            cut = len(rest) if i < 0 else i + 2
            lines.append(rest[:cut])
            rest = rest[cut:]
        for line in lines:
            self.faults.update(t_us, **self._counters())
            number, request = self.fw.answering.popleft()            # RevB prints one line per command, in order
            waiting = self.faults.active("reset")
            self._reset_due = self._reset_due or (waiting is not None and waiting.params.get("request") == request)
            spec = self.faults.active("no_reply")
            if spec is not None and spec.params.get("request", request) == request and self.faults.apply("no_reply"):
                self._no_reply_us = self.clock.now_us()
                self.log.add("REPLY_SUPPRESSED", text=line.decode("latin-1"), command=number, request=request)
                continue
            delay = 0
            late = self.faults.apply("late_reply")
            if late is not None:
                delay = int(late.params.get("delay_ms", 300)) * 1000
            bad = self.faults.apply("corrupted_reply")
            if bad is not None:
                line = self._corrupt(line, bad.params, bad.applied)
            self.log.add("REPLY", text=line.decode("latin-1"), delay_us=delay, command=number, request=request)
            self._send(line, t_us + delay)

    def _corrupt(self, line: bytes, params: dict[str, Any], n: int) -> bytes:
        rng = random.Random(f"{self.seed}:corrupted_reply:{n}")
        body, term = (line[:-2], line[-2:]) if line.endswith(b"\r\n") else (line, b"")
        mode = params.get("mode", "bitflip")
        if mode == "truncate":
            new = body
        elif mode == "garbage":
            new = bytes(rng.choice(b"0123456789 -OKInvalid") for _ in body) + term
        elif mode == "bitflip" and body:
            idx = int(params.get("index", rng.randrange(len(body))))
            b = bytearray(body)
            b[idx % len(b)] ^= 1 << int(params.get("bit", 0))
            new = bytes(b) + term
        else:
            raise ValueError(f"corrupted_reply: unknown mode {mode!r}")
        self.log.add("REPLY_CORRUPTED", mode=mode, original=line.decode("latin-1"), sent=new.decode("latin-1"))
        return new

    def _torn_read(self, wheel: int, value: int) -> int:
        self.faults.update(self.clock.now_us(), **self._counters())  # counters include this command
        spec = self.faults.active("torn_encoder_count")
        if spec is None or wheel not in WHEELS[spec.params.get("wheel", "left")]:
            return value
        self.faults.apply("torn_encoder_count")
        if "preset" in spec.params:
            value = wrap32(int(spec.params["preset"]))
            self.log.add("TEST_PRESET", wheel=wheel, count=value, note="test control: encoder count placed "
                                                                       "at a byte boundary before the read")
        step = int(spec.params.get("step", 1))
        mask = (1 << (8 * int(spec.params.get("split_bytes", 2)))) - 1
        new = wrap32(value + step)
        torn = wrap32((value & mask) | (new & ~mask & 0xFFFFFFFF))
        self.fw.enc[wheel] = new  # the interrupt's increment did happen
        self.log.add("TORN_READ", wheel=wheel, before=value, after=new, reported=torn)
        return torn
