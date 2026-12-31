"""battery_monitor (SW §15; IG-018 to IG-025): the only publisher of IF-ROS-15 /battery_state and IF-ROS-16 /power/status.

Runs on the Jetson beside the Sensor Nano driver. IF-ROS-11 is its only source of a voltage. IF-ROS-16 is published from the start,
at 5 Hz and at once on a change; IF-ROS-15 only after the first valid record, and with NaN and `present` false whenever the state
is not VALID. The time stamp of both is the original measurement time, however often they are repeated (OD-INC5-01).

A change is handed to the writer of the history file and published in the same call, and no publication waits for the file: the supervisor latches a critical
battery on its own record. The history counts as established only while the file is marked as in use and has followed every change (power_history).
"""

from __future__ import annotations

import math
import os
import sys
import time

from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import BatteryState

from billiebot_base.driver_config import ConfigurationInvalid, override_expiry
from billiebot_common.qos import Q_LATCHED, Q_STATE
from billiebot_interfaces.msg import BatteryRaw, NodeStatus, PowerStatus, SensorNanoStatus

from . import battery_core as core
from .evidence import ReceiptClock
from .node_common import PARAMETERS, parameters, run, snapshot, status_publisher
from .power_history import HistoryStore, Recorder

PERIOD, TICK = 0.2, 0.05                             # [s] nominal rate of both topics; evaluation
CONSTANTS = {"battery_divider_ratio": "ratio", "adc_reference_voltage": "reference"}


