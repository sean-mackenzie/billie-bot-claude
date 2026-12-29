"""motor_nano_driver (SW §13; IG-001 to IG-010; V2-MOB-001 to -013, -016, -018; V2-SAF-005).

The only owner of the Motor Nano. It executes /motion/cmd_authorized (IF-ROS-03) under the lease of
/safety/motion_authorization (IF-ROS-04) and nothing else: it subscribes to no other topic, offers no
service, publishes no transform and has no parameter that relaxes a check. Publishes IF-ROS-05
/base/status and IF-ROS-07 /joint_states, IF-ROS-06 /odom for accepted samples only, and IF-ROS-23.

One thread owns the serial port and runs MotorDriver.cycle() at 30 Hz; the executor receives messages
into the AuthorizationGate, which stamps them on the monotonic clock at reception, and publishes the
reports. A slow or stopped executor therefore cannot keep an old command alive.

An invalid configuration keeps the node up, FAULT, with the port closed. A valid configuration without
an accepted sign record or qualification runs inhibited and says why (driver_config.motion_blocks).
"""

from __future__ import annotations

import json
import math
import os
import signal
import sys
import threading
import time
from collections import deque

import rclpy
from geometry_msgs.msg import Quaternion
from nav_msgs.msg import Odometry
from rcl_interfaces.msg import ParameterDescriptor
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState

from billiebot_common.qos import NOMINAL_RATE_HZ, Q_STATE, q_cmd
from billiebot_interfaces.msg import BaseStatus, MotionAuthorization, MotionCommand, NodeStatus

from . import motor_driver_core as core
from .authorization import AuthorizationGate, Command, Envelope, Lease
from .diagnostics import DiagnosticWriter
from .driver_config import (FLT_CFG, FRAME_FIELDS, MOTOR_PARAMETERS, ConfigurationInvalid, frame_names,
                            load_motor_configuration)
from .node_support import IDENTITY_PARAMETERS, NodeStatusPublisher, monotonic_to_ros
from .serial_port import Endpoint
from .motor_protocol import BAUD

COMMAND_TOPIC, LEASE_TOPIC = "/motion/cmd_authorized", "/safety/motion_authorization"
UNOBSERVED = 1e6                                  # variance of axes a differential drive does not measure


def envelope_of(m) -> Envelope:
    return Envelope(m.envelope_id, m.max_linear_velocity, m.max_angular_velocity, m.max_wheel_speed,
                    m.max_linear_acceleration, m.max_angular_acceleration)


def lease_of(m: MotionAuthorization) -> Lease:
    return Lease(m.epoch, m.sequence, m.source.value, m.validity_duration, envelope_of(m.envelope), m.session_id, m.mission_id,
                 m.interruption)


def command_of(m: MotionCommand) -> Command:
    return Command(m.linear_velocity, m.angular_velocity, m.source.value, m.lease_present, m.lease_epoch,
                   m.lease_sequence, envelope_of(m.envelope_applied), m.input_present, m.input_age,
                   Time.from_msg(m.header.stamp).nanoseconds)


