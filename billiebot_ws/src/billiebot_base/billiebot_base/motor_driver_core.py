"""Motor Nano driver state machine and serial cycle (SW §13.3, §13.4, §13.9). No ROS.

One object owns the port for the life of the process and is called by one thread, once per cycle
(`cycle()`). The clock and the port are given by the caller, so every timing rule is testable with a
controlled clock.

States: CLOSED, BOOT_WAIT, VERIFYING, INHIBITED, ACTIVE, FAULT_COMM, FAULT_RESET, FAULT_ROLE, as in the
§13.4 table. The port is opened once; every fault state is left only by a new process.

Serial transactions. One request, then its reply, then the next request. The protocol has no sequence number and
the firmware's `OK` is the same for every `m` and for `r`. What can be known about a reply follows from the order
alone (INC3B-F01). RevB executes one line at a time and prints at most one reply per line into one buffer, so a reply
may be late or lost but never overtakes an earlier one:
  * `_unanswered` is the ordered list of the lines that may still be answered. A reply is matched to the EARLIEST of its
    shape; that line and all before it will not be answered any more. The true sender is that line or a later one.
  * A reply therefore belongs to the current request for certain only if no earlier line of its shape is open.
    Otherwise it is `ambiguous`: no measurement, no acknowledgement, and a failure of that transaction.
  * Nothing else shortens the list: not time, a quiet line, an emptied input buffer or a repeated request. After a
    lost reply it is the reply to a LATER request of the other shape that proves the lost one gone. Two open `e`
    would stay ambiguous for ever, so no `e` is sent while an earlier one is open; the `m` of the cycle resolves it,
    and in INHIBITED an `m 0 0` does. In a fault no `m` may be sent for that purpose: there the doubt stays.
  * After a time-out or an ambiguous reply the line is watched until it has been quiet for one more deadline before
    the next request. That lets late replies arrive while they can still be told apart; it proves nothing. A first
    zero does not wait for it.
  * A reply that no open line can have sent is counted, and one more of its kind is then expected.
"A zero was executed" is a weaker statement than "this request was acknowledged": a reply whose earliest sender is a
zero, with no other `m` or `r` open after it, proves the first without telling which of several zeros answered.
`zero_unconfirmed` ends with the first, `command_acknowledged` and `last_ack` need the second.
Not detectable: a device that answers one line twice, or a corrupted line that forms another valid one (no checksum).
Failures are counted per transaction type; five in a row of EITHER type is FAULT_COMM, so a type that
keeps failing is not hidden by another that succeeds.

Motion. The authorization is evaluated at the start of the cycle, again after the encoder transaction and
once more immediately before the `m` request is written, from the state at that instant: a target is
never computed before a blocking read and sent after it. When authority is gone the zero command is sent
first thing, without waiting for the quiet period and without the per-cycle change bound.

Restart (OD-INC4B-01). RevB takes the encoder reference of its PID frames only while a non-zero target is in force. After a stop
the reference stays where the last reset left it, and the first frame of a new target takes every count since then for speed:
full reverse, then far above the target. `m 0 0` sets the reference. The first non-zero target after anything else than a
non-zero target is therefore preceded, in the same cycle, by an `m 0 0` of its own (`_restart`):
  * needed unless the last `m` was non-zero and an `m` of this run of non-zero ones was acknowledged less than half the
    auto-stop ago (`_regulating`; SW §12.3 asks for an `m` every 0.25 s). Whatever else came last - no target yet, a stop, a hold,
    a target that rounds to zero, an incomplete write, a long gap - the reference may be old. A stop's own zero never counts;
  * valid only with its own certain `OK`, with nothing unexpected on the line, and only for one PID frame time (33 ms) from the
    moment before it was written. The first frame then holds at most the counts of that time, the target's own way to the
    device and one frame, which is what the wheels turn now and not what they turned since the stop;
  * it authorizes nothing. The decision and the target are made anew after it. If authority ended meanwhile, or the
    zero is doubtful or too old, no target follows: the driver is INHIBITED and starts over with a zero;
  * whether it is needed is decided by the target that is written and by no earlier one (INC4B2-F01). A command that arrives while a
    target is computed voids that target; `_target` returns one only if the decision after its computation still asks for
    it, and nothing is recomputed between the look at `_starts` and the write. A zero that a newer command turns
    into a start therefore gets its `m 0 0` in the same cycle.
Its `OK` does not end a run of failed targets, or a device that answers zeros only would never be a communication fault.
What no check can exclude is a process suspended between the last check and the write.

`m 0 0` on entry to INHIBITED is sent once. It is repeated while no zero is known to be executed (so that a failed
write is not taken for a delivered zero), and once after a lost `e` reply, as above; the failure limit bounds both.
Otherwise no `m` is sent and the firmware's own auto-stop holds the outputs at zero.

Incomplete writes (INC3-F01). The driver keeps the bytes the host has accepted since the last CR, which is what
the firmware's line buffer can hold at most:
  * nothing, or one letter: the next request replaces the letter, so the link is still aligned;
  * the start of an `m` that can only execute as `m 0 0`: a CR ends it before the next request, as a transaction of
    its own. Its `OK` is never taken for that of the request after it;
  * the start of an `m` with a digit 1 to 9, or an unknown number of bytes: ANY later line, a zero or an `e`
    included, would first execute the fragment. The driver goes to FAULT_COMM at once and writes nothing more
    in this process, not even at shutdown. No zero is sent and none is reported: `zero_unconfirmed` stays
    true. What ends the last executed target is the firmware's auto-stop, which the host cannot confirm.
    SW §13.4 asks for a zero attempt and `e` polling in FAULT_COMM; RevB cannot give both that and V2-MOB-009.

Reset of the Motor Nano (OD-INC4B4-01, an owner-approved exception to "`e` only" of the SW §13.4 table; INC4B4-F01). A reset that
destroys the reply to an `e` looks like a lost reply, so the target of that cycle, still authorized, can reach the restarted
controller, which then runs it until its auto-stop. The cycle that recognizes the reset therefore enters FAULT_RESET and
then, before anything else is sent, attempts one `m 0 0` (`_stop_after_reset`):
  * one attempt per process, whatever becomes of it. Later cycles, further resets and the shutdown send none, and a reset that is
    recognized in FAULT_COMM gets none: that fault has had its own. Afterwards `e` only, until the process is restarted;
  * only with a verified role and a line on which nothing unknown or moving is left. If the host accepts a part of the zero that
    is longer than a letter, the CR that must precede the next `e` executes that part, as the same single `m 0 0`. If the
    number of accepted bytes is unknown nothing more is written; FAULT_RESET and its reason remain;
  * an `OK` that only this CR can have caused, its own or a late one, proves that the part was executed (INC4B5-F01). From then on the
    target is known to be zero. Without that `OK`, and after a lone letter, it is not. The status keeps saying what it is defined to
    say: no zero was written in full, none is acknowledged;
  * no zero and no `OK` from before the recognition counts for it. Not written, incomplete, written, executed and acknowledged are
    told apart in the log, and as far as BaseStatus can say it there. None of them says that the wheels stand.
What was in force before is not compared with what is measured afterwards (`_forget_motion`): targets, running times and the mean
tracking error end there, a fault that is active stays. If the attempt fails or its execution is not proven, the target of the controller is
unknown until one sent before the recognition must have ended by the auto-stop. A further reset does not move that time: no target was sent
after the first recognition. This concerns only what is known of the target. Uncommanded motion does not wait for it (below).

Motion consistency (P-SAF-04, P-MOB-18; #73). Each accepted encoder interval is compared, per wheel, with every target
that was in force during it:
  FLT-BASE-NOMOTION   acknowledged target of at least 6 counts/frame, measured below 1, for 1.0 s. It cannot tell absent
                      motor power from a stall, a broken encoder path or a dead band (HF-18).
  FLT-BASE-TRACK      measured above 1.5 x target + 6 counts/frame, or of the opposite sign, for 0.3 s. One count per
                      interval has a sign (0.99 counts/frame at 30 Hz); an interval without a count has none.
  FLT-BASE-UNCMD      measured at 3 counts/frame or more for 0.3 s while this driver has withdrawn the motion authority (every state but
                      ACTIVE), whatever is known of the target; or while the target is zero under an authorization (a hold).
Authority and target are separate facts, and each part of an interval carries both (`_segment`; OD-INC4B6-01 Option B, INC4B6-F01). A stop
whose zero was refused, cut or lost leaves the target unknown, in FAULT_COMM for good. The wheels may then turn because the controller
still runs an earlier target, because they coast or because something turns them. The fault says that they turn without authority, not why.
Nothing is concluded from the lack of a zero, and no zero is assumed in order to count. The interval in which authority was withdrawn
belongs to both sides and is unknown; the next one is the first that counts. What becomes known of the target later breaks no evidence.
Without usable measurements, as after a fragment that forbids every further byte, nothing is detected and nothing is denied.
The times are sums of adjoining measured intervals, each between two accepted samples. An interval that spans a longer
gap, one with targets of which some fit and some do not, and anything around a rejected sample are unknown: the evidence
begins again after them, and they clear no fault that is active. One missed poll is no gap: the next reply measures the
whole interval. A fault ends authority
here at once, independently of the supervisor, and later motion needs a new authorization (`gate.interrupt`); while the
condition persists none is accepted. The filtered tracking error is reported only; no fault is derived from it.

Diagnostics (OD-INC4C-02). `Report.diagnostics` holds one record for each withdrawal (ACTIVE to another state) with the decision that caused it and the
last inputs of the gate in their order, for each stop or restart zero with its cause and the attribution of its `OK`, and for each start of a
motion with the command, the lease and the refusal before it. They are made of values at hand, at most DIAGNOSTICS in a cycle, and change nothing:
no transaction, no wait and no decision depends on them.
"""

