"""E2: the installed motor_nano_driver against the RevB simulator on a PTY, with real ROS publishers (#71, #72).

Every driver here is the installed executable, started by its launch file with resolver inputs written for the
run (INC3-P03); nothing in it is patched or relaxed. One test limits what the host accepts of one write, from
outside the driver (host_faults/sitecustomize.py). Claims are made from the bytes the simulator decoded, on
the clock shared with the station that published leases and commands. Kept apart throughout: command on the
wire, `OK` (parse acknowledgement), simulated bridge output, and encoder response of a synthetic wheel.
None of this is evidence of electrical behaviour, installed firmware, physical direction, stopping time or
qualification (SW §32.8).
"""

from __future__ import annotations

import fcntl
import json
import math
import os
import random
import signal
import time
from collections import Counter
from pathlib import Path

import pytest
import yaml
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState

from billiebot_common.qos import Q_LATCHED, Q_STATE
from billiebot_interfaces.msg import BaseStatus, DataSource, NodeStatus
from billiebot_sim.isolation import open_validated
from billiebot_tests.e2_harness import odometry
from billiebot_tests.e2_harness.drivers import (MANUAL, NAVIGATION, NONE, STANDBY, HostFaults, Row, Station, check_restarts, diagnostics, events,
                                                overlapping, qualified_inputs, replies, repository_inputs, start_driver, synthetic,
                                                unauthorized, wire, wrong_baud)
from billiebot_tests.e2_harness.processes import wait_for
from billiebot_tests.e2_harness.resets import after_reset, clock_offset, driver_decisions
from billiebot_tests.e2_harness.ros import DomainLease
from billiebot_tests.e2_harness.simulators import start_simulator

CYCLE, REPLY = 1 / 30, 0.020
LATENCY = 0.050                                              # allowance for ROS delivery and container scheduling
NO_IDENTITY = "the driver under test publishes no host runtime identity (IF-ROS-26 is host_monitor's)"
DRIVE = Row("control", expect=(18, 77))                      # 0.20 m/s and 0.80 rad/s in the normal envelope (AN-03)
STRAIGHT = Row("straight", v=0.10, w=0.0, expect=(31, 31))


class Motor:
    """One simulator, one driver and one station on one domain."""

    def __init__(self, procs, run_dir, domain, evidence, inputs, *, name="motor", faults=(), config=None, env=None):
        self.name, self.run_dir, self.procs, self.evidence = name, run_dir, procs, evidence
        self.env = {"ROS_DOMAIN_ID": str(domain), **(env or {})}
        scenario = run_dir / f"{name}-scenario.yaml"
        scenario.write_text(yaml.safe_dump({"scenario_id": f"mn-{name}", "device": "motor_nano", "synthetic": True, "seed": 3,
                                            "config": {"boot_silent_ms": 1000, **(config or {})}, "faults": list(faults)}))
        self.sim = start_simulator(procs, f"{name}-sim", scenario=scenario)
        evidence.scenario(self.sim)
        self.station = Station(domain)
        self.status = self.station.subscribe(BaseStatus, "/base/status", Q_STATE)
        self.node = self.station.subscribe(NodeStatus, "/system/node_status", Q_LATCHED)
        self.odom = self.station.subscribe(Odometry, "/odom", Q_STATE)
        self.joints = self.station.subscribe(JointState, "/joint_states", Q_STATE)
        self.inputs, self.starts = inputs, 0
        self.start()

    def start(self, **over):
        self.starts += 1
        args = {"port": self.sim.path, "endpoint_dir": self.sim.run_dir, "inputs": self.inputs, "env": self.env, **over}
        self.driver = start_driver(self.procs, f"{self.name}-driver{self.starts}", "motor_nano_driver", **args)

    def until(self, state: int, timeout_s: float = 30.0, after: float = 0.0):
        name = next(n for n in dir(BaseStatus) if n.startswith("STATE_") and getattr(BaseStatus, n) == state)
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            for t, m in self.status[-40:]:
                if t >= after and m.driver_state == state:
                    return t, m
            if not self.driver.process.alive():
                raise AssertionError(f"driver exited: {self.driver.process.output()[-3000:]}")
            time.sleep(0.01)
        raise AssertionError(f"{name} not reached; last: {self.status[-1][1] if self.status else None}\n"
                             f"{self.driver.process.output()[-2500:]}")

    def drive(self, row: Row = DRIVE, seconds: float = 0.8):
        """New authorization, then motion: the working control."""
        self.station.hold(STANDBY, 0.15)
        t = self.station.set(row)
        self.until(BaseStatus.STATE_ACTIVE, 3.0, after=t)
        time.sleep(seconds)
        return t

    def finish(self, *, authority=True, kill_sim=False) -> list:
        """Stops everything and returns the wire trace, after the checks that hold for every run."""
        identity = self.driver.identity()
        self.station.set(None)
        self.driver.stop()
        self.sim.stop()
        self.station.close()
        trace = wire(self.sim)
        assert {c for _, c, _ in trace} <= {"b", "e", "m", "r"}, Counter(c for _, c, _ in trace)
        assert not overlapping(self.sim, REPLY), "a request was sent while the previous one was open"
        self.evidence.set(starts=len(check_restarts(self.sim)))
        bad, worst = unauthorized(trace, self.station.sent, LATENCY)
        assert not bad, f"motor commands without authority: {bad[:5]}"
        (self.run_dir / f"{self.name}-station.json").write_text(json.dumps(
            {"sent": self.station.sent, "wire": trace, "largest_excess_over_cover_s": worst, "tolerance_s": LATENCY,
             "base_status": [[t, m.driver_state, m.command_sent, m.command_acknowledged, list(map(int, m.target_cpf)), list(m.reasons)]
                             for t, m in self.status]}))
        self.evidence.set(configuration_identity=identity["configuration_sha256"])
        return trace


@pytest.fixture
def motor(procs, run_dir, domain, evidence):
    made = []
    evidence.no_identity(NO_IDENTITY)

    def make(inputs=None, **kw):
        m = Motor(procs, run_dir, domain, evidence, inputs or qualified_inputs(run_dir / "inputs"), **kw)
        made.append(m)
        return m
    yield make
    for m in made:
        try:
            m.station.close()
        except Exception:
            pass


def targets(trace, start=0.0, end=math.inf):
    return [target for t, c, target in trace if c == "m" and start <= t < end]


# ------------------------------------------------------------------------- start-up and ownership
def test_repository_configuration_is_inhibited_whatever_is_published(motor, evidence):
    """The default, unqualified configuration: role verified, one zero, polling only; reasons and identities
    published; a valid lease with a fresh command changes nothing."""
    m = motor(repository_inputs())
    m.station.set(STANDBY)
    t_inhibited, first = m.until(BaseStatus.STATE_INHIBITED)
    m.station.hold(STANDBY, 0.3)
    m.station.hold(DRIVE, 1.5)
    ident = m.driver.identity()
    reasons = " ".join(m.status[-1][1].reasons)
    for text in ("no accepted motor and encoder signs", "no valid physical qualification record"):
        assert text in reasons
    s = m.status[-1][1]
    assert s.role_verification.value == s.role_verification.VERIFIED and s.motor_power == BaseStatus.MOTOR_POWER_NOT_SENSED
    assert s.firmware_identity_status == BaseStatus.FIRMWARE_IDENTITY_NOT_ESTABLISHED and s.firmware_identity == ""
    assert not s.command_accepted and not s.command_sent and all(math.isnan(x) for x in s.target_wheel_speed)
    assert "not established in the configuration" not in reasons             # both safety owners are active (INC-4)
    # With the wheel-speed limit established, encoder deltas are judged and published although nothing may drive the wheels.
    assert s.measured_valid and list(s.measured_cpf) == [0.0, 0.0] and len(m.odom) > 20 and len(m.joints) == pytest.approx(len(m.odom), abs=2)
    assert all(o.pose.pose.position.x == 0.0 for _, o in m.odom)
    n = m.node[-1][1]
    assert n.node_name == "motor_nano_driver" and n.data_source.value == DataSource.MOCK and n.state == NodeStatus.STATE_DEGRADED
    assert (n.configuration_identity, n.motion_configuration_identity) == (ident["configuration_sha256"], ident["motion_relevant_sha256"])
    assert ident["status"]["qualification"]["record_status"] == "RECORD_NOT_ESTABLISHED"
    # ownership: the lock is held; a second opener and a second driver are refused, the first is undisturbed
    fd = open_validated(m.sim.path, m.sim.record)
    with pytest.raises(BlockingIOError):
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    os.close(fd)
    other_domain = DomainLease()
    try:
        other = Station(other_domain.domain)
        got = other.subscribe(BaseStatus, "/base/status", Q_STATE)
        second = start_driver(m.procs, "second", "motor_nano_driver", m.sim.path, m.sim.run_dir, m.inputs,
                              env={"ROS_DOMAIN_ID": str(other_domain.domain)})
        _, refused = other.wait("/base/status", lambda x: any("another owner" in r for r in x.reasons), 30.0, "refusal of the second driver")
        assert refused.driver_state == BaseStatus.STATE_CLOSED and got
        second.stop()
        other.close()
    finally:
        other_domain.release()
    # graph: the driver's inputs and outputs, and nothing else
    node = m.station.node
    subs = {t for t, _ in node.get_subscriber_names_and_types_by_node("motor_nano_driver", "/")}
    pubs = {t for t, _ in node.get_publisher_names_and_types_by_node("motor_nano_driver", "/")}
    assert subs - {"/parameter_events"} == {"/motion/cmd_authorized", "/safety/motion_authorization"}
    assert pubs - {"/parameter_events", "/rosout"} == {"/base/status", "/odom", "/joint_states", "/system/node_status"}
    services = {s.rsplit("/", 1)[1] for s, _ in node.get_service_names_and_types_by_node("motor_nano_driver", "/")}
    assert all("parameter" in s for s in services), services
    assert node.count_publishers("/tf") == node.count_publishers("/tf_static") == 0
    for topic in ("/base/status", "/odom", "/joint_states"):
        info, = node.get_publishers_info_by_topic(topic)
        assert (info.qos_profile.reliability, info.qos_profile.durability) == (Q_STATE.reliability, Q_STATE.durability)
    t = [x for x, _ in m.status if x >= t_inhibited]
    assert (len(t) - 1) / (t[-1] - t[0]) == pytest.approx(30.0, rel=0.10)
    trace = m.finish()
    opened, = [t for t, e in events(m.sim, "CONNECT") if t < trace[0][0]]
    letters = "".join(c for _, c, _ in trace)
    assert letters.startswith("beeerme") and letters.count("b") == letters.count("r") == letters.count("m") == 1
    assert trace[0][0] - opened >= 3.0 - 0.01 and targets(trace) == [(0, 0)]
    assert not wrong_baud(m.sim, 57600) and not events(m.sim, "RX_DISCARDED", "UNMODELED_SIDE_EFFECT", "UNDEFINED_BEHAVIOUR")
    assert events(m.sim, "DISCONNECT")[-1][1]["detail"]["hupcl"] is False
    evidence.set(first_command_after_open_s=round(trace[0][0] - opened, 3))


