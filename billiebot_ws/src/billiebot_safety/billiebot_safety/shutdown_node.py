"""shutdown_coordinator (SW §15.8, §29.5; IG-024): asks the owners of an orderly shutdown to do their step, in order.

Reads IF-ROS-17 and its own record of progress; there is no other way to start it. It stops no host itself: /shutdown/stop_pi and /shutdown/stop_jetson are services of
the hosts, which do not exist yet (INC-6), like the record store (INC-7) and the gateway (INC-8). Until then every step is reported as failed for want of an owner.
"""

from __future__ import annotations

import sys
import time
from functools import partial

from rclpy.node import Node

from billiebot_base.driver_config import ConfigurationInvalid
from billiebot_common.qos import Q_LATCHED
from billiebot_interfaces.msg import NodeStatus, SafetyStatus, ShutdownStatus, StopEvidence
from billiebot_interfaces.srv import ShutdownStep

from . import host_clock
from . import shutdown_core as core
from .node_common import PARAMETERS, parameters, run, snapshot, status_publisher
from .shutdown_record import Progress

TICK, PERIOD, DISCOVERY = 0.05, 1.0, 2.0
SERVICES = {core.FLUSH: "/shutdown/flush_records", core.MARKER: "/shutdown/clean_marker", core.NOTIFY: "/shutdown/notify_operator",
            core.STOP_PI: "/shutdown/stop_pi", core.STOP_JETSON: "/shutdown/stop_jetson"}
_CANCEL = {StopEvidence.NAVIGATION_CANCEL_REFUSED: "navigation did not accept the cancellation",
           StopEvidence.NAVIGATION_CANCEL_NOT_CONFIRMED: "the cancellation of navigation is not confirmed",
           StopEvidence.NAVIGATION_CANCEL_UNKNOWN: "nothing is known about the cancellation of navigation"}
_CESSATION = {StopEvidence.CESSATION_NOT_CONFIRMED: "the wheels were still measured moving",
              StopEvidence.CESSATION_CONFIRMATION_UNAVAILABLE: "no encoder measurement confirms that the wheels stand",
              StopEvidence.CESSATION_NOT_EVALUATED: "it was not evaluated whether the wheels stand"}


def stop_of(m: SafetyStatus) -> core.Stop:
    e = m.stop_evidence
    inhibited = m.system_mode == SafetyStatus.MODE_SHUTTING_DOWN and m.active_source.value == 0
    if not e.authorization_revoked:
        return core.Stop(inhibited, inhibited)
    settled = e.navigation_cancellation != StopEvidence.NAVIGATION_CANCEL_REQUESTED and e.measured_cessation != StopEvidence.CESSATION_PENDING
    return core.Stop(inhibited, settled, tuple(x for x in (_CANCEL.get(e.navigation_cancellation), _CESSATION.get(e.measured_cessation)) if x))