class BatteryMonitor(Node):
    def __init__(self) -> None:
        super().__init__("battery_monitor")
        p = parameters(self, PARAMETERS + ("state_dir",))
        self.node_status = status_publisher(self, p)
        self.status_publisher = self.create_publisher(PowerStatus, "/power/status", Q_LATCHED)
        self.battery: core.Battery | None = None
        self.recorder: Recorder | None = None
        self.invalid, self.storage, self._expires, self._expired = "", "", None, False
        self._sequence, self._key, self._due, self._told = 0, None, 0.0, None
        try:
            snap = snapshot(p)
            settings = core.settings(snap)
            for name, attribute in CONSTANTS.items():        # the overlay of the same resolution: a different value is a wiring error
                given = self.declare_parameter(name, math.nan).value
                if given != getattr(settings, attribute):
                    raise ConfigurationInvalid(f"parameter {name} = {given} is not the value of the verified snapshot")
            store = HistoryStore(p["state_dir"])
            history = store.load()
            self._expires = override_expiry(snap["host"]) if settings.basis == core.OVERRIDE else None
            self.battery = core.Battery(settings, history, time.monotonic())
            self.recorder = Recorder(store, history)
            self.node_status.configuration(snap["configuration_sha256"], snap["motion_relevant_sha256"])
        except (ConfigurationInvalid, ValueError, OSError) as exc:
            self.invalid = f"FLT-CFG: {exc}"
            self.get_logger().error(f"no battery state until a restart: {exc}")
        self.receipts = ReceiptClock(time.monotonic(), TICK)
        if self.battery is not None:
            self.state_publisher = self.create_publisher(BatteryState, "/battery_state", Q_STATE)
            self.create_subscription(BatteryRaw, "/sensor_nano/battery_raw", self._raw, Q_STATE)
            self.create_subscription(SensorNanoStatus, "/sensor_nano/status", self._link, Q_LATCHED)
        self.create_timer(TICK, self._tick)
        self._publish()

    # ------------------------------------------------------------------------------------- input
    def _raw(self, m: BatteryRaw) -> None:
        now = time.monotonic()
        stamp = m.header.stamp.sec * 1_000_000_000 + m.header.stamp.nanosec
        latency = (self.get_clock().now().nanoseconds - stamp) * 1e-9
        self.battery.on_record(core.Record(m.adc_mean, m.instance_id, m.stream_generation, m.device_sequence, stamp, m.crc_valid, m.stamp_degraded,
                                           m.device_time_us),
                               now, latency, now - self.receipts.receipt(now))
        self._publish()

    def _link(self, m: SensorNanoStatus) -> None:
        now = time.monotonic()
        self.battery.on_link(m.instance_id, m.status_sequence, m.link_state, m.stream_generation, now, now - self.receipts.receipt(now))
        self._publish()

    def _tick(self) -> None:
        if self.receipts.tick(time.monotonic()):
            self.get_logger().warning("the battery monitor was held up; waiting messages are dated to the beginning of the gap")
        if self._expires is not None and time.time() >= self._expires:
            self._expired = True                             # for good, as in the supervisor (V2-CFG-012)
        self._publish()

    # ------------------------------------------------------------------------------------ output
    def _publish(self) -> None:
        now = time.monotonic()
        if self.battery is None:
            if now >= self._due:
                self._due = now + PERIOD
                self.status_publisher.publish(self._message(None, [self.invalid]))
                self.node_status.update(NodeStatus.STATE_FAULT, [self.invalid])
            return
        s = self.battery.status(now)
        self.recorder.update()                               # returns at once: a thread of its own writes
        self.storage = self.recorder.problem
        key = (*s.key(), self._expired, self.storage)
        if key == self._key and now < self._due:
            return
        self._due = now + PERIOD if key != self._key or now - self._due > PERIOD else self._due + PERIOD
        self._key = key
        reasons = list(s.reasons) + (["the temporary override has expired: restart with a new resolution"] if self._expired else [])
        m = self._message(s, reasons + ([self.storage] if self.storage else []))
        self.status_publisher.publish(m)
        if s.record is not None:
            self._publish_state(s, m.header.stamp)
        self._report(s, reasons)
        if self.recorder.failing:
            self.get_logger().error(self.storage, throttle_duration_sec=5.0)

    def _message(self, s: core.Status | None, reasons: list[str]) -> PowerStatus:
        self._sequence += 1
        m = PowerStatus(instance_id=self.node_status.instance_id, status_sequence=self._sequence, reasons=[r for r in reasons if r])
        m.status_stamp = self.get_clock().now().to_msg()
        m.filtered_voltage = m.voltage_uncertainty = m.measurement_age = math.nan
        if s is None:
            return m
        c, h = self.battery.settings, self.battery.history
        m.validity, m.policy_state = s.validity, s.policy
        m.calibration_basis = core.NOMINAL if self._expired else c.basis
        m.calibrated = c.calibrated and not self._expired
        m.policy_established, m.history_established = s.policy_established, h.established and not self.storage
        m.warning_latched, m.critical_latched, m.critical_event = s.warning, s.critical, h.event
        m.filtered_voltage, m.measurement_age, m.validity_losses = s.filtered, s.age, s.losses
        if s.validity == core.VALID:
            m.voltage_uncertainty = c.uncertainty
        if s.record is not None:
            m.measurement_known = True
            m.header.stamp = Time(nanoseconds=s.record.stamp_ns).to_msg()
            m.measurement_instance, m.measurement_generation, m.measurement_sequence = s.record.instance, s.record.generation, s.record.sequence
        return m

    def _publish_state(self, s: core.Status, stamp) -> None:
        """Pack voltage only (V2-PWR-005); every quantity that is not measured is NaN."""
        m = BatteryState(voltage=s.voltage, present=s.validity == core.VALID)
        m.header.stamp = stamp
        m.temperature = m.current = m.charge = m.capacity = m.design_capacity = m.percentage = math.nan
        self.state_publisher.publish(m)

    def _report(self, s: core.Status, reasons: list[str]) -> None:
        ready = s.validity == core.VALID and s.policy in (core.NORMAL, core.WARNING)
        state = NodeStatus.STATE_READY if ready else NodeStatus.STATE_STARTING if s.validity == core.UNKNOWN else NodeStatus.STATE_DEGRADED
        n = self.battery.counters
        counts = f"records: {n.accepted} accepted, {n.repeated} repeated, {n.undated} without a usable date, {n.implausible} implausible, {n.suspicious_steps} odd steps; {n.breaks} breaks of the filter"
        what = (core.VALIDITY_NAMES[s.validity], core.POLICY_NAMES[s.policy], *reasons)
        self.node_status.update(state, [*what, counts], what)
        if (told := what[:2]) != self._told:
            self._told = told
            self.get_logger().info(f"battery {what[0]}, policy {what[1]}: {'; '.join(reasons) or 'no remark'}")

    def finish(self) -> None:
        self._due = 0.0
        self._publish()
        if self.recorder is not None and (why := self.recorder.close()):
            self.get_logger().error(f"{why}; the next battery monitor will not trust it")


def main(argv: list[str] | None = None) -> int:
    return run(BatteryMonitor, argv)


if __name__ == "__main__":
    sys.exit(main())