# ------------------------------------------------------------------------- lease and source matrix
def _old(k):
    return lambda s: max(1, s.sequence - k)


MATRIX = [
    Row("navigation-normal", expect=(18, 77)),
    # OD-INC4-02: the nearest pairs (12, 50) and (18, 75) exceed 0.10 m/s and 0.15 m/s; E1 has the independent search.
    Row("navigation-near-dog", envelope=2, expect=(12, 49)),
    Row("navigation-zero-envelope", envelope=4, expect=(0, 0)),
    Row("manual-manual", source=MANUAL, envelope=3, expect=(17, 74)),
    Row("manual-near-dog", source=MANUAL, envelope=2, expect=(12, 49)),
    Row("manual-zero-envelope", source=MANUAL, envelope=4, expect=(0, 0)),
    Row("lease-envelope-above-the-configuration", lease={"envelope": (1, (5.0, 9.0, 5.0, 9.0, 9.0))},
        command={"envelope": (1, (5.0, 9.0, 5.0, 9.0, 9.0))}, v=1.0, w=4.0, expect=(18, 77)),
    Row("no-lease", False, send_lease=False),
    Row("no-lease-manual", False, source=MANUAL, envelope=3, send_lease=False),
    Row("lease-source-none", False, source=NONE, envelope=1, lease={"session_id": "e2-session"}, command={"source": NAVIGATION}),
    Row("lease-source-none-command-manual", False, source=NONE, envelope=3, command={"source": MANUAL}),
    Row("zero-validity", False, lease={"validity": 0.0}),
    Row("envelope-none", False, envelope=0),
    Row("nan-validity", False, lease={"validity": math.nan}),
    Row("negative-validity", False, lease={"validity": -0.3}),
    Row("unknown-source", False, lease={"source": 7}, command={"source": 7}),
    Row("infinite-envelope", False, lease={"envelope": (1, (math.inf, 0.8, 0.25, 0.5, 1.5))}),
    Row("no-session", False, lease={"session_id": ""}),
    Row("navigation-without-mission", False, lease={"mission_id": ""}),
    Row("navigation-with-manual-envelope", False, envelope=3),
    Row("manual-with-normal-envelope", False, source=MANUAL, envelope=1),
    Row("no-command", False, send_command=False),
    Row("command-other-epoch", False, command={"epoch": 1}),
    Row("command-future-sequence", False, command={"sequence": lambda s: s.sequence + 50}),
    Row("command-revoked-sequence", False, command={"sequence": 1}),
    Row("command-manual-under-navigation-lease", False, command={"source": MANUAL}),
    Row("command-navigation-under-manual-lease", False, source=MANUAL, envelope=3, command={"source": NAVIGATION}),
    Row("command-source-none", False, command={"source": NONE}),
    Row("command-without-lease", False, command={"lease_present": False}),
    Row("command-nan", False, command={"v": math.nan}),
    Row("command-infinite", False, command={"w": math.inf}),
    Row("command-without-input", False, command={"input_present": False}),
    Row("command-other-envelope", False, command={"envelope": 2}),
    Row("command-zero-stamp", False, command={"stamp": 0}),
]


def test_lease_and_source_matrix(motor, evidence):
    """Every row after a fresh authorization: the exact wire target when it authorizes, no non-zero target
    otherwise. A working control runs between groups of refused rows."""
    m = motor()
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    windows = []
    rows = []
    for i, row in enumerate(MATRIX):
        rows += ([DRIVE] if not row.authorizes and i % 6 == 0 else []) + [row]
    for row in rows + [DRIVE]:
        m.station.hold(STANDBY, 0.20)
        windows.append((row, *m.station.hold(row, 0.70 if row.expect else 0.40)))
    m.station.hold(STANDBY, 0.20)                                            # the zero of the driver's shutdown is outside the last window
    trace = m.finish()
    result = {}
    for row, start, end in windows:
        got = targets(trace, start, end)
        if row.expect is not None:
            assert got and got[-1] == row.expect, (row.name, got[-3:])
        else:
            assert all(x == (0, 0) for x in got), (row.name, got)
        result[row.name] = {"authorizes": row.authorizes, "last_target": got[-1] if got else None, "m_lines": len(got)}
    assert sum(1 for r, *_ in windows if r is DRIVE) >= 4
    (m.run_dir / "matrix.json").write_text(json.dumps(result, indent=1))
    evidence.set(matrix_rows=len(MATRIX))


def test_lease_ordering_epochs_and_publishers(motor):
    """Sequences of leases rather than single contents: duplicates, reordering, a new epoch, a command that
    outlives its lease, and a second publisher."""
    m = motor()
    st = m.station
    st.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)

    def expect_stop(row, limit, why):
        """Motion under a lease that is not renewed ends; it does not come back while the row continues."""
        t0 = st.set(row)
        t, s = m.until(BaseStatus.STATE_INHIBITED, 2.0, after=t0)
        assert t - t0 <= limit, (row.name, t - t0)
        time.sleep(0.4)
        assert m.status[-1][1].driver_state == BaseStatus.STATE_INHIBITED, why
    for name, seq in (("duplicate-lease", 0), ("reordered-leases", 2)):
        m.drive()
        held = st.sequence
        # The first lease of the row is already a repetition: authority ends 0.30 s after the last new one.
        expect_stop(Row(name, lease_effect="none", lease={"sequence": held - seq}, command={"sequence": held}), 0.30 + CYCLE + LATENCY, name)
    m.drive()
    held = st.sequence
    expect_stop(Row("command-under-an-expired-lease", command={"sequence": held}), 0.30 + CYCLE + LATENCY, "its own lease ended")
    # A supervisor restart: new epoch, granting at once. Nothing moves until that epoch has been in standby.
    m.drive()
    st.epoch, st.sequence = st.epoch + 1, 0
    expect_stop(Row("new-epoch-without-authorization", False), CYCLE + LATENCY, "a new epoch needs its own authorization")
    assert any("new operator authorization" in r for r in m.status[-1][1].reasons)
    m.drive()
    # The previous epoch speaks again: ignored, and the current grant is undisturbed.
    t0 = time.time()
    m.station._send_lease({"epoch": st.epoch - 1, "sequence": 10**6, "source": 1, "validity": 0.3, "envelope": 1, "session_id": "x",
                           "mission_id": "y"}, st.node.get_clock().now(), Row("retired-epoch", lease_effect="none"))
    time.sleep(0.3)
    assert m.until(BaseStatus.STATE_ACTIVE, 1.0, after=t0 + 0.2)
    # A second publisher on either topic.
    from billiebot_common.qos import NOMINAL_RATE_HZ, q_cmd
    from billiebot_interfaces.msg import MotionAuthorization, MotionCommand
    conflicts = []
    for msg, topic in ((MotionCommand, "/motion/cmd_authorized"), (MotionAuthorization, "/safety/motion_authorization")):
        m.drive()
        t0 = time.time()
        extra = st.node.create_publisher(msg, topic, q_cmd(NOMINAL_RATE_HZ[topic]))
        t, s = m.until(BaseStatus.STATE_INHIBITED, 3.0, after=t0)
        assert any("FLT-ARB-PUBLISHER" in r for r in s.reasons), s.reasons
        st.node.destroy_publisher(extra)
        time.sleep(0.5)
        assert m.status[-1][1].driver_state == BaseStatus.STATE_INHIBITED     # the running grant does not resume
        conflicts.append((t0, t))
    m.drive()
    trace = m.finish()
    for t0, t in conflicts:
        assert (0, 0) in targets(trace, t0, t + CYCLE + LATENCY)
    assert targets(trace)[-1] == (0, 0)


