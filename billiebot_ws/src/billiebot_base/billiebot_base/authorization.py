"""The driver's own enforcement of the motion lease and the authorized command (SW §23.3, §13.4;
IF-ROS-03, IF-ROS-04; V2-MOB-009, -010; V2-SAF-005). No ROS; every time is the caller's monotonic clock.

Motion is permitted at an instant only if ALL of these hold (`evaluate`):
  * a held lease, granted for a source, whose validity, timed from ITS receipt here, has not expired;
  * a command received less than the freshness limit ago, issued under a lease received here in the same
    grant and itself still within its validity, for the lease's source and under that lease's envelope;
  * no second publisher on either topic in the latest sample of the ROS graph (`set_publishers`). The node takes
    a sample every 0.1 s; an evaluation uses the last one and does not query the graph, so a second publisher
    is acted on only after discovery and the next sample. Until then its messages are judged by content;
  * nothing that blocks motion permanently in this process (`blocks`: configuration, qualification, signs).

Leases (the newest sequence of the current epoch counts; there is no replay protection, SW §23.3):
  * A lease of a new epoch is not honoured for motion until this driver has first received a lease WITHOUT
    motion authority (source NONE or validity 0) in that epoch. The supervisor starts every epoch in that
    state and leaves it only on an explicit operator request (V2-SAF-010), so the transition is the
    evidence of re-authorization that IF-ROS-04 can carry. It also applies to the first epoch seen after a
    driver restart: a grant already running when the driver starts is not picked up.
  * Validity 0, source NONE or envelope NONE revokes at once and discards the held command.
  * A sequence not above the newest one is discarded, never extends validity. An equal sequence with
    revoking content still revokes. An epoch left behind is never accepted again.
  * A malformed lease or command is treated as an absent one: what is held is dropped.
  * Any loss of authority (expiry, revocation, change of source, session or mission, conflict) drops the held
    command: motion needs a command received afterwards under a lease received afterwards.

The ZERO envelope (proximity hold, SW §22.6; INC3-F02) keeps the lease but permits no motion:
  * a command issued under it is executed as zero, whatever velocity it carries;
  * its first lease discards the held command and every earlier lease of the grant as a basis for commands, so
    that a command from before the hold is refused whenever it arrives;
  * the first lease without it does the same with everything received during the hold. Releasing the hold
    therefore moves nothing: that takes a new command issued under a lease received after the release.
  * a hold or revocation that arrives late, after a newer lease, still disqualifies what was issued up to it.

Interruptions that were never received (OD-INC4-01). The topics keep one message, so a short hold or revocation can be
overwritten before it is taken. Every lease therefore carries `interruption`, which the supervisor increases whenever
authority ended, a hold began or a hold ended. A lease with another value than the grant's says that something of the
kind happened in between: every earlier lease and the held command are discarded, as if it had been received. A value
that decreases within an epoch is malformed.

The driver's own faults (`interrupt`) end authority in the same way and in addition require a lease without motion
authority before any later grant, as after a publisher conflict.

Between other envelopes a renewal does not interrupt motion. A held command is limited by the newest lease
and by the lease it was issued under, so a relaxed limit applies only to commands issued after it.
A validity above the configured lease validity is limited to it.

Diagnostics (OD-INC4C-02). The gate keeps its last INPUTS inputs in the order in which it took them, with what each did, and a decision says
after which of them it was made and what it would take to permit motion again (NEEDS). Nothing is decided from either.

At exactly the limit (to within EPS, the resolution of the arithmetic) a lease or command is expired.
"""

from __future__ import annotations

import math
import threading
from collections import OrderedDict, deque
from dataclasses import dataclass, field

SOURCE_NONE, SOURCE_NAVIGATION, SOURCE_MANUAL = 0, 1, 2
ENV_NONE, ENV_NORMAL, ENV_NEAR_DOG, ENV_MANUAL, ENV_ZERO = 0, 1, 2, 3, 4
# Envelopes the supervisor may select per source (SW §23.4; ZERO is the proximity hold).
SOURCE_ENVELOPES = {SOURCE_NAVIGATION: (ENV_NORMAL, ENV_NEAR_DOG, ENV_ZERO),
                    SOURCE_MANUAL: (ENV_MANUAL, ENV_NEAR_DOG, ENV_ZERO)}