from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass, replace
from typing import Callable

from . import diff_drive as dd
from . import encoder as enc
from . import motor_protocol as mp
from .authorization import LIMIT_FIELDS, PROCESS, AuthorizationGate, Decision
from .driver_config import MonitorLimits, MotorConfiguration
from .serial_port import PortError, PortLost

CLOSED, BOOT_WAIT, VERIFYING, INHIBITED, ACTIVE, FAULT_COMM, FAULT_RESET, FAULT_ROLE = range(8)  # BaseStatus STATE_*
STATE_NAMES = ("CLOSED", "BOOT_WAIT", "VERIFYING", "INHIBITED", "ACTIVE", "FAULT_COMM", "FAULT_RESET", "FAULT_ROLE")
FAULTS = (FAULT_COMM, FAULT_RESET, FAULT_ROLE)
ROLE_NOT_ATTEMPTED, ROLE_IN_PROGRESS, ROLE_VERIFIED, ROLE_FAILED = range(4)                    # RoleVerification
FLT_ROLE, FLT_COMM, FLT_RESTART = "FLT-ROLE-MOTOR", "FLT-BASE-COMM", "FLT-BASE-RESTART"
FLT_NO_MOTION, FLT_TRACK, FLT_UNCOMMANDED = "FLT-BASE-NOMOTION", "FLT-BASE-TRACK", "FLT-BASE-UNCMD"
CONSISTENCY = {
    FLT_NO_MOTION: "commanded and acknowledged, no measured motion; motor power is not sensed, so a missing supply, a stall, "
                   "a broken encoder path and a dead band look alike",
    FLT_TRACK: "measured wheel motion exceeds the target by more than the tracking bound, or opposes it",
    FLT_UNCOMMANDED: "measured wheel motion while none is authorized or commanded; an earlier target that still runs, coasting and an "
                     "outside force look alike; software cannot remove motor power, physical intervention by the operator is required"}
ZERO_NOT_ISSUED, ZERO_ISSUED, ZERO_EXECUTED, ZERO_ACKNOWLEDGED = range(4)                        # BaseStatus ZERO_*
ZERO_REQUEST = mp.motor_request(0, 0, 0)
REPLANS = 3               # targets computed for one write; if the intent has changed after each, none is written
DIAGNOSTICS = 8           # records of one cycle
MAX_OPEN = 32             # the failure limit keeps `_unanswered` far shorter; only polling a silent device in a fault gets here


@dataclass(frozen=True)
class Settings:
    """Driver settings (SW §13.10 "driver defaults", engineering-authorized; provisional)."""
    cycle_s: float = 1.0 / 30.0                  # P-MOB-06
    boot_wait_s: float = 2.5                     # P-MOB-09
    listen_s: float = 0.5                        # SW §12.2 silent listening before the first request
    reply_timeout_s: float = 0.020               # P-MOB-08
    failure_limit: int = 5                       # P-MOB-08
    # Role verification is terminal: one lost millisecond would need a process restart, which resets the
    # device again. Its two requests therefore get a longer window, once each, not repeated requests.
    verify_timeout_s: float = 0.25
    stationary_samples: int = 3                  # equal `e` replies needed before `r`
    known_interval_s: float = 2.5 / 30.0         # a longer sample interval is an average over a gap, not continuous evidence
    tracking_window_s: float = 0.3               # averaging window of tracking_error