HOLD = Row("hold", False, envelope=4, v=0.10, w=0.0)
RELEASED = Row("released", v=0.10, w=0.0, send_command=False, lease_effect="grant")


def test_a_hold_and_its_release_move_nothing(motor, evidence):
    """INC3-F02 on the wire. Each case: motion, the ZERO envelope, its release by a lease alone. The held command,
    non-zero commands sent during the hold and a command from before the hold delivered after it are all without effect;
    a new command under the released lease moves again. `rapid`: hold and release within one driver cycle."""
    m = motor()
    st = m.station
    st.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    cases, delays = [], {}
    for k in range(3):
        for name, during, seconds in (("silent", False, 0.10), ("commanded", True, 0.15), ("rapid", False, 0.005)):
            m.drive(STRAIGHT, seconds=0.30 + 0.011 * k)
            before = st.sequence
            t_hold = st.set(HOLD if during else Row("hold-silent", False, envelope=4, send_command=False))
            time.sleep(seconds)
            t_release = st.set(RELEASED)
            time.sleep(0.04)
            now = st.node.get_clock().now()
            late = {"v": 0.10, "w": 0.0, "source": NAVIGATION, "lease_present": True, "epoch": st.epoch, "sequence": before,
                    "envelope": 1, "input_present": True, "input_age": 0.01, "stamp": now.nanoseconds}
            st._send_command(late, now, Row("before-the-hold", False))
            time.sleep(0.25)
            t_new = st.set(STRAIGHT)
            time.sleep(0.35)
            cases.append((name, t_hold, t_release, t_new, time.time()))
    trace = m.finish()
    for name, t_hold, t_release, t_new, end in cases:
        lines = [(t, x) for t, c, x in trace if c == "m" and t_hold <= t < t_new]
        zero = next(t for t, x in lines if x == (0, 0))
        assert zero - t_hold <= CYCLE + REPLY + LATENCY, (name, zero - t_hold)
        assert [x for t, x in lines if t > zero and x != (0, 0)] == [], (name, lines)
        assert targets(trace, t_new, end)[-1] == (31, 31), name
        delays.setdefault(name, []).append(round(zero - t_hold, 4))
    evidence.set(hold_to_zero_s=json.dumps(delays, sort_keys=True))


def test_limits_that_change_under_motion(motor):
    """Renewals that narrow and relax the envelope: motion continues; the narrower limit acts on the held command, the
    wider one only on commands issued under it."""
    m = motor()
    st = m.station
    st.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    fast, near = Row("fast", v=0.20, w=0.0), Row("near", envelope=2, v=0.20, w=0.0)
    slow = Row("slow-same-id", v=0.20, w=0.0, lease={"envelope": (1, (0.05, 0.8, 0.25, 0.5, 1.5))},
               command={"envelope": (1, (0.05, 0.8, 0.25, 0.5, 1.5))})
    m.drive(fast)
    marks = []
    for row, expect in ((near, 30), (fast, 61), (slow, 15), (fast, 61)):
        lease_only = Row(row.name + "-lease-only", v=0.20, w=0.0, envelope=row.envelope, lease=row.lease, send_command=False)
        previous = marks[-1][3] if marks else 61
        t = st.set(lease_only)
        time.sleep(0.15)
        t2 = st.set(row)
        time.sleep(0.6)
        marks.append((row.name, t, t2, expect, time.time(), previous))
    trace = m.finish()
    for name, t, t2, expect, end, previous in marks:
        held = targets(trace, t + CYCLE + LATENCY, t2)
        assert held and set(held) == {(min(previous, expect),) * 2}, (name, held)
        assert targets(trace, t, end)[-1] == (expect, expect) and (0, 0) not in targets(trace, t, end), name


# ------------------------------------------------------------------------------ loss of authority
def test_time_from_loss_of_authority_to_zero_on_the_wire(motor, evidence):
    """SVO-MOB-010, SVO-SAF-005: revocation, lease silence, command silence, silence of both. The bound is one
    driver cycle, plus the reply deadline of a transaction in progress, plus the latency allowance."""
    m = motor()
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    losses = []
    for k in range(3):
        for kind, row in (("revocation", STANDBY), ("lease-silence", Row("lease-silence", send_lease=False)),
                          ("command-silence", Row("command-silence", send_command=False)), ("silence", None)):
            m.drive(seconds=0.35 + 0.011 * k)
            t = m.station.set(row)
            time.sleep(0.5)
            # Everything published by the row in force until then authorized motion; what follows does not.
            before = [s for s in m.station.sent if s["t"] < t and s["authorizes"]]
            last = {x: [s["t"] for s in before if s["kind"] == x][-1] for x in ("lease", "command")}
            due = {"revocation": t, "lease-silence": last["lease"] + 0.30, "command-silence": last["command"] + 0.25,
                   "silence": min(last["command"] + 0.25, last["lease"] + 0.30)}[kind]
            losses.append((kind, t, due))
    trace = m.finish()
    delays = {}
    for kind, t, due in losses:
        zero = next(x for x, c, target in trace if c == "m" and target == (0, 0) and x >= t)
        after = [target for x, c, target in trace if c == "m" and zero < x < t + 0.5]
        assert after == [], (kind, after)                                    # one zero, then no `m`
        assert zero - due <= CYCLE + REPLY + LATENCY, (kind, zero - due)
        delays.setdefault(kind, []).append(round(zero - due, 4))
    (m.run_dir / "authority-loss.json").write_text(json.dumps(delays, indent=1))
    evidence.set(authority_loss_to_zero_s=json.dumps(delays, sort_keys=True))


@pytest.mark.parametrize("validity", [0.045, 0.060], ids=["ends-in-the-restart", "ends-after-the-target"])
def test_authority_expiring_during_a_serial_transaction(motor, evidence, validity):
    """Every reply takes 12 ms and each lease lasts 45 or 60 ms of the 108 to 141 ms between leases: authority ends again and
    again while the driver waits on the port. finish() checks every non-zero target against the leases. A start needs three
    replies (`e`, the zero of OD-INC4B-01, the target), so that 45 ms often end while the driver waits for the `OK` of that zero:
    what follows it is another zero, not the target. 60 ms leave time for one target. Which one a lease meets depends on its phase in
    the driver's cycle. The interval varies at random (fixed seed) over one whole cycle: with a constant one the cycle, which a start
    makes longer, can fall into step with the leases, and all of them meet the same phase."""
    m = motor(faults=[{"fault": "late_reply", "trigger": {"at_command": 8}, "params": {"delay_ms": 12}}])
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    vary, m.station.period = random.Random(4), 0.036                         # a lease goes with every third command
    t = m.station.set(Row("short-leases", lease={"validity": validity}))
    while time.time() < t + 15.0:                                            # 6 s gave as few as 19 targets in the 60 ms case; 20 are needed
        time.sleep(3 * m.station.period)
        m.station.period = vary.uniform(0.036, 0.047)
    end = time.time()
    trace = m.finish()
    got = targets(trace, t, end)
    ms = [(x, a) for x, c, a in trace if c == "m" and t <= x < end]
    broken_off = sum(a == b == (0, 0) and y - x < 0.020 for (x, a), (y, b) in zip(ms, ms[1:]))      # zero, OK, authority gone, zero
    assert got.count((0, 0)) >= 20 and (broken_off >= 5 if validity < 0.05 else len(got) - got.count((0, 0)) >= 20)
    evidence.set(nonzero_targets=len(got) - got.count((0, 0)), zeros=got.count((0, 0)), starts_broken_off_by_expiry=broken_off)


def test_driver_crash_and_restart(motor, evidence):
    """The layer below (firmware auto-stop, simulated output) when the driver dies; then a new driver process
    under the still running grant stays inhibited until a new authorization."""
    m = motor()
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT)
    t_kill = time.time()
    m.driver.process.kill()
    time.sleep(1.0)
    m.start()
    t, s = m.until(BaseStatus.STATE_INHIBITED, after=t_kill + 1.0)
    time.sleep(0.8)
    s = m.status[-1][1]
    assert s.driver_state == BaseStatus.STATE_INHIBITED and any("new operator authorization" in r for r in s.reasons)
    m.drive(STRAIGHT)
    # Orderly shutdown while moving: the last line is a zero.
    t_stop = time.time()
    trace = m.finish()
    last_before = [t for t, c, _ in trace if c == "m" and t < t_kill + 0.1][-1]
    stop = next(t for t, e in events(m.sim, "AUTO_STOP") if t > last_before)
    assert 0.5 < stop - last_before <= 0.5 + 0.02, stop - last_before        # strictly greater than 500 ms
    assert targets(trace, t_kill + 0.1, t) == [(0, 0)] or targets(trace, t_kill + 0.1, t) == []
    assert targets(trace, t_stop)[-1] == (0, 0)
    assert len(events(m.sim, "CONNECT")) == 2                                # one open per driver process
    evidence.set(simulated_auto_stop_after_last_m_s=round(stop - last_before, 4))