class MotorNanoDriver(Node):
    def __init__(self) -> None:
        super().__init__("motor_nano_driver")
        dynamic = ParameterDescriptor(dynamic_typing=True)
        text = {p: self.declare_parameter(p, "").value for p in IDENTITY_PARAMETERS}
        names = {p: self.declare_parameter(p, "").value for p in FRAME_FIELDS}
        overlay = {p: v for p in MOTOR_PARAMETERS if (v := self.declare_parameter(p, None, dynamic).value) is not None}
        self.node_status = NodeStatusPublisher(self, text["data_source"], text["host_id"])
        self._sequence = 0
        self.base_status = self.create_publisher(BaseStatus, "/base/status", Q_STATE)
        self.driver: core.MotorDriver | None = None
        self.invalid = ""
        try:
            self.frames = frame_names(names)
            self.cfg = load_motor_configuration(text["effective_dir"], text["configuration_identity"],
                                                text["snapshot_identity"], text["data_source"], overlay, os.environ)
        except ConfigurationInvalid as exc:
            self.invalid = f"{FLT_CFG}: {exc}"
            self.get_logger().error(f"configuration invalid, the serial port is not opened: {exc}")
            self.create_timer(1.0, self._publish_invalid)
            self._publish_invalid()
            return
        self.node_status.configuration(self.cfg.identity.configuration, self.cfg.identity.motion)
        self.odom = self.create_publisher(Odometry, "/odom", Q_STATE)
        self.joints = self.create_publisher(JointState, "/joint_states", Q_STATE)
        self.gate = AuthorizationGate(self.cfg.freshness, self.cfg.lease_validity, self.cfg.motion_blocks)
        self.create_subscription(MotionCommand, COMMAND_TOPIC,
                                 lambda m: self.gate.on_command(command_of(m), time.monotonic()), q_cmd(NOMINAL_RATE_HZ[COMMAND_TOPIC]))
        self.create_subscription(MotionAuthorization, LEASE_TOPIC,
                                 lambda m: self.gate.on_lease(lease_of(m), time.monotonic()), q_cmd(NOMINAL_RATE_HZ[LEASE_TOPIC]))
        self.create_timer(0.1, self._check_publishers)
        endpoint = Endpoint("motor_nano", text["data_source"], text["port"], text["endpoint_dir"], os.environ)
        self.driver = core.MotorDriver(self.cfg, self.gate, lambda: endpoint.open(BAUD))
        self._last_stamp_ns = 0
        self._reports: deque[core.Report] = deque(maxlen=30)
        self._ready = self.create_guard_condition(self._publish_reports)
        self._stop = threading.Event()
        self._thread_error = ""
        self._diagnostics = DiagnosticWriter(self.get_logger().info)
        self._thread = threading.Thread(target=self._serial_loop, name="motor_serial", daemon=True)
        for why in self.cfg.motion_blocks:
            self.get_logger().warning(f"motion inhibited: {why}")
        layers = ", ".join(f"{k}={v}" for k, v in sorted(self.cfg.layers.items()))
        self.get_logger().info(f"configuration {self.cfg.identity.configuration}; layers: {layers}")
        self._thread.start()

    # -------------------------------------------------------------------------- serial thread
    def _serial_loop(self) -> None:
        period = self.driver.settings.cycle_s
        due = time.monotonic()
        try:
            while not self._stop.is_set():
                self._reports.append(report := self.driver.cycle())
                if report.diagnostics:
                    self._diagnostics.offer(report.diagnostics)
                self._ready.trigger()
                due += period
                if (wait := due - time.monotonic()) > 0:
                    self._stop.wait(wait)
                else:
                    due = time.monotonic()           # late: never catch up with a burst of commands
        except Exception as exc:                     # the finally clause still sends the last zero
            self._thread_error = f"internal error in the serial thread: {type(exc).__name__}: {exc}"
            self.get_logger().fatal(self._thread_error)
        finally:
            self._diagnostics.offer(self.driver.close())
            if self._thread_error:
                self._ready.trigger()

    def shutdown(self) -> None:
        if self.driver is not None:
            self.gate.interrupt("the driver process is ending")      # a cycle that is waiting for a reply sends no target after it
            self._stop.set()
            self._thread.join(timeout=2.0)
            self._diagnostics.close()

    # ------------------------------------------------------------------------------- executor
    def _check_publishers(self) -> None:
        """A sample of the graph as discovered so far. The serial thread uses the latest sample; it never queries."""
        self.gate.set_publishers(self.count_publishers(COMMAND_TOPIC), self.count_publishers(LEASE_TOPIC), time.monotonic())

    def _status(self) -> BaseStatus:
        self._sequence += 1
        return BaseStatus(instance_id=self.node_status.instance_id, status_sequence=self._sequence)

    def _publish_invalid(self) -> None:
        m = self._status()
        m.header.stamp = self.get_clock().now().to_msg()
        m.driver_state, m.reasons = BaseStatus.STATE_CLOSED, [self.invalid]
        m.role_verification.reason = "port not opened"
        nan = [math.nan, math.nan]
        m.target_wheel_speed = m.measured_cpf = m.measured_wheel_speed = m.tracking_error = nan
        m.last_ack_age = m.measurement_age = math.nan
        self.base_status.publish(m)
        self.node_status.update(NodeStatus.STATE_FAULT, [self.invalid])

    def _publish_reports(self) -> None:
        while self._reports:
            self._publish(self._reports.popleft())
        if self._thread_error:
            raise RuntimeError(self._thread_error)   # exit: the supervisor sees the node disappear

    def _stamp(self, t: float) -> "Time":
        """Header stamp of a sample; strictly increasing, whatever the clock offset does between two."""
        ns = max(monotonic_to_ros(self, t), self._last_stamp_ns + 1)
        self._last_stamp_ns = ns
        return Time(nanoseconds=ns)

    def _publish(self, r: core.Report) -> None:
        if r.measured_cpf is not None:                               # an accepted sample, also after a fault
            self._status_stamp = self._stamp(r.last_accepted_sample).to_msg()
        if r.odometry is not None:
            self._publish_odometry(r.odometry, self._status_stamp)
        m = self._status()
        # Encoder time of the latest accepted sample, which also identifies it: a repeated stamp is no new measurement.
        # Before the first one there is none (zero stamp).
        m.header.stamp = getattr(self, "_status_stamp", m.header.stamp)
        # The driver's cycle, not the message: a report that never reached this point leaves a gap in the sequence.
        m.status_sequence = r.number
        m.header.frame_id = self.frames.base_frame
        m.driver_state, m.reasons = r.state, list(r.reasons)
        m.role_verification.value, m.role_verification.reason = r.role, r.role_reason
        m.firmware_identity = self.cfg.identity.firmware
        m.firmware_identity_status = (BaseStatus.FIRMWARE_IDENTITY_ESTABLISHED if m.firmware_identity
                                      else BaseStatus.FIRMWARE_IDENTITY_NOT_ESTABLISHED)
        m.motor_power = BaseStatus.MOTOR_POWER_NOT_SENSED
        m.lease_valid, m.lease_epoch, m.lease_sequence = r.decision.lease_valid, r.decision.lease_epoch, r.decision.lease_sequence
        m.command_accepted = r.state == core.ACTIVE and r.decision.permitted
        m.command_sent, m.command_acknowledged = r.command_sent, r.command_acknowledged
        nan = [math.nan, math.nan]
        m.target_cpf = list(r.target.counts) if r.target else [0, 0]
        m.target_wheel_speed = list(r.target.speed) if r.target else nan
        m.below_min_effective = bool(r.target and r.target.below_min_effective)
        m.scaled = r.scaled
        m.measured_valid = r.measured_cpf is not None
        m.measured_cpf = list(r.measured_cpf) if r.measured_cpf else nan
        m.measured_wheel_speed = list(r.measured_speed) if r.measured_speed else nan
        m.tracking_error = list(r.tracking_error) if r.tracking_error else nan
        m.last_ack_age = r.t - r.last_ack if r.last_ack is not None else math.nan
        c = r.counters
        m.reply_timeouts = c.reply_timeouts + c.write_failures
        m.malformed_replies = c.malformed_replies + c.unexpected_replies + c.late_replies + c.ambiguous_replies
        m.rejected_samples, m.resets_detected = r.rejected_samples, r.resets_detected
        m.no_motion, m.tracking_fault, m.uncommanded_motion = list(r.no_motion), list(r.tracking_fault), list(r.uncommanded)
        m.no_motion_suspected, m.motion_while_inhibited = any(r.no_motion), any(r.uncommanded)
        m.no_motion_events, m.tracking_events, m.uncommanded_events = (
            r.events[c] for c in (core.FLT_NO_MOTION, core.FLT_TRACK, core.FLT_UNCOMMANDED))
        m.publisher_conflicts = r.publisher_conflicts
        m.zero_command = r.zero_command
        m.measurement_age = r.t - r.last_accepted_sample if r.last_accepted_sample is not None else math.nan
        m.odometry_discontinuity = r.odometry_discontinuity
        self.base_status.publish(m)
        self._publish_node_status(r)
        for t, text in r.log:                                        # when it was decided; the stamp above is an encoder time
            self.get_logger().info(json.dumps({"monotonic": round(t, 6), "cycle": r.number, "decision": text}))

    def _publish_node_status(self, r: core.Report) -> None:
        if r.state == core.CLOSED:
            state = NodeStatus.STATE_UNAVAILABLE
        elif r.state in (core.BOOT_WAIT, core.VERIFYING):
            state = NodeStatus.STATE_STARTING
        elif r.state in core.FAULTS:
            state = NodeStatus.STATE_FAULT
        elif self.cfg.motion_blocks or any(r.no_motion + r.tracking_fault + r.uncommanded) or r.odometry_discontinuity:
            state = NodeStatus.STATE_DEGRADED
        else:
            state = NodeStatus.STATE_READY           # verified; whether a lease is held is not a health matter
        self.node_status.update(state, r.reasons)

    def _publish_odometry(self, o, stamp) -> None:
        m = Odometry()
        m.header.stamp, m.header.frame_id, m.child_frame_id = stamp, self.frames.odom_frame, self.frames.base_frame
        m.pose.pose.position.x, m.pose.pose.position.y = o.x, o.y
        m.pose.pose.orientation = Quaternion(z=math.sin(o.theta / 2.0), w=math.cos(o.theta / 2.0))
        p, t = [0.0] * 36, [0.0] * 36
        for i, a in enumerate((0, 1, 5)):
            for j, b in enumerate((0, 1, 5)):
                p[6 * a + b] = o.pose_covariance[i][j]
        t[0], t[35] = o.var_v, o.var_w
        for a in (2, 3, 4):
            p[7 * a] = t[7 * a] = UNOBSERVED
        t[7] = o.var_v                               # v_y = 0 is the no-side-slip constraint, as uncertain as v_x
        m.pose.covariance, m.twist.covariance = p, t
        m.twist.twist.linear.x, m.twist.twist.angular.z = o.v, o.w
        self.odom.publish(m)
        j = JointState()
        j.header.stamp = stamp
        j.name = [self.frames.left_joint_name, self.frames.right_joint_name]
        j.position, j.velocity = list(o.joint_position), list(o.joint_velocity)
        self.joints.publish(j)


def _first_interrupt(signum, frame) -> None:
    """SIGINT ends the process once. Ctrl-C on a launch reaches this process twice, from the terminal and from the
    launch; a second KeyboardInterrupt would end the wait for the serial thread before its last zero is written."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


def main(argv: list[str] | None = None) -> int:
    signal.signal(signal.SIGINT, _first_interrupt)   # before rclpy.init, whose own handler calls this one
    rclpy.init(args=argv)
    node = MotorNanoDriver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    except RuntimeError as exc:
        node.get_logger().fatal(str(exc))
        return 1
    finally:
        node.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