@dataclass
class Counters:
    reply_timeouts: int = 0
    malformed_replies: int = 0
    unexpected_replies: int = 0
    late_replies: int = 0
    ambiguous_replies: int = 0
    write_failures: int = 0


@dataclass(frozen=True)
class Reply:
    ok: bool                                     # the expected reply, unambiguously to this request
    counts: tuple[int, int] | None = None
    ambiguous: bool = False
    t_sent: float = math.nan
    t_reply: float = math.nan
    written: bool = False                        # the host accepted the whole request
    zero: bool = False                           # proves that an `m 0 0` was executed after every other `m`


@dataclass(eq=False)
class _Line:
    """A request that was written in full and may still be answered."""
    kind: str                                    # shape of its reply
    zero: bool                                   # `m 0 0`
    completes: bool = False                      # the CR that ends, and so executes, a partly written reset zero


@dataclass(frozen=True)
class Report:
    """Everything one cycle established. Times are the driver's monotonic clock."""
    number: int                                  # of the cycle; a missing one is a report that was not passed on
    t: float
    state: int
    reasons: tuple[str, ...]
    role: int
    role_reason: str
    decision: Decision
    command_sent: bool
    command_acknowledged: bool
    target: dd.WheelTarget | None                # sent in this cycle, wheel frame
    wire_target: tuple[int, int] | None          # the arguments of the `m` request
    scaled: bool
    sample: enc.Sample | None
    odometry: enc.OdometrySample | None
    measured_cpf: tuple[float, float] | None
    measured_speed: tuple[float, float] | None
    tracking_error: tuple[float, float] | None
    last_ack: float | None
    counters: Counters
    rejected_samples: int
    resets_detected: int
    no_motion: tuple[bool, bool]                 # per wheel, as the two below
    tracking_fault: tuple[bool, bool]
    uncommanded: tuple[bool, bool]
    events: dict[str, int]                       # fault code -> times raised since the process started
    publisher_conflicts: int
    zero_command: int                            # ZERO_*, since authority was last lost
    odometry_discontinuity: bool
    last_accepted_sample: float | None
    zero_unconfirmed: bool
    log: tuple[tuple[float, str], ...]           # decisions of this cycle, when they were made
    diagnostics: tuple[dict, ...] = ()


class _Sustained:
    """True once a condition has been measured for `hold` seconds without interruption. None: unknown."""

    def __init__(self, hold: float):
        self.hold, self.measured, self.active = hold, 0.0, False

    def update(self, dt: float, condition: bool | None) -> bool:
        """One interval of dt seconds. Returns whether the condition has just become active."""
        before = self.active
        if condition:
            self.measured += dt
            self.active = self.active or self.measured >= self.hold - 1e-9
        else:
            self.measured = 0.0
            self.active = self.active and condition is None          # only a measurement ends a fault
        return self.active and not before


