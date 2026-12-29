"""E2: the installed sensor_nano_driver against the Sensor Nano simulator on a PTY (#43).

Sensor values are the simulator's synthetic sources; the expected numbers are computed here from the raw
register values given to the simulator, not from the production decoder. What the driver detects (framing, sequence,
range, freshness, resets) is kept apart from what only a battery policy could judge (a frozen or drifting
count: INC-5). No voltage exists anywhere in these tests.
"""

from __future__ import annotations

import json
import math
import os
import re
import signal
import time

import pytest
import yaml
from sensor_msgs.msg import FluidPressure, Imu, MagneticField, Temperature

from billiebot_common.qos import Q_LATCHED, Q_SENSOR, Q_STATE
from billiebot_interfaces.msg import BatteryRaw, DataSource, NodeStatus, SensorNanoStatus
from billiebot_tests.e2_harness.drivers import HostFaults, Station, events, qualified_inputs, repository_inputs, start_driver, wrong_baud
from billiebot_tests.e2_harness.simulators import start_simulator

NO_IDENTITY = "the driver under test publishes no host runtime identity (IF-ROS-26 is host_monitor's)"
SETTLE, LATENCY = 3.0, 0.15
STATE = {getattr(SensorNanoStatus, n): n[5:] for n in dir(SensorNanoStatus) if n.startswith("LINK_")}
S = SensorNanoStatus


class Sensor:
    def __init__(self, procs, run_dir, domain, evidence, inputs=None, *, name="sensor", faults=(), config=None, env=None):
        self.name, self.run_dir, self.procs, self.evidence, self.domain = name, run_dir, procs, evidence, domain
        self.scenario = run_dir / f"{name}-scenario.yaml"
        self.scenario.write_text(yaml.safe_dump({"scenario_id": f"sn-{name}", "device": "sensor_nano", "synthetic": True, "seed": 5,
                                                 "config": {"boot_silent_ms": 500, **(config or {})}, "faults": list(faults)}))
        self.sim = start_simulator(procs, f"{name}-sim", scenario=self.scenario)
        self.t_sim = time.time()                             # about the simulation's time zero (exactly: summary.json)
        evidence.scenario(self.sim)
        self.station = st = Station(domain)
        self.status = st.subscribe(S, "/sensor_nano/status", Q_LATCHED)
        self.node = st.subscribe(NodeStatus, "/system/node_status", Q_LATCHED)
        self.battery = st.subscribe(BatteryRaw, "/sensor_nano/battery_raw", Q_STATE)
        self.imu = st.subscribe(Imu, "/imu/data", Q_SENSOR)
        self.mag = st.subscribe(MagneticField, "/imu/mag", Q_SENSOR)
        self.pressure = st.subscribe(FluidPressure, "/barometer/pressure", Q_SENSOR)
        self.temperature = st.subscribe(Temperature, "/barometer/temperature", Q_SENSOR)
        self.driver = start_driver(procs, f"{name}-driver", "sensor_nano_driver", self.sim.path, self.sim.run_dir,
                                   inputs or repository_inputs(), env={"ROS_DOMAIN_ID": str(domain), **(env or {})})

    @property
    def measurements(self):
        return [self.battery, self.imu, self.mag, self.pressure, self.temperature]

    def until(self, state, timeout_s=30.0, after=0.0):
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            for t, m in list(self.status):
                if t >= after and m.link_state == state:
                    return t, m
            if not self.driver.process.alive():
                raise AssertionError(self.driver.process.output()[-3000:])
            time.sleep(0.01)
        raise AssertionError(f"{STATE[state]} not reached; saw {[STATE[m.link_state] for _, m in self.status]}")

    def states(self, after=0.0):
        out = []
        for t, m in self.status:
            if t >= after and (not out or out[-1] != STATE[m.link_state]):
                out.append(STATE[m.link_state])
        return out

    def stream(self, record, m=None):
        m = m or self.status[-1][1]
        return next(r for r in m.streams if r.record_type == record)

    def finish(self, *, sim_alive=True):
        identity = self.driver.identity()
        self.driver.stop()
        if sim_alive:
            self.sim.stop()
        self.station.close()
        self.evidence.set(configuration_identity=identity["configuration_sha256"])
        (self.run_dir / f"{self.name}-station.json").write_text(json.dumps(
            {"status": [[t, STATE[m.link_state], list(m.reasons), m.crc_errors, m.format_errors, m.sequence_gaps, m.reset_count,
                         {r.record_type: [r.fresh, r.rate, r.records_accepted] for r in m.streams}] for t, m in self.status],
             "battery": [[t, m.adc_mean, m.device_sequence, m.device_time_us, m.stamp_degraded] for t, m in self.battery]}))
        if sim_alive:                                        # receive only: not one byte was sent to the device
            assert not events(self.sim, "RX_IGNORED", "RX_DISCARDED")
        return identity


