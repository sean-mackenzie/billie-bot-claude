"""sensor_nano_driver (SW §14; IG-013 to IG-017; V2-PWR-001, -006, -010; V2-MOB-007; V2-IF-008).

The only owner of the Sensor Nano. Receive only: the port is opened read-only. Publishes IF-ROS-11
/sensor_nano/battery_raw (raw counts, no voltage), IF-ROS-12 /sensor_nano/status, IF-ROS-13 /imu/data,
IF-ROS-14 /imu/mag, /barometer/pressure, /barometer/temperature (diagnostic), and IF-ROS-23.

/imu/data is published only when an accepted IMU orientation record is in effect (calibration gate
estimation.imu_fusion, VO-25), the device reports bno_ok and the gyroscope is calibrated. The values are
the device's own, in imu_link axes as sensed; the driver applies no rotation.

One thread reads the port, cuts lines and stamps them with the host receipt time into a bounded queue
(the oldest line is dropped and counted when it is full); the executor takes them out and publishes.
The device's report of a failed CRC self-check is recognized before that queue can drop it: the first one
becomes an event, which is never dropped, and ends the use of the device for this process (INC3-F04).
Both executor callbacks process what is queued, in order, before the time is advanced.
When the device node disappears the thread waits for the same bound endpoint and opens it once; a
refused open is not retried until the endpoint has been seen to go away and come back.
"""

from __future__ import annotations

import math
import os
import sys
import threading
import time
from collections import deque

import rclpy
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import FluidPressure, Imu, MagneticField, Temperature

from billiebot_common.qos import Q_LATCHED, Q_SENSOR, Q_STATE
from billiebot_interfaces.msg import BatteryRaw, NodeStatus, SensorNanoStatus, SensorRecordStatus

from . import sensor_stream as st
from .driver_config import FLT_CFG, ConfigurationInvalid, snapshot_identity, verified_snapshot
from .node_support import IDENTITY_PARAMETERS, STATUS_PERIOD_S, NodeStatusPublisher, monotonic_to_ros
from .sensor_protocol import SerialLineAssembler, is_self_check_failure
from .serial_port import Endpoint, PortError, PortLost

BAUD = 115200
IMU_GATE = "estimation.imu_fusion"
GYRO_CALIBRATED = 3                               # BNO055 gyroscope calibration status: fully calibrated
# P-IMU-01, provisional bench values: diagonal variances of orientation, angular rate, acceleration.
ORIENTATION_COV, RATE_COV, ACCEL_COV = (0.01, 0.01, 0.05), (0.005,) * 3, (0.1,) * 3
IMU_FRAME, BARO_FRAME = "imu_link", "imu_link"
QUEUE_LINES = 256                                 # about 3.7 s of records at the nominal rates

LINE_KINDS = ("line", "overlong")                 # queue entries the capacity limits; the others are rare events


def diagonal(v) -> list[float]:
    return [v[0], 0.0, 0.0, 0.0, v[1], 0.0, 0.0, 0.0, v[2]]


class LineReader:
    """The reader thread: port lifetime, line assembly, receipt times, bounded queue."""

    def __init__(self, endpoint: Endpoint, notify, capacity: int = QUEUE_LINES, clock=time.monotonic):
        self.endpoint, self.notify, self.capacity, self.clock = endpoint, notify, capacity, clock
        self._lock = threading.Lock()
        self._items: deque = deque()              # ("line", text, t) | (event, detail, t)
        self._queued_lines = 0
        self._overflowed = 0
        self._self_check_failed = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="sensor_serial", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)

    def put(self, kind: str, detail, t: float) -> None:
        with self._lock:
            if kind == "line" and is_self_check_failure(detail):
                if self._self_check_failed:          # terminal already: repetitions add nothing
                    return
                self._self_check_failed = True
                kind, detail = "self_check_failed", None
            if kind in LINE_KINDS:
                if self._queued_lines >= self.capacity:
                    # Drop the oldest line, never a port event or the self-check failure.
                    del self._items[next(i for i, item in enumerate(self._items) if item[0] in LINE_KINDS)]
                    self._queued_lines -= 1
                    self._overflowed += 1
                self._queued_lines += 1
            self._items.append((kind, detail, t))
        self.notify()

    def take(self) -> list:
        with self._lock:
            items, self._items, self._queued_lines = list(self._items), deque(), 0
            if self._overflowed:
                items.insert(0, ("overflow", self._overflowed, self.clock()))
                self._overflowed = 0
        return items

    def _run(self) -> None:
        port, reopen_allowed, told = None, True, ""
        while not self._stop.is_set():
            if port is None:
                if (why := self.endpoint.problem()):
                    if self.endpoint.refusal:
                        self.put("refused", why, self.clock())
                        return                       # no authority to open anything: nothing to wait for
                    if why != told:
                        self.put("absent", why, self.clock())
                        told = why
                    reopen_allowed = True
                    self._stop.wait(0.2)
                    continue
                if not reopen_allowed:
                    self._stop.wait(0.2)
                    continue
                reopen_allowed = False
                try:
                    port = self.endpoint.open(BAUD, read_only=True)
                except PortError as exc:
                    self.put("refused", str(exc), self.clock())
                    continue
                assembler, overlong = SerialLineAssembler(), 0
                self.put("opened", None, self.clock())
            try:
                data = port.read(0.1)
            except PortLost as exc:
                port.close()
                port = None
                self.put("lost", str(exc), self.clock())
                continue
            now = self.clock()
            for line in assembler.feed(data) if data else ():
                self.put("line", line, now)
            if assembler.overlong_discards != overlong:
                self.put("overlong", assembler.overlong_discards - overlong, now)
                overlong = assembler.overlong_discards
        if port is not None:
            port.close()