class ShutdownCoordinator(Node):
    def __init__(self) -> None:
        super().__init__("shutdown_coordinator")
        p = parameters(self, PARAMETERS + ("state_dir",))
        self.node_status = status_publisher(self, p)
        self.core: core.Shutdown | None = None
        self.progress: Progress | None = None
        self.storage = "" if p["state_dir"] else "no state directory given: after a restart every step would be asked again"
        self.invalid, self._due, self._key, self._told = "", 0.0, None, 0
        try:
            snap = snapshot(p)
            self.core = core.Shutdown(float(snap["shared"]["values"]["safety.stop_confirmation_time"]["value"]))
            self.core.host_start = host_clock.host_start()
            if p["state_dir"]:
                self.progress = Progress(p["state_dir"])
                former, self.storage = self.progress.load(core.WRITE)
                self.core.recorded = 0
                if former is not None:
                    self.core.restore(former, time.monotonic())
            self.node_status.configuration(snap["configuration_sha256"], snap["motion_relevant_sha256"])
        except (ConfigurationInvalid, KeyError, TypeError, ValueError) as exc:
            self.invalid = f"FLT-CFG: {exc}"
            self.get_logger().error(f"no shutdown coordination until a restart: {exc}")
        self.publisher = self.create_publisher(ShutdownStatus, "/safety/shutdown_status", Q_LATCHED)
        self.owners = {}
        if self.core is not None:
            self.owners = {phase: self.create_client(ShutdownStep, name) for phase, name in SERVICES.items()}
            self.create_subscription(SafetyStatus, "/safety/status", self._status, Q_LATCHED)
        self._waiting: tuple[int, float] | None = None    # a step whose owner is not discovered yet
        self.create_timer(TICK, self._tick)
        self._tick()

    def _status(self, m: SafetyStatus) -> None:
        self.core.on_status(m.instance_id, m.shutdown_request, m.shutdown_reason, stop_of(m), time.monotonic())
        self._tick()

    def _tick(self) -> None:
        if self.core is not None:
            t = time.monotonic()
            self._record()
            phase = self.core.step(t)
            self._record()
            if phase is not None:
                self._waiting = (phase, t)
            if self._waiting is not None:
                self._ask(t)
            for _, what in self.core.log[self._told:]:
                self.get_logger().warning(f"shutdown {self.core.key[1]}: {what}")
            self._told = len(self.core.log)
        self._publish()

    def _record(self) -> None:
        c = self.core
        if self.progress is not None and c.revision:
            self.progress.offer(c.revision, c.body())
            c.recorded, c.record_problem = self.progress.state()

    def _ask(self, t: float) -> None:
        phase, since = self._waiting
        client, c = self.owners[phase], self.core
        if phase != c.phase:
            self._waiting = None
        elif client.service_is_ready():
            self._waiting = None
            q = ShutdownStep.Request(step=core.STEPS[phase], supervisor_instance=c.key[0], shutdown_request=c.key[1], text=c.notice)
            client.call_async(q).add_done_callback(partial(self._answer, phase, c.key))
        elif t - since >= DISCOVERY:
            self._waiting = None
            c.answer(phase, c.key, False, [f"no owner: nobody offers {SERVICES[phase]}"], t)

    def _answer(self, phase: int, key: tuple[str, int], future) -> None:
        try:
            r = future.result()
            completed, reasons = r.completed, list(r.reasons)
        except Exception as exc:  # noqa: BLE001 - whatever ended the call, the step is not confirmed
            completed, reasons = False, [f"the call failed: {type(exc).__name__}"]
        self.core.answer(phase, key, completed, reasons, time.monotonic())
        self._tick()

    def _publish(self) -> None:
        now, c = time.monotonic(), self.core
        key = None if c is None else (c.key, c.phase, c.flushed, c.clean, c.notified, len(c.failures))
        if key == self._key and now < self._due:
            return
        self._key, self._due = key, now + PERIOD
        m = ShutdownStatus(instance_id=self.node_status.instance_id)
        m.header.stamp = self.get_clock().now().to_msg()
        if c is None:
            m.failures = [self.invalid]
            self.node_status.update(NodeStatus.STATE_FAULT, [self.invalid])
        else:
            m.supervisor_instance, m.shutdown_request = c.key
            m.phase, m.records_flushed, m.clean_marker_written, m.operator_notified = c.phase, c.flushed, c.clean, c.notified
            m.failures, m.notice = list(c.failures), c.notice
            storage = [x for x in (self.storage, c.record_problem) if x]
            missing = [SERVICES[p] for p, x in self.owners.items() if not x.service_is_ready()]
            self.node_status.update(NodeStatus.STATE_DEGRADED if missing or storage or c.failures else NodeStatus.STATE_READY,
                                    ([f"no owner for {', '.join(missing)}"] if missing else []) + storage + c.failures)
        self.publisher.publish(m)

    def finish(self) -> None:
        self._due = 0.0
        self._publish()


def main(argv: list[str] | None = None) -> int:
    return run(ShutdownCoordinator, argv)


if __name__ == "__main__":
    sys.exit(main())