@pytest.fixture
def sensor(procs, run_dir, domain, evidence):
    made = []
    evidence.no_identity(NO_IDENTITY)

    def make(inputs=None, **kw):
        s = Sensor(procs, run_dir, domain, evidence, inputs, **kw)
        made.append(s)
        return s
    yield make
    for s in made:
        try:
            s.station.close()
        except Exception:
            pass


def rate(got):
    return (len(got) - 1) / (got[-1][0] - got[0][0])


def stamp(m):
    return m.header.stamp.sec + m.header.stamp.nanosec * 1e-9


# --------------------------------------------------------------------------------- nominal stream
def test_nominal_stream_topics_rates_units_and_stamps(sensor, evidence):
    s = sensor(config={"sources": {"adc_count": 712}})
    t_open_status, _ = s.until(S.LINK_SETTLING)
    t0, _ = s.until(S.LINK_STREAMING)
    time.sleep(6.5)
    assert s.states()[-3:] == ["SETTLING", "VERIFYING", "STREAMING"]
    m = s.status[-1][1]
    assert m.role_verification.value == m.role_verification.VERIFIED and m.self_check_valid and m.bno_ok and m.bmp_ok
    assert m.fusion_mode == 12 and m.crc_errors == m.format_errors == m.sequence_gaps == m.queue_overflows == m.overlong_lines == 0
    assert {r.record_type: r.fresh for r in m.streams} == {x: True for x in "IMBPS"}
    for record, hz in (("I", 50.0), ("M", 10.0), ("B", 5.0), ("P", 2.0), ("S", 1.0)):
        assert s.stream(record).rate == pytest.approx(hz, rel=0.10), record
    # Units: 712 counts as counts; 1/16 uT registers to tesla; Pa; degC.
    assert {b.adc_mean for _, b in s.battery} == {712.0} and rate(s.battery) == pytest.approx(5.0, rel=0.10)
    f = s.mag[-1][1].magnetic_field
    assert (f.x, f.y, f.z) == pytest.approx((320 / 16 * 1e-6, 80 / 16 * 1e-6, -640 / 16 * 1e-6), abs=1e-12)
    assert s.pressure[-1][1].fluid_pressure == 101325.0 and s.temperature[-1][1].temperature == 22.5
    assert s.mag[-1][1].header.frame_id == s.pressure[-1][1].header.frame_id == "imu_link"
    # Battery record: sequence and device time of the device; stamp half the averaging window before receipt.
    b = [x for _, x in s.battery]
    assert all(p.device_sequence < q.device_sequence and p.device_time_us < q.device_time_us for p, q in zip(b, b[1:]))
    assert all(x.crc_valid and x.stamp_source == BatteryRaw.STAMP_SOURCE_HOST_RECEIPT for x in b)
    lead = sorted(t - stamp(x) for t, x in s.battery)
    assert lead[len(lead) // 2] == pytest.approx(0.100, abs=0.030) and sum(x.stamp_degraded for x in b) <= len(b) // 5
    # No accepted IMU orientation: withheld, with the reason. Nothing else on the graph.
    assert not s.imu and any("/imu/data is not published" in r for r in m.reasons)
    n = s.node[-1][1]
    assert (n.node_name, n.data_source.value, n.state) == ("sensor_nano_driver", DataSource.MOCK, NodeStatus.STATE_READY)
    node = s.station.node
    pubs = {t for t, _ in node.get_publisher_names_and_types_by_node("sensor_nano_driver", "/")} - {"/parameter_events", "/rosout"}
    assert pubs == {"/sensor_nano/battery_raw", "/sensor_nano/status", "/imu/data", "/imu/mag", "/barometer/pressure",
                    "/barometer/temperature", "/system/node_status"}
    assert not {t for t, _ in node.get_subscriber_names_and_types_by_node("sensor_nano_driver", "/")} - {"/parameter_events"}
    for topic in ("/sensor_nano/battery_raw", "/sensor_nano/status"):
        assert node.count_publishers(topic) == 1
    assert node.count_publishers("/tf") == node.count_publishers("/battery_state") == 0
    for topic, qos in (("/sensor_nano/battery_raw", Q_STATE), ("/imu/mag", Q_SENSOR), ("/sensor_nano/status", Q_LATCHED)):
        info, = node.get_publishers_info_by_topic(topic)
        assert (info.qos_profile.reliability, info.qos_profile.durability) == (qos.reliability, qos.durability)
    ident = s.finish()
    assert n.configuration_identity == ident["configuration_sha256"]
    connect = events(s.sim, "CONNECT")
    first = min(x[0][0] for x in s.measurements if x)
    assert len(connect) == 1 and first - connect[0][0] >= SETTLE and not wrong_baud(s.sim, 115200)
    evidence.set(first_measurement_after_open_s=round(first - connect[0][0], 3), battery_rate_hz=round(rate(s.battery), 3))


def test_imu_data_with_a_synthetic_orientation_record(sensor, run_dir):
    s = sensor(qualified_inputs(run_dir / "inputs", imu=True))
    s.until(S.LINK_STREAMING)
    time.sleep(2.0)
    assert rate(s.imu) == pytest.approx(50.0, rel=0.10)
    m = s.imu[-1][1]
    q, w, a = m.orientation, m.angular_velocity, m.linear_acceleration
    assert m.header.frame_id == "imu_link" and q.w ** 2 + q.x ** 2 + q.y ** 2 + q.z ** 2 == pytest.approx(1.0, abs=1e-9)
    assert w.z == pytest.approx(math.radians(round(math.degrees(0.1) * 16) / 16), abs=1e-4) and a.z == pytest.approx(9.81, abs=1e-3)
    assert all(c[0] > 0 and c[4] > 0 and c[8] > 0 for c in (m.orientation_covariance, m.angular_velocity_covariance,
                                                            m.linear_acceleration_covariance))
    s.finish()


def test_an_uncalibrated_gyroscope_withholds_imu_data_only(sensor, run_dir):
    s = sensor(qualified_inputs(run_dir / "inputs", imu=True), config={"sources": {"calib": 0xCF}})     # gyroscope status 0
    s.until(S.LINK_STREAMING)
    time.sleep(1.5)
    assert not s.imu and s.battery and s.mag and s.stream("I").fresh
    s.finish()


# --------------------------------------------------------------------------------- stream faults
def test_damaged_lost_and_out_of_range_records(sensor, evidence):
    """CRC errors, transport losses and a CRC-valid battery count above the ADC range, while streaming."""
    at = 300                                                                 # records; about 4.4 s after the boot
    s = sensor(faults=[{"fault": "crc_error", "trigger": {"at_record": at}, "clear": {"count": 5}},
                       {"fault": "sequence_gap", "trigger": {"at_record": at + 60}, "clear": {"count": 4}},
                       {"fault": "adc_out_of_range", "trigger": {"at_record": at + 100}, "clear": {"count": 3},
                        "params": {"value": 1024.0}}])
    s.until(S.LINK_STREAMING)
    time.sleep(6.0)                                                          # the last injection, 4.4 s from here, and one 1 Hz status after it
    m = s.status[-1][1]
    assert m.link_state == S.LINK_STREAMING and m.reset_count == 0
    assert (m.crc_errors, m.format_errors) == (5, 3) and m.sequence_gaps >= 1
    values = {b.adc_mean for _, b in s.battery}
    s.finish()
    assert max(values) <= 1023.0
    lost = {e["detail"]["seq"] for _, e in events(s.sim, "RECORD_LOST_IN_TRANSPORT", "CRC_ERROR_INJECTED", "ADC_OUT_OF_RANGE_INJECTED")}
    assert len(lost) == 12 and not lost & {b.device_sequence for _, b in s.battery}
    evidence.set(rejected_records=8, lost_records=4)


def test_stale_battery_records_under_a_live_stream(sensor, evidence):
    """`B` slows to one in 5 s while I, M, P and S continue: B is stale after 1.0 s, the others are not."""
    s = sensor(faults=[{"fault": "rate_change", "trigger": {"at_us": 7_500_000}, "clear": {"duration_us": 3_000_000},
                        "params": {"record": "B", "period_us": 5_000_000}}])
    s.until(S.LINK_STREAMING)
    t_change = None
    end = time.monotonic() + 12.0
    while time.monotonic() < end and t_change is None:
        t_change = next((t for t, m in s.status if m.link_state == S.LINK_STREAMING and not s.stream("B", m).fresh
                         and s.stream("B", m).records_accepted), None)
        time.sleep(0.02)
    assert t_change is not None
    last_b = [stamp(b) + 0.1 for t, b in s.battery if t < t_change][-1]     # its receipt by the driver: the stamp plus half the averaging window
    assert 1.0 <= t_change - last_b <= 1.0 + 0.1 + LATENCY
    m = next(m for t, m in s.status if t == t_change)
    assert {r.record_type: r.fresh for r in m.streams} == {"I": True, "M": True, "B": False, "P": True, "S": True}
    assert any("B records are stale" in r for r in m.reasons)
    s.until(S.LINK_STREAMING, after=t_change)
    time.sleep(4.0)
    assert s.stream("B").fresh and s.status[-1][1].reset_count == 0
    s.finish()
    evidence.set(stale_after_last_b_s=round(t_change - last_b, 3))


@pytest.mark.parametrize("released_after", [3.05, 3.6])
def test_settling_records_processed_late_are_not_published(sensor, run_dir, evidence, released_after):
    """INC3-F03. The ROS executor starts no callback from the settling time until after its end while the reader thread
    goes on; then the 0.1 s timer and the reader's event are both due. Which of them runs first is the executor's
    choice and is not controlled here (the E1 tests force each order)."""
    host = HostFaults(run_dir, "late")
    s = sensor(env=host.env)
    t_settling, _ = s.until(S.LINK_SETTLING)
    host.stall()
    time.sleep(max(0.0, t_settling + released_after - time.time()))
    t_release = host.release()
    t, m = s.until(S.LINK_STREAMING, 10.0)
    time.sleep(1.0)
    s.finish()
    assert t >= t_release and any(e.get("fault") == "stall" for e in host.log())
    # The receipt time is the message stamp (for B plus half its averaging window).
    receipts = [stamp(x) + (0.1 if got is s.battery else 0.0) for got in s.measurements for _, x in got]
    opened = events(s.sim, "CONNECT")[0][0]
    assert receipts and min(receipts) >= opened + SETTLE - 0.005
    first = next(m for x, m in s.status if x >= t_release and m.link_state in (S.LINK_VERIFYING, S.LINK_STREAMING))
    accepted = sum(r.records_accepted for r in first.streams)                # 68 records/s, from 3.0 s after the open only
    assert accepted <= 68 * (t_release - opened - SETTLE + LATENCY) + 5
    evidence.set(released_after_open_s=round(t_release - opened, 3), first_receipt_after_open_s=round(min(receipts) - opened, 3))


def test_the_self_check_failure_is_not_lost_with_a_full_queue(sensor, run_dir, evidence):
    """INC3-F04. The device reports the failed self-check when it starts and goes on sending; the executor starts no
    callback until more lines than the queue holds have followed. FAULT, nothing is published, and it stays."""
    host = HostFaults(run_dir, "full")
    host.stall()
    s = sensor(env=host.env, faults=[{"fault": "crc_self_check_failure", "trigger": {"at_us": 0}}])
    s.until(S.LINK_CLOSED)                                                   # published before the executor runs
    time.sleep(6.0)
    t_release = host.release()
    t, m = s.until(S.LINK_FAULT, 3.0)
    time.sleep(4.0)
    last = s.status[-1][1]
    assert t >= t_release and s.states(t) == ["FAULT"] and any("self-check failed" in r for r in last.reasons)
    assert s.node[-1][1].state == NodeStatus.STATE_FAULT and last.queue_overflows > 0 and not any(s.measurements)
    s.finish()
    assert events(s.sim, "SELF_CHECK_FAILURE_LINE")
    evidence.set(queue_overflows=last.queue_overflows)


def test_a_device_reset_settles_again(sensor):
    s = sensor(faults=[{"fault": "reset", "trigger": {"at_us": 8_000_000}}])
    s.until(S.LINK_STREAMING)
    t, m = s.until(S.LINK_SETTLING, 10.0, after=s.until(S.LINK_STREAMING)[0])
    s.until(S.LINK_STREAMING, 10.0, after=t)
    time.sleep(1.0)
    assert s.status[-1][1].reset_count == 1
    s.finish()
    reset = events(s.sim, "RESET")[-1][0]
    boot_record = reset + 0.5                                                # the application starts after the silent boot
    gap = [x for got in s.measurements for x, _ in got if reset + LATENCY < x < boot_record + SETTLE]
    assert gap == [], "a measurement was published in the settling time after the reset"


def test_a_reinitialization_pause_is_not_a_loss(sensor):
    """The BNO055 stops; after the firmware's cool-down everything pauses for about 1 s. The link stays up."""
    s = sensor(faults=[{"fault": "reinit_pause", "trigger": {"at_us": 6_000_000}}])
    t0, _ = s.until(S.LINK_STREAMING)
    time.sleep(8.5)
    assert s.states(t0) == ["STREAMING"] and s.status[-1][1].reset_count == 0
    stale = [m for t, m in s.status if t > t0 and not s.stream("I", m).fresh]
    assert stale and s.stream("I").fresh and s.status[-1][1].imu_reinits >= 1
    assert all(m.link_state == S.LINK_STREAMING for m in stale)
    s.finish()
    assert events(s.sim, "REINITIALIZATION")


def test_crc_self_check_failure_is_a_fault_while_settling(sensor):
    s = sensor(faults=[{"fault": "crc_self_check_failure", "trigger": {"at_us": 0}}])
    t, m = s.until(S.LINK_FAULT)
    time.sleep(4.0)
    assert s.status[-1][1].link_state == S.LINK_FAULT and any("self" in r for r in m.reasons)
    assert s.node[-1][1].state == NodeStatus.STATE_FAULT and not any(s.measurements)
    s.finish()
    assert t - events(s.sim, "CONNECT")[0][0] < SETTLE


# ------------------------------------------------------------------------------- role and link
@pytest.mark.parametrize("name, kw", [
    ("motor-nano-on-the-port", {"faults": [{"fault": "wrong_role", "trigger": {"at_us": 0}}]}),
    ("imu-missing", {"config": {"bno_present": False}, "faults": [{"fault": "imu_read_failure", "trigger": {"at_us": 0}}]})])
def test_role_verification_fails_without_measurements(sensor, name, kw):
    """A Motor Nano (silent) on the port; and a Sensor Nano without its IMU, which sends only two of the four
    measurement types and so cannot be verified (SW §14.3)."""
    s = sensor(name=name, **kw)
    t, m = s.until(S.LINK_FAULT_ROLE)
    assert any("FLT-ROLE-SENSOR" in r for r in m.reasons) and m.role_verification.value == m.role_verification.FAILED
    time.sleep(1.0)
    assert s.status[-1][1].link_state == S.LINK_FAULT_ROLE and not any(s.measurements)
    s.finish()


def test_link_silence_and_queued_data(sensor, evidence):
    """The simulator process is halted for 4 s and continues with the backlog of that time: LOST after 3.0 s of
    silence with the port kept, then settling again; the backlog is not published as measurements."""
    s = sensor()
    s.until(S.LINK_STREAMING)
    time.sleep(1.0)
    t_halt = time.time()
    os.killpg(s.sim.process.pid, signal.SIGSTOP)
    try:
        time.sleep(4.0)
    finally:
        t_go = time.time()
        os.killpg(s.sim.process.pid, signal.SIGCONT)
    t_lost, _ = s.until(S.LINK_LOST, 1.0)
    assert SETTLE - 0.05 <= t_lost - t_halt <= 3.0 + 0.1 + LATENCY
    s.until(S.LINK_STREAMING, 12.0, after=t_go)
    time.sleep(1.0)
    s.finish()
    assert len(events(s.sim, "CONNECT")) == 1                                # the port was kept
    assert not [t for got in s.measurements for t, _ in got if t_halt + LATENCY < t < t_go + SETTLE - 0.05]
    evidence.set(lost_after_silence_s=round(t_lost - t_halt, 3))


def test_the_device_disappears_and_the_same_endpoint_returns_once(sensor, evidence):
    """The simulator dies: LOST, no scan and no other port. A new simulator in the same run directory with the same PTY path
    is the return of the bound endpoint: opened once, settled and verified again."""
    s = sensor()
    s.until(S.LINK_STREAMING)
    time.sleep(0.5)
    path = s.sim.path
    s.sim.process.kill()
    t_lost, m = s.until(S.LINK_LOST, 5.0)
    assert any("disappeared" in r for r in m.reasons)
    time.sleep(1.0)
    assert s.status[-1][1].link_state == S.LINK_LOST
    (s.sim.run_dir / "endpoint.json").rename(s.run_dir / "endpoint-before.json")
    replacement = s.procs.start("sensor-sim-2", ["python3", "-m", "billiebot_sim.serve", "--run-dir", str(s.sim.run_dir),
                                                 "--scenario", str(s.scenario)])
    deadline = time.monotonic() + 10.0
    while not (s.sim.run_dir / "endpoint.json").exists():
        assert replacement.alive() and time.monotonic() < deadline
        time.sleep(0.02)
    assert json.loads((s.sim.run_dir / "endpoint.json").read_text())["path"] == path, "the kernel gave another PTY number"
    t_back, _ = s.until(S.LINK_STREAMING, 15.0, after=t_lost)
    time.sleep(0.5)
    s.driver.stop()
    replacement.stop()
    s.finish(sim_alive=False)
    opens = events(s.sim, "CONNECT")
    assert len(opens) == 1
    assert not [t for got in s.measurements for t, _ in got if t_lost + LATENCY < t < opens[0][0] + SETTLE]
    evidence.set(streaming_after_return_s=round(t_back - opens[0][0], 3))


def test_frozen_values_pass_the_driver(sensor):
    """Constant values with rising sequence and time are a valid stream for the driver: it claims no detection."""
    s = sensor(config={"sources": {"adc_steps": [[t * 200_000, 700 + t % 7] for t in range(100)]}},
               faults=[{"fault": "frozen_value", "trigger": {"at_us": 7_000_000}, "params": {"records": ["B"]}}])
    s.until(S.LINK_STREAMING)
    time.sleep(5.0)
    frozen = [b.adc_mean for _, b in s.battery][-8:]
    assert len(set(frozen)) == 1 and len({b.adc_mean for _, b in s.battery}) > 1
    m = s.status[-1][1]
    assert m.link_state == S.LINK_STREAMING and s.stream("B").fresh and not any(re.search("frozen|constant", r) for r in m.reasons)
    s.finish()


# ------------------------------------------------------------------------------------ isolation
def test_no_endpoint_is_opened_without_validation(procs, run_dir, evidence):
    from billiebot_tests.e2_harness.ros import DomainLease
    evidence.no_identity(NO_IDENTITY)
    motor_sim = start_simulator(procs, "motor-sim", device="motor_nano")
    sensor_sim = start_simulator(procs, "sensor-sim", device="sensor_nano")
    for x in (motor_sim, sensor_sim):
        evidence.scenario(x)
    alias = run_dir / "alias"
    alias.symlink_to(sensor_sim.path)
    cases = {"motor-endpoint": (motor_sim.path, motor_sim.run_dir, "role"), "alias": (alias, sensor_sim.run_dir, "endpoint"),
             "motor-pty": (motor_sim.path, sensor_sim.run_dir, "endpoint"), "physical": ("/dev/ttyUSB1", sensor_sim.run_dir, "endpoint")}
    leases, stations, drivers = [], {}, {}
    try:
        for name, (port, directory, _) in cases.items():
            leases.append(DomainLease())
            stations[name] = Station(leases[-1].domain)
            stations[name].subscribe(S, "/sensor_nano/status", Q_LATCHED)
            drivers[name] = start_driver(procs, name, "sensor_nano_driver", str(port), str(directory), repository_inputs(),
                                         env={"ROS_DOMAIN_ID": str(leases[-1].domain)})
        ids = {drivers[name].identity(60.0)["configuration_sha256"] for name in cases}
        for name, (_, _, why) in cases.items():
            stations[name].wait("/sensor_nano/status", lambda m: any(why in r for r in m.reasons), 60.0, name)
        time.sleep(1.0)
        for name in cases:
            assert stations[name].received["/sensor_nano/status"][-1][1].link_state == S.LINK_CLOSED
    finally:
        for x in stations.values():
            x.close()
        for lease in leases:
            lease.release()
    evidence.set(configuration_identity=ids.pop())
    assert not ids
    for x in (motor_sim, sensor_sim):
        x.stop()
        assert not events(x, "CONNECT")