def test_repeated_interrupts_do_not_lose_the_last_zero(motor):
    """Ctrl-C on a launch signals the node twice. Replies take 12 ms, so that the serial thread is nearly always inside
    a transaction when the signals arrive: the last line is still a zero, and the process ends in order."""
    m = motor(faults=[{"fault": "late_reply", "trigger": {"at_command": 8}, "params": {"delay_ms": 12}}])
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT)
    node, = [int(p.name) for p in Path("/proc").iterdir() if p.name.isdigit() and _child_of(p, m.driver.process.pid)]
    t = time.time()
    for _ in range(5):
        try:
            os.kill(node, signal.SIGINT)
        except ProcessLookupError:
            break
        time.sleep(0.002)
    wait_for(lambda: not m.driver.process.alive(), 10.0, "the end of the driver and its launch")
    output = m.driver.process.output()
    trace = m.finish()
    assert targets(trace, t)[-1:] == [(0, 0)], "no zero was written at shutdown"
    assert "Traceback" not in output, output[-2000:]


def _child_of(p, parent):
    try:
        return int((p / "stat").read_text().rsplit(")", 1)[1].split()[1]) == parent
    except (OSError, ValueError):
        return False


# --------------------------------------------------------------------------------- communication
def fault(name, at, **params):
    clear = params.pop("clear", None)
    return {"fault": name, "trigger": {"at_command": at}, "params": params, **({"clear": clear} if clear else {})}


@pytest.mark.parametrize("name, spec, counter", [
    ("no-reply", fault("no_reply", 60), "reply_timeouts"),
    ("late-reply", fault("late_reply", 60, delay_ms=30), "reply_timeouts"),
    ("garbage", fault("corrupted_reply", 60, mode="garbage"), "malformed_replies"),
    ("truncated", fault("corrupted_reply", 60, mode="truncate"), "malformed_replies")])
def test_persistent_reply_faults_end_in_the_communication_fault(motor, name, spec, counter):
    m = motor(name=name, faults=[spec])
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, seconds=0.0)
    t, s = m.until(BaseStatus.STATE_FAULT_COMM, 10.0)
    assert any("FLT-BASE-COMM" in r for r in s.reasons)
    n_odom = len(m.odom)
    m.station.hold(STANDBY, 0.3)
    m.station.hold(STRAIGHT, 1.0)                                            # a new authorization does not recover it
    s = m.status[-1][1]
    assert s.driver_state == BaseStatus.STATE_FAULT_COMM and getattr(s, counter) >= 5 and not s.measured_valid
    assert m.node[-1][1].state == NodeStatus.STATE_FAULT and len(m.odom) <= n_odom + 1
    trace = m.finish()
    applied = events(m.sim, "FAULT_ACTIVATED")[0][0]
    assert t - applied <= 5 * (CYCLE + 4 * REPLY) + LATENCY
    after = [(c, x) for tt, c, x in trace if tt > t]
    assert {c for c, _ in after} == {"e"} and targets(trace)[-1] == (0, 0)   # its zero attempt, then polling only
    assert len(events(m.sim, "CONNECT")) == 1


def stop_in_doubt(m, seconds):
    """A clean stop as the control; then motion until the scenario's faults show, and authority ends after the driver's
    second report of a failure. The stop follows that report at once: only then is the reply to the last target surely
    still under way when the zero is sent. Returns (time of the clean stop, time of the second stop)."""
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, seconds=0.3)
    t_clean = m.station.hold(STANDBY, 0.4)[0]
    m.drive(STRAIGHT, seconds=0.0)
    failures = lambda s: s.reply_timeouts + s.malformed_replies                             # noqa: E731
    base = failures(m.status[-1][1])
    wait_for(lambda: len({failures(s) for _, s in m.status[-8:] if failures(s) > base}) >= 2, 10.0, "two failing cycles", interval_s=0.002)
    t_stop = m.station.set(STANDBY)
    time.sleep(seconds)
    return t_clean, t_stop


def unconfirmed(s):
    return any("the zero command is not acknowledged" in r for r in s.reasons)


@pytest.mark.parametrize("delay_ms", [80, 85, 90, 150])
def test_late_replies_to_targets_do_not_confirm_the_zero(motor, evidence, delay_ms):
    """INC3B-F01. From one command on every reply is late and those to `m 0 0` are lost, so each `OK` that arrives after the
    stop answers a target. The simulator records which. No status may credit one to the zero. How many cycles pass before
    the stop depends on the host; the assertions do not (E1 covers every schedule)."""
    m = motor(name=f"stale-{delay_ms}", faults=[fault("late_reply", 150, delay_ms=delay_ms), fault("no_reply", 150, request="m 0 0")])
    t_clean, t_stop = stop_in_doubt(m, 1.0)
    m.station.hold(STRAIGHT, 0.5)                                            # nothing resumes
    status = list(m.status)
    trace, answered = m.finish(), replies(m.sim)
    began = events(m.sim, "FAULT_ACTIVATED")[0][0]
    assert t_clean < began < t_stop
    zeros = [t for t, c, x in trace if c == "m" and x == (0, 0) and t > began]
    stale = [d for t, d, request, reply in answered if reply == "OK" and request == "m 31 31" and t < zeros[0] < d]
    assert stale and not [r for r in answered if r[2] == "m 0 0" and r[0] > began], "the stimulus did not occur"
    assert zeros[0] - t_stop <= CYCLE + 2 * REPLY + LATENCY and set(targets(trace, zeros[0])) == {(0, 0)} and len(zeros) <= 7
    # The control: the zero of the clean stop, answered in time, is acknowledged and confirmed.
    clean = [s for t, s in status if t_clean < t < t_clean + 0.4 and s.driver_state == BaseStatus.STATE_INHIBITED]
    assert any(s.command_sent and s.command_acknowledged and list(s.target_cpf) == [0, 0] for s in clean) and not unconfirmed(clean[-1])
    # Replies this late acknowledge nothing at all, and no status after the zero calls it confirmed.
    # A report of the cycle before the zero may still be on its way; it says ACTIVE.
    late = [(t, s) for t, s in status if t > zeros[0] and s.driver_state != BaseStatus.STATE_ACTIVE]
    assert len([t for t, _ in late if t > stale[-1]]) >= 10, "no status after the arrival of the stale replies"
    assert all(unconfirmed(s) for _, s in late), [(round(t - zeros[0], 3), s.command_acknowledged, unconfirmed(s)) for t, s in late][:12]
    assert not [t for t, s in status if t > began + LATENCY and s.command_acknowledged]
    assert late[-1][1].driver_state == BaseStatus.STATE_FAULT_COMM and "FLT-BASE-COMM" in late[-1][1].reasons[0]
    evidence.set(stale_ok_after_first_zero_s=json.dumps([round(d - zeros[0], 4) for d in stale]), zeros_sent=len(zeros),
                 reports_after_the_zero=len(late))


def test_a_doubtful_stop_is_confirmed_by_a_later_certain_reply(motor):
    """Two late replies and one lost reply to a zero, then a timely link: the zero is repeated and confirmed, no fault."""
    m = motor(faults=[fault("late_reply", 150, delay_ms=45, clear={"count": 2}),
                      fault("no_reply", 150, request="m 0 0", clear={"count": 1})])
    _, t_stop = stop_in_doubt(m, 0.8)
    s = m.status[-1][1]
    assert s.driver_state == BaseStatus.STATE_INHIBITED and not unconfirmed(s)
    m.drive(STRAIGHT, seconds=0.5)
    assert m.status[-1][1].command_acknowledged and list(m.status[-1][1].target_cpf) == [31, 31]
    status = list(m.status)
    trace, answered = m.finish(), replies(m.sim)
    lost = events(m.sim, "REPLY_SUPPRESSED")[0][0]
    confirmed = next(t for t, s in status if t > lost + LATENCY and s.driver_state == BaseStatus.STATE_INHIBITED and not unconfirmed(s))
    assert any(unconfirmed(s) for t, s in status if lost < t < confirmed)
    assert [r for r in answered if r[2] == "m 0 0" and lost < r[0] and r[1] <= confirmed]


