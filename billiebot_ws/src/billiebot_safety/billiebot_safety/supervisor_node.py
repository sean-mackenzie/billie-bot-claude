"""safety_supervisor (SW §23): the only publisher of IF-ROS-04 and IF-ROS-17. Decisions: supervisor_core.

A decision reaches the wire in the callback that made it: the lease first, then the status, then the latch record. In between
the lease is renewed, and the status repeated, at the renewal rate (0.10 s). The conditions are evaluated twice as often, so that
an input which passes its age limit is found well within the one cycle that V2-SAF-015 allows.

A lease that grants goes out only directly after such an evaluation: writing the latch record can hold this process up for longer than
its evidence may age, and the callback that runs first afterwards must not renew or widen anything on its own (INC4B2-F02).
"""

from __future__ import annotations

import json
import math
import sys
import time
import uuid
from pathlib import Path

import tf2_ros
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import Odometry
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import LaserScan

from billiebot_base.authorization import Envelope, Lease
from billiebot_base.driver_config import ConfigurationInvalid
from billiebot_common.qos import NOMINAL_RATE_HZ, Q_LATCHED, Q_LATCHED_MANY, Q_SENSOR, Q_STATE, q_cmd
from billiebot_common.runtime_identity import message as identity_message
from billiebot_common.runtime_identity import qos as identity_qos
from billiebot_interfaces import msg, srv

from . import host_clock, settings
from .compatibility import Compatibility, Identity
from .evidence import ReceiptClock
from .latches import Inhibited, LatchStore, StoreError
from . import faults
from . import supervisor_core as core
from . import power_record
from .node_common import PARAMETERS, envelope_message, parameters, run, snapshot, status_publisher
from .spaced import Spaced

LEASE, COMMAND = "/safety/motion_authorization", "/motion/cmd_authorized"
TICK = 0.05                                          # [s] of the receipt clock and of the evaluation
STANDBY_PERIOD = 0.1                                 # [s] without a valid configuration there is no configured period
C = msg.MotionChainStatus
STATIC = Time()


