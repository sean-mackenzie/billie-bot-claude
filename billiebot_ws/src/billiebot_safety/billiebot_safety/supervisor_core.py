"""Decision logic of safety_supervisor (SW §23.3 to §23.7; #88, #73). No ROS, no threads, no clock of its own.

Every method takes the instant `t` of the decision: the present, monotonic, never a receipt time. An input also takes `held`, the
time it may have waited before this process looked at it (evidence.ReceiptClock); it ages the evidence and nothing else, so that a
backlog can neither look current nor move a deadline (INC4B-F02). `request_motion` alone writes to the disk before it decides, and
is therefore given the clock as well: what held before the write is judged again after it (INC4B2-F02). Messages are read by
attribute. `step` is called at the lease renewal rate; `lease` gives the content of the next IF-ROS-04 message.

    STARTING --> MONITORING --> MANUAL | MISSION          only by an accepted request
    MANUAL | MISSION --> MONITORING                       release, or a class B condition lost
    any --> FAULT_LATCHED --> MONITORING                  class A fault; explicit clear of every latch
    any --> SHUTTING_DOWN

Leaving MANUAL or MISSION withdraws authority in the same call. A grant is possible only after STANDBY messages without
authority have been published since the start and since authority was last lost: both receivers need to have seen one.
`interruption` increases whenever authority ends, a hold begins or a hold ends (IF-ROS-04).

What this module never claims: motor power is not sensed, `OK` is a parse acknowledgement, and an encoder value is a
measurement of the wheels, not of the robot. No state here isolates the motors.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

from billiebot_base.authorization import (ENV_MANUAL, ENV_NEAR_DOG, ENV_NONE, ENV_NORMAL, ENV_ZERO, SOURCE_MANUAL, SOURCE_NAVIGATION,
                                          SOURCE_NONE, Envelope, Lease)
from billiebot_base.driver_config import clamp

from .compatibility import Compatibility
from .evidence import Watch, Wheels
from .hold import ProximityHold, distance_to_polygon
from .latches import Latch, LatchStore, State, StoreError
from .settings import SafetyConfiguration

STARTING, MONITORING, MANUAL, MISSION, FAULT_LATCHED, SHUTTING_DOWN = range(6)                  # SafetyStatus MODE_*
MODE_NAMES = ("STARTING", "MONITORING", "MANUAL", "MISSION", "FAULT_LATCHED", "SHUTTING_DOWN")
UNKNOWN, SATISFIED, NOT_SATISFIED, NOT_APPLICABLE = range(4)                                    # AuthorizationCondition STATE_*
STANDBY = 3                                                  # messages without authority before any grant
START_S = 0.5                                                # shortest STARTING: one base-status age
GATEWAY, MISSION_MANAGER = "operator_gateway", "mission_manager"
DETECTOR, ARBITER = "oakd_detector", "motion_arbiter"
NAVIGATION_SERVERS = ("planner_server", "controller_server", "behavior_server", "bt_navigator", "velocity_smoother", "collision_monitor")
ZERO = Envelope(ENV_ZERO, 0.0, 0.0, 0.0, 0.0, 0.0)
NO_ENVELOPE = Envelope(ENV_NONE, 0.0, 0.0, 0.0, 0.0, 0.0)

FLT_STOP, FLT_SUP_LOSS, FLT_SUP_RESTART = "FLT-OP-STOP", "FLT-SUP-LOSS", "FLT-SUP-RESTART"
FLT_ROLE_MOTOR, FLT_ROLE_SENSOR = "FLT-ROLE-MOTOR", "FLT-ROLE-SENSOR"
FLT_COMM, FLT_RESTART = "FLT-BASE-COMM", "FLT-BASE-RESTART"
FLT_NO_MOTION, FLT_TRACK, FLT_UNCOMMANDED = "FLT-BASE-NOMOTION", "FLT-BASE-TRACK", "FLT-BASE-UNCMD"
FLT_PUBLISHER, FLT_POWER, FLT_CFG = "FLT-ARB-PUBLISHER", "FLT-PWR-CRITICAL", "FLT-CFG"
CODE_RE = re.compile(r"FLT-[A-Z0-9]+(-[A-Z0-9]+)*\Z")
PHYSICAL_INTERVENTION = "software cannot remove motor power: physical intervention by the operator is required"
TEXT = {
    FLT_STOP: "software stop requested",
    FLT_SUP_LOSS: "supervision lost while motion was authorized",
    FLT_SUP_RESTART: "the supervisor started while motion was authorized or a mission was executing",
    FLT_ROLE_MOTOR: "Motor Nano role not verified", FLT_ROLE_SENSOR: "Sensor Nano role not verified",
    FLT_COMM: "communication with the motor driver or the Motor Nano failed",
    FLT_RESTART: "the motor driver was restarted or the Motor Nano was reset",
    FLT_NO_MOTION: "motion commanded and acknowledged, none measured; motor power is not sensed, so absent motor power, a stall, "
                   "a broken encoder path and a dead band cannot be told apart",
    FLT_TRACK: "measured wheel motion exceeds the target by more than the tracking bound, or opposes it",
    FLT_UNCOMMANDED: "measured wheel motion while none is authorized or commanded, or motion that did not cease after a stop; an earlier target "
                     f"that still runs, coasting and an outside force look alike; {PHYSICAL_INTERVENTION}",
    FLT_PUBLISHER: "the authorized-command path does not have exactly its one publisher",
    FLT_POWER: "battery state critical", FLT_CFG: "configuration, interface version or latch record cannot be relied on"}
# BaseStatus and other message constants this module depends on; test_supervisor_core.py compares them.
B_CLOSED, B_BOOT, B_VERIFYING, B_INHIBITED, B_ACTIVE, B_COMM, B_RESET, B_ROLE = range(8)
ROLE_VERIFIED, ROLE_FAILED = 2, 3
LINK_STREAMING = 3
POWER_VALID, BASIS_ACCEPTED, POLICY_NORMAL, POLICY_WARNING, POLICY_CRITICAL, POLICY_SHUTDOWN = 1, 1, 1, 2, 3, 4
NODE_READY, NODE_DEGRADED = 1, 2
PRESENCE_UNKNOWN = 0
CESS_NONE, CESS_PENDING, CESS_CONFIRMED, CESS_CONTINUES, CESS_UNAVAILABLE = range(5)            # StopEvidence CESSATION_*
CANCEL_UNKNOWN, CANCEL_NOT_APPLICABLE = 0, 1


@dataclass(frozen=True)
class Condition:
    cid: str
    state: int
    age: float = math.nan
    reason: str = ""
    code: str = ""                                           # latched when lost under a lease; '' or CND-*: withdrawal

    @property
    def met(self) -> bool:
        return self.state in (SATISFIED, NOT_APPLICABLE)


@dataclass
class Stop:
    """Separate evidence about the latest loss of authority (StopEvidence)."""
    revoked: float | None = None                             # [monotonic s]
    cause: str = ""
    zero: int = 0
    cancellation: int = CANCEL_UNKNOWN
    cessation: int = CESS_NONE
    delay: float = math.nan


@dataclass
class Session:
    sid: str
    opened: float
    heartbeat: Watch = field(default_factory=lambda: Watch(math.inf))


def stamp_ns(header: Any) -> int:
    return header.stamp.sec * 1_000_000_000 + header.stamp.nanosec


class Supervisor:
    def __init__(self, cfg: SafetyConfiguration, compatibility: Compatibility, store: LatchStore, t: float, wall: Callable[[], float],
                 new_session: Callable[[], str]):
        self.cfg, self.compat, self.store, self.wall, self._new_session = cfg, compatibility, store, wall, new_session
        self.state, problem = store.load()
        self.epoch = max(self.state.epoch + 1, int(wall() * 1e9))
        self.sequence = self.interruption = 0
        self.mode, self.source, self.mission = STARTING, SOURCE_NONE, ""
        self.envelope = NO_ENVELOPE
        self.session: Session | None = None
        self._session_seen = False
        self._start, self._standby, self._grants = t, 0, 0
        self._view = SOURCE_NAVIGATION
        self._expired = False
        self._revoked_once = False
        self.stop = Stop()
        self.log: list[tuple[float, str]] = []               # decisions since the node last took them
        self.unsaved = True                                  # the latch record is behind `state`
        self.store_problem = ""
        a, s = cfg.timing, cfg.space
        self.base, self.sensor = Watch(a["base_status_age"]), Watch(a["sensor_status_age"], retained=True)
        self.power, self.missions = Watch(a["power_status_age"], retained=True), Watch(a["mission_status_age"], retained=True)
        self.scan, self.dog, self.ekf = Watch(a["scan_age"]), Watch(a["dog_state_age"]), Watch(a["estimator_age"])
        self.pose, self.transform = Watch(s["pose_age"]), Watch(a["estimator_age"])
        self.location, self.costmaps = (Watch(a["node_status_age"], retained=True) for _ in (0, 1))
        self.nodes: dict[tuple[str, str], Watch] = {}
        self.peer, self._peer_progress = Watch(a["pi_link_age"]), 0
        self.wheels = Wheels(a["base_status_age"])
        self._dog_message = (0, t)                           # stamp of the latest dog message, and its first receipt
        self.graph = Watch(a["publisher_period"])
        self.output = Watch(a["publisher_period"])           # receipt of IF-ROS-03: DDS reports a crashed publisher only after its lease, 10 s
        self._granted_publisher: str | None = None
        self._arbiter: str | None = None
        self.hold = ProximityHold(s["hold_enter"], s["hold_release"], s["hold_release_time"], a["dog_state_age"])
        authority = self.state.authority
        self.state.epoch, self.state.authority = self.epoch, False
        if self.state.latches:
            self.mode = FAULT_LATCHED
        if problem:
            self.latch(t, FLT_CFG, f"earlier latches are not known: {problem}")
        if authority:
            self.latch(t, FLT_SUP_RESTART, "the previous supervisor process ended while it was authorizing motion")
        self.save()

    # ----------------------------------------------------------------------------- authority
    @property
    def authorized(self) -> bool:
        return self.mode in (MANUAL, MISSION)

    def lease(self) -> Lease:
        """The next IF-ROS-04 message."""
        self.sequence += 1
        if not self.authorized:
            self._standby += 1
            return Lease(self.epoch, self.sequence, SOURCE_NONE, 0.0, NO_ENVELOPE, interruption=self.interruption)
        return Lease(self.epoch, self.sequence, self.source, self.cfg.timing["validity"], self.envelope,
                     self.session.sid if self.session else "", self.mission, self.interruption)

    def _end(self, t: float, mode: int, cause: str) -> None:
        """Authority ends now; the caller publishes the revocation next."""
        manual = self.source == SOURCE_MANUAL
        self.mode, self.source, self.mission, self.envelope = mode, SOURCE_NONE, "", NO_ENVELOPE
        self.interruption += 1
        self._standby, self._granted_publisher, self._revoked_once = 0, None, True
        self.stop = Stop(t, cause, cancellation=CANCEL_NOT_APPLICABLE if manual else CANCEL_UNKNOWN, cessation=CESS_PENDING)
        self.state.authority, self.unsaved = False, True
        self.log.append((t, f"authority ended: {cause}"))

    def latch(self, t: float, code: str, detail: str) -> None:
        new = code not in self.state.latches
        if new:
            self.state.latches[code] = Latch(code, int(self.wall() * 1e9), TEXT.get(code, "requested by a node"), detail[:500])
            self.unsaved = True
            self.log.append((t, f"latched {code}: {detail}"))
        if self.authorized:
            self._end(t, FAULT_LATCHED, f"{code}: {detail}")
        elif self.mode != SHUTTING_DOWN:
            self.mode = FAULT_LATCHED

    def save(self) -> bool:
        """Called after the messages that follow from a decision have been published."""
        if not self.unsaved:
            return True
        try:
            self.store.save(self.state)
        except StoreError as exc:
            self.store_problem = str(exc)
            return False
        self.unsaved, self.store_problem = False, ""
        return True

    # -------------------------------------------------------------------------------- inputs
    def supervise(self, t: float) -> None:
        """C1 at this instant. Every call that uses, refreshes, ends or replaces the session begins with it: the loss of
        supervision counts from the time limit and not from the next cycle, and no later event undoes it."""
        if self.authorized and not (c := self._c1(t)).met:
            self.latch(t, c.code, f"C1: {c.reason}")

    def on_heartbeat(self, m: Any, t: float, held: float = 0.0) -> None:
        self.supervise(t)
        if self.session is not None and m.session_id == self.session.sid:
            self.session.heartbeat.offer(m, m.heartbeat_sequence, t, held=held)

    def on_base_status(self, m: Any, t: float, held: float = 0.0) -> None:
        known = self.base.value
        if known is not None and m.instance_id != known.instance_id:
            self.latch(t, FLT_RESTART, "the motor driver process was restarted")
        usable = self.base.offer(m, m.status_sequence, t, instance=m.instance_id, held=held)
        self.wheels.offer(m, stamp_ns(m.header), self._measured(m), t, self.wall() - stamp_ns(m.header) * 1e-9, held, usable)
        if not usable:
            return
        if m.driver_state == B_ACTIVE and not self._grants:
            self.latch(t, FLT_SUP_RESTART, "the motor driver was active when this supervisor started")
        if m.role_verification.value == ROLE_FAILED or m.driver_state == B_ROLE:
            self.latch(t, FLT_ROLE_MOTOR, m.role_verification.reason or "; ".join(m.reasons))
        if m.driver_state == B_COMM:
            self.latch(t, FLT_COMM, "; ".join(m.reasons))
        same = known is not None and m.instance_id == known.instance_id
        if m.driver_state == B_RESET or (same and m.resets_detected > known.resets_detected):
            self.latch(t, FLT_RESTART, "; ".join(m.reasons) or "Motor Nano reset detected")
        # Counts, so that an event between two statuses is not missed. The counts already latched are in the record.
        done = self.state.base_events or {}
        done = done if done.get("instance") == m.instance_id else {}
        counts = {FLT_NO_MOTION: (m.no_motion_events, m.no_motion), FLT_TRACK: (m.tracking_events, m.tracking_fault),
                  FLT_UNCOMMANDED: (m.uncommanded_events, m.uncommanded_motion), FLT_PUBLISHER: (m.publisher_conflicts, ())}
        for code, (n, flags) in counts.items():
            if n > done.get(code, 0) or any(flags):
                what = ("a second publisher on /motion/cmd_authorized or /safety/motion_authorization, seen by the motor driver"
                        if code == FLT_PUBLISHER else self._motion_detail(m, code, n))
                self.latch(t, code, what)
        if any(n > done.get(c, 0) for c, (n, _) in counts.items()):
            self.state.base_events = {"instance": m.instance_id, **{c: int(n) for c, (n, _) in counts.items()}}
            self.unsaved = True
        self._cessation(m, t)

    @staticmethod
    def _motion_detail(m: Any, code: str, events: int) -> str:
        """What the status shows, and the driver's own evidence while it reports the condition. `target_cpf` is what was sent in that cycle;
        without a command it is a default and says nothing of the target the controller has (INC4B6-F01)."""
        sent = f"sent in this cycle: target {[int(x) for x in m.target_cpf]}" if m.command_sent else "no motor command in this cycle"
        said = next((f"; driver: {r[r.rfind('(') + 1:-1]}" for r in reversed(m.reasons) if r.startswith(code) and r.endswith(")")), "")
        return f"measured {[round(float(x), 1) for x in m.measured_cpf]} counts/frame (left, right), {events} event(s); {sent}{said}"

    def on_sensor_status(self, m: Any, t: float, held: float = 0.0) -> None:
        self.sensor.offer(m, stamp_ns(m.header), t, held=held)
        if m.role_verification.value == ROLE_FAILED:
            self.latch(t, FLT_ROLE_SENSOR, m.role_verification.reason or "; ".join(m.reasons))

    def on_power(self, m: Any, t: float, held: float = 0.0) -> None:
        self.power.offer(m, stamp_ns(m.header), t, held=held)
        if self._power_critical(m):
            self.latch(t, FLT_POWER, f"policy state {m.policy_state}, filtered voltage {m.filtered_voltage:.2f} V")

    @staticmethod
    def _power_critical(m: Any) -> bool:
        return m.critical_latched or m.policy_state in (POLICY_CRITICAL, POLICY_SHUTDOWN)

    def on_mission_status(self, m: Any, t: float, held: float = 0.0) -> None:
        if m.mission_active and not self._session_seen:       # no session: it cannot have been accepted since this start
            self.latch(t, FLT_SUP_RESTART, f"mission {m.mission_id!r} was executing when this supervisor started")
        self.missions.offer(m, stamp_ns(m.header), t, held=held)

    def on_runtime_identity(self, m: Any, t: float, held: float = 0.0) -> None:
        self.compat.on_identity(m)
        self._check_compatibility(t)

    def on_node_status(self, m: Any, t: float, held: float = 0.0) -> None:
        w = self.nodes.setdefault((m.host, m.node_name), Watch(self.cfg.timing["node_status_age"], retained=True))
        if w.offer(m, stamp_ns(m.header), t, instance=m.instance_id, held=held) and m.host and m.host == self.compat.peer:
            self._peer_progress += 1                         # any node of that host whose own status advanced
            self.peer.offer(m, self._peer_progress, t, held=held)
        if m.node_name == ARBITER and m.host == self.compat.host:
            if self._arbiter not in (None, m.instance_id) and self.authorized:
                self.latch(t, FLT_PUBLISHER, "motion_arbiter was restarted while motion was authorized")
            self._arbiter = m.instance_id
        self.compat.on_node(m)
        self._check_compatibility(t)

    def _check_compatibility(self, t: float) -> None:
        if (conflicts := self.compat.conflicts()):
            self.latch(t, FLT_CFG, "; ".join(conflicts))

    def on_scan(self, ns: int, usable: bool, t: float, latency: float, held: float = 0.0) -> None:
        if usable:
            self.scan.offer(True, ns, t, latency, held=held)

    def on_dog_state(self, m: Any, t: float, positions: Sequence[tuple[float, ...]], held: float = 0.0) -> None:
        """positions: every valid position of the message as (x, y, age of its evidence at receipt, view), in base_link.

        What protects is applied from every message, at once. The watchdog decides only whether the message also counts as
        continuous observation: for C12 and for the clearance that ends a hold (INC4-F03)."""
        ns = stamp_ns(m.header)
        continuous = self.dog.offer(m, ns, t, held=held)
        if ns != self._dog_message[0]:
            self._dog_message = ns, t - held
        current = {}                                         # view -> (time of the evidence, x, y)
        for i, (x, y, age, *view) in enumerate(positions):
            at = min(t - held - age, self._dog_message[1])          # the stamp is that of the newest evidence: a repetition is no newer
            if all(map(math.isfinite, (x, y, age))) and 0.0 <= age and t - at <= self.dog.limit + 1e-9:
                current[view[0] if view else i] = at, x, y
        d = {view: distance_to_polygon((x, y), self.cfg.footprint) for view, (_, x, y) in current.items()}
        if self.hold.observe(t, d, {view: p[0] for view, p in current.items()}, reference=not continuous):
            self.interruption += 1
            self.log.append((t, f"proximity hold {'active: ' + self.hold.reason if self.hold.active else 'released: clearance observed'}"))
        self._select(t)

    def on_localization(self, m: Any, t: float, held: float = 0.0) -> None:
        self.location.offer(m, stamp_ns(m.header), t, instance=m.instance_id, held=held)

    def on_pose(self, m: Any, t: float, latency: float, held: float = 0.0) -> None:
        self.pose.offer(m, stamp_ns(m.header), t, latency, held=held)

    def on_transform(self, ns: int, t: float, latency: float) -> None:
        self.transform.offer(True, ns, t, latency)

    def on_estimator(self, m: Any, t: float, latency: float, held: float = 0.0) -> None:
        self.ekf.offer(m, stamp_ns(m.header), t, latency, held=held)

    def on_costmaps(self, m: Any, t: float, held: float = 0.0) -> None:
        self.costmaps.offer(m, stamp_ns(m.header), t, instance=m.instance_id, held=held)

    def on_graph(self, command: Sequence[str], lease: int, t: float, held: float = 0.0) -> None:
        """Publishers discovered now: endpoint identifiers on IF-ROS-03, and their number on IF-ROS-04 (this one included)."""
        self.graph.offer((tuple(command), lease), t, t, held=held)
        if len(command) > 1:
            self.latch(t, FLT_PUBLISHER, f"{len(command)} publishers on /motion/cmd_authorized")
        if lease > 1:
            self.latch(t, FLT_PUBLISHER, f"{lease} publishers on /safety/motion_authorization")
        if self.authorized and self._granted_publisher is not None and list(command) != [self._granted_publisher]:
            self.latch(t, FLT_PUBLISHER, "the publisher of /motion/cmd_authorized disappeared or was replaced while motion was authorized")

    def on_command(self, m: Any, t: float, held: float = 0.0) -> None:
        """IF-ROS-03, observed only: the arbiter publishes every cycle, with and without authority."""
        self.output.offer(True, stamp_ns(m.header), t, held=held)

    # ------------------------------------------------------------------------------ conditions
    def conditions(self, source: int, t: float, request: bool = False) -> list[Condition]:
        """C1 to C14 for a source. request: with what only a new authorization requires."""
        nav = source == SOURCE_NAVIGATION
        rows: list[tuple[str, bool, Callable[..., Condition]]] = [
            ("C1", True, self._c1), ("C2", True, self._c2), ("C3", True, self._c3), ("C4", True, self._c4),
            ("C5", True, lambda t: self._c5(t, request and nav)), ("C6", True, lambda t: self._c6(source)), ("C7", True, lambda t: self._c7(nav)),
            ("C8", True, self._c8), ("C9", nav, self._c9), ("C10", nav, self._c10), ("C11", nav, self._c11), ("C12", nav, self._c12),
            ("C13", True, self._c13), ("C14", nav, self._c14)]
        return [f(t) if applies else Condition(cid, NOT_APPLICABLE) for cid, applies, f in rows]

    @staticmethod
    def _row(cid: str, problem: str, age: float = math.nan, code: str = "", unknown: bool = False) -> Condition:
        age = age if math.isfinite(age) else math.nan
        return Condition(cid, (UNKNOWN if unknown else NOT_SATISFIED) if problem else SATISFIED, age, problem, code if problem else "")

    def _late(self, cid: str, w: Watch, what: str, t: float, code: str = "") -> Condition | None:
        if w.value is None:
            return self._row(cid, f"no {what} received", code=code, unknown=True)
        if not w.fresh(t):
            return self._row(cid, f"{what} is {w.age(t):.2f} s old (limit {w.limit:g} s)", w.age(t), code)
        return None

    def _c1(self, t: float) -> Condition:
        if self.session is None:
            return self._row("C1", "no supervision session", code=FLT_SUP_LOSS)
        h = self.session.heartbeat
        return self._late("C1", h, "operator heartbeat", t, FLT_SUP_LOSS) or self._row("C1", "", h.age(t))

    def _c2(self, t: float) -> Condition:
        return self._row("C2", f"latched: {', '.join(sorted(self.state.latches))}" if self.state.latches else "")

    def _c3(self, t: float) -> Condition:
        if (late := self._late("C3", self.base, "motor driver status", t)):
            return late
        if (late := self._late("C3", self.sensor, "Sensor Nano status", t, FLT_ROLE_SENSOR)):
            return late
        for what, m, code in (("Motor Nano", self.base.value, FLT_ROLE_MOTOR), ("Sensor Nano", self.sensor.value, FLT_ROLE_SENSOR)):
            r = m.role_verification
            if r.value != ROLE_VERIFIED:
                state = "failed" if r.value == ROLE_FAILED else "not completed"
                return self._row("C3", f"{what} role verification {state}: {r.reason}", code=code, unknown=r.value != ROLE_FAILED)
        if self.sensor.value.link_state != LINK_STREAMING:
            return self._row("C3", f"Sensor Nano link not streaming (state {self.sensor.value.link_state})", code=FLT_ROLE_SENSOR)
        return self._row("C3", "", max(self.base.age(t), self.sensor.age(t)))

    def _c4(self, t: float) -> Condition:
        if (late := self._late("C4", self.base, "motor driver status", t, FLT_COMM)):
            return late
        m, age = self.base.value, self.base.age(t)
        if m.driver_state in (B_CLOSED, B_BOOT, B_VERIFYING):
            return self._row("C4", f"motor driver not ready (state {m.driver_state}): {'; '.join(m.reasons)}", age, FLT_COMM, unknown=True)
        if m.driver_state not in (B_INHIBITED, B_ACTIVE):
            return self._row("C4", f"motor driver fault (state {m.driver_state}): {'; '.join(m.reasons)}", age,
                             FLT_RESTART if m.driver_state == B_RESET else FLT_COMM)
        if m.odometry_discontinuity:
            return self._row("C4", "wheel feedback is discontinuous since the driver started, or its latest sample was not usable", age, FLT_COMM)
        if not m.measured_valid or not math.isfinite(m.measurement_age):
            return self._row("C4", "no valid wheel measurement", age, FLT_COMM, unknown=True)
        old = m.measurement_age + age
        if old > self.cfg.timing["base_status_age"]:
            return self._row("C4", f"wheel measurement is {old:.2f} s old", old, FLT_COMM)
        return self._row("C4", "", age)

    def _c5(self, t: float, new_mission: bool) -> Condition:
        code = "CND-PWR-INVALID"
        if self.cfg.power_calibration:
            return self._row("C5", f"no accepted power calibration in effect: {', '.join(self.cfg.power_calibration)}", code=code)
        if (late := self._late("C5", self.power, "power status", t, code)):
            return late
        m, age, limit = self.power.value, self.power.age(t), self.cfg.timing["power_measurement_age"]
        bad = [w for w, x in (
            (f"validity state {m.validity}", m.validity != POWER_VALID),
            ("calibration basis is not an accepted calibration", m.calibration_basis != BASIS_ACCEPTED or not m.calibrated),
            ("battery policy not established", not m.policy_established),
            (f"measurement {m.measurement_age:.2f} s old (limit {limit:g} s)", not 0.0 <= m.measurement_age <= limit),
            ("no filtered voltage", not math.isfinite(m.filtered_voltage)),
            (f"policy state {m.policy_state}", m.policy_state not in (POLICY_NORMAL, POLICY_WARNING) or m.critical_latched),
            ("battery warning: no new mission", new_mission and (m.policy_state == POLICY_WARNING or m.warning_latched))) if x]
        return self._row("C5", "; ".join(bad), age, code)

    def _c6(self, source: int) -> Condition:
        return self._row("C6", "; ".join(self.cfg.eligibility.reasons.get(source, ("source not evaluated",))))

    def _c7(self, nav: bool) -> Condition:
        if self._expired:
            return self._row("C7", "a motion-relevant temporary override has expired: restart with a new resolution", code="CND-CFG-EXPIRED")
        if (conflicts := self.compat.conflicts()):
            return self._row("C7", "; ".join(conflicts), code=FLT_CFG)
        return self._row("C7", "; ".join(self.compat.missing(nav)), unknown=True)

    def _c8(self, t: float) -> Condition:
        if (late := self._late("C8", self.graph, "graph sample", t, FLT_PUBLISHER)):
            return late
        command, lease = self.graph.value
        if len(command) != 1 or lease > 1:
            return self._row("C8", f"{len(command)} publishers on /motion/cmd_authorized, {lease} on /safety/motion_authorization",
                             self.graph.age(t), FLT_PUBLISHER)
        if (late := self._late("C8", self.output, "arbiter output", t, FLT_PUBLISHER)):
            return late
        if (late := self._late("C8", self.base, "motor driver status", t)):
            return late
        m = self.base.value
        # A new supervisor does not discover the endpoint of its crashed predecessor; the receivers know it until the DDS lease ends.
        arbiter = self.nodes.get((self.compat.host, ARBITER))
        for who, x in (("the motor driver", m), ("the arbiter", arbiter.current(t) if arbiter is not None else None)):
            if x is not None and any(r.startswith(FLT_PUBLISHER) for r in x.reasons):
                return self._row("C8", f"{who} sees a second publisher", self.base.age(t), FLT_PUBLISHER)
        if m.motion_while_inhibited or any(m.uncommanded_motion):
            return self._row("C8", "measured wheel motion while inhibited", self.base.age(t), FLT_UNCOMMANDED)
        return self._row("C8", "", self.base.age(t))

    def _c9(self, t: float) -> Condition:
        if (late := self._late("C9", self.missions, "mission status", t)):
            return late
        m, age = self.missions.value, self.missions.age(t)
        if not m.mission_active or not m.mission_id:
            return self._row("C9", "the mission manager reports no active mission", age)
        if self.mission and m.mission_id != self.mission:
            return self._row("C9", f"the active mission is {m.mission_id!r}, not {self.mission!r}", age)
        return self._row("C9", "", age)

    def _c10(self, t: float) -> Condition:
        code = "CND-LOC"
        for w, what in ((self.location, "localization context"), (self.pose, "localization pose"), (self.transform, "map to base_link transform"),
                        (self.ekf, "state estimate")):
            if (late := self._late("C10", w, what, t, code)):
                return late
        c, p, age = self.location.value, self.pose.value, self.pose.age(t)
        mission = self.missions.value
        cov = [float(x) for x in p.pose.covariance]
        a, b, d, yaw = cov[0], 0.5 * (cov[1] + cov[6]), cov[7], cov[35]
        largest = 0.5 * (a + d) + math.hypot(0.5 * (a - d), b)     # of the x-y covariance: the least certain direction
        ok = all(map(math.isfinite, (a, b, d, yaw))) and min(a, d, yaw) >= 0.0 and largest >= 0.0
        sxy, syaw = (math.sqrt(largest), math.sqrt(yaw)) if ok else (math.inf, math.inf)
        s = self.cfg.space
        bad = [w for w, x in (
            ("no map loaded", not c.map_loaded or not c.map_identity),
            (f"map {c.map_identity!r} is not covered by the qualification record", c.map_identity not in self.cfg.eligibility.map_ids),
            ("the mission's map is not the loaded map", mission is not None and mission.map_identity != c.map_identity),
            ("the initial pose is not confirmed in this session", not c.initial_pose_confirmed or self.session is None
             or c.confirmed_session_id != self.session.sid),
            (f"position uncertainty {sxy:.3f} m (limit {s['sigma_xy']:g} m)", not sxy <= s["sigma_xy"] + 1e-9),
            (f"heading uncertainty {syaw:.3f} rad (limit {s['sigma_yaw']:g} rad)", not syaw <= s["sigma_yaw"] + 1e-9)) if x]
        return self._row("C10", "; ".join(bad), age, code)

    def _c11(self, t: float) -> Condition:
        code = "CND-LIDAR"
        if (late := self._late("C11", self.scan, "usable lidar scan", t, code) or self._late("C11", self.costmaps, "costmap status", t, code)):
            return late
        bad, limit = [], self.cfg.timing["node_status_age"]
        m, since = self.costmaps.value, self.costmaps.age(t)
        for name, current, age in (("local", m.local_current, m.local_update_age), ("global", m.global_current, m.global_update_age)):
            if not current or not 0.0 <= age + since <= limit:
                bad.append(f"{name} costmap not current")
        bad += [f"{n} not active" for n in NAVIGATION_SERVERS if not self._node_ok(n, t, (NODE_READY,))]
        return self._row("C11", "; ".join(bad), self.scan.age(t), code)

    def _node_ok(self, name: str, t: float, states: tuple[int, ...]) -> bool:
        w = self.nodes.get((self.compat.host, name))
        return w is not None and (m := w.current(t)) is not None and m.state in states

    def _c12(self, t: float) -> Condition:
        code = "CND-DOG-AWARENESS"
        if (late := self._late("C12", self.dog, "dog state", t, code)):
            return late
        m, age = self.dog.value, self.dog.age(t)
        e = m.presence_time
        evidence = e.age + age if e.valid and math.isfinite(e.age) and e.age >= 0.0 else math.inf
        bad = [w for w, x in (
            (f"{DETECTOR} not available", not self._node_ok(DETECTOR, t, (NODE_READY, NODE_DEGRADED))),
            (f"dog presence unknown: {m.presence_reason}", m.presence == PRESENCE_UNKNOWN),
            (f"dog evidence older than {self.dog.limit:g} s", evidence > self.dog.limit + 1e-9)) if x]
        return self._row("C12", "; ".join(bad), min(evidence, 1e9), code)

    def _c13(self, t: float) -> Condition:
        return self._row("C13", f"proximity hold active: {self.hold.reason}" if self.hold.active else "", self.dog.age(t))

    def _c14(self, t: float) -> Condition:
        return self._late("C14", self.peer, f"node status from host {self.compat.peer or '(not given)'}", t, "CND-PI-LINK") or self._row("C14", "", self.peer.age(t))

    # ---------------------------------------------------------------------------------- cycle
    def _select(self, t: float) -> None:
        """The envelope of the active source at this instant (V2-SAF-016, OD-INC4-03)."""
        if not self.authorized:
            return
        e = self.cfg.envelopes
        near = self.hold.nearest(t, self.cfg.timing["dog_state_age"])
        base = e[ENV_MANUAL if self.source == SOURCE_MANUAL else ENV_NORMAL]
        if self.hold.active:
            self.envelope = ZERO
        elif near is not None and near <= self.cfg.space["near_dog_radius"] + 1e-9:
            self.envelope = clamp(e[ENV_NEAR_DOG], base)
        else:
            self.envelope = base

    def _expiry(self) -> None:
        exp = self.cfg.override_expires
        if exp is not None and self.wall() >= exp:
            self._expired = True                             # for good: setting the clock back restores nothing

    def step(self, t: float) -> None:
        self._expiry()
        if self.mode == STARTING and t - self._start >= START_S and self._standby >= STANDBY:
            self.mode = MONITORING
            self.log.append((t, "start-up complete, motion inhibited"))
        if self.authorized:
            failed = [c for c in self.conditions(self.source, t) if not c.met and c.cid not in ("C2", "C13")]
            faults = [c for c in failed if c.code.startswith("FLT-")]
            for c in faults:
                self.latch(t, c.code, f"{c.cid}: {c.reason}")
            if failed and self.authorized:
                self._end(t, MONITORING, "; ".join(f"{c.code or c.cid}: {c.reason}" for c in failed))
        self._select(t)
        self._confirmation(t)

    # -------------------------------------------------------------------- stop confirmation
    def _measured(self, m: Any) -> bool | None:
        """Whether a wheel moves; None: not measured."""
        if not m.measured_valid or not all(map(math.isfinite, m.measured_cpf)):
            return None
        return any(abs(x) >= self.cfg.timing["still_cpf"] for x in m.measured_cpf)

    def _cessation(self, m: Any, t: float) -> None:
        """Two adjoining stationary encoder measurements, both taken after the revocation and both current now."""
        s = self.stop
        if s.revoked is None or self.authorized:
            return
        s.zero = max(s.zero, m.zero_command)
        if s.cessation in (CESS_CONFIRMED, CESS_NONE) or (at := self.wheels.stationary(t, s.revoked)) is None:
            return
        s.cessation, s.delay = CESS_CONFIRMED, at - s.revoked
        self.log.append((t, f"measured wheel cessation confirmed {s.delay:.3f} s after the revocation"))

    def _confirmation(self, t: float) -> None:
        s = self.stop
        if s.revoked is None or self.authorized or s.cessation not in (CESS_PENDING, CESS_UNAVAILABLE):
            return
        # A wheel reported to turn counts also when the time of the measurement is doubtful. Motion must be measured now:
        # feedback that returns late (a restarted driver) is first seen as pending.
        moving = (m := self.base.current(t)) is not None and bool(self._measured(m)) and \
            m.measurement_age + self.base.age(t) <= self.cfg.timing["base_status_age"]
        usable = m is not None and self._measured(m) is not None and self.wheels.current(t)
        s.cessation = CESS_PENDING if moving or usable else CESS_UNAVAILABLE
        if moving and t - s.revoked >= self.cfg.timing["stop_confirmation"]:
            s.cessation = CESS_CONTINUES
            self.latch(t, FLT_UNCOMMANDED, f"wheel motion still measured {t - s.revoked:.1f} s after the stop: "
                                           f"{[round(float(x), 1) for x in m.measured_cpf]} counts/frame")

    def wheels_stand(self, t: float) -> bool | None:
        """For the status: True with the evidence a confirmed stop needs, False when a wheel turns, None when neither is shown."""
        if not self.wheels.current(t) or self.wheels.moving:
            return False if self.wheels.current(t) else None
        since = self.stop.revoked if self.stop.revoked is not None and not self.authorized else -math.inf
        return True if self.stop.cessation == CESS_CONFIRMED or self.wheels.stationary(t, since) is not None else None

    # ------------------------------------------------------------------------------- services
    def _session_problem(self, sid: str, t: float) -> str:
        if self.session is None or not sid or sid != self.session.sid:
            return "not the active supervision session"
        c = self._c1(t)
        return "" if c.met else c.reason

    def open_session(self, caller: str, evidence: str, t: float) -> tuple[bool, str, list[str]]:
        self.supervise(t)
        why = []
        if caller != GATEWAY:
            why.append(f"only {GATEWAY} opens a session")
        if not evidence:
            why.append("no operator action is stated")
        if self.session is not None and (self.session.heartbeat.fresh(t) or t - self.session.opened <= self.cfg.timing["heartbeat"]):
            why.append("another session is active")
        if self.mode == SHUTTING_DOWN:
            why.append("shutting down")
        if why:
            return False, "", why
        self.session = Session(self._new_session(), t, Watch(self.cfg.timing["heartbeat"]))
        self._session_seen = True
        self.log.append((t, f"session {self.session.sid} opened"))
        return True, self.session.sid, []

    def close_session(self, caller: str, sid: str, reason: str, t: float) -> tuple[bool, list[str]]:
        self.supervise(t)
        if caller != GATEWAY:
            return False, [f"only {GATEWAY} closes a session"]
        if self.session is None or sid != self.session.sid:
            return False, ["not the active supervision session"]
        if self.authorized:
            self.latch(t, FLT_SUP_LOSS, f"session closed while motion was authorized: {reason}")
        self.session = None
        self.log.append((t, "session closed"))
        return True, []

    def request_motion(self, caller: str, source: int, sid: str, mission: str, t: float, clock: Callable[[], float]) -> tuple[bool, list[str]]:
        """A successor must know of the authority before the first lease exists, so the record is written first. That can take
        longer than the evidence may age. Nothing is granted on what was true before the write: every condition of the request is
        judged again at the time after it, and only that judgement grants. A refusal then leaves no trace but the record, which
        says `authority` until the caller's next `save`; a successor that finds it so latches FLT-SUP-RESTART."""
        self.supervise(t)
        if source not in (SOURCE_MANUAL, SOURCE_NAVIGATION):
            return False, ["unknown motion source"]
        self._view = source
        if not (why := self._request_problems(caller, source, sid, mission, t)):
            self.state.authority = self.unsaved = True
            began, saved, t = t, self.save(), clock()
            why = self._request_problems(caller, source, sid, mission, t) if saved else [self.store_problem]
            if why:
                self.state.authority, self.unsaved = False, True
                if saved:
                    why.append(f"found after the latch record was written, which took {t - began:.3f} s; request again")
        if why:
            self.log.append((t, f"request for source {source} refused: {'; '.join(why)}"))
            return False, why
        self.mode, self.source, self.mission = (MISSION if source == SOURCE_NAVIGATION else MANUAL), source, mission
        self._grants += 1
        self._granted_publisher = self.graph.value[0][0]
        self.stop = Stop()
        self._select(t)
        self.log.append((t, f"authorized: {MODE_NAMES[self.mode]}"))
        return True, []

    def _request_problems(self, caller: str, source: int, sid: str, mission: str, t: float) -> list[str]:
        """Everything that stands against a new authorization at this instant; it changes no authority and latches nothing."""
        self._expiry()
        nav = source == SOURCE_NAVIGATION
        why = []
        expected = MISSION_MANAGER if nav else GATEWAY
        if caller != expected:
            why.append(f"only {expected} requests this source")
        if self.mode != MONITORING:
            why.append(f"mode is {MODE_NAMES[self.mode]}, not MONITORING")
        elif self._standby < STANDBY:
            why.append("the end of the previous authorization is still being distributed; request again")
        if (p := self._session_problem(sid, t)):
            why.append(p)
        if nav == (not mission):
            why.append("a navigation request names a mission and a manual request does not")
        why += [f"{c.cid}: {c.reason}" for c in self.conditions(source, t, request=True) if not c.met and c.cid != "C13"]
        if nav and self.hold.active:
            why.append("proximity hold active")
        m = self.missions.value
        if nav and mission and m is not None and m.mission_id != mission:
            why.append(f"C9: the mission manager reports mission {m.mission_id!r}")
        return why

    def release_motion(self, source: int, sid: str, mission: str, reason: str, t: float) -> tuple[bool, list[str]]:
        self.supervise(t)
        if not self.authorized:
            return False, ["no motion is authorized"]
        if source != self.source or self.session is None or sid != self.session.sid or mission != self.mission:
            return False, ["not the authorization in force"]
        self._end(t, MONITORING, f"released: {reason or 'no reason given'}")
        return True, []

    def request_stop(self, caller: str, reason: str, code: str, t: float) -> None:
        """Always accepted, from any node."""
        self.supervise(t)
        detail = f"{caller or 'unnamed caller'}: {reason or 'no reason given'}"
        if code and not CODE_RE.match(code):
            detail, code = f"{detail} (unknown code {code[:40]!r})", FLT_STOP
        self.latch(t, code or FLT_STOP, detail)

    def cause(self, code: str, t: float) -> str:
        """Why a latch cannot be cleared yet; '' when its cause is gone."""
        m = self.base.current(t)
        healthy = self._c4(t)
        if code in (FLT_ROLE_MOTOR, FLT_ROLE_SENSOR):
            return "" if (c := self._c3(t)).met else c.reason
        if code in (FLT_COMM, FLT_RESTART):
            return healthy.reason
        if code in (FLT_NO_MOTION, FLT_TRACK, FLT_UNCOMMANDED):
            if m is None:
                return "no current motor driver status"
            if any(m.no_motion) or any(m.tracking_fault) or any(m.uncommanded_motion):
                return "the driver still reports the condition"
            return {True: "the wheels still move", None: "wheel motion is not measured", False: ""}[self._measured(m)]
        if code == FLT_PUBLISHER:
            return "" if (c := self._c8(t)).met else c.reason
        if code == FLT_SUP_RESTART:
            if m is None or m.driver_state == B_ACTIVE:
                return "the motor driver is not known to be inhibited"
            mission = self.missions.current(t)
            return "a mission is still executing" if mission is not None and mission.mission_active else ""
        if code == FLT_POWER:
            p = self.power.current(t)
            return "no current power status" if p is None else "the battery state is still critical" if self._power_critical(p) else ""
        if code == FLT_CFG:
            return "; ".join(self.compat.conflicts())
        return ""

    def clear(self, caller: str, sid: str, codes: Sequence[str], t: float) -> tuple[list[str], list[tuple[str, str]], list[str]]:
        """(cleared, refused with reason, general reasons)."""
        self.supervise(t)
        why = [] if caller == GATEWAY else [f"only {GATEWAY} clears faults"]
        if (p := self._session_problem(sid, t)):
            why.append(p)
        if not codes:
            why.append("no fault code given")
        if why:
            return [], [(c, why[0]) for c in codes], why
        cleared, refused = [], []
        for code in dict.fromkeys(codes):
            problem = "not latched" if code not in self.state.latches else self.cause(code, t)
            (refused.append((code, problem)) if problem else cleared.append(code))
        kept = {c: self.state.latches.pop(c) for c in cleared}
        if cleared:
            self.unsaved = True
            if not self.save():                              # a clear that is not on record did not happen
                self.state.latches.update(kept)
                return [], refused + [(c, self.store_problem) for c in cleared], [self.store_problem]
            self.log.append((t, f"cleared {', '.join(cleared)}"))
        if self.mode == FAULT_LATCHED and not self.state.latches:
            self.mode = MONITORING
        return cleared, refused, []

    def confirm_area_clear(self, caller: str, sid: str, evidence: str, t: float) -> list[str]:
        """Reasons for refusal; [] when accepted. It authorizes nothing."""
        self.supervise(t)
        why = [] if caller == GATEWAY else [f"only {GATEWAY} confirms the area"]
        if (p := self._session_problem(sid, t)):
            why.append(p)
        if not evidence:
            why.append("no operator action is stated")
        if why:
            return why
        was = self.hold.active
        if (p := self.hold.confirm_clear(t, self.cfg.timing["dog_state_age"])):
            return [p]
        if was:
            self.interruption += 1
            self.log.append((t, "proximity hold released: area confirmed clear by the operator"))
        self._select(t)
        return []

    def shutdown(self, t: float) -> None:
        if self.authorized:
            self._end(t, MONITORING, "supervisor shutdown")
        self.mode = SHUTTING_DOWN