ENVELOPE_NAMES = {ENV_NONE: "NONE", ENV_NORMAL: "NORMAL", ENV_NEAR_DOG: "NEAR_DOG", ENV_MANUAL: "MANUAL", ENV_ZERO: "ZERO"}
FLT_PUBLISHER = "FLT-ARB-PUBLISHER"
EPS = 1e-9                                        # [s]
INPUTS = 12
# What a refused decision waits for. COMMAND: the grant is valid and only an acceptable command is missing, which may be the held one as soon as
# the lease it names has been received. The others outlast that: a command issued under a lease received later; a renewal of a lease that ran
# out; a new authorization by the supervisor; a new process.
COMMAND, NEW_COMMAND, LEASE, AUTHORIZATION, PROCESS = NEEDS = ("command", "new command", "lease", "authorization", "process")
LIMIT_FIELDS = ("linear", "angular", "wheel", "linear_acceleration", "angular_acceleration")


def expired(received: float, limit: float, now: float) -> bool:
    return now - received >= limit - EPS


@dataclass(frozen=True)
class Envelope:
    envelope_id: int
    linear: float
    angular: float
    wheel: float
    linear_acceleration: float
    angular_acceleration: float

    def limits(self) -> tuple[float, ...]:
        return tuple(getattr(self, f) for f in LIMIT_FIELDS)

    def problem(self) -> str | None:
        if self.envelope_id not in ENVELOPE_NAMES:
            return f"unknown envelope {self.envelope_id}"
        if not all(math.isfinite(x) and x >= 0.0 for x in self.limits()):
            return "an envelope limit is negative or not finite"
        if self.envelope_id == ENV_ZERO and any(self.limits()[:3]):
            return "a ZERO envelope carries a non-zero speed limit"
        return None


@dataclass(frozen=True)
class Lease:
    epoch: int
    sequence: int
    source: int
    validity: float
    envelope: Envelope
    session_id: str = ""
    mission_id: str = ""
    interruption: int = 0

    def grants_motion(self) -> bool:
        return self.source != SOURCE_NONE and self.validity > 0.0 and self.envelope.envelope_id != ENV_NONE

    def context(self) -> tuple[int, str, str]:
        return self.source, self.session_id, self.mission_id

    def problem(self) -> str | None:
        if self.source not in (SOURCE_NONE, SOURCE_NAVIGATION, SOURCE_MANUAL):
            return f"unknown source {self.source}"
        if not (math.isfinite(self.validity) and self.validity >= 0.0):
            return "validity is negative or not finite"
        if (e := self.envelope.problem()) is not None:
            return e
        if not self.grants_motion():
            return None
        if self.envelope.envelope_id not in SOURCE_ENVELOPES[self.source]:
            return f"envelope {ENVELOPE_NAMES[self.envelope.envelope_id]} is not one of source {self.source}"
        if not self.session_id:
            return "a motion lease without a supervision session"
        if self.source == SOURCE_NAVIGATION and not self.mission_id:
            return "a navigation lease without a mission"
        if self.source == SOURCE_MANUAL and self.mission_id:
            return "a manual lease that names a mission"
        return None


@dataclass(frozen=True)
class Command:
    v: float
    w: float
    source: int
    lease_present: bool
    epoch: int
    sequence: int
    envelope: Envelope
    input_present: bool
    input_age: float
    stamp_ns: int

    def problem(self) -> str | None:
        if not (math.isfinite(self.v) and math.isfinite(self.w)):
            return "velocity is not finite"
        if self.source not in (SOURCE_NONE, SOURCE_NAVIGATION, SOURCE_MANUAL):
            return f"unknown source {self.source}"
        if self.stamp_ns <= 0:
            return "no output stamp"
        if (e := self.envelope.problem()) is not None:
            return e
        moving = self.v != 0.0 or self.w != 0.0
        if moving and (self.source == SOURCE_NONE or not self.lease_present):
            return "a non-zero velocity without a source and a lease"
        if moving and not self.input_present:
            return "a non-zero velocity without an originating input"
        if self.input_present and not (math.isfinite(self.input_age) and self.input_age >= 0.0):
            return "input age is negative or not finite"
        return None


