"""Motor Nano RevB firmware model (SW §12.3, IF-SER-MN).

Behavioural authority: the committed source `firmware/motor_nano/RevB/ROSArduinoBridge/`
(`ROSArduinoBridge.ino`, `diff_controller.h`, `commands.h`, `encoder_driver.ino`,
`motor_driver.ino`), as compiled: USE_BASE, ARDUINO_ENC_COUNTER, L298_MOTOR_DRIVER, no servos,
BAUDRATE 57600, MAX_PWM 255, PID_INTERVAL = 1000 / 30 = 33 ms, AUTO_STOP_INTERVAL 500 ms, gains
Kp 20, Kd 12, Ki 0, Ko 50. The legacy MockSerial of billiebot_base is not an authority.

This module is the firmware state only. It has no clock of its own: `loop_pass()` is one pass of
`loop()` at the current `millis` value, and the device (device.py) calls it once per millisecond,
moves the encoder counts (the interrupt routines) and owns boot, reset, transport and faults.

What is reproduced, transcribed from the source (line references are to ROSArduinoBridge.ino):
  * command parsing character by character, including its quirks: only CR (13) ends a command; a
    space advances the argument index; any other byte at argument 0 REPLACES the command letter (so
    LF from a CR LF line ending becomes the next command letter until overwritten); a third
    space-separated field is appended to argv2; an empty line runs command 0 -> "Invalid Command";
  * atoi() of both arguments (16-bit, see cint.avr_atoi) before every command, as in runCommand();
  * every command of commands.h with its reply text and CR LF terminator; `s` and `t` reply
    "Invalid Command" because USE_SERVOS is undefined;
  * `m`: resets the auto-stop timer; `m 0 0` drives both outputs to 0, resets the PID and clears
    `moving`; any other pair sets `moving` and the targets (no PID reset);
  * `o`: resets the auto-stop timer, resets the PID, clears `moving` and writes the raw PWM;
  * `r`: zeroes both encoder counts and resets the PID; it changes neither `moving` nor the auto-stop
    timer;
  * `u`: strtok_r over ':' into Kp, Kd, Ki, Ko (in that order);
  * the PID frame: `if (millis() > nextPID) { updatePID(); nextPID += 33; }` with unsigned compare;
  * doPID() in avr-gcc types: input is int16, Perror is long, the Kd term is a 16-bit int product,
    the division by Ko truncates toward zero, output saturates at +-255 and ITerm (int16) integrates
    only when not saturated; right wheel computed before left, as in updatePID();
  * the auto-stop: `if ((millis() - lastMotorCommand) > 500)` in unsigned arithmetic with
    `lastMotorCommand` a signed long initialized to 500, so the branch runs from the first pass
    after reset until 500 ms and again from 1001 ms if no motion command arrives. It sets both
    outputs to 0 and clears `moving`; it does NOT reset the PID or the targets (updatePID resets the
    PID on the next frame only if a PrevInput is non-zero) - unlike `m 0 0` and unlike a reset;
  * setMotorSpeed() of the L298 driver: sign selects the channel, magnitude clamped to 255, and
    analogWrite() semantics (0 = LOW, 255 = HIGH, other values the 8-bit OCR register).

What is NOT the firmware's defined behaviour and how the model handles it (each is recorded as an
UNDEFINED_BEHAVIOUR event, so a scenario that reaches it is visible, never silently "fixed"):
  * argument longer than 15 characters: the firmware writes past argv1/argv2 (no bounds check,
    FW-3); the model drops the excess characters;
  * atoi() overflow (|value| > 32767): unpredictable per avr-libc; the model wraps modulo 2^16;
  * `u` with fewer than four fields reads uninitialized stack (pid_args); the model leaves the
    unassigned gains unchanged; more than four fields overflow pid_args; the model ignores them;
  * Ko = 0: division by zero in doPID(); the model uses 0 for the quotient;
  * signed 16/32-bit overflow in the PID: wraps (avr-gcc practice).

Generic pin commands `a`, `d`, `c`, `w`, `x`, `p` reply exactly as the firmware does but have NO
physical side effect in the simulator: an `x` or `w` on D3/D9/D10/D11 would drive the L298N inputs on
the robot (HF-01) and `p` drives an arbitrary pin as an output; the simulator only records an
UNMODELED_SIDE_EFFECT event for each, so that a host-whitelist test can assert that none was sent
(`MotorNanoDevice.unmodeled_commands`). A simulated "no motion" never shows that such a command is
harmless. `a` and `d` return a configured value (default 0) and `p` blocks the loop for a configured
time (default 1000 ms, the pulseIn() time-out of an unconnected pin) and replies 0.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Callable

from ..cint import avr_atoi, c_div, println, u32, wrap16, wrap32
from ..events import UNDEFINED_BEHAVIOUR, UNMODELED_SIDE_EFFECT, EventLog

BAUDRATE = 57600
MAX_PWM = 255
PID_RATE = 30
PID_INTERVAL = 1000 // PID_RATE  # 33 (integer division in the firmware)
AUTO_STOP_INTERVAL = 500
DEFAULT_GAINS = (20, 12, 0, 50)  # Kp, Kd, Ki, Ko (diff_controller.h)
ARG_BUFFER = 16  # char argv1[16], argv2[16]
RX_BUFFER_SIZE = 64  # HardwareSerial receive ring buffer on the ATmega328P
LEFT, RIGHT = 0, 1
INVALID = b"Invalid Command\r\n"
OK = b"OK\r\n"
GENERIC_PIN_COMMANDS = {ord("a"): "analogRead", ord("d"): "digitalRead", ord("c"): "pinMode",
                        ord("w"): "digitalWrite", ord("x"): "analogWrite", ord("p"): "Ping"}


@dataclass
class SetPointInfo:
    """diff_controller.h SetPointInfo with avr-gcc widths."""

    TargetTicksPerFrame: float = 0.0  # double (IEEE single on AVR); always an int16 value here
    Encoder: int = 0                  # long
    PrevEnc: int = 0                  # long
    PrevInput: int = 0                # int (16 bit)
    ITerm: int = 0                    # int (16 bit)
    output: int = 0                   # long


@dataclass(frozen=True)
class Drive:
    """The firmware's command to one L298N channel pair after setMotorSpeed()/analogWrite()."""

    reverse: bool
    analog_value: int   # the value given to analogWrite(): 0..255 for every reachable input

    @property
    def signed_pwm(self) -> int:
        """Duty in 1/255 with the direction sign (analogWrite: 0 LOW, 255 HIGH, else OCR = value)."""
        duty = self.analog_value & 0xFF if not 0 <= self.analog_value <= 255 else self.analog_value
        return -duty if self.reverse else duty


