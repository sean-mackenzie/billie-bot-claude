"""Decision logic of motion_arbiter (SW §23.3; #89). No ROS, no clock of its own.

Output (IF-ROS-03) at every cycle:
  no lease in force                     zero, source NONE, lease_present false, envelope NONE
  lease, but nothing usable to forward  zero under the lease (its source, epoch, sequence, envelope), input_present false
  lease and an eligible input           the input scaled (AN-03) and stepped within the lease's limits, none above the
                                        configured and qualified ones
A zero is never delayed by the acceleration bound, and a tightened limit holds from the same cycle.

The lease is checked by the driver's own AuthorizationGate class, in this process, on this process's receipt times: the
arbiter relies on nothing the driver or the supervisor does with it.

What an input belongs to (OD-INC4-01). No velocity is invented: without an eligible input the output is zero.
  manual       the ManualCommand names the session, epoch and authorization interval it was formed under; all three must be
               those of the lease in force. Its stamp is the instant the operator's input reached the gateway, which runs on this
               host (SW §11.2): the input is as old as that, however late or often it is published.
  navigation   /motion/cmd_nav is the standard unstamped Twist. What is known of a sample is its publication time, which
               DDS carries (source timestamp, this host's system clock). It is used only when published
                 after this process received the first lease of the interval in force (`_boundary`), and
                 at or after `output_valid_from` of a current NavigationCommandContext that names the lease's mission, epoch
                 and interval: only the producer can know when its pipeline stopped working on older intent.
               Emptying a queue would not show this: a sample published during a hold can still arrive after its release.
A held navigation command stays usable only while the context that vouched for it does: the same producing process, still bound to
this interval, with a boundary not later than the command. That is checked when a context arrives, so that a withdrawal between two
cycles counts, and again at output. A replaced process is not accepted again; if it goes on speaking, two pipelines may be
publishing Twists that name no author, and none is used for the life of a context.
A context that does not name its producing process vouches for nothing (INC4B-F01): no later one could be told to come from the
same process or from another. It ends the context in use, whoever sent it, and is otherwise forgotten, so that the next
proper context is accepted.
Between the end of a binding and its return, whatever ended it, a Twist belongs to nothing, and it can be delivered after the return.
The return is therefore a boundary of its own (`_nav_floor`, INC4B2-F04): only a Twist published after the arbiter saw the binding come
into force counts, whichever process states it and however early its `output_valid_from`. The same holds for the first binding of an
interval and for one that returns because two producers stopped disputing it. Renewals of a binding in force move no boundary.
The boundary applies to the command that is held as well as to one that arrives (INC4B3-F01): a binding can end by age and return between
two cycles, so that none of them saw it end, and the held command was formed under the one that ended.
What stays open: the reader keeps ten contexts, so an invalid one that more than ten others overtook is never seen; and the origin
of a Twist is known only by its publication time, so that a second pipeline on the topic is recognized by its context alone. No queue
depth can show who published a Twist.

Input age counts from its origin (operator input; Twist: publication) and further on the monotonic clock. Both system times that are
compared come from this host. When its clock is stepped, everything held is dropped; set back, samples look older than the
boundary and are refused until it catches up. A time that cannot be right (none, in the future, an input stamped after its own
publication) also ends the held command: the producer's clock is then not known.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping

from billiebot_base import diff_drive as dd
from billiebot_base.authorization import (ENV_NONE, ENV_ZERO, SOURCE_MANUAL, SOURCE_NAVIGATION, AuthorizationGate, Envelope,
                                          Lease)
from billiebot_base.driver_config import clamp

NO_ENVELOPE = Envelope(ENV_NONE, 0.0, 0.0, 0.0, 0.0, 0.0)
FUTURE_NS = 1_000_000                                # tolerated: two reads of one clock
STEP_NS, SLEW = 2_000_000, 1e-3                      # a larger change of system time against monotonic time is a step


def names_a_process(instance: Any) -> bool:
    """A usable `instance_id`: one printable token."""
    return isinstance(instance, str) and bool(instance) and instance.isprintable() and not any(c.isspace() for c in instance)


def nanoseconds(stamp: Any) -> int:
    return stamp.sec * 1_000_000_000 + stamp.nanosec


@dataclass(frozen=True)
class ArbiterConfiguration:
    freshness: float
    validity: float
    context_age: float
    envelopes: Mapping[int, Envelope]                # configured and qualified
    wheel_separation: float
    host: str = ""


@dataclass(frozen=True)
class Input:
    v: float
    w: float
    origin_ns: int                                   # system clock: operator input at the gateway; Twist: publication
    received: float                                  # monotonic, minus the age known at receipt
    producer: str = ""                               # process instance of the navigation context that vouched for it


@dataclass(frozen=True)
class Output:
    v: float = 0.0
    w: float = 0.0
    lease: Lease | None = None
    envelope: Envelope = NO_ENVELOPE
    scaled: bool = False
    input: Input | None = None
    input_age: float = math.nan
    reason: str = ""


class Arbiter:
    def __init__(self, cfg: ArbiterConfiguration):
        self.cfg = cfg
        self.gate = AuthorizationGate(cfg.freshness, cfg.validity)
        self._interval: tuple[Any, ...] | None = None
        self._boundary = 0
        self._clock = 0                              # highest system time seen [ns]
        self._input: Input | None = None
        self._context: tuple[Any, float] | None = None
        self._context_stamp: tuple[str, int] | None = None
        self._replaced: deque[str] = deque(maxlen=16)        # producer instances that another one has followed
        self._disputed = -math.inf                           # until then two producers are known to speak
        self._bound = False                                  # navigation context and lease agree, as last seen
        self._nav_floor = 0                                  # system time when they last came to, or the producer changed
        self._newest = 0                                     # origin of the latest input taken
        self._offset: tuple[int, float] | None = None        # (system minus monotonic time [ns], when)
        self._last, self._last_t = (0.0, 0.0), 0.0         # command and instant of the last cycle
        self.refused: dict[str, int] = {}

    # -------------------------------------------------------------------------------- inputs
    def on_lease(self, lease: Lease, t: float, wall_ns: int) -> bool:
        """Returns whether authority changed, so that the output must not wait for the next cycle."""
        before = self._interval
        self.gate.on_lease(lease, t)
        self._follow(t, wall_ns)
        return self._interval != before

    def _follow(self, t: float, wall_ns: int) -> Lease | None:
        """Keeps the interval of the lease in force; everything held belongs to the interval it arrived in."""
        self._check_clock(t, wall_ns)
        lease, _, interruptions, _ = self.gate.held(t)
        interval = None if lease is None else (lease.epoch, lease.interruption, lease.context(), lease.envelope.envelope_id == ENV_ZERO,
                                               interruptions)
        if interval != self._interval:
            self._interval, self._boundary, self._input, self._last = interval, self._clock, None, (0.0, 0.0)
            self._bound = False
        self._bind(lease, t)
        return lease

    def _bind(self, lease: Lease | None, t: float) -> None:
        """Notes whether the navigation binding holds at t. When it comes into force, everything published until now is refused."""
        holds = lease is not None and lease.source == SOURCE_NAVIGATION and not self._context_problem(lease, t)
        if holds and not self._bound:
            self._nav_floor = max(self._nav_floor, self._clock, self._wall(t) or 0)
        self._bound = holds

    def _check_clock(self, t: float, wall_ns: int) -> None:
        self._clock = max(self._clock, wall_ns)
        offset = wall_ns - round(t * 1e9)
        if self._offset is not None and abs(offset - self._offset[0]) > STEP_NS + SLEW * 1e9 * abs(t - self._offset[1]):
            self._refuse("the system clock was stepped")
            self._boundary, self._input, self._context, self._context_stamp, self._bound = self._clock, None, None, None, False
        self._offset = offset, t

    def _wall(self, t: float) -> int | None:
        return None if self._offset is None else round(t * 1e9) + self._offset[0]

    def _refuse(self, why: str) -> None:
        self.refused[why] = self.refused.get(why, 0) + 1

    def _take(self, v: float, w: float, origin_ns: int, published_ns: int, t: float, wall_ns: int, producer: str = "") -> None:
        age = max((wall_ns - origin_ns) * 1e-9, 0.0)
        if not (math.isfinite(v) and math.isfinite(w)):
            self._refuse("not finite")
        elif origin_ns <= 0 or max(origin_ns, published_ns) > wall_ns + FUTURE_NS or origin_ns > published_ns + FUTURE_NS:
            self._refuse("no usable time")
            self._input = None
        elif origin_ns <= self._boundary:
            self._refuse("from before the interval in force")
        elif origin_ns <= self._newest:
            self._refuse("not newer than the last one")
        elif age >= self.cfg.freshness - 1e-9:
            self._refuse("too old")
        else:
            self._input, self._newest = Input(v, w, origin_ns, t - age, producer), origin_ns

    def on_manual(self, m: Any, published_ns: int, t: float, wall_ns: int) -> None:
        lease = self._follow(t, wall_ns)
        if lease is None or lease.source != SOURCE_MANUAL:
            self._refuse("manual not selected")
        elif (m.session_id, m.lease_epoch, m.interruption) != (lease.session_id, lease.epoch, lease.interruption):
            self._refuse("another session or interval")
        else:
            self._take(m.linear_velocity, m.angular_velocity, nanoseconds(m.header.stamp), published_ns, t, wall_ns)

    def on_navigation(self, v: float, w: float, published_ns: int, t: float, wall_ns: int) -> None:
        lease = self._follow(t, wall_ns)
        if lease is None or lease.source != SOURCE_NAVIGATION:
            self._refuse("navigation not selected")
        elif (why := self._context_problem(lease, t)):
            self._refuse(why)
        elif published_ns < self._valid_from():
            self._refuse("published before the pipeline worked for this interval")
        elif published_ns <= self._nav_floor:
            self._refuse("published before the navigation binding came into force")
        else:
            self._take(v, w, published_ns, published_ns, t, wall_ns, self._context[0].instance_id)

    def on_context(self, m: Any, t: float) -> bool:
        """Returns whether it ended the command in use, so that the zero must not wait for the next cycle."""
        stamp, wall = nanoseconds(m.header.stamp), self._wall(t)
        self._bind(self.gate.held(t)[0], t)                  # the one in use may have ended by its age
        instance, last = self._context_stamp or (m.instance_id, -1)
        replaced = False
        if not names_a_process(m.instance_id):
            self._refuse("navigation context without a producer identity")
            self._context = None                             # the order of proper contexts is not touched: the next one counts
        elif m.instance_id in self._replaced:
            if stamp > last:                                 # not a late message of a process that has ended
                self._refuse("a replaced navigation producer still speaks")
                self._disputed = t + self.cfg.context_age
        elif stamp <= last:                                  # repeated, reordered, or retained from an earlier process
            return False
        elif wall is not None and stamp > wall + FUTURE_NS:
            self._context = None
        else:
            replaced = instance != m.instance_id
            if replaced:
                self._replaced.append(instance)
            self._context, self._context_stamp = (m, t), (m.instance_id, stamp)
        lease = self.gate.held(t)[0]
        self._bound = self._bound and not replaced
        self._bind(lease, t)
        return self._revalidate(lease, t)

    def _revalidate(self, lease: Lease | None, t: float) -> bool:
        """Drops the held navigation command when what vouched for it no longer does. A later context cannot bring it back."""
        i = self._input
        if i is None or lease is None or lease.source != SOURCE_NAVIGATION:
            return False
        why = self._context_problem(lease, t)
        if not why and i.producer != self._context[0].instance_id:
            why = "of another navigation producer"
        if not why and i.origin_ns < self._valid_from():
            why = "published before the pipeline worked for this interval"
        if not why and i.origin_ns <= self._nav_floor:
            why = "published before the navigation binding came into force"
        if why:
            self._input = None
            self._refuse(why)
        return bool(why)

    def _valid_from(self) -> int:
        return nanoseconds(self._context[0].output_valid_from)

    def _context_problem(self, lease: Lease, t: float) -> str:
        if t < self._disputed:
            return "two navigation producers"
        if self._context is None:
            return "no current navigation context"
        m, received = self._context
        wall = self._wall(t)                                 # the topic retains: a first message may be of any age
        age = t - received if wall is None else max(t - received, (wall - nanoseconds(m.header.stamp)) * 1e-9)
        if age > self.cfg.context_age:
            return "no current navigation context"
        if not m.output_bound or self._valid_from() <= 0:
            return "navigation output not bound to an interval"
        if m.host != self.cfg.host or not m.host:
            return "navigation context of another host: its clock is not comparable"
        if (m.mission_id, m.lease_epoch, m.interruption) != (lease.mission_id, lease.epoch, lease.interruption):
            return "navigation context of another mission or interval"
        return ""

    # --------------------------------------------------------------------------------- cycle
    def cycle(self, t: float, wall_ns: int) -> Output:
        lease = self._follow(t, wall_ns)
        dt, self._last_t = min(max(t - self._last_t, 0.0), 0.1) if self._last_t > 0.0 else 0.0, t
        if lease is None:
            return Output(reason=self.gate.held(t)[3])
        own = self.cfg.envelopes.get(lease.envelope.envelope_id)
        envelope = clamp(lease.envelope, own) if own is not None else Envelope(ENV_ZERO, 0.0, 0.0, 0.0, 0.0, 0.0)
        self._revalidate(lease, t)
        i = self._input
        if i is None or t - i.received >= self.cfg.freshness - 1e-9:
            self._input = self._input if i is None else None
            self._last = (0.0, 0.0)
            return Output(lease=lease, envelope=envelope, reason="no current input")
        age = t - i.received
        if lease.envelope.envelope_id == ENV_ZERO:
            self._last = (0.0, 0.0)
            return Output(lease=lease, envelope=envelope, input=i, input_age=age, reason="motion is held")
        b, limits = self.cfg.wheel_separation, (envelope.wheel, envelope.linear, envelope.angular)
        v, w, s = dd.scale_to_limits(i.v, i.w, b, *limits)
        self._last = self._step((v, w), envelope, dt)
        return Output(*self._last, lease, envelope, s < 1.0, i, age)

    def _step(self, wanted: tuple[float, float], e: Envelope, dt: float) -> tuple[float, float]:
        """Bounded body acceleration along the straight line between the two commands, then the limits in force."""
        if wanted == (0.0, 0.0):
            return wanted
        dv, dw = wanted[0] - self._last[0], wanted[1] - self._last[1]
        k = min([1.0] + [a * dt / abs(d) for d, a in ((dv, e.linear_acceleration), (dw, e.angular_acceleration)) if abs(d) > a * dt])
        v, w = self._last[0] + k * dv, self._last[1] + k * dw
        s = dd.limit_scale(v, w, self.cfg.wheel_separation, e.wheel, e.linear, e.angular)
        return v * s, w * s