@dataclass(frozen=True)
class Decision:
    permitted: bool
    reasons: tuple[str, ...] = ()
    v: float = 0.0
    w: float = 0.0
    envelope: Envelope | None = None             # the newest lease's envelope: limits for this instant
    issued: Envelope | None = None               # the envelope the command was issued under: limits it as well
    interruptions: int = 0                       # changes when authority ended or was held, however briefly
    lease_valid: bool = False
    lease_epoch: int = 0
    lease_sequence: int = 0
    # Diagnostics only.
    lease_age: float = math.nan
    lease_interruption: int = 0                  # the supervisor's count in the newest lease
    command_epoch: int = 0                       # what the held command names; 0: none is held
    command_sequence: int = 0
    command_age: float = math.nan
    needs: str = ""                              # one of NEEDS; '': permitted
    after_input: int = 0                         # number of the last input taken before this decision


@dataclass(frozen=True)
class Input:
    """Something the gate took, or did by the clock."""
    number: int
    t: float
    what: str                                    # "lease", "command", "limit", "publishers", "driver"
    epoch: int
    sequence: int                                # of the lease, or of the lease a command names
    interruption: int
    effect: str


@dataclass
class Counters:
    malformed_leases: int = 0
    stale_leases: int = 0
    unarmed_leases: int = 0
    malformed_commands: int = 0
    stale_commands: int = 0
    conflicts: int = 0
    revocations: int = 0
    missed_interruptions: int = 0                # shown only by the count of a later lease


@dataclass
class _Grant:
    lease: Lease
    received: float
    validity: float
    # Leases a command may have been issued under: sequence -> (received, validity, envelope).
    history: "OrderedDict[int, tuple[float, float, Envelope]]" = field(default_factory=OrderedDict)