class MotorNanoFirmware:
    def __init__(self, log: EventLog, *, analog_read_value: int = 0, digital_read_value: int = 0,
                 ping_block_ms: int = 1000, trace_frames: bool = False):
        self.log = log
        self.analog_read_value = analog_read_value
        self.digital_read_value = digital_read_value
        self.ping_block_ms = ping_block_ms
        self.trace_frames = trace_frames
        self.encoder_report_hook: Callable[[int, int], int] | None = None  # torn-read fault (device)
        self.frame_trace: list[dict] = []
        self.moving_frames = 0      # those of them executed under a target (`moving` set)
        self.frames = 0      # PID frames executed since the simulation started (not reset by a reset)
        self.commands = 0    # commands executed since the simulation started
        self.power_on()

    # ------------------------------------------------------------------ reset state and setup()
    def power_on(self) -> None:
        """Global initializers after a reset, then setup(). millis() restarts at 0."""
        self.millis = 0
        self.enc = [0, 0]                       # left_enc_pos, right_enc_pos (volatile long)
        self.arg = 0
        self.index = 0
        self.cmd = 0
        self.argv1 = bytearray(ARG_BUFFER)
        self.argv2 = bytearray(ARG_BUFFER)
        self.Kp, self.Kd, self.Ki, self.Ko = DEFAULT_GAINS
        self.moving = 0
        self.nextPID = PID_INTERVAL             # unsigned long nextPID = PID_INTERVAL
        self.lastMotorCommand = AUTO_STOP_INTERVAL  # long lastMotorCommand = AUTO_STOP_INTERVAL
        self.pid = [SetPointInfo(), SetPointInfo()]
        self.rx: deque[int] = deque()
        # The L298N inputs are not driven until the first setMotorSpeeds() (the first auto-stop pass):
        # initMotorController() only writes the unused enable pins (motor_driver.ino).
        self.drive: list[Drive | None] = [None, None]
        self.blocked_until: int | None = None
        self.pending_reply = b""
        self.answering: deque[tuple[int, str]] = deque()   # (number, text) of executed commands whose reply is not out yet
        self.autostop_firing = False
        self.resetPID()  # setup(): initMotorController(); resetPID();

    # ------------------------------------------------------------------------- encoder driver
    def readEncoder(self, i: int) -> int:
        return self.enc[i]

    def add_counts(self, i: int, delta: int) -> None:
        """The pin-change interrupt routines, net effect over one millisecond."""
        self.enc[i] = wrap32(self.enc[i] + delta)

    def resetEncoders(self) -> None:
        self.enc = [0, 0]

    # --------------------------------------------------------------------------- motor driver
    def setMotorSpeed(self, i: int, spd: int) -> None:
        spd = wrap16(spd)  # int parameter
        reverse = False
        if spd < 0:
            spd = wrap16(-spd)  # -(-32768) stays -32768 on the target
            reverse = True
        if spd > 255:
            spd = 255
        if not 0 <= spd <= 255:
            self.log.add(UNDEFINED_BEHAVIOUR, what="analogWrite value outside 0..255", value=spd,
                         modeled_as="duty = value & 0xFF")
        self.drive[i] = Drive(reverse, spd)

    def setMotorSpeeds(self, left: int, right: int) -> None:
        self.setMotorSpeed(LEFT, left)
        self.setMotorSpeed(RIGHT, right)

    # ---------------------------------------------------------------------------- PID control
    def resetPID(self) -> None:
        for i in (LEFT, RIGHT):
            p = self.pid[i]
            p.TargetTicksPerFrame = 0.0
            p.Encoder = self.readEncoder(i)
            p.PrevEnc = p.Encoder
            p.output = 0
            p.PrevInput = 0
            p.ITerm = 0

    def _wrapped(self, what: str, exact: int, wrapped: int) -> int:
        if exact != wrapped:
            self.log.add(UNDEFINED_BEHAVIOUR, what=f"signed overflow in {what}", exact=exact, wrapped=wrapped)
        return wrapped

    def doPID(self, p: SetPointInfo) -> None:
        input_ = self._wrapped("input", p.Encoder - p.PrevEnc, wrap16(wrap32(p.Encoder - p.PrevEnc)))
        Perror = int(p.TargetTicksPerFrame - input_)  # long = double - int: truncation, exact here
        d_in = self._wrapped("input - PrevInput", input_ - p.PrevInput, wrap16(input_ - p.PrevInput))
        kd_term = self._wrapped("Kd * dInput", self.Kd * d_in, wrap16(self.Kd * d_in))  # int * int
        num = wrap32(wrap32(self.Kp * Perror) - kd_term + p.ITerm)                      # long
        if self.Ko == 0:
            self.log.add(UNDEFINED_BEHAVIOUR, what="division by Ko = 0 in doPID", modeled_as="quotient 0")
            output = 0
        else:
            output = c_div(num, self.Ko)
        p.PrevEnc = p.Encoder
        output = wrap32(output + p.output)
        if output >= MAX_PWM:
            output = MAX_PWM
        elif output <= -MAX_PWM:
            output = -MAX_PWM
        else:
            p.ITerm = wrap16(wrap32(p.ITerm + self.Ki * Perror))
        p.output = output
        p.PrevInput = input_

    def updatePID(self) -> None:
        left, right = self.pid
        left.Encoder = self.readEncoder(LEFT)
        right.Encoder = self.readEncoder(RIGHT)
        self.frames += 1
        if not self.moving:
            if left.PrevInput != 0 or right.PrevInput != 0:
                self.resetPID()
            self._trace("idle")
            return
        self.moving_frames += 1
        self.doPID(right)
        self.doPID(left)
        self.setMotorSpeeds(left.output, right.output)
        self._trace("pid")

    def _trace(self, kind: str) -> None:
        if self.trace_frames:
            self.frame_trace.append({"t_us": self.log.now_us(), "millis": self.millis, "frame": self.frames, "kind": kind,
                                     "enc": list(self.enc), "output": [p.output for p in self.pid],
                                     "prev_input": [p.PrevInput for p in self.pid],
                                     "target": [p.TargetTicksPerFrame for p in self.pid]})

    # ------------------------------------------------------------------------------- commands
    def resetCommand(self) -> None:
        self.cmd = 0
        self.argv1 = bytearray(ARG_BUFFER)
        self.argv2 = bytearray(ARG_BUFFER)
        self.arg = 0
        self.index = 0

    @staticmethod
    def _cstr(buf: bytearray) -> bytes:
        return bytes(buf).split(b"\0", 1)[0]

    def _store(self, buf: bytearray, chr_: int) -> None:
        if self.index >= ARG_BUFFER:
            self.log.add(UNDEFINED_BEHAVIOUR, what="argument longer than 15 characters (argv overflow, FW-3)",
                         index=self.index, modeled_as="character dropped")
        else:
            buf[self.index] = chr_
        self.index += 1

    def _terminate(self, buf: bytearray) -> None:
        if self.index < ARG_BUFFER:
            buf[self.index] = 0

    def runCommand(self) -> bytes:
        a1, a2 = self._cstr(self.argv1), self._cstr(self.argv2)
        arg1, of1 = avr_atoi(a1)
        arg2, of2 = avr_atoi(a2)
        if of1 or of2:
            self.log.add(UNDEFINED_BEHAVIOUR, what="atoi overflow (16-bit)", argv1=a1.decode("latin-1"),
                         argv2=a2.decode("latin-1"), modeled_as="wrap modulo 2^16")
        cmd = self.cmd
        self.commands += 1
        self.answering.append((self.commands, " ".join(x for x in (chr(cmd), a1.decode("latin-1"), a2.decode("latin-1")) if x)))
        self.log.add("COMMAND", cmd=chr(cmd) if 32 <= cmd < 127 else cmd, argv1=a1.decode("latin-1"),
                     argv2=a2.decode("latin-1"), arg1=arg1, arg2=arg2, millis=self.millis)
        if cmd in GENERIC_PIN_COMMANDS:
            self.log.add(UNMODELED_SIDE_EFFECT, cmd=chr(cmd), function=GENERIC_PIN_COMMANDS[cmd], pin=arg1,
                         value=arg2, note="generic pin command: replied as the firmware does, physical effect "
                                          "not simulated (HF-01); never part of the V2 host whitelist")
        if cmd == ord("b"):
            return println(BAUDRATE)
        if cmd == ord("a"):
            return println(self.analog_read_value)
        if cmd == ord("d"):
            return println(self.digital_read_value)
        if cmd in (ord("x"), ord("w"), ord("c")):
            return OK
        if cmd == ord("p"):
            self.blocked_until = self.millis + self.ping_block_ms
            self.pending_reply = println(0)
            return b""
        if cmd == ord("e"):
            left, right = self.readEncoder(LEFT), self.readEncoder(RIGHT)
            if self.encoder_report_hook is not None:
                left, right = self.encoder_report_hook(LEFT, left), self.encoder_report_hook(RIGHT, right)
            return f"{left} {right}\r\n".encode("ascii")
        if cmd == ord("r"):
            self.resetEncoders()
            self.resetPID()
            return OK
        if cmd == ord("m"):
            self.lastMotorCommand = wrap32(self.millis)
            if arg1 == 0 and arg2 == 0:
                self.setMotorSpeeds(0, 0)
                self.resetPID()
                self.moving = 0
            else:
                self.moving = 1
            self.pid[LEFT].TargetTicksPerFrame = float(arg1)
            self.pid[RIGHT].TargetTicksPerFrame = float(arg2)
            return OK
        if cmd == ord("o"):
            self.lastMotorCommand = wrap32(self.millis)
            self.resetPID()
            self.moving = 0
            self.setMotorSpeeds(arg1, arg2)
            return OK
        if cmd == ord("u"):
            tokens = [t for t in a1.split(b":") if t]  # strtok_r skips empty fields
            vals = [avr_atoi(t)[0] for t in tokens]
            if len(vals) != 4:
                self.log.add(UNDEFINED_BEHAVIOUR, what=f"`u` with {len(vals)} fields (pid_args[4])",
                             modeled_as="missing gains unchanged; extra fields ignored")
            gains = [self.Kp, self.Kd, self.Ki, self.Ko]
            for i, v in enumerate(vals[:4]):
                gains[i] = v
            self.Kp, self.Kd, self.Ki, self.Ko = gains
            return OK
        return INVALID  # includes `s`, `t` (USE_SERVOS undefined) and command 0 (empty line)

    # ---------------------------------------------------------------------------------- loop()
    def receive(self, data: bytes) -> int:
        """Bytes arriving at the UART. Returns the number dropped because the 64-byte buffer was full."""
        dropped = 0
        for b in data:
            if len(self.rx) >= RX_BUFFER_SIZE - 1:  # the ring buffer keeps one slot free
                dropped += 1
            else:
                self.rx.append(b)
        if dropped:
            self.log.add("RX_OVERFLOW", dropped=dropped)
        return dropped

    def loop_pass(self) -> bytes:
        """One pass of loop() at the current millis(); returns the bytes written to Serial."""
        out = b""
        if self.blocked_until is not None:  # inside Ping(): pulseIn() is blocking the loop
            if self.millis < self.blocked_until:
                return b""
            self.blocked_until = None  # Ping() returns: println(), then resetCommand() in loop()
            out, self.pending_reply = self.pending_reply, b""
            self.resetCommand()
        out += self._serial_section()
        if self.blocked_until is None:
            self._loop_tail()
        return out

    def _serial_section(self) -> bytes:
        out = b""
        while self.rx:
            chr_ = self.rx.popleft()
            if chr_ == 13:
                if self.arg == 1:
                    self._terminate(self.argv1)
                elif self.arg == 2:
                    self._terminate(self.argv2)
                out += self.runCommand()
                if self.blocked_until is not None:
                    return out  # resetCommand() runs after Ping() returns
                self.resetCommand()
            elif chr_ == ord(" "):
                if self.arg == 0:
                    self.arg = 1
                elif self.arg == 1:
                    self._terminate(self.argv1)
                    self.arg = 2
                    self.index = 0
                continue
            else:
                if self.arg == 0:
                    self.cmd = chr_
                elif self.arg == 1:
                    self._store(self.argv1, chr_)
                elif self.arg == 2:
                    self._store(self.argv2, chr_)
        return out

    def _loop_tail(self) -> None:
        if u32(self.millis) > self.nextPID:
            self.updatePID()
            self.nextPID = u32(self.nextPID + PID_INTERVAL)
        firing = u32(self.millis - u32(self.lastMotorCommand)) > AUTO_STOP_INTERVAL
        if firing:
            if not self.autostop_firing:
                self.log.add("AUTO_STOP", millis=self.millis, moving_before=self.moving)
            self.setMotorSpeeds(0, 0)
            self.moving = 0
        self.autostop_firing = firing