@pytest.mark.parametrize("k", [0, 2, 4, 7])
def test_a_target_the_host_wrote_only_in_part(motor, run_dir, evidence, k):
    """INC3-F01. Of `m 31 31` CR the host accepts k bytes; then authority is revoked, granted again, and the driver is
    shut down. k = 4 and 7: the fragment would move the wheels, so no byte follows it, the zero is reported as not
    acknowledged and what ends the previous target is the simulated firmware's auto-stop. k = 0 and 2: aligned, or
    harmless: a zero is executed and acknowledged, and the next authorization moves again.
    The short write is imposed on the driver's os.write; that a real adapter can produce it is not shown."""
    host = HostFaults(run_dir, f"cut-{k}")
    m = motor(name=f"cut-{k}", env=host.env)
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT)
    host.cut_next_target(k)
    wait_for(lambda: any(e.get("fault") == "short_write" for e in host.log()), 2.0, "the short write")
    t_revoked = m.station.set(STANDBY)
    time.sleep(0.8)
    held = m.status[-1][1]
    m.station.hold(STRAIGHT, 0.8)
    resumed = m.status[-1][1]
    trace = m.finish()
    log = host.log()
    cut = next(i for i, e in enumerate(log) if e.get("fault") == "short_write")
    t_cut, later = log[cut]["t"], [e["write"] for e in log[cut + 1:] if "write" in e]
    assert log[cut]["write"] == "m 31 31\r"[:k] and log[cut]["of"] == "m 31 31\r"
    evidence.set(bytes_after_the_short_write=sum(map(len, later)))
    if k in (0, 2):
        after = [x for t, x in ((t, x) for t, c, x in trace if c == "m") if t > t_cut]
        assert after[0] == (0, 0) and held.driver_state == BaseStatus.STATE_INHIBITED
        assert not any("not acknowledged" in r for r in held.reasons) and targets(trace, t_revoked + CYCLE + LATENCY, t_revoked + 0.8) in ([], [(0, 0)])
        assert resumed.driver_state == BaseStatus.STATE_ACTIVE and targets(trace)[-1] == (0, 0)
        return
    assert later == [] and [c for t, c, _ in trace if t > t_cut] == []
    for s in (held, resumed):
        assert s.driver_state == BaseStatus.STATE_FAULT_COMM and not s.command_sent and not s.command_acknowledged
        assert "FLT-BASE-COMM" in s.reasons[0] and "m 31" in s.reasons[0] and any("not acknowledged" in r for r in s.reasons)
    assert not any(x.command_acknowledged for t, x in m.status if t > t_cut + LATENCY)
    last = [t for t, c, _ in trace if c == "m"][-1]
    stop = next(t for t, e in events(m.sim, "AUTO_STOP") if t > last)
    assert 0.5 < stop - last <= 0.5 + 0.02
    evidence.set(simulated_auto_stop_after_last_m_s=round(stop - last, 4))


def test_isolated_reply_faults_are_counted_and_survived(motor):
    faults = [fault("no_reply", 60, clear={"count": 1}), fault("late_reply", 100, delay_ms=60, clear={"count": 1}),
              fault("corrupted_reply", 140, mode="bitflip", index=0, bit=6, clear={"count": 1}),
              fault("corrupted_reply", 180, mode="garbage", clear={"count": 1})]
    m = motor(faults=faults)
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, seconds=4.0)
    s = m.status[-1][1]
    assert s.driver_state == BaseStatus.STATE_ACTIVE and s.reply_timeouts >= 3 and s.malformed_replies >= 2
    trace = m.finish()
    assert len(events(m.sim, "FAULT_CLEARED")) == 4 and targets(trace)[-2] == (31, 31)
    # Travel is not lost with a reply: the accepted samples cover the gaps.
    travelled = sum(1 for _ in m.odom)
    x = m.odom[-1][1].pose.pose.position.x
    span = m.odom[-1][0] - next(t for t, o in m.odom if o.twist.twist.linear.x > 0.05)
    assert travelled > 100 and x == pytest.approx(0.1 * span, rel=0.15)


def test_the_device_disappearing_is_terminal(motor):
    m = motor()
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT)
    m.sim.process.kill()
    t, s = m.until(BaseStatus.STATE_FAULT_COMM, 5.0)
    assert any("not reopened" in r for r in s.reasons)
    time.sleep(1.0)
    assert m.status[-1][1].driver_state == BaseStatus.STATE_FAULT_COMM and m.driver.process.alive()
    m.evidence.set(configuration_identity=m.driver.identity()["configuration_sha256"], raw_note="simulator killed: no event file")


# --------------------------------------------------------------------------- resets and encoders
@pytest.mark.parametrize("name, silent_ms, at", [pytest.param("short-boot", 5, 160, id="short-boot-5"),
                                                 pytest.param("short-boot-next", 5, 161, id="short-boot-5-next-command"),
                                                 pytest.param("long-boot", 1000, 160, id="long-boot-1000")])
def test_a_reset_of_the_device_stops_all_motor_commands(motor, name, silent_ms, at):
    """A reset shorter than the reply tolerance shows as counts near zero (FAULT_RESET). With a normal silent
    boot the communication fault comes first, and the reset is recognized when the device answers again.
    The two short boots hit an `e` and an `m`. If the reply to `e` is lost, one authorized target can follow before the
    next `e` shows the reset: until then nothing distinguishes it from a lost reply. After that `e` the driver sends one zero and no other
    motor command (OD-INC4B4-01); after a communication fault, which has had its own zero, none."""
    m = motor(name=name, faults=[{"fault": "reset", "trigger": {"at_command": at}, "params": {"boot_silent_ms": silent_ms}}])
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, seconds=0.0)
    want = BaseStatus.STATE_FAULT_RESET if silent_ms < 20 else BaseStatus.STATE_FAULT_COMM
    t, s = m.until(want, 10.0)
    m.station.hold(STANDBY, 0.3)
    m.station.hold(STRAIGHT, 1.5)
    s = m.status[-1][1]
    assert s.driver_state == want and s.resets_detected == 1 and s.odometry_discontinuity
    # The wheels are still measured (uncommanded motion, cessation: INC-4); no sample spans the reset.
    # After lost replies the order of the counts stays in doubt: then the measurement is reported unavailable.
    assert s.measured_valid is (silent_ms < 20)
    assert max(abs(x) for _, b in m.status if b.measured_valid for x in b.measured_cpf) < 70
    assert any("FLT-BASE-RESTART" in r for r in s.reasons)
    trace = m.finish()
    reset = events(m.sim, "RESET")[-1][0]
    shown = next(tt for tt, c, _ in trace if c == "e" and tt > reset)         # the first reply that can show the reset
    blind = [x for x in targets(trace, reset, shown) if x != (0, 0)]
    assert len(blind) <= 1 and targets(trace, shown) == ([(0, 0)] if silent_ms < 20 else [])
    assert silent_ms >= 20 or shown - reset <= CYCLE + 2 * REPLY + LATENCY
    assert not [o for tt, o in m.odom if tt > t]                             # nothing integrated across the reset
    assert max(o.twist.twist.linear.x for _, o in m.odom) < 0.25


def reset_at(request, frame=30):
    """5 ms of silence, right after the controller has executed the next `request`."""
    return {"fault": "reset", "trigger": {"at_moving_frame": frame}, "params": {"boot_silent_ms": 5, "request": request}}