class MotorDriver:
    def __init__(self, config: MotorConfiguration, gate: AuthorizationGate, open_port: Callable[[], object],
                 settings: Settings = Settings(), clock: Callable[[], float] = time.monotonic,
                 wall_clock: Callable[[], float] = time.time):
        self.cfg, self.gate, self.settings, self.clock, self.wall_clock = config, gate, settings, clock, wall_clock
        self._open_port = open_port
        self.port = None
        self.state = CLOSED
        self.fault_reasons: list[str] = []
        self.role, self.role_reason = ROLE_NOT_ATTEMPTED, "port not opened"
        self.counters = Counters()
        self.encoder_reset = "not attempted"
        self._reader = mp.ReplyReader()
        self._fail = {mp.COUNTS: 0, mp.OK: 0}
        self._unanswered: deque[_Line] = deque(maxlen=MAX_OPEN)            # in the order sent
        self._order_lost = False                 # a line had to be dropped from `_unanswered`: no reply is certain any more
        self._quiet_needed = False
        self._line: bytes | None = b""           # accepted by the host since the last CR; None: not known
        self._phase, self._phase_t = "", 0.0
        self._still: list[tuple[int, int]] = []
        self._zero_pending = False
        self._interruptions = 0                  # of the authority, as seen at the start of this cycle
        self._zero_tried = False                 # written in full since authority was lost
        self._previous = (0.0, 0.0)              # continuous wheel target sent last [m/s]
        self._in_force: tuple[tuple[int, int], bool] | None = None   # (target counts, acknowledged) since the last m
        self._regulated = -math.inf              # when the latest acknowledged `m` was sent, of a run of non-zero ones
        self._cycles = 0
        self.tracker = enc.EncoderTracker(config.r, config.n, config.wheel_max, config.encoder_signs)
        self.odometry = enc.Odometry(config.r, config.n, config.b)
        self._gap = False
        self._last_ack: float | None = None
        self._last_accepted: float | None = None
        self._errors: deque[tuple[float, float, float]] = deque()
        self._span = [self._segment()]           # what held since the last accepted sample, one entry per change
        self._outlived = math.inf                # after a reset: from when on no target of before it can still be in force
        m = config.monitor
        self._faults = {} if m is None else {code: (_Sustained(hold), _Sustained(hold)) for code, hold in (
            (FLT_NO_MOTION, m.no_motion_time), (FLT_TRACK, m.tracking_time), (FLT_UNCOMMANDED, m.uncommanded_time))}
        self.events = dict.fromkeys(CONSISTENCY, 0)
        self._evidence = dict.fromkeys(CONSISTENCY, "")                    # what was measured when the fault was last raised
        self._zero_level = ZERO_NOT_ISSUED
        self._opened = False
        self._decided = Decision(False)          # the latest decision; for the diagnostics, as the next three
        self._refused: tuple[float, Decision] | None = None
        self._withdrawn_at: float | None = None
        self._start_noted = False                # of the present ACTIVE state
        self._begin_cycle()

    # ------------------------------------------------------------------------------ cycle
    def _begin_cycle(self) -> None:
        self._sent: tuple[dd.WheelTarget, tuple[int, int], bool] | None = None
        self._acked = False
        self._scaled, self._sent_at = False, math.nan
        self._sample: enc.Sample | None = None
        self._odom: enc.OdometrySample | None = None
        self._measured: tuple[float, float] | None = None
        self._log: list[tuple[float, str]] = []
        self._diagnostics: list[dict] = []

    def _note(self, what: str) -> None:
        self._log.append((self.clock(), what))

    def _diagnose(self, kind: str, t: float, **what) -> None:
        if len(self._diagnostics) < DIAGNOSTICS:
            self._diagnostics.append({"diagnostic": kind, "monotonic": t, "cycle": self._cycles, **what})

    def _held(self, d: Decision) -> dict:
        """What a decision rested on. Interruptions: of this gate; the supervisor's own count is the lease's."""
        return {"reasons": d.reasons, "lease_valid": d.lease_valid, "epoch": d.lease_epoch, "lease": d.lease_sequence, "lease_age": d.lease_age,
                "supervisor_interruption": d.lease_interruption, "command_epoch": d.command_epoch, "command_names_lease": d.command_sequence,
                "command_age": d.command_age, "interruptions": d.interruptions, "after_input": d.after_input}

    def _withdrawal(self, to: int, cause: str, needs: str | None = None) -> None:
        """Called before the state changes. cause: '' if the latest decision is the reason. needs: what motion waits for, if not what that decision says."""
        d, t = self._decided, self.clock()
        self._withdrawn_at = t
        interrupted = d.interruptions != self._interruptions
        self._diagnose("withdrawal", t, **{"from": STATE_NAMES[self.state], "to": STATE_NAMES[to]},
                       cause=cause or ("authority was interrupted since the cycle began" if d.permitted else "refused"),
                       needs=d.needs if needs is None else needs, interrupted=interrupted, interruptions_at_begin=self._interruptions,
                       **self._held(d), inputs=self.gate.recent())

    def cycle(self) -> Report:
        self._cycles += 1
        self._begin_cycle()
        try:
            if self.state == CLOSED:
                self._open()
            elif self.state == BOOT_WAIT:
                self.port.read(0.0)                                  # bootloader output is discarded
                if self.clock() - self._phase_t >= self.settings.boot_wait_s:
                    self._drain()
                    self.state, self._phase, self._phase_t = VERIFYING, "listen", self.clock()
                    self.role, self.role_reason = ROLE_IN_PROGRESS, "listening for unsolicited data"
            elif self.state == VERIFYING:
                self._verify()
            elif self.state in (INHIBITED, ACTIVE):
                self._run()
            elif self.state in (FAULT_COMM, FAULT_RESET) and self.port is not None:
                if self._unsafe():
                    self._stray(self.port.read(0.0))                 # receive only: a line would run the fragment
                else:
                    self._poll_encoders(faulted=True)
        except PortLost as exc:
            self._lost(str(exc))
        return self._report()

    def _open(self) -> None:
        if self._opened:                                             # one open per process, successful or not
            return
        self._opened = True
        try:
            self.port = self._open_port()
        except PortError as exc:
            self.fault_reasons = [f"port not opened: {exc}"]
            return
        self.state, self._phase_t = BOOT_WAIT, self.clock()
        self.role_reason = "waiting for the device to boot"

    def _lost(self, why: str) -> None:
        if self.port is not None:
            self.port.close()
            self.port = None
        self._quiet_needed = False
        self._in_force = None
        if self.state == ACTIVE:
            self._withdrawal(FAULT_COMM, "the port was lost", PROCESS)
        self._zero_pending = self._zero_pending or self.state == ACTIVE
        if self.state == FAULT_RESET:                                # the first fault stays the state
            self.fault_reasons.append(f"{FLT_COMM}: {why}; the port is not reopened")
        if self.state not in FAULTS:
            self.state, self.fault_reasons = FAULT_COMM, [f"{FLT_COMM}: {why}; the port is not reopened"]
            if self.role != ROLE_VERIFIED:
                self.role, self.role_reason = ROLE_FAILED, f"device lost during verification: {why}"

    def close(self) -> tuple[dict, ...]:
        """Process shutdown: a last zero if a non-zero target may be in force, with its acknowledgement awaited
        so that it has left the host, then the port is closed. Nothing is written after a fragment that may move.
        Returns the diagnostics of this zero."""
        self._diagnostics = []
        if self.port is None:
            return ()
        try:
            if not self._unsafe() and (self.state == ACTIVE or (self._zero_pending and self.state not in FAULTS)):
                self._send_zero("the process is ending")
        except PortError:
            pass
        if self.port is not None:
            self.port.close()
            self.port = None
        return tuple(self._diagnostics)

    # ---------------------------------------------------------------------- serial transactions
    def _drain(self) -> None:
        self.port.read(0.0)
        self._reader.clear()

    def _stray(self, data: bytes) -> None:
        """Lines that arrive while no request is outstanding."""
        for kind, _ in self._reader.feed(data):
            self._unmatched(kind)

    def _unmatched(self, kind: str) -> None:
        if kind == mp.MALFORMED:
            self.counters.malformed_replies += 1
        elif (line := self._match(kind)) is not None:
            self.counters.late_replies += 1
            self._reset_zero_completed(line)
            if self._zero_tried and not self._unsafe() and self._proves_zero(line):
                self._zero_pending = False
                self._zero_level = max(self._zero_level, ZERO_EXECUTED)
        else:
            self.counters.unexpected_replies += 1
            self._expect(kind, zero=False)                           # replies and requests have slipped

    def _expect(self, kind: str, zero: bool, completes: bool = False) -> _Line:
        self._order_lost = self._order_lost or len(self._unanswered) == MAX_OPEN
        self._unanswered.append(line := _Line(kind, zero, completes))
        return line

    def _may_answer(self, kind: str) -> bool:
        return any(line.kind == kind for line in self._unanswered)

    def _match(self, kind: str) -> _Line | None:
        """The earliest open line that can have sent this reply. It and all lines before it are closed."""
        if not self._may_answer(kind):
            return None
        while (line := self._unanswered.popleft()).kind != kind:
            pass
        return line

    def _proves_zero(self, line: _Line) -> bool:
        """`line` is the earliest possible sender of an `OK`; the later ones are still open."""
        return not self._order_lost and line.zero and all(x.zero for x in self._unanswered if x.kind == mp.OK)

    def _reset_zero_completed(self, line: _Line) -> None:
        """INC4B5-F01. `line` is the earliest possible sender of an `OK`. If it is the CR that ended a partly written reset zero and no
        other `OK` is open, the controller has executed that prefix, which is `m 0 0`, after every target: from now on the target is zero.
        For the motion monitor only. `_span` keeps the unknown it holds, so the target of the interval in progress stays unknown.
        What the status says of the zero does not change: no `m 0 0` was written in full."""
        if line.completes and self._in_force is None and not self._order_lost and not self._may_answer(mp.OK):
            self._in_force = ((0, 0), True)
            self._note("reset zero completed by the CR: target zero for the motion monitor")

    def _unsafe(self) -> bool:
        """A further byte could end a line that moves a wheel."""
        return self._line is None or mp.may_move(self._line)

    def _settle_line(self, preempt: Callable[[], bool] = lambda: False) -> None:
        """Before a request: take what is already there, and after a time-out wait for a quiet line."""
        if (data := self.port.read(0.0)):
            self._stray(data)
        if self._quiet_needed:
            quiet = self.settings.reply_timeout_s
            end, limit = self.clock() + quiet, self.clock() + 3 * quiet
            while (now := self.clock()) < min(end, limit):
                if preempt():
                    break
                if (data := self.port.read(min(end - now, 0.005))):
                    self._stray(data)
                    end = self.clock() + quiet
            else:
                if now >= end:                                       # quiet, not merely the time limit
                    self._quiet_needed = False                       # says nothing about the replies still open
        if self._reader.partial:                                     # an unterminated fragment answers nothing
            self.counters.malformed_replies += 1
            self._reader.clear()

    def _transact(self, request: bytes, expect: str, timeout: float) -> Reply:
        """One request and its reply. `_settle_line` has been called; nothing else is in progress. The only
        place that writes."""
        if self._unsafe():
            return Reply(False)
        if b" " in self._line and request != mp.CR:                  # past the letter: only a CR ends it
            failures, fragment = dict(self._fail), self._line
            r = self._transact(mp.CR, mp.OK, timeout)                # executes as `m 0 0`, with its own reply
            self._fail = failures                                    # neither a success nor a failure of its class
            if self.state == FAULT_RESET:                            # the reset zero: its one attempt, ended by the CR
                self._note(f"CR after the incomplete `{fragment.decode('ascii')}` "
                           + ("not written" if not r.written else "answered" if r.ok else "written, no certain reply"))
            if self._line != b"":                                     # refused, or its length is unknown
                return self._failed(expect)
        before = self._line
        self._line = None                                            # not known while, or if, the write fails
        sent = self.port.write(request, timeout)
        if 0 < sent <= len(request):
            self._line = request[:sent].rsplit(mp.CR, 1)[-1]
        elif sent == 0:
            self._line = before
        if sent != len(request):
            self.counters.write_failures += 1
            return self._failed(expect)
        t_sent = self.clock()
        deadline = t_sent + timeout
        mine = self._expect(expect, zero=expect == mp.OK and request == ZERO_REQUEST,
                            completes=request == mp.CR and self.state == FAULT_RESET)
        got: list[tuple[tuple[int, int] | None, float]] = []
        certain = zero = False
        while (now := self.clock()) < deadline and not certain:
            data = self.port.read(deadline - now)
            for kind, counts in self._reader.feed(data) if data else ():
                if kind == expect and not certain:
                    line = self._match(kind)
                    certain, zero = line is mine and not self._order_lost, zero or self._proves_zero(line)
                    self._reset_zero_completed(line)
                    got.append((counts, self.clock()))
                else:
                    self._unmatched(kind)
        if not got:
            self.counters.reply_timeouts += 1
            self._quiet_needed = True
            return replace(self._failed(expect), written=True)
        counts, t_reply = got[-1]
        self.counters.late_replies += len(got) - 1
        if not certain:
            self._quiet_needed = True
            self.counters.ambiguous_replies += 1
            self._count_failure(expect)
            return Reply(False, counts, True, t_sent, t_reply, True, zero)
        if expect in self._fail:
            self._fail[expect] = 0
        return Reply(True, counts, False, t_sent, t_reply, True, zero)

    def _count_failure(self, expect: str) -> None:
        if expect in self._fail:
            self._fail[expect] += 1

    def _failed(self, expect: str) -> Reply:
        self._count_failure(expect)
        return Reply(False)

    # ------------------------------------------------------------------------------ verification
    def _verify(self) -> None:
        s = self.settings
        if self._phase == "listen":
            if self.port.read(0.0):
                self._role_failed("unsolicited data while listening: another device, or noise at another baud rate")
            elif self.clock() - self._phase_t >= s.listen_s:
                self._phase = "baud"
            return
        if self._phase == "baud":
            r = self._transact(mp.baud_request(), mp.BAUD_REPLY, s.verify_timeout_s)
            if not r.ok or self._other_lines():
                self._role_failed("no clean `57600` reply to the baud-rate request")
                return
            self._phase = "counts"
            self.role_reason = "baud-rate reply correct"
            return
        self._settle_line()
        r = self._transact(mp.encoder_request(), mp.COUNTS,
                           s.verify_timeout_s if self._phase == "counts" else s.reply_timeout_s)
        if self._phase == "counts":
            if not r.ok or self._other_lines():
                self._role_failed("no clean reply of two integers to the encoder request")
                return
            self.role, self.role_reason, self._phase = ROLE_VERIFIED, "", "still"
        if not r.ok:
            self._encoders_not_reset("skipped: the encoder reading was not reliable")
            return
        self._still.append(r.counts)
        if len(set(self._still)) > 1:
            self._encoders_not_reset("skipped: the wheels were moving")
        elif len(self._still) >= s.stationary_samples:
            self._settle_line()
            r = self._transact(mp.reset_encoders_request(), mp.OK, s.reply_timeout_s)
            self.encoder_reset = "done" if r.ok else "unconfirmed; not repeated"
            self._enter_inhibited()

    def _other_lines(self) -> bool:
        c = self.counters
        return bool(c.malformed_replies or c.unexpected_replies or c.late_replies)

    def _encoders_not_reset(self, why: str) -> None:
        self.encoder_reset = why
        self._enter_inhibited()

    def _role_failed(self, why: str) -> None:
        self.state, self.role, self.role_reason = FAULT_ROLE, ROLE_FAILED, why
        self.fault_reasons = [f"{FLT_ROLE}: {why}"]

    # ------------------------------------------------------------------------- normal operation
    def _decide(self) -> Decision:
        d = self._decided = self._judge(t := self.clock())
        if not d.permitted:
            self._refused = t, d
        return d

    def _judge(self, t: float) -> Decision:
        d = self.gate.evaluate(t)
        if (active := [c for c, w in self._faults.items() if any(x.active for x in w)]):
            return replace(d, permitted=False, reasons=tuple(f"{c}: {CONSISTENCY[c]}" for c in active) + d.reasons)
        exp = self.cfg.override_expires
        if exp is not None and self.wall_clock() >= exp:             # V2-CFG-012: no value changes, motion ends
            why = "CND-CFG-EXPIRED: a motion-relevant temporary override has expired"
            return Decision(False, d.reasons + (why,), lease_valid=d.lease_valid, lease_epoch=d.lease_epoch,
                            lease_sequence=d.lease_sequence, needs=PROCESS, after_input=d.after_input)
        return d

    def _enter_inhibited(self, cause: str = "") -> None:
        if self.state == ACTIVE:
            self._note("inhibited")
            self._withdrawal(INHIBITED, cause)
        self.state, self._zero_pending, self._previous = INHIBITED, True, (0.0, 0.0)
        self._zero_tried, self._zero_level = False, ZERO_NOT_ISSUED
        self._span.append(self._segment())

    def _run(self) -> None:
        d = self._decide()
        if self.state == ACTIVE and (not d.permitted or d.interruptions != self._interruptions):
            self._enter_inhibited()                                  # also for a hold or revocation that is over already
        self._interruptions = d.interruptions
        self._settle_line(preempt=lambda: (self._zero_pending and not self._zero_tried)
                          or (self.state == ACTIVE and not self._decide().permitted))
        if self._zero_pending or (self.state == INHIBITED and self._may_answer(mp.COUNTS)):
            self._send_zero("" if self._zero_pending else "the reply to an encoder request is open")     # its `OK` closes a lost `e`
            if self.state in FAULTS:
                return
        self._poll_encoders()
        if self.state in FAULTS:
            return
        if self.state == INHIBITED:
            if self._zero_pending or not self._decide().permitted:
                return
            self.state, self._previous, self._start_noted = ACTIVE, (0.0, 0.0), False
            self._span.append(self._segment())
        self._settle_line(preempt=lambda: not self._decide().permitted)
        plan = self._target()
        reference = -math.inf                                        # until when the PID reference is usable for a start
        if plan is not None and self._starts(plan[0]):
            reference = self.clock() + self.cfg.tf
            if not self._restart():
                if self.state not in FAULTS:
                    self._enter_inhibited("the restart zero is not certain")
                return
            self._note("restart zero executed")
            plan = self._target()                                    # what was planned before the transaction is void
        if plan is None:
            self._enter_inhibited()
            self._send_zero()
            return
        target, following, self._scaled = plan
        if self._starts(target) and self.clock() > reference:
            self._note("restart zero too old")
            self._enter_inhibited("the restart zero is too old")
            return
        d = self._decided
        self._send(target, following)
        if any(target.counts) and self._sent and not self._start_noted:
            self._start_noted = True
            t, last = self._refused or (math.nan, None)
            self._diagnose("start", self._sent_at, target=self._sent[1], acknowledged=self._acked, withdrawn=self._withdrawn_at, **self._held(d),
                           last_refused=t, last_refusal=last.reasons if last else (), last_needs=last.needs if last else "", inputs=self.gate.recent())

    def _target(self) -> tuple[dd.WheelTarget, tuple[float, float], bool] | None:
        """`_plan` of the decision in force when this returns, the instant of transmission. None: no authority, authority that was
        interrupted since the cycle began, or an intent that does not settle."""
        d = self._decide()
        for _ in range(REPLANS):
            if not d.permitted or d.interruptions != self._interruptions:
                return None
            plan, planned = self._plan(d), d
            d = self._decide()
            if (d.permitted, d.interruptions, d.v, d.w, d.envelope, d.issued) == (
                    True, planned.interruptions, planned.v, planned.w, planned.envelope, planned.issued):
                return plan
        self._note("the command kept changing while its target was computed")
        return None

    def _starts(self, target: dd.WheelTarget) -> bool:
        """The target would start the PID frames, or restart them, with whatever encoder reference is left."""
        return any(target.counts) and not self._regulating()

    def _regulating(self) -> bool:
        """The PID frames run now, so that their encoder reference is current."""
        return self.clock() - self._regulated <= 0.5 * self.cfg.auto_stop

    def _restart(self) -> bool:
        """`m 0 0` for the PID reference. Returns whether it was executed for certain and nothing is doubtful on the line."""
        if self._quiet_needed:                                       # the line did not become quiet
            return False
        before, failures = replace(self.counters), self._fail[mp.OK]
        self._send(dd.WheelTarget((0, 0), (0.0, 0.0), False, False), self._previous, "restart: reference of the PID frames")
        if not self._acked:
            return False
        self._fail[mp.OK] = failures
        self._settle_line()
        return self.counters == before

    def _plan(self, d: Decision) -> tuple[dd.WheelTarget, tuple[float, float], bool]:
        """(integer target, continuous target, scaled) for an authorized command."""
        c = self.cfg
        # The limits in force now AND those the command was issued under: neither relaxes the other.
        active, issued = c.limits_for(d.envelope), c.limits_for(d.issued)
        env = replace(active, **{f: min(getattr(active, f), getattr(issued, f)) for f in LIMIT_FIELDS})
        v, w, s = dd.scale_to_limits(d.v, d.w, c.b, env.wheel, env.linear, env.angular)
        bound = dd.wheel_step_bound(env.linear_acceleration, env.angular_acceleration, c.b, self.settings.cycle_s,
                                    c.step_factor)
        wheels = dd.wheel_speeds(v, w, c.b)
        nxt = dd.step_toward(self._previous, wheels, bound) if bound > 0.0 else (0.0, 0.0)
        # An intermediate target must satisfy the limits in force now, which may have been lowered.
        bv, bw = dd.body_twist(*nxt, c.b)
        k = dd.limit_scale(bv, bw, c.b, env.wheel, env.linear, env.angular)
        nxt = (nxt[0] * k, nxt[1] * k)
        target = dd.realize(nxt, c.r, c.b, c.n, c.tf, env.wheel, env.linear, env.angular, c.min_effective, mp.INT16_MAX)
        return target, nxt, s < 1.0

    def _send_zero(self, cause: str = "") -> None:
        cause = cause or ("no zero is known to be executed" if self._zero_tried else "no motion authority")
        self._settle_line(preempt=lambda: not self._zero_tried)      # a first stop does not wait for a quiet line
        self._send(dd.WheelTarget((0, 0), (0.0, 0.0), False, False), (0.0, 0.0), cause)

    def _send(self, target: dd.WheelTarget, continuous: tuple[float, float], cause: str = "") -> None:
        """cause: of a zero that no command asked for."""
        wire = (self.cfg.motor_signs[0] * target.counts[0], self.cfg.motor_signs[1] * target.counts[1])
        limit = max(abs(wire[0]), abs(wire[1]))
        if limit:
            self._zero_level = ZERO_NOT_ISSUED                       # an earlier zero says nothing about what follows this target
        else:
            self._regulated = -math.inf
        r = self._transact(mp.motor_request(wire[0], wire[1], limit), mp.OK, self.settings.reply_timeout_s)
        self._previous = continuous
        self._acked, self._sent_at = r.ok, r.t_sent
        if cause:                                                    # the `OK` is its own, some zero's, or nothing certain
            self._diagnose("zero", r.t_sent if r.written else self.clock(), cause=cause, state=STATE_NAMES[self.state], written=r.written, acknowledged=r.ok,
                           executed=r.ok or r.zero, reply_after=r.t_reply - r.t_sent, open_replies=len(self._unanswered))
        if r.written:
            self._sent = (target, wire, r.ok)
            self._in_force = (target.counts, r.ok)
            if target.counts == (0, 0):
                if self.state != ACTIVE:
                    self._log.append((r.t_sent, "zero written"))
                self._zero_level = max(self._zero_level, ZERO_ACKNOWLEDGED if r.ok else ZERO_EXECUTED if r.zero else ZERO_ISSUED)
            self._zero_tried = target.counts == (0, 0)
        else:
            self._in_force = None
            if self._unsafe():
                self._framing_lost()
            elif self.state not in FAULTS:
                self._enter_inhibited("the target was not written")  # a zero is the next request
            self._regulated = -math.inf
        self._span.append(self._segment())
        if r.ok:
            self._last_ack = r.t_reply
            if limit:
                self._regulated = r.t_sent
        if target.counts == (0, 0) and r.zero:
            self._zero_pending = False
        self._check_failures()

    def _check_failures(self) -> None:
        worst = max(self._fail, key=lambda k: self._fail[k])
        if self._fail[worst] >= self.settings.failure_limit and self.state not in FAULTS:
            what = "encoder" if worst == mp.COUNTS else "motor"
            self._fault(FAULT_COMM, f"{FLT_COMM}: {self._fail[worst]} consecutive {what} replies missing or unusable")

    def _framing_lost(self) -> None:
        """No zero attempt and no polling: either would execute the fragment first."""
        held = "an unknown part of a command" if self._line is None else f"`{self._line.decode('ascii')}`"
        if self.state == FAULT_RESET:                                # the first fault stays the state
            self._note("transmission ended")
            self.fault_reasons.append(f"{FLT_COMM}: incomplete write: {held} may be in the Motor Nano's line buffer; nothing more is sent")
            return
        self._note(STATE_NAMES[FAULT_COMM])
        if self.state == ACTIVE:
            self._withdrawal(FAULT_COMM, "incomplete motor command", PROCESS)
        self.state, self._zero_pending, self._previous = FAULT_COMM, True, (0.0, 0.0)
        self.fault_reasons = [f"{FLT_COMM}: incomplete motor command: {held} may be in the Motor Nano's line buffer and "
                              "any further line would execute it; nothing more is sent, no zero command was issued"]

    def _fault(self, state: int, why: str) -> None:
        """FAULT_COMM or FAULT_RESET: one attempt of a zero; afterwards `e` only."""
        self._note(STATE_NAMES[state])
        if self.state == ACTIVE:
            self._withdrawal(state, why, PROCESS)
        self.state, self.fault_reasons, self._previous = state, [why], (0.0, 0.0)
        self._zero_pending = True
        self._span.append(self._segment())
        if state == FAULT_RESET:
            self._stop_after_reset()
        else:
            self._send_zero(f"fault: {STATE_NAMES[state]}")

    def _stop_after_reset(self) -> None:
        """OD-INC4B4-01. Nothing that was sent or answered before this counts for this zero."""
        self._zero_tried, self._zero_level, self._sent, self._acked = False, ZERO_NOT_ISSUED, None, False
        if self.role != ROLE_VERIFIED or self._unsafe():
            self._note("reset zero suppressed: role not verified or line not safe")
            return
        self._send_zero("a reset of the Motor Nano was recognized")
        if self._sent:
            how = "acknowledged" if self._acked else "executed, reply not its own for certain" if self._zero_level == ZERO_EXECUTED else \
                "written, not acknowledged"
        else:
            how = "not written" if self._line == b"" else "incomplete: " + (
                "accepted length unknown" if self._line is None else f"`{self._line.decode('ascii')}` accepted")
        self._note(f"reset zero {how}")

    # ------------------------------------------------------------------------------- encoders
    def _poll_encoders(self, faulted: bool = False) -> None:
        self._settle_line(preempt=lambda: self.state == ACTIVE and not self._decide().permitted)
        if self._may_answer(mp.COUNTS) and not faulted:              # two open `e` could never be told apart
            return
        r = self._transact(mp.encoder_request(), mp.COUNTS, self.settings.reply_timeout_s)
        if r.counts is None:
            self._gap = True
            if self._unsafe() and self.state != FAULT_COMM:
                self._framing_lost()
            if not faulted:
                self._check_failures()
            return
        t = 0.5 * (r.t_sent + r.t_reply)
        s = self.tracker.update(r.counts, t, after_gap=self._gap, ambiguous=r.ambiguous)
        self._sample = s
        if not r.ambiguous:
            self._gap = False
        if s.kind == enc.RESET:
            self._forget_motion()
            if not faulted:
                self._fault(FAULT_RESET, f"{FLT_RESTART}: Motor Nano reset detected ({s.reason})")
            else:
                self.fault_reasons.append(f"{FLT_RESTART}: Motor Nano reset detected after the fault")
            return
        if s.kind == enc.ACCEPTED:                                   # also after a fault: do the wheels stop?
            self._last_accepted = s.t
            if not faulted:
                self._odom = self.odometry.integrate(s)
            self._measured = (s.delta[0] * self.cfg.tf / s.dt, s.delta[1] * self.cfg.tf / s.dt)
            if self._in_force is None and s.t >= self._outlived:     # ended by the auto-stop; the target up to here is still unknown
                self._in_force = ((0, 0), False)
            self._monitor(s.dt)
        elif s.kind != enc.AMBIGUOUS:                                # measuring begins again; an ambiguous reply is a missed one
            self._span = [self._segment()]
            for w in (w for wheels in self._faults.values() for w in wheels):
                w.update(0.0, None)
        if faulted:
            return
        if self.tracker.consecutive_rejected >= self.settings.failure_limit:
            self._fault(FAULT_COMM, f"{FLT_COMM}: {self.tracker.consecutive_rejected} consecutive encoder samples "
                                    f"rejected ({s.reason})")
            return
        self._check_failures()

    def _forget_motion(self) -> None:
        """At a reset: whether a target of before it runs in the restarted controller is not known, unless the last one was zero."""
        zero = self._in_force is not None and self._in_force[0] == (0, 0)
        end = self.clock() + (0.0 if zero else self.cfg.auto_stop + self.cfg.tf)
        self._outlived = min(self._outlived, end)                    # no target follows the first recognition: a further reset adds no time
        self._in_force = None
        self._span = [self._segment()]
        self._errors.clear()
        for w in (w for wheels in self._faults.values() for w in wheels):
            w.update(0.0, None)                                      # evidence begins again; an active fault stays

    def _segment(self) -> tuple[tuple[tuple[int, int], bool] | None, bool]:
        """What holds from now on: (`_in_force`, motion authority withdrawn by this driver). Neither is derived from the other."""
        return self._in_force, self.state != ACTIVE

    def _monitor(self, dt: float) -> None:
        """One accepted interval of dt seconds against everything that held during it (module docstring)."""
        span, self._span = self._span, [self._segment()]             # the first: what held when the interval began
        m, t, limits = self._measured, self._last_accepted, self.cfg.monitor
        if limits is not None:
            for code, wheels in self._faults.items():
                for i in (0, 1):
                    fits = {self._inconsistent(code, *(force or (None, False)), i, m[i], limits, withdrawn) for force, withdrawn in span}
                    if dt > self.settings.known_interval_s:
                        fits = {None}
                    if wheels[i].update(dt, fits.pop() if len(fits) == 1 else None):
                        self.events[code] += 1
                        self._note(f"detected {code}")
                        self._evidence[code] = self._measured_against(span[-1], [j for j in (0, 1) if wheels[j].active])
                        self.gate.interrupt(self._alert(code), self.clock())
                        self._zero_pending = self._zero_pending or self.state == INHIBITED      # once more
        if span[-1][0] is not None:
            target = span[-1][0][0]
            self._errors.append((t, target[0] - m[0], target[1] - m[1]))
        while self._errors and t - self._errors[0][0] > self.settings.tracking_window_s:
            self._errors.popleft()

    def _measured_against(self, segment: tuple, wheels: list[int]) -> str:
        """The evidence of a fault: what was measured, and what was known of authority and target. No cause."""
        force, withdrawn = segment
        target = "target of the controller not known" if force is None else f"target {list(force[0])}" + ("" if force[1] else ", not confirmed")
        return (", ".join(f"{('left', 'right')[i]} wheel" for i in wheels) + f" at {[round(self._measured[i], 1) for i in wheels]} counts/frame, "
                f"motion authority {'withdrawn' if withdrawn else 'held'}, {target}")

    def _alert(self, code: str) -> str:
        return f"{code}: {CONSISTENCY[code]} ({self._evidence[code]})"

    @staticmethod
    def _inconsistent(code: str, target: tuple[int, int] | None, acked: bool, i: int, m: float, x: MonitorLimits,
                      withdrawn: bool = False) -> bool | None:
        """None: no evidence either way. target None: not known, which matters to uncommanded motion only under an authorization."""
        if code == FLT_UNCOMMANDED:
            if abs(m) < x.uncommanded_measured:
                return False
            return True if withdrawn or target == (0, 0) else None if target is None else False
        if target is None:
            return None
        if code == FLT_NO_MOTION:
            still = abs(target[i]) >= x.no_motion_target and abs(m) < x.no_motion_measured
            return None if still and not acked else still
        return target != (0, 0) and (abs(m) > (1.0 + x.tracking_excess_ratio) * abs(target[i]) + x.tracking_excess_margin
                                     or m * target[i] < 0)

    # --------------------------------------------------------------------------------- report
    def _report(self) -> Report:
        c, now = self.cfg, self.clock()
        d = self._decide()
        if self.state in FAULTS or (self.state == CLOSED and self.fault_reasons):
            reasons = tuple(self.fault_reasons) + tuple(self._alert(c) for c, w in self._faults.items() if any(x.active for x in w))
        elif self.state in (CLOSED, BOOT_WAIT, VERIFYING):
            reasons = (self.role_reason,)
        elif self.state == ACTIVE:
            reasons = ()
        else:
            reasons = d.reasons
        if self._zero_pending and self.state not in (CLOSED, BOOT_WAIT, VERIFYING):
            reasons += ("the zero command is not acknowledged",)
        speed = None
        if self._measured is not None:
            speed = tuple(dd.frame_speed(m, c.r, c.n, c.tf) for m in self._measured)
        err = None
        if self._measured is not None and self._errors:
            k = dd.frame_speed(1.0, c.r, c.n, c.tf) / len(self._errors)
            err = (k * sum(e[1] for e in self._errors), k * sum(e[2] for e in self._errors))
        flags = {c: tuple(x.active for x in self._faults[c]) if self._faults else (False, False) for c in CONSISTENCY}
        broken = self._sample is not None and self._sample.kind in (enc.REJECTED, enc.AMBIGUOUS, enc.RESET)
        return Report(
            self._cycles, now, self.state, reasons, self.role, self.role_reason, d, self._sent is not None, self._acked,
            self._sent[0] if self._sent else None, self._sent[1] if self._sent else None, self._scaled,
            self._sample, self._odom, self._measured, speed, err, self._last_ack, Counters(**vars(self.counters)),
            self.tracker.rejected, self.tracker.resets, flags[FLT_NO_MOTION], flags[FLT_TRACK], flags[FLT_UNCOMMANDED],
            dict(self.events), self.gate.counters.conflicts,
            ZERO_NOT_ISSUED if self.state == ACTIVE else self._zero_level, broken or self.tracker.discontinuity_latched,
            self._last_accepted, self._zero_pending, tuple(self._log), tuple(self._diagnostics))