class SafetySupervisor(Node):
    def __init__(self) -> None:
        super().__init__("safety_supervisor")
        p = parameters(self, PARAMETERS + ("peer_host_id", "state_dir"))
        self.node_status = status_publisher(self, p)
        self.lease_publisher = self.create_publisher(msg.MotionAuthorization, LEASE, q_cmd(NOMINAL_RATE_HZ[LEASE]))
        self.status_publisher = self.create_publisher(msg.SafetyStatus, "/safety/status", Q_LATCHED)
        self.core: core.Supervisor | None = None
        self.invalid = ""
        self._last = None
        self._spaced = Spaced()
        self._epoch, self._sequence = time.time_ns(), 0
        try:
            snap = snapshot(p)
            cfg = settings.load(snap, p["data_source"], Path(get_package_share_directory("billiebot_description")) / "config" / "geometry.yaml")
            own = Identity(msg.InterfaceVersion.VERSION, msg.InterfaceVersion.DEFINITIONS_SHA256, cfg.shared_sha, cfg.motion_sha,
                           cfg.configuration_sha, cfg.data_source)
            self.core = core.Supervisor(cfg, Compatibility(own, p["host_id"], p["peer_host_id"]), LatchStore(p["state_dir"]),
                                        time.monotonic(), time.time, lambda: uuid.uuid4().hex, self._power_record(p["state_dir"]))
            self.node_status.configuration(cfg.configuration_sha, cfg.motion_sha)
        except (ConfigurationInvalid, StoreError, OSError) as exc:
            self.invalid = str(exc)
            self.get_logger().error(f"FLT-CFG: motion stays inhibited until a restart: {exc}")
            self.record = self._power_record(p["state_dir"]) if p["state_dir"] else None
            self.inhibited = Inhibited(p["state_dir"], core.FLT_CFG, core.TEXT[core.FLT_CFG], self.invalid, time.time_ns())
            if self.record is not None:
                self.inhibited.critical_duty(self.record(core.LOOK))
        self._offer_services()
        if self.core is None:
            self.create_timer(STANDBY_PERIOD, self._invalid_cycle)
            return
        self.receipts = ReceiptClock(time.monotonic(), TICK)
        self.tf = tf2_ros.Buffer(cache_time=Duration(seconds=2.0))
        self.tf_listener = tf2_ros.TransformListener(self.tf, self)
        self._listen()
        self.create_timer(TICK, self._tick)
        self.create_timer(0.1, self._graph)
        self.create_timer(cfg.timing["renewal"], self._renew)

    @staticmethod
    def _power_record(state_dir: str) -> power_record.Reader:
        path = Path(state_dir) / power_record.FILE
        return power_record.Reader(lambda: power_record.read(path, time.monotonic, host_clock.since_start, host_clock.host_start))

    # -------------------------------------------------------------------------------- inputs
    def _listen(self) -> None:
        s = self.core

        def plain(kind, topic, qos, use):
            self.create_subscription(kind, topic, lambda m: self._decide(use, m), qos)
        plain(msg.OperatorHeartbeat, "/operator/heartbeat", q_cmd(NOMINAL_RATE_HZ["/operator/heartbeat"]), s.on_heartbeat)
        plain(msg.BaseStatus, "/base/status", Q_STATE, s.on_base_status)
        plain(msg.SensorNanoStatus, "/sensor_nano/status", Q_LATCHED, s.on_sensor_status)
        plain(msg.PowerStatus, "/power/status", Q_LATCHED, s.on_power)
        plain(msg.MissionStatusV2, "/mission/status", Q_LATCHED, s.on_mission_status)
        plain(msg.NodeStatus, "/system/node_status", Q_LATCHED_MANY, s.on_node_status)
        plain(msg.RuntimeIdentity, identity_qos.TOPIC, identity_qos.IF_ROS_26_SUBSCRIBER, s.on_runtime_identity)
        plain(msg.LocalizationContext, "/localization/context", Q_LATCHED, s.on_localization)
        plain(msg.CostmapStatus, "/navigation/costmap_status", Q_LATCHED, s.on_costmaps)
        plain(msg.StoreStatus, "/records/store_status", Q_LATCHED, s.on_store_status)
        plain(msg.HostStatus, "/system/host_status", Q_STATE, s.on_host_status)
        plain(msg.MotionCommand, COMMAND, q_cmd(NOMINAL_RATE_HZ[COMMAND]), s.on_command)
        plain(LaserScan, "/scan", Q_SENSOR, lambda m, t, held: s.on_scan(core.stamp_ns(m.header), usable(m), t, self._latency(m), held))
        plain(PoseWithCovarianceStamped, "/amcl_pose", Q_STATE, lambda m, t, held: s.on_pose(m, t, self._latency(m), held))
        plain(Odometry, "/odometry/filtered", Q_STATE, lambda m, t, held: s.on_estimator(m, t, self._latency(m), held))
        plain(msg.DogStateV2, "/dog/state", Q_STATE, lambda m, t, held: s.on_dog_state(m, t, self._positions(m), held))

    def _latency(self, m) -> float:
        """Age at receipt of a sample stamped on this host. A stamp in the future gives a negative age: not accepted."""
        age = (self.get_clock().now().nanoseconds - core.stamp_ns(m.header)) * 1e-9
        return 0.0 if -0.002 < age < 0.0 else age

    def _tick(self) -> None:
        if self.receipts.tick(time.monotonic()):
            self.get_logger().warning("the supervisor was held up; waiting messages are dated to the beginning of the gap")
        self._evaluate()
        self._after()

    def _graph(self) -> None:
        command = [bytes(e.endpoint_gid).hex() for e in self.get_publishers_info_by_topic(COMMAND)]
        self._decide(lambda n, t, held: self.core.on_graph(command, n, t, held), self.count_publishers(LEASE))

    def _positions(self, m) -> list[tuple[float, float, float, int]]:
        """Every valid dog position of the message in base_link, with the age its producer states and the view it is from
        (0 relative, 1 map)."""
        out = []
        location = self.core.location.value
        map_ok = m.map_position_valid and location is not None and m.map_identity == location.map_identity
        views = ((m.relative_position_valid, m.relative_position_frame, m.relative_position, m.relative_position_time),
                 (map_ok and self._map_transform() is not None, "map", m.map_position, m.map_position_time))
        for view, (valid, frame, point, when) in enumerate(views):
            if valid and when.valid and (xy := self._to_base(frame, point)) is not None:
                out.append((*xy, when.age, view))
        return out

    def _to_base(self, frame: str, p) -> tuple[float, float] | None:
        if frame == "base_link":
            return p.x, p.y
        try:
            tr = self.tf.lookup_transform("base_link", frame, STATIC).transform
        except tf2_ros.TransformException:
            return None
        q, v = tr.rotation, (p.x, p.y, p.z)
        u = (q.x, q.y, q.z)
        a = [2.0 * x for x in cross(u, v)]
        r = [v[i] + q.w * a[i] + cross(u, a)[i] for i in range(3)]
        return r[0] + tr.translation.x, r[1] + tr.translation.y

    def _map_transform(self) -> int | None:
        """Stamp [ns] of the newest map -> base_link transform, None when it does not resolve or is not current."""
        try:
            stamp = self.tf.lookup_transform("map", "base_link", STATIC).header
        except tf2_ros.TransformException:
            return None
        return core.stamp_ns(stamp) if 0.0 <= self._latency_ns(core.stamp_ns(stamp)) <= self.core.transform.limit else None

    def _latency_ns(self, ns: int) -> float:
        return max((self.get_clock().now().nanoseconds - ns) * 1e-9, 0.0)

    # ----------------------------------------------------------------------------- decisions
    def _decide(self, use, m):
        """One input: the decision and, if it changed authority, its publication. The decision is made now; only the evidence is
        dated back when it may have been waiting (INC4B-F02)."""
        now = time.monotonic()
        self.core.supervise(now)                             # a lease that follows from this input must not outlive C1
        result = use(m, now, now - self.receipts.receipt(now))
        self._after()
        return result

    def _after(self, renew: bool = False) -> None:
        s = self.core
        if not renew and (self._last is None or (s.authorized and self._key() != self._last)):
            self._evaluate()                                 # nothing is published before the first evaluation, whichever input came first
        now, key = time.monotonic(), self._key()
        changed = key != self._last
        self._last = key
        if changed or renew:
            self._publish_lease(s.lease())
            self._publish_status(now)
        for t, text in s.log:
            self.get_logger().info(json.dumps({"monotonic": round(t, 6), "written": round(now, 6), "decision": text}))
        s.log.clear()
        if not self._spaced(s.save):
            self.get_logger().error(s.store_problem, throttle_duration_sec=5.0)
        if s.store_note:
            self.get_logger().warning(s.store_note, throttle_duration_sec=5.0)

    def _key(self) -> tuple:
        s = self.core
        return s.mode, s.source, s.mission, s.interruption, s.envelope, s.hold.active, tuple(sorted(s.state.latches)), s.shutdown_id

    def _evaluate(self) -> None:
        now = time.monotonic()
        if (ns := self._map_transform()) is not None:
            self.core.on_transform(ns, now, self._latency_ns(ns))
        self.core.step(now)

    def _renew(self) -> None:
        self._evaluate()
        self._after(renew=True)
        s = self.core
        ready = s.mode in (core.MONITORING, core.MANUAL, core.MISSION)
        state = msg.NodeStatus.STATE_READY if ready else msg.NodeStatus.STATE_STARTING if s.mode == core.STARTING else msg.NodeStatus.STATE_DEGRADED
        self.node_status.update(state, [core.MODE_NAMES[s.mode], *sorted(s.state.latches), *([s.store_problem] if s.store_problem else [])])

    # -------------------------------------------------------------------------------- output
    def _publish_lease(self, l: Lease) -> None:
        m = msg.MotionAuthorization(epoch=l.epoch, sequence=l.sequence, interruption=l.interruption, validity_duration=l.validity,
                                    envelope=envelope_message(l.envelope), session_id=l.session_id, mission_id=l.mission_id)
        m.header.stamp = self.get_clock().now().to_msg()
        m.source.value = l.source
        self.lease_publisher.publish(m)

    def _ros_time(self, t: float):
        return Time(nanoseconds=max(0, self.get_clock().now().nanoseconds + round((t - time.monotonic()) * 1e9))).to_msg()

    def _publish_status(self, t: float) -> None:
        s = self.core
        m = msg.SafetyStatus(system_mode=s.mode, epoch=s.epoch, interruption=s.interruption, session_id=s.session.sid if s.session else "",
                             mission_id=s.mission, instance_id=self.node_status.instance_id, proximity_hold_active=s.hold.active,
                             active_envelope=envelope_message(s.envelope))
        m.header.stamp = self.get_clock().now().to_msg()
        m.active_source.value = s.source
        for code, x in sorted(s.state.latches.items()):
            m.latched_faults.append(msg.LatchedFault(
                code=code, fault_class=faults.CODES[code].cls if code in faults.CODES else msg.LatchedFault.CLASS_UNKNOWN, time=Time(nanoseconds=x.time_ns).to_msg(),
                clearable=not s.cause(code, t) and not s.store_problem, reason=x.reason, detail=x.detail))
        m.conditions = [msg.AuthorizationCondition(condition_id=c.cid, state=c.state, evidence_age=c.age, reason=c.reason)
                        for c in s.conditions(s.source if s.authorized else s._view, t)]
        m.qualification = identity_message.qualification_message(s.cfg.qualification)
        m.motion_status = self._chain(t)
        e, stop = m.stop_evidence, s.stop
        e.authorization_revoked = stop.revoked is not None
        if stop.revoked is not None:
            e.revoked_at = self._ros_time(stop.revoked)
        e.cause, e.zero_command, e.navigation_cancellation = stop.cause, stop.zero, stop.cancellation
        e.measured_cessation, e.cessation_delay = stop.cessation, stop.delay
        e.cause_codes, e.loss_class, e.cancellation_request = stop.codes, stop.cls, stop.request
        e.required_outcome = msg.MissionOutcome(value=stop.outcome, reason=stop.cause if stop.outcome else "", mission_id=stop.mission)
        m.degraded_functions = s.degraded(t)
        m.latch_record_current, m.storage_problem = not s.unsaved, s.store_problem
        m.shutdown_request, m.shutdown_reason = s.shutdown_id, s.shutdown_reason
        self.status_publisher.publish(m)

    def _chain(self, t: float) -> msg.MotionChainStatus:
        """The six items of V2-SAF-011, each from its own evidence; what is not known is not derived from another."""
        s, m = self.core, C()
        b = s.base.current(t)
        m.command_acceptance = C.ACCEPTANCE_UNKNOWN if b is None else C.ACCEPTANCE_ACCEPTED if b.command_accepted else C.ACCEPTANCE_NOT_ACCEPTED
        m.mission_authorization = C.MISSION_AUTH_AUTHORIZED if s.mode == core.MISSION else C.MISSION_AUTH_NONE
        m.software_motion_authorization = (C.MOTION_AUTH_AUTHORIZED if s.authorized else
                                           C.MOTION_AUTH_REVOKED if s.stop.revoked is not None else C.MOTION_AUTH_NOT_AUTHORIZED)
        m.motor_power_availability = C.MOTOR_POWER_NOT_SENSED
        if b is not None:
            if b.command_sent and any(b.target_cpf):
                m.execution_acknowledgement = C.ACK_COMMAND_ACKNOWLEDGED if b.command_acknowledged else C.ACK_NOT_ACKNOWLEDGED
            elif b.zero_command == msg.BaseStatus.ZERO_ACKNOWLEDGED or (b.command_sent and b.command_acknowledged):
                m.execution_acknowledgement = C.ACK_ZERO_COMMAND_ACKNOWLEDGED
            elif b.zero_command != msg.BaseStatus.ZERO_NOT_ISSUED or b.command_sent:
                m.execution_acknowledgement = C.ACK_ZERO_COMMAND_ISSUED
        # Never "confirmed" from one sample, or before the stop evidence says so.
        m.measured_motion = {True: C.MEASURED_CESSATION_CONFIRMED, False: C.MEASURED_MOVING, None: C.MEASURED_UNAVAILABLE}[
            s.wheels_stand(t) if b is not None else None]
        return m

    def _invalid_cycle(self) -> None:
        self._sequence += 1
        none = Envelope(0, 0.0, 0.0, 0.0, 0.0, 0.0)
        self._publish_lease(Lease(self._epoch, self._sequence, 0, 0.0, none))
        m = msg.SafetyStatus(system_mode=msg.SafetyStatus.MODE_FAULT_LATCHED, epoch=self._epoch, instance_id=self.node_status.instance_id)
        m.header.stamp = self.get_clock().now().to_msg()
        r = self.inhibited
        if self.record is not None:
            r.critical_duty(self.record(0.0))
        m.latched_faults = [msg.LatchedFault(code=x.code, fault_class=msg.LatchedFault.CLASS_A_LATCHING, time=Time(nanoseconds=x.time_ns).to_msg(),
                                             clearable=False, reason=x.reason, detail=x.detail) for _, x in sorted(r.state.latches.items())]
        m.latch_record_current, m.storage_problem = not r.unsaved, r.problem
        if r.state.shutdown_reason:                          # requested before, on this start of the host
            m.shutdown_request, m.shutdown_reason = r.state.shutdown_number, r.state.shutdown_reason
        m.stop_evidence.cessation_delay = math.nan
        self.status_publisher.publish(m)
        self.node_status.update(msg.NodeStatus.STATE_FAULT, [f"{core.FLT_CFG}: {self.invalid}", *([r.problem] if r.problem else [])])
        if not self._spaced(r.save):
            self.get_logger().error(r.problem, throttle_duration_sec=5.0)

    # ------------------------------------------------------------------------------ services
    def _offer_services(self) -> None:
        def serve(kind, name, handler):
            def call(q, a):
                if self.core is None:
                    a.reasons = [f"{core.FLT_CFG}: {self.invalid}"]
                    if kind is srv.RequestStop:
                        a.accepted = True                    # nothing is authorized; a stop is never refused
                        code = q.fault_code if q.fault_code in faults.LATCHING else core.FLT_STOP
                        self.inhibited.latch(code, core.TEXT[code], f"{q.caller or 'unnamed caller'}: {q.reason or 'no reason given'}", time.time_ns())
                    return a
                self._decide(lambda _, t, held: handler(q, a, t), None)
                if kind is srv.RequestMotion and a.accepted and not self.core.authorized:
                    a.accepted, a.epoch, a.reasons = False, 0, [self.core.stop.cause]        # it ended before its first lease
                return a
            self.create_service(kind, name, call)
        serve(srv.OpenSession, "/operator/open_session", self._open)
        serve(srv.CloseSession, "/operator/close_session", self._close)
        serve(srv.RequestMotion, "/safety/request_motion", self._request)
        serve(srv.ReleaseMotion, "/safety/release_motion", self._release)
        serve(srv.RequestStop, "/safety/stop", self._stop)
        serve(srv.ClearFault, "/safety/clear_fault", self._clear)
        serve(srv.RequestShutdown, "/safety/request_shutdown", self._request_shutdown)
        serve(srv.ConfirmAreaClear, "/safety/confirm_area_clear", self._confirm)

    def _open(self, q, a, t) -> None:
        a.accepted, a.session_id, a.reasons = self.core.open_session(q.caller, q.operator_action_evidence, t)

    def _close(self, q, a, t) -> None:
        a.accepted, a.reasons = self.core.close_session(q.caller, q.session_id, q.reason, t)

    def _request(self, q, a, t) -> None:
        a.accepted, a.reasons = self.core.request_motion(q.caller, q.source.value, q.session_id, q.mission_id, t, time.monotonic)
        a.epoch = self.core.epoch if a.accepted else 0

    def _release(self, q, a, t) -> None:
        a.accepted, a.reasons = self.core.release_motion(q.source.value, q.session_id, q.mission_id, q.reason, t)

    def _request_shutdown(self, q, a, t) -> None:
        a.accepted, a.reasons = self.core.request_shutdown(q.caller, q.session_id, q.operator_action_evidence, q.reason, t)
        a.shutdown_request = self.core.shutdown_id if a.accepted else 0

    def _stop(self, q, a, t) -> None:
        self.core.request_stop(q.caller, q.reason, q.fault_code, t)
        a.accepted = True

    def _clear(self, q, a, t) -> None:
        a.cleared_codes, refused, a.reasons = self.core.clear(q.caller, q.session_id, q.fault_codes, t)
        a.refused = [msg.ItemRefusal(item=c, reason=r) for c, r in refused]
        a.accepted = bool(a.cleared_codes) and not refused

    def _confirm(self, q, a, t) -> None:
        a.reasons = self.core.confirm_area_clear(q.caller, q.session_id, q.operator_action_evidence, t)
        a.accepted, a.hold_active = not a.reasons, self.core.hold.active

    def finish(self) -> None:
        """Three messages without authority: a receiver that misses one sees the next."""
        if self.core is not None:
            self.core.shutdown(time.monotonic())
            for _ in range(core.STANDBY):
                self._after(renew=True)
                time.sleep(0.02)


def cross(a, b) -> tuple[float, float, float]:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def usable(m: LaserScan) -> bool:
    """At least one return inside the sensor's range: a blocked or dead lidar publishes scans too."""
    return any(m.range_min <= r <= m.range_max for r in m.ranges)


def main(argv: list[str] | None = None) -> int:
    return run(SafetySupervisor, argv)


if __name__ == "__main__":
    sys.exit(main())