@pytest.mark.parametrize("case", ["acknowledged", "reply-lost", "refused", "partly-written", "after-a-target", "inhibited", "pushed"])
def test_the_one_zero_after_a_reset(motor, run_dir, evidence, case):
    """OD-INC4B4-01, INC4B4-F01. Except in `after-a-target` and `inhibited` the reset destroys the reply to an `e`, so that an authorized
    target always reaches the restarted controller before the driver can know: the test fails if it did not. Judged separately: the bytes
    the host wrote, the commands the controller executed, and what the driver reports."""
    host = HostFaults(run_dir, "motor-host")
    late = case in ("refused", "partly-written")                             # time to give the order, after the zero of the start
    request = {"after-a-target": "m 31 31", "inhibited": "m 0 0"}.get(case, "e")
    faults = [reset_at(request, 75 if late else 30)]
    if case == "reply-lost":
        faults.append({"fault": "no_reply", "trigger": {"at_moving_frame": 30}, "params": {"request": "m 0 0"}})
    if case == "pushed":                                                     # by hand, from just before the reset on
        faults.append({"fault": "external_motion", "trigger": {"at_moving_frame": 30}, "params": {"wheel": "both", "counts_per_s": 400}})
    m = motor(name=case, faults=faults, env=host.env)
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, seconds=1.3 if case == "inhibited" else 0.0)
    if late:
        host.cut_next_zero(0 if case == "refused" else 4)
    if case == "inhibited":
        m.station.set(STANDBY)
    offset = clock_offset()
    t, _ = m.until(BaseStatus.STATE_FAULT_RESET, 10.0)
    before = [s.driver_state for tt, s in m.status if tt < t][-1]
    m.station.hold(STRAIGHT, 0.5)                                            # the authorization goes on, then a new one
    m.station.hold(STANDBY, 0.3)
    m.station.hold(STRAIGHT, 2.0)                                            # the old false FLT-BASE-NOMOTION came 1.8 s after the reset
    rows = [s for tt, s in m.status if tt >= t]
    m.finish()
    assert abs(clock_offset() - offset) < 0.005
    r = after_reset(m.sim, driver_decisions(m.driver.process.output(), offset))
    (run_dir / "reset.json").write_text(json.dumps(r, indent=1))
    evidence.set(**{f"reset_{k}_ms": str(v) for k, v in r.items() if k != "driver"})
    entered = next(tt for tt, what in r["driver"] if what == "FAULT_RESET")

    # the stimulus
    retained = case not in ("after-a-target", "inhibited")
    assert [x for _, x in r["targets_before_poll"]] == ([(31, 31)] if retained else []), r
    assert before == (BaseStatus.STATE_INHIBITED if case == "inhibited" else BaseStatus.STATE_ACTIVE)
    # the controller
    zeros = r["zeros_after_poll"]
    assert not r["targets_after_poll"] and len(zeros) == (case != "refused"), r
    if case == "refused":                                                    # only the independent auto-stop ends the target
        assert 500 < r["auto_stop_of_a_target"] - r["targets_before_poll"][0][0] <= 520
    else:
        assert r["auto_stop_of_a_target"] is None and zeros[0] - r["poll"] < (CYCLE + 3 * REPLY + LATENCY if case == "partly-written" else REPLY + LATENCY) * 1e3
        assert not retained or zeros[0] - r["targets_before_poll"][0][0] < 250                     # long before the auto-stop would
        assert case == "partly-written" or zeros[0] >= entered - 2           # inhibited first; the simulator's clock has steps of 1 ms
    assert bool(r["zero_replies_lost"]) == (case == "reply-lost") and (case == "pushed" or r["last_measured_motion"] < 1800)
    # the bytes, as the host accepted them, from the poll that shows the reset to the end of the process
    wall = [t_reset for t_reset, e in events(m.sim, "RESET") if e["detail"]["reason"] == "fault"][-1]
    bytes_ = [((e["t"] - wall) * 1e3, e["write"]) for e in host.log() if "write" in e]
    poll = max(tt for tt, w in bytes_ if w == "e\r" and tt < entered)        # the last request before the decision; it can take less than 0.5 ms
    wrote = [(tt, w) for tt, w in bytes_ if tt > poll]
    first = {"refused": [""], "partly-written": ["m 0 ", "\r"]}.get(case, ["m 0 0\r"])
    assert [w for _, w in wrote][:len(first)] == first and {w for _, w in wrote[len(first):]} == {"e\r"}, wrote[:6]
    # the report
    want = {"refused": BaseStatus.ZERO_NOT_ISSUED, "partly-written": BaseStatus.ZERO_NOT_ISSUED,
            "reply-lost": BaseStatus.ZERO_ISSUED}.get(case, BaseStatus.ZERO_ACKNOWLEDGED)
    open_ = "the zero command is not acknowledged"
    for s in rows:
        assert s.driver_state == BaseStatus.STATE_FAULT_RESET and s.resets_detected == 1 and s.odometry_discontinuity
        assert "FLT-BASE-RESTART" in s.reasons[0] and s.zero_command == want and (open_ in s.reasons) == (want != BaseStatus.ZERO_ACKNOWLEDGED)
        assert not s.no_motion_events and not s.tracking_events and not any(s.no_motion) and not any(s.tracking_fault)
        assert not s.command_accepted and list(s.target_cpf) == [0, 0]
    assert not rows[0].measured_valid and rows[0].command_acknowledged == (want == BaseStatus.ZERO_ACKNOWLEDGED)
    # Refused: the target runs on for half a second without any authority, which is motion like the push (OD-INC4B6-01, Option B).
    assert rows[-1].uncommanded_events == 2 * (case in ("pushed", "refused")) and rows[-1].measured_valid
    if case == "refused":
        first_alert = next(x for x, what in r["driver"] if what == "detected FLT-BASE-UNCMD")
        assert r["targets_before_poll"][0][0] + 300 < first_alert < r["auto_stop_of_a_target"] + 100 and not any(rows[-1].uncommanded_motion)
    assert not [o for tt, o in m.odom if tt > t]


def test_a_sensor_nano_on_the_motor_port_gets_no_command(motor):
    """Protocol level: the endpoint is the expected one, the device behind it is not (SVO-MOB-007)."""
    m = motor(faults=[{"fault": "wrong_role", "trigger": {"at_us": 0}}])
    m.station.set(DRIVE)
    t, s = m.until(BaseStatus.STATE_FAULT_ROLE)
    m.station.hold(STANDBY, 0.3)
    m.station.hold(DRIVE, 1.0)
    s = m.status[-1][1]
    assert s.driver_state == BaseStatus.STATE_FAULT_ROLE and any("FLT-ROLE-MOTOR" in r for r in s.reasons)
    assert s.role_verification.value == s.role_verification.FAILED and not m.odom
    assert m.finish() == [] and not events(m.sim, "RX_DISCARDED", "RX_IGNORED")   # not one byte was sent


def test_counter_wrap_torn_reads_and_odometry(motor, evidence):
    """The left counter is placed just below 2^31 at the first sample and runs through the wrap. The right
    one's first sample is torn at a 16-bit boundary (131071 for 65535 -> 65536); later it jumps by 400."""
    faults = [{"fault": "torn_encoder_count", "trigger": {"at_command": 7}, "clear": {"count": 1},
               "params": {"wheel": "left", "preset": 2**31 - 300, "step": 1, "split_bytes": 1}},
              {"fault": "torn_encoder_count", "trigger": {"at_command": 7}, "clear": {"count": 1},
               "params": {"wheel": "right", "preset": 65535, "step": 1, "split_bytes": 2}},
              {"fault": "torn_encoder_count", "trigger": {"at_command": 170}, "clear": {"count": 1},
               "params": {"wheel": "right", "step": 400, "split_bytes": 1}}]
    m = motor(faults=faults)
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, seconds=3.5)
    st = [s for _, s in m.status]
    odom, joints = [o for _, o in m.odom], [j for _, j in m.joints]
    trace = m.finish()
    presets = [e["detail"] for _, e in events(m.sim, "TEST_PRESET")]
    assert presets and presets[0]["count"] == 2**31 - 300
    # Wrap: about 30 * 31 counts/s pass the boundary within the first half second of motion.
    speeds = [o.twist.twist.linear.x for o in odom]
    assert max(speeds) < 0.2 and min(speeds) > -0.01
    stamps = [o.header.stamp.sec + o.header.stamp.nanosec * 1e-9 for o in odom]
    assert all(b > a for a, b in zip(stamps, stamps[1:]))
    assert all(a.header.stamp == b.header.stamp for a, b in zip(odom, joints))
    for o in odom:
        p, t = o.pose.covariance, o.twist.covariance
        assert all(p[7 * i] > 0 and t[7 * i] > 0 for i in range(6))
        assert o.header.frame_id == "odom" and o.child_frame_id == "base_link"
    assert joints[-1].name == ["left_wheel_joint", "right_wheel_joint"]
    # The jump of 400 makes the simulated firmware loop brake the right wheel, so the path curves a little.
    assert sum(joints[-1].position) / 2 * 0.034 == pytest.approx(odom[-1].pose.pose.position.x, rel=0.05)
    # AN-05 for every interval the driver integrated, from the stamps of its two samples and the counts between them (INC4B2-F05).
    ns = lambda h: h.stamp.sec * 10**9 + h.stamp.nanosec                                      # noqa: E731
    used, left = odometry.intervals([odometry.Pose(ns(o.header), tuple(j.position)) for o, j in zip(odom, joints)],
                                    [odometry.Status(ns(s.header), s.status_sequence, s.measured_valid, s.rejected_samples, s.resets_detected, s.instance_id) for s in st])
    wrong = [(i, odom[i.index].twist.covariance[0], odometry.variances(i.counts, i.dt)) for i in used
             if not (odometry.within(odom[i.index].twist.covariance[0], i.counts, i.dt)
                     and odometry.within(odom[i.index].twist.covariance[35], i.counts, i.dt, 1))]
    assert not wrong, f"{len(wrong)} of {len(used)}: {wrong[:3]}"
    assert len(used) >= 60 and len(used) + len(left) == len(odom) - 1
    # What was left out has its reason in the injected faults; nothing else may be left out.
    assert left and all("rejected" in why for _, why in left) and len(left) <= 2, left
    evidence.set(integrated_intervals=len(used), interval_min_max_ms=json.dumps([round(f(i.dt for i in used) * 1e3, 3) for f in (min, max)]),
                 intervals_left_out=json.dumps(left), missed_polls=sum(i.missed for i in used), last_interval=json.dumps(
                     {"dt_ms": round(used[-1].dt * 1e3, 3), "counts": used[-1].counts, "published": odom[used[-1].index].twist.covariance[0],
                      "expected": odometry.variances(used[-1].counts, used[-1].dt)[0]}))
    rejected = max(s.rejected_samples for s in st)
    evidence.set(rejected_samples=rejected, torn_reads=len(events(m.sim, "TORN_READ")))
    assert rejected == 2 and st[-1].odometry_discontinuity and st[-1].driver_state == BaseStatus.STATE_ACTIVE
    assert [e["detail"]["reported"] for _, e in events(m.sim, "TORN_READ")][1] == 131071
    # The torn value never became motion: the wheels start at zero and no single step is a jump.
    turns = [[p * 2000 / (2 * math.pi) for p in j.position] for j in joints]
    assert turns[0] == [0.0, 0.0] and max(abs(b[i] - a[i]) for a, b in zip(turns, turns[1:]) for i in (0, 1)) < 100