class AuthorizationGate:
    def __init__(self, freshness: float | None, lease_validity: float | None, blocks: tuple[str, ...] = ()):
        """freshness, lease_validity: configured limits [s]; None (not established) blocks motion."""
        self.freshness, self.lease_validity = freshness, lease_validity
        self.blocks = tuple(blocks)
        if freshness is None or lease_validity is None:
            self.blocks += ("command freshness or lease validity is not established",)
        self.counters = Counters()
        self._lock = threading.Lock()
        self._epoch: int | None = None
        self._old_epochs: OrderedDict[int, None] = OrderedDict()
        self._sequence = -1
        self._interval = 0                       # newest `interruption` of the epoch
        self._armed = False
        self._grant: _Grant | None = None
        self._command: tuple[Command, float] | None = None
        self._last_stamp: tuple[int, float] | None = None
        self._why_no_lease = "no motion lease received"
        self._why_no_command = "no authorized command received"
        self._conflict = ""
        self._interruptions = 0
        self._lost = AUTHORIZATION               # what a missing grant waits for
        self._command_needs = COMMAND            # what a missing command waits for
        self._inputs: deque[Input] = deque(maxlen=INPUTS)
        self._number = 0

    # ------------------------------------------------------------------------------ inputs
    def _took(self, now: float, what: str, effect: str, epoch: int = 0, sequence: int = 0, interruption: int = 0) -> None:
        self._number += 1
        self._inputs.append(Input(self._number, now, what, epoch, sequence, interruption, effect))

    def recent(self) -> tuple[Input, ...]:
        with self._lock:
            return tuple(self._inputs)

    def set_publishers(self, command: int, lease: int, now: float = math.nan) -> None:
        with self._lock:
            conflict = "; ".join(f"{n} publishers on {t}" for n, t in
                                 ((command, "/motion/cmd_authorized"), (lease, "/safety/motion_authorization")) if n > 1)
            if conflict and not self._conflict:
                self.counters.conflicts += 1
                self._drop(f"{FLT_PUBLISHER}: {conflict}")
                self._armed = False
                self._took(now, "publishers", conflict)
            self._conflict = f"{FLT_PUBLISHER}: {conflict}" if conflict else ""

    def on_lease(self, lease: Lease, now: float) -> None:
        with self._lock:
            self._expire(now)
            self._took(now, "lease", self._lease(lease, now), lease.epoch, lease.sequence, lease.interruption)

    def _lease(self, lease: Lease, now: float) -> str:
        """What it did."""
        if (why := lease.problem()) is not None:
            self.counters.malformed_leases += 1
            self._drop(f"malformed lease: {why}")
            return "malformed"
        if lease.epoch in self._old_epochs:
            self.counters.stale_leases += 1
            return "of an old epoch"
        if lease.epoch != self._epoch:
            if self._epoch is not None:
                self._old_epochs[self._epoch] = None
                while len(self._old_epochs) > 64:
                    self._old_epochs.popitem(last=False)
                self._drop("a new supervisor epoch needs a new operator authorization")
            self._epoch, self._sequence, self._armed, self._interval = lease.epoch, -1, False, lease.interruption
        if lease.sequence <= self._sequence:
            self.counters.stale_leases += 1
            if lease.sequence == self._sequence and not lease.grants_motion() and self._grant is not None:
                self._revoke()
            elif self._grant is not None and (lease.envelope.envelope_id == ENV_ZERO or not lease.grants_motion()):
                if lease.sequence == self._sequence:
                    self._grant.lease = lease
                self._disqualify(lease.sequence, "a hold or revocation was received late")
                return "late hold or revocation"
            return "not new"
        self._sequence = lease.sequence
        if lease.interruption < self._interval:
            self.counters.malformed_leases += 1
            self._armed = False
            self._drop("malformed lease: its interruption count decreased")
            return "malformed"
        self._interval = lease.interruption
        if not lease.grants_motion():
            held = self._grant is not None
            if held:
                self._revoke()
            else:
                self._why_no_lease, self._lost = "no motion authorized by the supervisor", AUTHORIZATION
            self._armed = not self._conflict
            return "revocation" if held else "no motion authority"
        if not self._armed or self._conflict:
            self.counters.unarmed_leases += 1
            self._why_no_lease = ("the lease's epoch has not been seen without motion authority since this driver "
                                  "started or lost it: a new operator authorization is needed")
            self._lost = AUTHORIZATION
            return "refused: new authorization needed"
        if self._grant is not None and self._grant.lease.context() != lease.context():
            self._drop("the lease's source, session or mission changed")
        validity = lease.validity if self.lease_validity is None else min(lease.validity, self.lease_validity)
        effect = "renewal"
        if self._grant is None:
            effect = "grant"
            self._drop("no command received under the current lease")
            self._grant = _Grant(lease, now, validity)
        g = self._grant
        held, hold = (x.envelope.envelope_id == ENV_ZERO for x in (g.lease, lease))
        if held != hold:
            effect = "hold" if hold else "release of a hold"
            self._disqualify(None, "motion is held (ZERO envelope)" if hold else "the hold was released")
        elif lease.interruption != g.lease.interruption:
            effect = "renewal after a missed interruption"
            self.counters.missed_interruptions += 1
            self._disqualify(None, "an interruption of authority that was not received")
        g.lease, g.received, g.validity = lease, now, validity
        g.history[lease.sequence] = (now, validity, lease.envelope)
        while len(g.history) > 32:
            g.history.popitem(last=False)
        return effect

    def on_command(self, command: Command, now: float) -> None:
        with self._lock:
            self._expire(now)
            self._took(now, "command", self._take(command, now), command.epoch, command.sequence)

    def _take(self, command: Command, now: float) -> str:
        if (why := command.problem()) is not None:
            self.counters.malformed_commands += 1
            self._command, self._why_no_command, self._command_needs = None, f"malformed command: {why}", COMMAND
            return "malformed"
        if self._last_stamp is not None and command.stamp_ns <= self._last_stamp[0]:
            self.counters.stale_commands += 1   # repeated or reordered output: refreshes nothing
            return "not new"
        self._last_stamp = (command.stamp_ns, now)
        self._command = (command, now)
        known = self._grant is not None and command.epoch == self._grant.lease.epoch and command.sequence in self._grant.history
        return "held" if known else "held, its lease is not"

    def interrupt(self, why: str, now: float = math.nan) -> None:
        """A fault of the receiver itself: authority ends, and a new operator authorization is needed."""
        with self._lock:
            self._drop(why)
            self._armed = False
            self._took(now, "driver", why.split(":")[0])

    # ------------------------------------------------------------------------------ decision
    def held(self, now: float) -> tuple[Lease | None, float, int, str]:
        """(lease in force or None, its receipt, interruptions so far, why there is none), for a receiver that issues
        commands rather than executing them (motion_arbiter)."""
        with self._lock:
            self._expire(now)
            why = "; ".join((*self.blocks, *filter(None, (self._conflict,))))
            if self._grant is None or why:
                return None, now, self._interruptions, why or self._why_no_lease
            return self._grant.lease, self._grant.received, self._interruptions, ""

    def evaluate(self, now: float) -> Decision:
        with self._lock:
            self._expire(now)
            g = self._grant
            held = dict(interruptions=self._interruptions, lease_valid=g is not None, lease_epoch=g.lease.epoch if g else 0,
                        lease_sequence=g.lease.sequence if g else 0, after_input=self._number)
            if g is not None:
                held.update(lease_age=now - g.received, lease_interruption=g.lease.interruption)
            if self._command is not None:
                x, since = self._command
                held.update(command_epoch=x.epoch, command_sequence=x.sequence, command_age=now - since)
            needs = PROCESS if self.blocks else AUTHORIZATION if self._conflict or not self._armed else self._lost if g is None else ""
            reasons = list(self.blocks)
            if self._conflict:
                reasons.append(self._conflict)
            if g is None:
                reasons.append(self._why_no_lease)
            if self._command is None:
                reasons.append(self._why_no_command)
                needs = needs or self._command_needs
            elif g is not None and (why := self._binding(self._command[0], g, now)) is not None:
                reasons.append(why)
                c = self._command[0]                 # the lease it names may still be on its way
                ahead = c.lease_present and (c.epoch, c.source) == (g.lease.epoch, g.lease.source) and c.sequence > g.lease.sequence
                needs = needs or (COMMAND if ahead else NEW_COMMAND)
            if reasons:
                return Decision(False, tuple(reasons), needs=needs, **held)
            assert g is not None and self._command is not None
            c = self._command[0]
            v, w = (0.0, 0.0) if g.lease.envelope.envelope_id == ENV_ZERO else (c.v, c.w)
            return Decision(True, (), v, w, g.lease.envelope, c.envelope, **held)

    # ------------------------------------------------------------------------------ internals
    @staticmethod
    def _binding(c: Command, g: _Grant, now: float) -> str | None:
        if not c.lease_present or c.source == SOURCE_NONE:
            return "the command names no source or lease"
        if c.epoch != g.lease.epoch:
            return "the command was issued under another epoch"
        if c.source != g.lease.source:
            return "the command's source is not the lease's source"
        entry = g.history.get(c.sequence)
        if entry is None:
            return "the command names a lease that was not received in this grant, or not since a hold began or ended"
        received, validity, envelope = entry
        if expired(received, validity, now):
            return "the lease the command was issued under has expired"
        if (c.envelope.envelope_id != envelope.envelope_id
                or any(x > y + EPS for x, y in zip(c.envelope.limits(), envelope.limits()))):
            return "the command was not clamped to its lease's envelope"
        return None

    def _expire(self, now: float) -> None:
        g = self._grant
        if g is not None and expired(g.received, g.validity, now):
            self._drop("the lease expired")
            self._lost = LEASE
            self._took(now, "limit", "the lease expired", g.lease.epoch, g.lease.sequence, g.lease.interruption)
        if self.freshness is None:
            self._command = None
        elif self._command is not None and expired(self._command[1], self.freshness, now):
            old = self._command[0]
            self._command, self._why_no_command, self._command_needs = None, "the authorized command is stale", COMMAND
            self._took(now, "limit", "the command is stale", old.epoch, old.sequence)
        if self._last_stamp is not None and self.freshness is not None and expired(self._last_stamp[1], self.freshness, now):
            self._last_stamp = None                # a restarted arbiter or a stepped clock can resume

    def _disqualify(self, upto: int | None, why: str) -> None:
        """The leases of the grant up to a sequence (None: all), and the held command if it was issued under one of
        them (None: whatever it names), no longer permit motion."""
        assert self._grant is not None
        for s in [s for s in self._grant.history if upto is None or s <= upto]:
            del self._grant.history[s]
        if upto is None:
            self._interruptions += 1
        if self._command is not None and (upto is None or self._command[0].sequence <= upto):
            self._command = None
            self._why_no_command, self._command_needs = f"no authorized command received since {why}", NEW_COMMAND

    def _revoke(self) -> None:
        self.counters.revocations += 1
        self._drop("the supervisor revoked the lease")

    def _drop(self, why: str) -> None:
        self._interruptions += 1
        self._grant = None
        self._command = None
        self._why_no_lease, self._lost = why, AUTHORIZATION
        self._why_no_command, self._command_needs = "no authorized command received since authority was lost", NEW_COMMAND
