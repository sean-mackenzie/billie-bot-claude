"""motion_arbiter (SW §23.3): the only publisher of IF-ROS-03 /motion/cmd_authorized. Decisions: arbiter_core.

Its two command inputs are not given to the executor: they are taken once per output cycle together with the time DDS
recorded at publication, so a sample that waited in the queue is as old as it is. An operator's input counts from its own earlier
stamp, which IF-ROS-03 passes on as `input_stamp`. Leases are timed at receipt, as in the
motor driver (SW §23.8; the absolute expiry DFR-01 is deferred).
"""

from __future__ import annotations

import sys
import time

from geometry_msgs.msg import Twist
from rclpy.callback_groups import CallbackGroup
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time

from billiebot_base.driver_config import ConfigurationInvalid
from billiebot_base.motor_nano_driver import lease_of
from billiebot_common.qos import NOMINAL_RATE_HZ, Q_CMD_UNTIMED, q_cmd
from billiebot_interfaces.msg import ManualCommand, MotionAuthorization, MotionCommand, NavigationCommandContext, NodeStatus

from . import eligibility, settings
from .arbiter_core import Arbiter, ArbiterConfiguration, Output
from .node_common import PARAMETERS, envelope_message, parameters, run, snapshot, status_publisher

COMMAND, LEASE = "/motion/cmd_authorized", "/safety/motion_authorization"
MANUAL, NAVIGATION, CONTEXT = "/motion/cmd_manual", "/motion/cmd_nav", "/motion/nav_command_context"
# This reader's own queue; what a producer offers stays Q-LATCHED. With a queue of one, a context that ends the binding is lost when the
# next one follows before the executor looks (INC4B-F01). A process that is held up for more than ten contexts can still miss one.
CONTEXT_READER = QoSProfile(reliability=ReliabilityPolicy.RELIABLE, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                            history=HistoryPolicy.KEEP_LAST, depth=10)


def clocks() -> tuple[float, int]:
    """(monotonic [s], system time [ns]) of one instant. Read again when the process was interrupted in between, which would
    look like a step of the system clock."""
    for _ in range(5):
        before, wall, after = time.monotonic(), time.time_ns(), time.monotonic()
        if after - before < 2e-4:
            break
    return after, wall


class Polled(CallbackGroup):
    """Subscriptions that this node takes from itself; the executor never waits for them."""

    def can_execute(self, entity) -> bool:
        return False

    def beginning_execution(self, entity) -> bool:
        return False

    def ending_execution(self, entity) -> None:
        pass


class MotionArbiter(Node):
    def __init__(self) -> None:
        super().__init__("motion_arbiter")
        p = parameters(self, PARAMETERS)
        self.node_status = status_publisher(self, p)
        self.core: Arbiter | None = None
        self.last_stamp = 0
        self.reason = ""
        self.publisher = self.create_publisher(MotionCommand, COMMAND, q_cmd(NOMINAL_RATE_HZ[COMMAND]))
        try:
            snap = snapshot(p)
            limits = settings.envelopes(snap, eligibility.evaluate(snap, p["data_source"]).limits)
            v = settings.values(snap, {**settings.TIMING, **settings.MOTION})
            self.core = Arbiter(ArbiterConfiguration(v["command_freshness"], v["validity"], v["node_status_age"], limits,
                                                     v["wheel_separation"], p["host_id"]))
            self.node_status.configuration(snap["configuration_sha256"], snap["motion_relevant_sha256"])
        except ConfigurationInvalid as exc:
            self.reason = f"FLT-CFG: {exc}"
            self.get_logger().error(f"configuration invalid, only zero is published: {exc}")
        polled = Polled()
        self.inputs = [(self.create_subscription(kind, topic, lambda m: None, qos, callback_group=polled), kind, use) for kind, topic, qos, use in (
            (ManualCommand, MANUAL, q_cmd(NOMINAL_RATE_HZ[MANUAL]), self._manual), (Twist, NAVIGATION, Q_CMD_UNTIMED, self._navigation))]
        self.create_subscription(MotionAuthorization, LEASE, self._lease, q_cmd(NOMINAL_RATE_HZ[LEASE]))
        self.create_subscription(NavigationCommandContext, CONTEXT, self._navigation_context, CONTEXT_READER)
        self.create_timer(1.0 / NOMINAL_RATE_HZ[COMMAND], self._cycle)
        self.create_timer(0.1, self._graph)

    # -------------------------------------------------------------------------------- inputs
    def _lease(self, m: MotionAuthorization) -> None:
        if self.core is not None and self.core.on_lease(lease_of(m), *clocks()):
            self._cycle()

    def _navigation_context(self, m: NavigationCommandContext) -> None:
        if self.core is not None and self.core.on_context(m, time.monotonic()):
            self._cycle()

    def _manual(self, m: ManualCommand, published_ns: int) -> None:
        self.core.on_manual(m, published_ns, *clocks())

    def _navigation(self, m: Twist, published_ns: int) -> None:
        self.core.on_navigation(m.linear.x, m.angular.z, published_ns, *clocks())

    def _take(self) -> None:
        for sub, kind, use in self.inputs:
            with sub.handle:
                while (got := sub.handle.take_message(kind, False)) is not None:
                    use(got[0], got[1]["source_timestamp"])

    def _graph(self) -> None:
        if self.core is not None:
            self.core.gate.set_publishers(self.count_publishers(COMMAND), self.count_publishers(LEASE))

    # -------------------------------------------------------------------------------- output
    def _cycle(self) -> None:
        if self.core is None:
            self._publish(Output(reason=self.reason))
            return
        self._take()
        self._publish(self.core.cycle(*clocks()))

    def _publish(self, o: Output) -> None:
        m = MotionCommand()
        self.last_stamp = max(self.get_clock().now().nanoseconds, self.last_stamp + 1)
        m.header.stamp, m.header.frame_id = Time(nanoseconds=self.last_stamp).to_msg(), "base_link"
        m.linear_velocity, m.angular_velocity = o.v, o.w
        m.lease_present = o.lease is not None
        if o.lease is not None:
            m.source.value, m.lease_epoch, m.lease_sequence = o.lease.source, o.lease.epoch, o.lease.sequence
        m.envelope_applied, m.scaled = envelope_message(o.envelope), o.scaled
        m.input_present, m.input_age = o.input is not None, o.input_age
        if o.input is not None:
            m.input_stamp = Time(nanoseconds=o.input.origin_ns).to_msg()
        self.publisher.publish(m)
        fault = self.core is None
        self.node_status.update(NodeStatus.STATE_FAULT if fault else NodeStatus.STATE_READY, [o.reason] if o.reason else [])

    def finish(self) -> None:
        self._publish(Output(reason="arbiter shutdown"))


def main(argv: list[str] | None = None) -> int:
    return run(MotionArbiter, argv)


if __name__ == "__main__":
    sys.exit(main())