def test_reversed_simulated_feedback_is_visible_and_not_repaired(motor, evidence):
    """The right wheel's counts run against its drive. No host sign repairs this: the firmware loop runs away in
    the simulation. The driver sees the wrong direction, stops within the tracking time and stays inhibited under the running
    grant, and never publishes odometry that says the command was followed. (Latching: the chain tests.)"""
    m = motor(faults=[{"fault": "reversed_feedback_sign", "trigger": {"at_us": 0}, "params": {"wheel": "right"}}])
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    t0 = m.drive(STRAIGHT, seconds=1.5)
    run = [(t, s) for t, s in m.status if t > t0]
    wrong = [t for t, s in run if s.measured_valid and s.measured_wheel_speed[1] < 0]
    faulted = [(t, s) for t, s in run if s.tracking_fault[1]]
    assert wrong and faulted and not any(s.tracking_fault[0] for _, s in run)
    assert faulted[0][0] - wrong[0] <= 0.3 + 2 * CYCLE + LATENCY             # one cycle for the sample, one for the status
    assert faulted[0][1].driver_state == BaseStatus.STATE_INHIBITED and any("FLT-BASE-TRACK" in r for r in faulted[0][1].reasons)
    assert m.status[-1][1].driver_state == BaseStatus.STATE_INHIBITED and m.status[-1][1].tracking_events >= 1
    followed = [o for t, o in m.odom if t > t0 + 0.8 and abs(o.twist.twist.angular.z) < 0.1 and o.twist.twist.linear.x > 0.08]
    assert not followed
    trace = m.finish()
    assert set(targets(trace, faulted[0][0])) <= {(0, 0)}
    evidence.set(samples_showing_wrong_direction=len(wrong), wrong_direction_to_fault_s=round(faulted[0][0] - wrong[0], 4))


def test_stalled_wheels_raise_the_no_motion_fault(motor):
    """`OK` without encoder movement: acknowledged, not moving, said so within 1.0 s plus one cycle, and inhibited (INC-4)."""
    m = motor(config={"wheel": {"breakaway_pwm": 255}})
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    t0 = m.drive(STRAIGHT, seconds=1.6)
    k = next(i for i, (_, x) in enumerate(m.status) if x.no_motion_events)
    first, before, s = m.status[k][0], m.status[k - 1][1], m.status[-1][1]
    assert before.command_sent and before.command_acknowledged and list(before.target_cpf) == [31, 31]
    assert list(before.measured_wheel_speed) == [0.0, 0.0] and before.tracking_error[0] == pytest.approx(0.1, abs=0.01)
    assert 1.0 <= first - t0 <= 1.0 + 0.2 + CYCLE + LATENCY                  # the ramp to the threshold takes 0.1 s
    assert s.driver_state == BaseStatus.STATE_INHIBITED                      # the running grant does not resume
    trace = m.finish()
    assert set(targets(trace, first)) <= {(0, 0)}


# --------------------------------------------------------------------- configuration and isolation
def test_small_targets_and_effective_values(motor, evidence, run_dir):
    """r comes from the snapshot (here an accepted synthetic 0.0400 m), is reported with its layer, and changes the
    counts; 1 and 2 counts per frame are reported below the minimum effective target."""
    r = 0.0400
    m = motor(qualified_inputs(run_dir / "inputs", accept={"drive.wheel_radius": (r, "m", "CAL-ODOM-01")}))
    m.station.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    seen = []
    for v in (0.10, 0.008, 0.004, 0.001):
        want = int(v * 2000 * 0.033 / (2 * math.pi * r) + 0.5)
        t0 = m.drive(Row(f"v{v}", v=v, w=0.0, expect=(want, want)), seconds=0.5)
        s = m.status[-1][1]
        assert list(s.target_cpf) == [want, want] and s.below_min_effective is (want < 3), (v, s.target_cpf)
        seen.append((v, want, t0, time.time()))
    out = m.driver.process.output()
    assert "drive.wheel_radius=accepted_calibration" in out and "drive.wheel_separation=nominal" in out
    trace = m.finish()
    for v, want, t0, t1 in seen:
        assert targets(trace, t0, t1)[-1] == (want, want)
    evidence.set(targets_cpf=json.dumps([(v, n) for v, n, *_ in seen]))


WHEELS = {"left": synthetic.bc.wheel(), "right": synthetic.bc.wheel(), "harness_identity": "test-harness", "evidence": "synthetic"}
GATES = {
    "control": ({}, None),
    "no-record": ({"omit": ("pqr",)}, "no valid physical qualification record"),
    "left-wheel-not-qualified": ({"pqr": {"motor_direction_encoder_sign": {**WHEELS, "left": synthetic.bc.wheel(False, None, None, False)}}},
                                 "direction and encoder-sign"),
    "no-negative-feedback-shown": ({"pqr": {"motor_direction_encoder_sign": {**WHEELS, "right": synthetic.bc.wheel(feedback=False)}}}, "qualification record"),
    "no-harness-identity": ({"pqr": {"motor_direction_encoder_sign": {**WHEELS, "harness_identity": None}}}, "qualification record"),
    "other-configuration": ({"pqr": {"configuration_identity__motion_relevant_sha256": "0" * 64}}, "configuration identity"),
    "other-calibration": ({"pqr": {"calibration_status__accepted_calibration_sha256": "0" * 64}}, "accepted-calibration record"),
    "firmware-not-established": ({"omit": ("firmware_identity",)}, "firmware applicability"),
    "other-firmware": ({"firmware": {"motor_nano": {"source_commit": "abc1234", "build": "another"}}}, "firmware applicability"),
    "no-accepted-signs": ({"signs": False}, "no accepted motor and encoder signs"),
    "inconsistent-signs": ({"motor": (1, -1)}, "inconsistent sign record for the right wheel"),
    "no-safety-timing": ({"planned": False}, "not established in the configuration"),
}


@pytest.mark.parametrize("group", [0, 1, 2])
def test_one_changed_prerequisite_keeps_the_driver_inhibited(procs, run_dir, evidence, group):
    """Each case has its own simulator, driver, station and domain; the cases of a group run at the same time."""
    evidence.no_identity(NO_IDENTITY)
    names = ["control"] + [n for n in GATES if n != "control"][group::3]
    leases, motors = [DomainLease() for _ in names], {}
    try:
        for lease, name in zip(leases, names):
            motors[name] = Motor(procs, run_dir, lease.domain, evidence, qualified_inputs(run_dir / name, **GATES[name][0]), name=name)
            motors[name].station.set(STANDBY)
        for name, m in motors.items():
            m.until(BaseStatus.STATE_INHIBITED, 60.0)
        t0 = max(m.station.set(DRIVE) for m in motors.values())
        time.sleep(1.5)
        # Judged over one window, taken before any case is stopped: stopping one and reading its trace occupies this
        # process, which also publishes the leases of the others, and a late lease rightly expires in the driver.
        window = {name: [s for t, s in list(m.status) if t >= t0 + 0.3] for name, m in motors.items()}
        ids = {}
        for name, m in motors.items():
            why, got = GATES[name][1], window[name]
            assert len(got) >= 20, (name, len(got))
            if why is None:
                assert got[-1].driver_state == BaseStatus.STATE_ACTIVE, got[-1].reasons
            else:
                for s in got:
                    assert s.driver_state == BaseStatus.STATE_INHIBITED and any(why in r for r in s.reasons), (name, s.reasons)
                assert name == "no-safety-timing" or any(s.lease_valid for s in got), (name, got[-1].reasons)
            trace = m.finish()
            got = [x for x in targets(trace) if x != (0, 0)]
            assert bool(got) is (why is None), (name, got[:3])
            ids[name] = m.driver.identity()["configuration_sha256"]
        evidence.set(configuration_identity=";".join(f"{k}={v}" for k, v in ids.items()))
    finally:
        for m in motors.values():
            try:
                m.station.close()
            except Exception:
                pass
        for lease in leases:
            lease.release()