def process_queue(driver) -> None:
    """Everything the reader has queued, in order, into the stream; measurements are published as they come out."""
    s = driver.stream
    for kind, detail, t in driver.reader.take():
        if kind == "line":
            m = s.on_line(detail, t, time.monotonic())
            if m is not None:
                driver._publish_measurement(m)
        elif kind == "self_check_failed":
            s.self_check_failed(t)
        elif kind == "opened":
            s.opened(t)
        elif kind == "lost":
            s.port_lost(t, f"the device disappeared ({detail}); waiting for the same endpoint")
        elif kind == "absent":
            if s.state == st.CLOSED:                 # when LOST, the loss stays the reason
                s.not_opened(f"endpoint refused: {detail}; waiting for it")
        elif kind == "refused":
            s.not_opened(detail)
            driver.get_logger().error(f"port not opened: {detail}")
        elif kind == "overlong":
            s.note_overlong(detail, t)
        elif kind == "overflow":
            s.note_overflow(detail, t)


class SensorNanoDriver(Node):
    def __init__(self) -> None:
        super().__init__("sensor_nano_driver")
        text = {p: self.declare_parameter(p, "").value for p in IDENTITY_PARAMETERS}
        self.node_status = NodeStatusPublisher(self, text["data_source"], text["host_id"])
        self.status = self.create_publisher(SensorNanoStatus, "/sensor_nano/status", Q_LATCHED)
        self.stream = st.SensorStream()
        self.reader: LineReader | None = None
        self._status_key, self._status_t, self._status_sequence = None, -math.inf, 0
        self.invalid, self.imu_withheld = "", ""
        try:
            snap = verified_snapshot(text["effective_dir"], text["configuration_identity"], text["snapshot_identity"],
                                     text["data_source"], os.environ)
        except ConfigurationInvalid as exc:
            self.invalid = f"{FLT_CFG}: {exc}"
            self.stream.not_opened(self.invalid)
            self.get_logger().error(f"configuration invalid, the serial port is not opened: {exc}")
        else:
            ident = snapshot_identity(snap, text["snapshot_identity"], "sensor_nano", text["data_source"])
            self.node_status.configuration(ident.configuration, ident.motion)
            gate = (snap["status"].get("calibration_gates") or {}).get(IMU_GATE) or {}
            if gate.get("satisfied") is not True:
                self.imu_withheld = "/imu/data is not published: no accepted IMU orientation record (VO-25)"
                self.get_logger().info(self.imu_withheld)
            self.battery = self.create_publisher(BatteryRaw, "/sensor_nano/battery_raw", Q_STATE)
            self.imu = self.create_publisher(Imu, "/imu/data", Q_SENSOR)
            self.mag = self.create_publisher(MagneticField, "/imu/mag", Q_SENSOR)
            self.pressure = self.create_publisher(FluidPressure, "/barometer/pressure", Q_SENSOR)
            self.temperature = self.create_publisher(Temperature, "/barometer/temperature", Q_SENSOR)
            self._ready = self.create_guard_condition(self._drain)
            endpoint = Endpoint("sensor_nano", text["data_source"], text["port"], text["endpoint_dir"], os.environ)
            self.reader = LineReader(endpoint, self._ready.trigger)
        self.create_timer(0.1, self._tick)
        self._tick()
        if self.reader is not None:
            self.reader.start()

    def shutdown(self) -> None:
        if self.reader is not None:
            self.reader.stop()

    # -------------------------------------------------------------------------------- stream
    def _drain(self) -> None:
        process_queue(self)
        self._publish_status()

    def _tick(self) -> None:
        now = time.monotonic()                       # taken first: time never overtakes a line that is queued
        if self.reader is not None:
            process_queue(self)
        self.stream.tick(now)
        self._publish_status()

    # --------------------------------------------------------------------------- measurements
    def _publish_measurement(self, m: st.Measurement) -> None:
        r = m.record
        stamp = Time(nanoseconds=monotonic_to_ros(self, m.stamp)).to_msg()
        if m.type == "B":
            out = BatteryRaw(adc_mean=r.adc_mean, device_sequence=r.seq, device_time_us=r.t_us,
                             stamp_source=BatteryRaw.STAMP_SOURCE_HOST_RECEIPT, stamp_degraded=m.stamp_degraded, crc_valid=True,
                             instance_id=self.node_status.instance_id, stream_generation=self.stream.generation)
            out.header.stamp = stamp
            self.battery.publish(out)
        elif m.type == "I":
            if self.imu_withheld or not self.stream.bno_ok(m.receipt) or r.cal_gyr < GYRO_CALIBRATED:
                return
            out = Imu()
            out.header.stamp, out.header.frame_id = stamp, IMU_FRAME
            n = math.sqrt(sum(q * q for q in r.quaternion))
            o, w, a = out.orientation, out.angular_velocity, out.linear_acceleration
            o.w, o.x, o.y, o.z = (q / n for q in r.quaternion)
            w.x, w.y, w.z = r.angular_velocity
            a.x, a.y, a.z = r.linear_acceleration
            out.orientation_covariance, out.angular_velocity_covariance = diagonal(ORIENTATION_COV), diagonal(RATE_COV)
            out.linear_acceleration_covariance = diagonal(ACCEL_COV)
            self.imu.publish(out)
        elif m.type == "M":
            out = MagneticField()                    # covariance zero: unknown (sensor_msgs convention)
            out.header.stamp, out.header.frame_id = stamp, IMU_FRAME
            f = out.magnetic_field
            f.x, f.y, f.z = (v * 1e-6 for v in r.magnetic_field)
            self.mag.publish(out)
        elif m.type == "P":
            p, t = FluidPressure(fluid_pressure=r.pressure_pa), Temperature(temperature=r.temperature_c)
            p.header.stamp = t.header.stamp = stamp
            p.header.frame_id = t.header.frame_id = BARO_FRAME
            self.pressure.publish(p)
            self.temperature.publish(t)

    # -------------------------------------------------------------------------------- status
    def _publish_status(self) -> None:
        s, now = self.stream, time.monotonic()
        degraded = s.degradations(now)
        if self.invalid or s.state in (st.FAULT, st.FAULT_ROLE):
            state = NodeStatus.STATE_FAULT
        elif s.state in (st.CLOSED, st.LOST):
            state = NodeStatus.STATE_UNAVAILABLE
        elif s.state in (st.SETTLING, st.VERIFYING):
            state = NodeStatus.STATE_STARTING
        else:
            state = NodeStatus.STATE_DEGRADED if degraded else NodeStatus.STATE_READY
        reasons = ([s.reason] if s.reason else []) + degraded + ([self.imu_withheld] if self.imu_withheld else [])
        # The reasons hold running numbers: a change is one of the state, of what is degraded, or of a stream.
        streams = s.health(now)
        key = (s.state, s.reason, len(degraded), s.resets, s.generation, tuple(h.fresh for h in streams))
        self.node_status.update(state, reasons, key)
        if key == self._status_key and now - self._status_t < STATUS_PERIOD_S:
            return
        self._status_key, self._status_t = key, now
        self._status_sequence += 1
        m = SensorNanoStatus(instance_id=self.node_status.instance_id, status_sequence=self._status_sequence, stream_generation=s.generation)
        m.header.stamp = self.get_clock().now().to_msg()
        m.link_state, m.reasons = s.state, reasons
        m.role_verification.value, m.role_verification.reason = s.role, s.role_reason
        m.streams = [SensorRecordStatus(record_type=h.type, fresh=h.fresh, rate=h.rate, age=h.age, records_accepted=h.accepted)
                     for h in streams]
        m.crc_errors, m.format_errors, m.overlong_lines = s.stats.crc_errors, s.stats.malformed_errors, s.overlong
        m.sequence_gaps, m.queue_overflows, m.reset_count = s.stats.sequence_gaps, s.overflows, s.resets
        m.self_check_age = math.nan
        if s.self_check is not None:
            c, t = s.self_check
            m.self_check_valid, m.self_check_age = True, now - t
            m.bno_ok, m.bmp_ok, m.fusion_mode = bool(c.bno_ok), bool(c.bmp_ok), c.fusion_mode
            m.i2c_errors, m.imu_read_errors, m.bmp_errors = c.i2c_errors, c.imu_read_errors, c.bmp_errors
            m.imu_reinits, m.imu_records_dropped = c.reinits, c.imu_records_dropped
        self.status.publish(m)


def main(argv: list[str] | None = None) -> int:
    rclpy.init(args=argv)
    node = SensorNanoDriver()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