def test_nothing_is_opened_without_a_validated_endpoint_and_snapshot(procs, run_dir, evidence, domain):
    """Isolation is decided before the open: another role's endpoint, an alias, another PTY, a stale record, a
    physical path, a physical data source, and a changed snapshot or overlay. The simulators see no client."""
    evidence.no_identity(NO_IDENTITY)
    inputs = qualified_inputs(run_dir / "inputs")
    sim = start_simulator(procs, "motor-sim", device="motor_nano")
    sensor = start_simulator(procs, "sensor-sim", device="sensor_nano")
    stale = start_simulator(procs, "stale-sim", device="motor_nano")
    for s in (sim, sensor, stale):
        evidence.scenario(s)
    stale.stop()
    alias = run_dir / "alias"
    alias.symlink_to(sim.path)
    base = start_driver(procs, "resolve", "motor_nano_driver", "", "", inputs, env={"ROS_DOMAIN_ID": str(domain)})
    ident = base.identity()
    cases = {"other-role": (sensor.path, sensor.run_dir, "role"), "alias": (str(alias), sim.run_dir, "not the simulator endpoint"),
             "other-pty": (sensor.path, sim.run_dir, "not the simulator endpoint"),
             "stale": (stale.path, stale.run_dir, "endpoint refused"), "physical-path": ("/dev/ttyUSB0", sim.run_dir, "endpoint refused"),
             "no-record": (sim.path, run_dir, "no simulator endpoint record"), "unnamed": ("", "", "must name")}
    leases, stations = [], {}
    try:
        for name, (port, directory, _) in cases.items():
            leases.append(DomainLease())
            env = {"ROS_DOMAIN_ID": str(leases[-1].domain)}
            stations[name] = Station(leases[-1].domain)
            stations[name].subscribe(BaseStatus, "/base/status", Q_STATE)
            start_driver(procs, name, "motor_nano_driver", str(port), str(directory), inputs, env=env)
        for name, (_, _, why) in cases.items():
            _, s = stations[name].wait("/base/status", lambda x: bool(x.reasons), 60.0, name)
            assert s.driver_state == BaseStatus.STATE_CLOSED and any(why in r for r in s.reasons), (name, s.reasons)
        # The snapshot and the overlay: the node started directly, as the launch starts it, with one thing changed.
        effective = base.identity_file.parent
        params = effective / "ros" / "motor_nano_driver.yaml"
        changed = run_dir / "overlay.yaml"
        changed.write_text(params.read_text().replace("wheel_radius: 0.034", "wheel_radius: 0.035"))
        assert changed.read_text() != params.read_text()
        from billiebot_common.config import identity
        snap = identity.snapshot_digest(ident)
        frames = ["odom_frame:=odom", "base_frame:=base_link", "left_joint_name:=left_wheel_joint", "right_joint_name:=right_wheel_joint"]
        for name, file, sha, why in (("overlay", changed, snap, "wheel_radius"), ("snapshot", params, "f" * 64, "snapshot"),
                                     ("no-overlay", None, snap, "FLT-CFG")):
            leases.append(DomainLease())
            stations[name] = Station(leases[-1].domain)
            stations[name].subscribe(BaseStatus, "/base/status", Q_STATE)
            stations[name].subscribe(NodeStatus, "/system/node_status", Q_LATCHED)
            args = ["data_source:=MOCK", f"port:={sim.path}", f"endpoint_dir:={sim.run_dir}", f"effective_dir:={effective}",
                    f"snapshot_identity:={sha}", *frames]
            argv = ["ros2", "run", "billiebot_base", "motor_nano_driver", "--ros-args"]
            argv += ["--params-file", str(file)] if file else []
            for a in args:
                argv += ["-p", a]
            procs.start(name, argv, env={"ROS_DOMAIN_ID": str(leases[-1].domain)})
        for name, why in (("overlay", "wheel_radius"), ("snapshot", "snapshot"), ("no-overlay", "FLT-CFG")):
            _, s = stations[name].wait("/base/status", lambda x: bool(x.reasons), 60.0, name)
            assert s.driver_state == BaseStatus.STATE_CLOSED and any("FLT-CFG" in r and why in r for r in s.reasons), (name, s.reasons)
            _, n = stations[name].wait("/system/node_status", lambda x: x.state == NodeStatus.STATE_FAULT, 10.0, name)
            assert not n.configuration_loaded
        # The launch itself refuses the physical data source under the non-physical contract, and an absent one.
        for name, source in (("physical", "PHYSICAL"), ("no-source", "")):
            p = start_driver(procs, name, "motor_nano_driver", sim.path, sim.run_dir, inputs, data_source=source).process
            wait_for(lambda: not p.alive(), 30.0, f"refusal of data source {source!r}")
            assert p.returncode() != 0 and "data_source" in p.output()
    finally:
        for s in stations.values():
            s.close()
        for lease in leases:
            lease.release()
    evidence.set(configuration_identity=ident["configuration_sha256"])
    for s in (sim, sensor):
        s.stop()
        assert not events(s, "CONNECT", "COMMAND"), "a simulator saw a client"


# --------------------------------------------------------------- diagnostics of a withdrawal (OD-INC4C-02)
def test_the_order_of_lease_and_command_is_on_record_and_agrees_with_the_wire(motor, evidence):
    """The station sends the next lease and the command issued under it in a chosen order, the second one 0.3 ms or 45 ms after the first, while the wheels
    turn. 45 ms hold more than one cycle: if the command goes first the driver must stop, and its record must say that a command within a
    valid grant was missing. With 0.3 ms it may or may not look between the two; both are legitimate and are only counted. Then an authentic
    revocation, a hold of which only the count tells, and a reset. Every record is compared with the bytes the simulator decoded."""
    faults = [{"fault": "reset", "trigger": {"at_signal": 1}, "params": {"boot_silent_ms": 5}}]
    m = motor(faults=faults)
    st, offset = m.station, clock_offset()
    lease = Row("the lease", v=0.10, w=0.0, send_command=False)
    early = Row("the command", v=0.10, w=0.0, send_lease=False, command={"sequence": lambda s: s.sequence + 1})
    late = Row("the command", v=0.10, w=0.0, send_lease=False)
    st.set(STANDBY)
    m.until(BaseStatus.STATE_INHIBITED)
    m.drive(STRAIGHT, 0.5)
    trials = []
    for k in range(32):
        order, gap = ("command", "lease")[k % 2], (0.045, 0.0003)[k // 2 % 2]
        time.sleep(0.25 + 0.0043 * k)                                        # another phase of the driver's cycle each time
        with st._lock:                                                       # nothing else is published meanwhile
            t0 = time.time()
            for row in ((early, lease) if order == "command" else (lease, late)):
                st._emit(row, True)
                end = time.time() + (gap if row is (early if order == "command" else lease) else 0.0)
                while time.time() < end:
                    pass
            t1 = time.time()
        trials.append({"order": order, "gap_s": gap, "from": t0, "to": t1 + 0.12})
    time.sleep(0.4)
    marks = {}
    marks["revocation"] = st.set(STANDBY)
    time.sleep(0.4)
    m.drive(STRAIGHT, 0.5)
    with st._lock:
        st.interruption += 1                                                 # a hold began and ended; neither message came through
        marks["missed hold"] = time.time()
    time.sleep(0.5)
    os.kill(m.sim.record["pid"], signal.SIGUSR1)
    marks["reset"] = time.time()
    m.until(BaseStatus.STATE_FAULT_RESET, 2.0, after=marks["reset"])
    time.sleep(0.5)
    offset = 0.5 * (offset + clock_offset())
    trace = m.finish()
    rows = diagnostics(m.driver.process.output(), offset)
    within = lambda kind, a, b: [r for r in rows if r["diagnostic"] == kind and a <= r["t"] < b]    # noqa: E731
    stops = [r["t"] for r in rows if r["diagnostic"] == "withdrawal"]
    counts = Counter()
    for x in trials:
        w = within("withdrawal", x["from"], x["to"])
        counts[f"{x['order']} first, {x['gap_s'] * 1e3:g} ms: {len(w)} withdrawal"] += 1
        if x["order"] == "lease":
            assert not w, (x, w)
            continue
        assert len(w) == 1 or (not w and x["gap_s"] < 0.001), (x, w)
        for r in w:
            assert r["needs"] == "command" and r["lease_valid"] and not r["interrupted"] and r["command_names_lease"] == r["lease"] + 1, r
            assert r["inputs"][-1]["effect"] in ("held, its lease is not", "renewal") and "names a lease that was not received" in r["reasons"][0]
            s = within("start", r["t"], x["to"] + 0.2)
            took = [(i["what"], i["effect"]) for i in s[0]["inputs"] if i["sequence"] >= r["command_names_lease"]] if s else []
            # The topics keep one message: the regular lease that follows at once may replace the one the command names.
            assert s and s[0]["last_needs"] == "command" and took[0] == ("command", "held, its lease is not") and ("lease", "renewal") in took, (r, s)
    assert counts["command first, 45 ms: 1 withdrawal"] == 8 and counts["lease first, 45 ms: 0 withdrawal"] == 8, counts
    for name, needs, effect in (("revocation", "authorization", "revocation"), ("missed hold", "new command", "renewal after a missed interruption"),
                                ("reset", "process", None)):
        r = within("withdrawal", marks[name] - 0.005, marks[name] + 0.4)[0]
        assert r["needs"] == needs or (name == "missed hold" and r["needs"] == ""), (name, r)
        assert effect is None or any(i["effect"] == effect for i in r["inputs"]), (name, r)
    assert events(m.sim, "RESET") and [r for r in rows if r["diagnostic"] == "zero" and "reset of the Motor Nano" in r["cause"]]
    # The wire. Each recorded zero and start is one executed command at that time, and after each withdrawal the next `m` is a zero.
    sent = [(t, x) for t, c, x in trace if c == "m"]
    for r in rows:
        if r["diagnostic"] in ("zero", "start"):
            if r["diagnostic"] == "zero" and (not r["written"] or r["cause"] == "the process is ending"):
                continue
            want = (0, 0) if r["diagnostic"] == "zero" else tuple(r["target"])
            assert any(abs(t - r["t"]) < 0.006 and x == want for t, x in sent), r
    for t in stops:
        after = [x for y, x in sent if y > t + 0.001]
        assert not after or after[0] == (0, 0), t
    # In which order the executor took a command and its lease, and how far apart, whatever was published first.
    took = {i["number"]: i for r in rows for i in r.get("inputs", ())}
    pairs = [(b["t"] - a["t"], a["effect"]) for n, a in sorted(took.items()) if (b := took.get(n + 1)) and a["sequence"] == b["sequence"]
             and (a["what"], b["what"]) == ("command", "lease")]
    evidence.set(command_taken_before_its_lease_ms=json.dumps([round(d * 1e3, 3) for d, _ in pairs]))
    evidence.set(trials=json.dumps(dict(counts)), records=len(rows), lost=sum(r.get("records_lost_before", 0) for r in rows))
    (m.run_dir / "diagnostics.json").write_text(json.dumps({"trials": trials, "marks": marks, "records": rows}, indent=1))
