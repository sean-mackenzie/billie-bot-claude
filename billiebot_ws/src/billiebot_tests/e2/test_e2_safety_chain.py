"""E2: request, lease, arbitration, driver, simulated RevB and wheel feedback through the installed processes (#88, #89, #73).

The supervisor, the arbiter, both Nano drivers and the runtime identity publishers of two hosts are the installed executables.
Synthetic: the upstream producers (operator gateway, mission manager, localization, Nav2, perception, power), the resolver inputs
and mode eligibility (e2/synthetic_eligibility). See billiebot_tests/e2_harness/chain.py for how a run is judged.

Not evidence of electrical behaviour, installed firmware, physical motion or stopping, or of any qualification (SW §32.8). A
zero target on the wire is not a stopped wheel; both are reported, and the wheel is a synthetic model.
"""

from __future__ import annotations

import json
import math
import time

import pytest

from billiebot_interfaces.msg import BaseStatus, MotionChainStatus, MotionCommand, SafetyStatus
from billiebot_tests.e2_harness.chain import (CYCLE, FRONT, GATEWAY, LATENCY, MANUAL, MAP, NAVIGATION, NONE, POWER, STOP_BOUND, SUPERVISOR_CYCLE,
                                              Chain, stamp_s)
from billiebot_tests.e2_harness.drivers import HostFaults, events, qualified_inputs, replies, repository_inputs

S, C = SafetyStatus, MotionChainStatus


@pytest.fixture
def chain(procs, run_dir, domain, evidence):
    made = []

    def make(**kw):
        c = Chain(procs, run_dir, domain, evidence, **kw)
        made.append(c)
        return c
    yield make
    for c in made:
        c.up.close()


def targets(trace, start=0.0, end=math.inf):
    return [x for t, c, x in trace if c == "m" and start <= t < end]


def final(trace, w):
    """The last non-zero target of a window."""
    return [x for x in targets(trace, w["start"], w["end"]) if x != (0, 0)][-1]


# ------------------------------------------------------------------------------------- controls
def test_manual_and_navigation_controls(chain, evidence):
    """The positive controls: exact wire targets of both sources, the unselected source without effect, separate evidence for
    the six items of V2-SAF-011, and orderly ends. Before each request the commands were already being published."""
    c = chain()
    up = c.up
    up.speed.update(manual=(-0.15, -0.6), navigation=(0.5, 2.0))
    time.sleep(0.5)
    assert c.status().system_mode == S.MODE_MONITORING and not any(c.base().target_cpf)
    m = c.status().motion_status
    assert (m.software_motion_authorization, m.motor_power_availability) == (C.MOTION_AUTH_NOT_AUTHORIZED, C.MOTOR_POWER_NOT_SENSED)
    assert m.command_acceptance == C.ACCEPTANCE_NOT_ACCEPTED and m.measured_motion == C.MEASURED_CESSATION_CONFIRMED
    c.drive(MANUAL, (0.15, 0.6), 0.8, "manual")                              # navigation keeps publishing
    s, b = c.status(), c.base()
    assert (s.system_mode, s.active_source.value, s.mission_id) == (S.MODE_MANUAL, MANUAL, "") and s.active_envelope.max_linear_velocity == 0.15
    m = s.motion_status
    assert (m.command_acceptance, m.mission_authorization, m.software_motion_authorization, m.motor_power_availability, m.execution_acknowledgement,
            m.measured_motion) == (C.ACCEPTANCE_ACCEPTED, C.MISSION_AUTH_NONE, C.MOTION_AUTH_AUTHORIZED, C.MOTOR_POWER_NOT_SENSED,
                                   C.ACK_COMMAND_ACKNOWLEDGED, C.MEASURED_MOVING)
    assert b.driver_state == BaseStatus.STATE_ACTIVE and b.motor_power == BaseStatus.MOTOR_POWER_NOT_SENSED
    c.release(MANUAL)
    _, stopped = c.until(lambda s: s.stop_evidence.measured_cessation == s.stop_evidence.CESSATION_CONFIRMED, 3.0, "measured cessation", after=time.time() - 0.1)
    e = stopped.stop_evidence
    assert e.authorization_revoked and e.navigation_cancellation == e.NAVIGATION_CANCEL_NOT_APPLICABLE and e.cessation_delay > 0
    c.until(lambda s: s.stop_evidence.zero_command == s.stop_evidence.ZERO_ACKNOWLEDGED, 1.0, "acknowledged zero", after=time.time() - 0.5)
    assert c.status().motion_status.execution_acknowledgement == C.ACK_ZERO_COMMAND_ACKNOWLEDGED
    c.drive(NAVIGATION, (0.5, 2.0), 0.8, "navigation")                       # manual keeps publishing
    s = c.status()
    assert (s.system_mode, s.active_source.value, s.mission_id) == (S.MODE_MISSION, NAVIGATION, "mission-1")
    assert s.motion_status.mission_authorization == C.MISSION_AUTH_AUTHORIZED
    c.release(NAVIGATION)
    time.sleep(0.3)
    assert c.status().stop_evidence.navigation_cancellation == s.stop_evidence.NAVIGATION_CANCEL_UNKNOWN    # nobody reported one
    assert c.close_session().accepted and not c.latched()                    # release, then closure: nothing latches
    trace = c.finish()
    # Independent arithmetic: v 0.15 and w 0.6 keep their ratio; 0.5 and 2.0 are scaled together to 0.25 m/s at the faster wheel.
    per = 2 * math.pi * 0.034 / 2000 / 0.033                                 # [m/s] per count/frame
    for w, (v, om) in zip(c.windows, ((0.15, 0.6), (0.5, 2.0))):
        k = min(1.0, 0.20 / v if w["source"] == NAVIGATION else 1.0, (0.80 if w["source"] == NAVIGATION else 0.60) / om, 0.25 / (v + om * 0.155))
        left, right = final(trace, w)
        assert abs(left * per - k * (v - om * 0.155)) <= 1.5 * per and abs(right * per - k * (v + om * 0.155)) <= 1.5 * per, (w["name"], left, right)
        assert max(left, right) * per <= 0.25 and (left + right) / 2 * per <= 0.20 + 1e-12 and (right - left) * per / 0.31 <= 0.80 + 1e-12
        evidence.set(**{f"target_{w['name']}": f"{left},{right}"})
    # SVO-SAF-003: opposite signs were on offer from the unselected source all the time
    assert all(l + r >= 0 for l, r in targets(trace))
    # the producers of the chain, from the graph
    used = [json.loads(x) for x in c.provider.with_suffix(".used.jsonl").read_text().splitlines()]
    assert {u["data_source"] for u in used} == {"MOCK"} and all(all(u["production_reasons"].values()) for u in used)


@pytest.mark.parametrize("case", ["repository", "synthetic-inputs"])
def test_production_eligibility_refuses_every_mode(chain, evidence, case):
    """Without the synthetic provider: the repository configuration, and the driver's direction-qualified synthetic inputs, refuse a
    request whose other conditions are met; nothing moves whatever is published. The four calibration gates stay inhibited."""
    c = chain(eligible={}, inputs=repository_inputs() if case == "repository" else None, wait=False)
    c.until(lambda s: s.epoch > 0, 60.0, "supervisor status")
    c.open()
    c.clear()
    c.up.mission = ("mission-1", True)
    c.until(lambda s: all(x.state in (1, 3) for x in s.conditions if x.condition_id in ("C1", "C2", "C3", "C7", "C8")), 30.0, "common conditions")
    c.up.speed.update(manual=(0.1, 0.0), navigation=(0.1, 0.0))
    time.sleep(3.2)
    for source in (MANUAL, NAVIGATION):
        r = c.request(source)
        assert not r.accepted and any(x.startswith("C6: ") and "not authorized by the physical qualification record" in x for x in r.reasons), list(r.reasons)
        failed = {x.split(":")[0] for x in r.reasons}
        assert failed == ({"C5", "C6"} | ({"C10"} if source == NAVIGATION else set()) if case == "repository" else {"C6"} | ({"C10"} if source == NAVIGATION else set())), failed
    time.sleep(0.5)
    ident = c.running["supervisor"].identity()
    assert not c.status().qualification.manual_authorized and not c.status().qualification.mission_authorized
    if case == "repository":
        assert not any(g["satisfied"] for g in ident["status"]["calibration_gates"].values()) and len(ident["status"]["calibration_gates"]) == 4
        assert ident["status"]["qualification"]["record_status"] == "RECORD_NOT_ESTABLISHED"
        assert c.base().measured_valid and c.up.seen["/odom"]                # wheels are measured although nothing may drive them
    trace = c.finish()
    assert set(targets(trace)) <= {(0, 0)} and all(m.linear_velocity == m.angular_velocity == 0.0 and m.source.value == NONE and not m.lease_present
                                                   for _, m in c.up.seen["/motion/cmd_authorized"])


# ------------------------------------------------------------------------------ C1 to C14 at run time
#: producer that stops -> (condition, limit [s], latched codes)
SILENCE = {"heartbeat": ("C1", 2.0, {"FLT-SUP-LOSS"}), "power": ("C5", 2.0, set()), "mission": ("C9", 3.0, set()),
           "pose": ("C10", 2.0, set()), "tf": ("C10", 0.2, set()), "ekf": ("C10", 0.2, set()), "location": ("C10", 3.0, set()),
           "scan": ("C11", 0.5, set()), "costmaps": ("C11", 3.0, set()), "node:controller_server": ("C11", 3.0, set()),
           "dog": ("C12", 1.0, set()), "node:oakd_detector": ("C12", 3.0, set()), "node:thermal_camera": ("C14", 3.0, set())}
#: age that a healthy sample already states about its evidence; the limit applies to the sum
STATED = {"costmaps": 0.5, "dog": 0.05}
NAMES = {"C10": "CND-LOC", "C11": "CND-LIDAR", "C12": "CND-DOG-AWARENESS", "C14": "CND-PI-LINK", "C5": "CND-PWR-INVALID", "C1": "FLT-SUP-LOSS", "C9": "C9"}
GROUPS = {"fast": ["scan", "ekf", "tf"], "supervision-and-dog": ["heartbeat", "dog"], "power-and-pose": ["power", "pose"],
          "three-seconds-a": ["mission", "location"], "three-seconds-b": ["costmaps", "node:controller_server"],
          "three-seconds-c": ["node:oakd_detector", "node:thermal_camera"]}


@pytest.mark.parametrize("group", sorted(GROUPS))
def test_an_input_that_goes_silent_withdraws_navigation(chain, evidence, group):
    """SVO-SAF-015: one producer at a time stops, three trials each. Its condition is false within its limit plus one supervisor cycle of
    the last sample; the others stay satisfied. When it comes back nothing resumes; a new request moves again."""
    c = chain()
    late = {}
    for name in GROUPS[group]:
        cid, limit, codes = SILENCE[name]
        limit -= STATED.get(name, 0.0)
        for k in range(3):
            c.drive(NAVIGATION, seconds=0.25 + 0.037 * k, name=f"{name}-{k}")
            c.up.silent.add(name)
            time.sleep(0.01)
            last = c.up.times[name][-1]
            c.forbid(last + limit + STOP_BOUND + LATENCY)
            t, s = c.until(lambda s: c.condition(cid, s).state != 1, limit + 3.0, f"{cid} false", after=last)
            late.setdefault(name, []).append(round(t - last - limit, 4))
            assert 0.0 < t - last - limit + 0.002 <= SUPERVISOR_CYCLE + LATENCY, (name, t - last)
            assert NAMES[cid] in s.stop_evidence.cause and {f.code for f in s.latched_faults} == codes, s.stop_evidence.cause
            assert s.system_mode == (S.MODE_FAULT_LATCHED if codes else S.MODE_MONITORING)
            others = [x.condition_id for x in s.conditions if x.state not in (1, 3) and x.condition_id not in (cid, "C2")]
            assert not others or name in ("dog", "node:oakd_detector"), others
            c.trial(name, last, limit, criterion={"SVO-NAV-012": ("zero_executed", 0.67)} if name == "scan" else {})
            r = c.request(NAVIGATION)
            assert not r.accepted and any(x.startswith(f"{cid}: ") for x in r.reasons), list(r.reasons)
            c.up.silent.discard(name)
            if codes:
                c.until(lambda s: c.condition("C1", s).state == 1, 5.0, "heartbeat again", after=time.time())
                assert not c.request(NAVIGATION).accepted                   # still latched
                c.clear(codes)
            time.sleep(0.4)
            assert c.status().active_source.value == NONE                   # no automatic pickup
    trace = c.finish()
    c.timing(trace)
    evidence.set(condition_false_after_limit_s=json.dumps(late, sort_keys=True), **{                  # without the allowance above
        "criterion SVO-SAF-015 condition false <= limit + 0.100": "NOT MET" if any(x > SUPERVISOR_CYCLE for v in late.values() for x in v) else "MET"})


#: what a producer says -> condition; the withdrawal takes one message and one supervisor cycle
CONTENT = [("power", dict(validity=3), "C5"), ("power", dict(calibration_basis=2), "C5"), ("power", dict(measurement_age=1.2), "C5"),
           ("mission", dict(mission_id="mission-2"), "C9"), ("mission", dict(mission_active=False), "C9"),
           ("location", dict(map_identity="other-map"), "C10"), ("location", dict(confirmed_session_id="earlier"), "C10"),
           ("pose", {"pose.covariance": [0.0231] + [0.0] * 35}, "C10"), ("costmaps", dict(local_current=False), "C11"),
           ("node:bt_navigator", dict(state=2), "C11"), ("dog", dict(presence=0, presence_reason="camera covered"), "C12"),
           ("dog", {"presence_time.age": 1.3}, "C12"), ("node:oakd_detector", dict(state=4), "C12")]


@pytest.mark.parametrize("half", [0, 1])
def test_an_input_that_says_no_withdraws_navigation(chain, half):
    """The same conditions falsified by content while the messages keep coming."""
    c = chain()
    for name, change, cid in CONTENT[half::2]:
        c.drive(NAVIGATION, seconds=0.2, name=f"{name}-{cid}-{next(iter(change))}")
        period = c.up.PERIODS[name]
        t0 = time.time()
        c.up.over[name] = change
        c.forbid(t0 + period + STOP_BOUND + LATENCY)
        _, s = c.until(lambda s: s.system_mode != S.MODE_MISSION, period + 2.0, f"{cid} false", after=t0)
        assert NAMES[cid] in s.stop_evidence.cause and not s.latched_faults, (name, s.stop_evidence.cause)
        c.trial(f"{name}:{next(iter(change))}", t0, period)
        del c.up.over[name]
        time.sleep(0.3)
    c.timing(c.finish())


def test_a_sensor_driver_that_falls_silent_withdraws_either_source(chain):
    """C3 with the real producer: the Sensor Nano driver is stopped by SIGKILL while a source drives. Limit 3.0 s, latched."""
    c = chain()
    for source in (NAVIGATION, MANUAL):
        c.drive(source, seconds=0.3)
        c.kill("sensor_nano_driver")
        last = time.time()                                                   # its last status is at most 1 s older
        c.forbid(last + 3.0 + STOP_BOUND + LATENCY)
        _, s = c.until(lambda s: "FLT-ROLE-SENSOR" in {f.code for f in s.latched_faults}, 4.5, "FLT-ROLE-SENSOR", after=last)
        assert c.condition("C3", s).state != 1 and "Sensor Nano status" in s.stop_evidence.cause
        c.trial("sensor-driver", last, 3.0)
        c.start("sensor_nano_driver")
        c.clear()
        c.settle()
    c.timing(c.finish())


def test_a_command_source_that_falls_silent_gets_zero(chain):
    """The source stops publishing, three trials each; authorization goes on. The arbiter's freshness limit of 0.25 s ends motion
    (AN-08: 0.32 s), nothing is latched, and no command is made up while the source is silent."""
    c = chain()
    for source, name in ((NAVIGATION, "navigation"), (MANUAL, "manual")):
        for k in range(3):
            c.drive(source, seconds=0.3 + 0.017 * k)
            c.up.speed[name] = None
            time.sleep(0.01)
            last = c.up.times[name][-1]
            c.forbid(last + 0.25 + STOP_BOUND + LATENCY)
            c.trial(f"source-{name}", last, 0.25)
            time.sleep(1.0)
            s, b = c.status(), c.base()
            assert s.active_source.value == source and not s.latched_faults and s.system_mode in (S.MODE_MISSION, S.MODE_MANUAL)
            assert not any(b.target_cpf) and s.motion_status.measured_motion != C.MEASURED_MOVING
            c.release(source)
            c.settle()
    c.timing(c.finish())


def test_manual_needs_no_navigation_evidence_and_loses_nothing_with_it(chain):
    """Everything that only navigation needs is absent: navigation is refused with each reason, manual driving works."""
    c = chain()
    c.up.silent |= {n for n, (cid, _, _) in SILENCE.items() if cid in ("C9", "C10", "C11", "C12", "C14")}
    time.sleep(3.3)
    r = c.request(NAVIGATION)
    assert not r.accepted and {x.split(":")[0] for x in r.reasons} == {"C9", "C10", "C11", "C12", "C14"}, list(r.reasons)
    c.drive(MANUAL, (0.10, 0.0), 1.0)
    assert {x.condition_id for x in c.status().conditions if x.state == 3} == {"C9", "C10", "C11", "C12", "C14"}
    assert final(c.finish(), c.windows[0]) == (31, 31)                       # nearest to 0.10 m/s; the limit is 0.15


# --------------------------------------------------------------------------- process loss (SVO-SAF-004, -005)
@pytest.mark.parametrize("who", ["supervisor", "arbiter", "motor_nano_driver"])
def test_a_process_that_dies_ends_motion_and_its_restart_starts_none(chain, evidence, who):
    """Three trials of SIGKILL, with both sources still publishing. Supervisor: lease validity 0.30 s; arbiter: command
    freshness 0.25 s; driver: the simulated firmware's auto-stop. Each restarted process stays inhibited until a fault has been
    cleared and motion requested again."""
    c = chain()
    # The restarted publisher and the endpoint of the dead one coexist until the DDS lease ends: a publisher conflict, by design.
    code = {"supervisor": "FLT-SUP-RESTART", "arbiter": "FLT-ARB-PUBLISHER", "motor_nano_driver": "FLT-BASE-RESTART"}[who]
    also = {"supervisor": {"FLT-ARB-PUBLISHER"}, "arbiter": set(), "motor_nano_driver": {"FLT-BASE-COMM"}}[who]
    for k in range(3):
        c.drive((NAVIGATION, MANUAL, NAVIGATION)[k], (0.10, 0.0), 0.3 + 0.041 * k, f"{who}-{k}")
        t = c.kill(who)
        limit = {"supervisor": 0.30, "arbiter": 0.25, "motor_nano_driver": 0.0}[who]
        c.forbid(t + limit + STOP_BOUND + LATENCY)
        c.trial(who, t, limit, path=2 * CYCLE + 0.02 if who != "motor_nano_driver" else 0, no_zero=who == "motor_nano_driver",
                criterion={"supervisor": {"SVO-SAF-004": ("arbiter_zero_published", 0.30 + CYCLE), "SVO-SAF-019 motion end": ("measured_cessation", 0.30)},
                           "arbiter": {"SVO-SAF-004": ("zero_executed", 0.25 + CYCLE), "SVO-SAF-019 motion end": ("measured_cessation", 0.25)}}.get(who, {}))
        time.sleep(1.0)
        if who != "supervisor":
            _, s = c.until(lambda s: s.system_mode == S.MODE_FAULT_LATCHED, 3.0, "latched", after=t)
        c.start(who)
        _, s = c.until(lambda s: code in {f.code for f in s.latched_faults}, 30.0, code, after=t + 1.0)
        if who == "motor_nano_driver":
            c.until(lambda b: b.driver_state == b.STATE_INHIBITED, 30.0, "restarted driver", "/base/status", after=t + 1.0)
        time.sleep(1.0)
        assert c.latched() <= {code} | also and c.status().active_source.value == NONE
        if who == "supervisor":
            c.recover()
        c.clear()
        c.settle()
    trace = c.finish()
    out = c.timing(trace)
    if who == "motor_nano_driver":
        stops = [t for t, e in events(c.motor, "AUTO_STOP")]
        for x in c.trials:
            last = [t for t, cmd, _ in trace if cmd == "m" and t <= x["event"] + 0.05][-1]
            stop = next(t for t in stops if t > last)
            assert 0.5 < stop - last <= 0.52
    evidence.set(process=who, trials=len(out[who]))


def test_orderly_shutdown_of_the_supervisor_ends_motion_at_once(chain):
    c = chain()
    c.drive(NAVIGATION, seconds=0.4)
    t = time.time()
    c.running["supervisor"].process.proc.send_signal(2)
    c.forbid(t + 0.5)
    time.sleep(1.5)
    stop = next(stamp_s(m.header) for _, m in c.up.seen["/safety/motion_authorization"] if m.source.value == NONE and stamp_s(m.header) > t)
    c.start("supervisor")
    _, s = c.until(lambda s: s.epoch > 0 and s.system_mode in (S.MODE_MONITORING, S.MODE_FAULT_LATCHED), 30.0, "restart", after=t + 1.5)
    assert "FLT-SUP-RESTART" in {f.code for f in s.latched_faults}           # the mission was still executing
    trace = c.finish()
    zero = next(x for x, cmd, y in trace if cmd == "m" and y == (0, 0) and x > stop - 0.01)
    assert zero - stop <= STOP_BOUND - SUPERVISOR_CYCLE + LATENCY


# --------------------------------------------------------------------------------------- hold (C13)
def test_proximity_hold_and_restriction_for_both_sources(chain, evidence):
    """OD-INC4-03. The dog approaches while navigation drives, then while an operator drives: 2.0 m restriction, 0.6 m hold. The hold outlasts
    the end of the mission, a lost position and a session; its release moves nothing that was sent before it."""
    c = chain()
    c.drive(NAVIGATION, (0.20, 0.0), 0.6, "navigation")
    c.up.positions = 1.9
    t_near = time.time()
    time.sleep(0.8)
    assert c.status().active_envelope.envelope_id == 2 and list(c.base().target_cpf) == [30, 30]
    c.up.positions = 0.59
    t_hold = time.time()
    c.forbid(t_hold + 0.2 + STOP_BOUND - SUPERVISOR_CYCLE + LATENCY)
    c.trial("hold", t_hold, 0.2)
    _, s = c.until(lambda s: s.proximity_hold_active, 1.0, "hold", after=t_hold)
    time.sleep(0.4)
    s = c.status()
    assert (s.system_mode, s.active_envelope.envelope_id, s.active_envelope.max_linear_velocity) == (S.MODE_MISSION, 4, 0.0)
    # the mission ends; the hold stays; navigation is refused, manual driving is authorized with ZERO
    r = c.up.call("release", source=NAVIGATION, caller="mission_manager", session_id=c.up.session, mission_id="mission-1", reason="cancelled")
    assert r.accepted
    time.sleep(0.4)
    r = c.request(NAVIGATION)
    assert not r.accepted and "proximity hold active" in list(r.reasons)
    c.up.speed["manual"] = (0.10, 0.0)
    r = c.request(MANUAL)
    assert r.accepted and c.until(lambda s: s.system_mode == S.MODE_MANUAL, 1.0, "manual", after=time.time() - 0.2)[1].active_envelope.envelope_id == 4
    time.sleep(0.5)
    # contradicted by current evidence, then not known, then unconfirmed by a wrong session
    confirm = lambda **kw: c.up.call("confirm", **{"caller": GATEWAY, "session_id": c.up.session, "operator_action_evidence": "e2: area clear", **kw})   # noqa: E731
    assert not confirm().accepted
    c.up.positions = None
    time.sleep(1.4)
    assert c.status().proximity_hold_active and not confirm(session_id="other").accepted and not confirm(operator_action_evidence="").accepted
    old = c.up.bound
    t_release = time.time()
    r = confirm()
    assert r.accepted and not r.hold_active
    c.windows.append({"start": t_release, "end": math.inf, "name": "manual-after-hold", "source": MANUAL})
    # commands of the interval before the release are refused for good, whenever they come
    c.until(lambda b: any(b.target_cpf), 2.0, "manual motion under the running authorization", "/base/status", after=t_release)
    c.up.over["manual"] = {"interruption": old[1]}
    t_old = time.time()
    c.forbid(t_old + 0.1 + 0.25 + STOP_BOUND + LATENCY)
    time.sleep(0.8)
    assert not any(c.base().target_cpf) and c.status().system_mode == S.MODE_MANUAL
    del c.up.over["manual"]
    c.up.call("release", source=MANUAL, caller=GATEWAY, session_id=c.up.session, reason="e2")
    # clearance by observation: 3 s beyond 0.9 m, restarted by one lost position
    c.up.positions = 0.3
    c.until(lambda s: s.proximity_hold_active, 1.0, "second hold", after=time.time())
    c.up.positions = 0.95
    t_clear = time.time()
    time.sleep(2.0)
    c.up.positions = None
    time.sleep(0.5)
    c.up.positions = 0.95
    t_again = time.time()
    t, _ = c.until(lambda s: not s.proximity_hold_active, 6.0, "observed clearance", after=t_again)
    assert 3.0 - 0.06 <= t - t_again <= 3.0 + 0.2 + 0.2 + LATENCY and t - t_clear > 5.0
    c.up.positions = 1.5
    time.sleep(0.4)
    c.drive(MANUAL, (0.15, 0.0), 0.8, "manual-near-dog")
    trace = c.finish()
    assert final(trace, c.windows[0]) == (30, 30) and max(targets(trace, t_near + 0.2 + STOP_BOUND + LATENCY, c.windows[0]["end"])) == (30, 30)
    assert final(trace, c.windows[1]) == (31, 31) and final(trace, c.windows[2]) == (30, 30)
    assert max(targets(trace, c.windows[0]["start"], t_near)) == (61, 61)
    c.timing(trace)
    evidence.set(observed_clearance_s=round(t - t_again, 3), footprint_front_m=FRONT)


def test_a_receiver_that_misses_a_whole_hold_still_drops_older_commands(chain, run_dir):
    """OD-INC4-01. The arbiter's or the driver's executor starts no callback while a hold begins and is released. Its queues (depth 1)
    then contain only messages from after the release and one command. Upstream bound its commands to the old interval: no motion."""
    host = {n: HostFaults(run_dir, n) for n in ("arbiter", "motor_nano_driver")}
    env = {"motor_nano_driver": host["motor_nano_driver"].env}
    c = chain(wait=False, env=env)
    c.ready()
    c.drive(NAVIGATION, seconds=0.4, name="driver-stalled")
    before = c.status().interruption
    t = time.time()
    host["motor_nano_driver"].stall()
    c.up.positions = 0.4
    c.forbid(t + 0.30 + STOP_BOUND + LATENCY)
    c.until(lambda s: s.proximity_hold_active, 1.0, "hold", after=t)
    s = c.status()
    # Without the driver's status, C4 ends the authorization after 0.5 s: a latched communication fault, as designed.
    _, s = c.until(lambda s: "FLT-BASE-COMM" in {f.code for f in s.latched_faults}, 2.0, "driver silence", after=t)
    c.up.positions = None
    host["motor_nano_driver"].release()
    time.sleep(1.2)
    assert c.status().interruption >= before + 2 and not any(c.base().target_cpf)
    assert c.up.call("confirm", caller=GATEWAY, session_id=c.up.session, operator_action_evidence="e2").accepted
    c.clear()
    c.settle()
    # An upstream pipeline that has not noticed the new interval gets no motion under a new authorization.
    frozen = dict(lease_epoch=c.up.bound[0], interruption=before)
    c.up.over["context"] = frozen
    c.up.emit("context")
    r = None
    end = time.monotonic() + 10
    while time.monotonic() < end and not (r := c.request(NAVIGATION)).accepted:
        time.sleep(0.1)
    assert r.accepted, list(r.reasons)
    t_grant = time.time()
    time.sleep(1.0)
    assert c.status().system_mode == S.MODE_MISSION and not any(c.base().target_cpf)
    del c.up.over["context"]
    # The stalled driver kept a target for the validity of its last lease, by its own clock; windows judge this run.
    c.windows.append({"start": time.time(), "end": math.inf, "name": "bound-again", "source": NAVIGATION})
    c.up.emit("context")
    c.until(lambda b: any(b.target_cpf), 2.0, "motion once the producer is bound", "/base/status", after=t_grant + 1.0)
    time.sleep(0.4)
    c.finish(oracle=False)


@pytest.mark.parametrize("who", ["supervisor", "arbiter"])
def test_a_process_that_is_held_up_resumes_no_motion(chain, run_dir, who):
    """No callback runs for 1.5 s while messages queue up, twice. The receivers' own limits end motion; what waited in the queues
    counts from the beginning of the gap, and nothing moves until the fault is cleared and motion requested again."""
    host = HostFaults(run_dir, who)
    c = chain(env={who: host.env})
    for k in range(2):
        c.drive((NAVIGATION, MANUAL)[k], seconds=0.4 + 0.03 * k)
        t = time.time()
        host.stall()
        limit = {"supervisor": 0.30, "arbiter": 0.25}[who]
        c.forbid(t + limit + STOP_BOUND + LATENCY)
        c.trial(f"{who}-held-up", t, limit, path=2 * CYCLE + 0.02)
        time.sleep(1.5)
        t = host.release()
        _, s = c.until(lambda s: s.system_mode == S.MODE_FAULT_LATCHED, 2.0, "latched", after=t - 0.6)
        assert ("FLT-BASE-COMM" if who == "supervisor" else "FLT-ARB-PUBLISHER") in {f.code for f in s.latched_faults}, s.latched_faults
        time.sleep(0.6)
        assert not any(c.base().target_cpf)
        c.clear()
        c.settle()
    c.timing(c.finish())


# ---------------------------------------------------------------------- publishers (SVO-SAF-002)
def test_a_second_or_missing_publisher_latches_and_inhibits(chain, evidence):
    """SVO-SAF-002: a rogue publisher of IF-ROS-03 with and without messages and one of IF-ROS-04; discovery delay reported apart."""
    from billiebot_common.qos import NOMINAL_RATE_HZ, q_cmd
    from billiebot_interfaces.msg import MotionAuthorization
    c = chain()
    node, delays = c.up.node, {}
    for name, kind, topic, talk in (("silent", MotionCommand, "/motion/cmd_authorized", False), ("talking", MotionCommand, "/motion/cmd_authorized", True),
                                    ("lease", MotionAuthorization, "/safety/motion_authorization", False)):
        c.drive(NAVIGATION, seconds=0.4, name=name)
        t0 = time.time()
        rogue = node.create_publisher(kind, topic, q_cmd(NOMINAL_RATE_HZ[topic]))
        found = None
        c.forbid(t0 + 1.0 + STOP_BOUND + LATENCY)
        while time.time() < t0 + 2.0:
            if found is None and node.count_publishers(topic) > 1:
                found = time.time()
            if talk:
                m = MotionCommand(linear_velocity=0.2, lease_present=True, lease_epoch=c.status().epoch, lease_sequence=2**40, input_present=True, input_age=0.0)
                m.header.stamp, m.source.value = node.get_clock().now().to_msg(), NAVIGATION
                rogue.publish(m)
            if c.status().system_mode == S.MODE_FAULT_LATCHED:
                break
            time.sleep(0.02)
        t, s = c.until(lambda s: "FLT-ARB-PUBLISHER" in {f.code for f in s.latched_faults}, 1.0, "publisher latch", after=t0)
        assert t - t0 <= 1.0 + SUPERVISOR_CYCLE                              # SVO-SAF-002, no allowance
        _, b = c.until(lambda b: b.driver_state == b.STATE_INHIBITED, 1.0, "driver inhibited", "/base/status", after=t0)
        c.trial(f"publisher-{name}", t0, 1.0)
        delays[name] = {"latched": round(t - t0, 4), "discovered_by_the_test": None if found is None else round(found - t0, 4)}
        assert not c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-ARB-PUBLISHER"]).accepted    # the cause persists
        node.destroy_publisher(rogue)
        time.sleep(0.5)
        assert "FLT-ARB-PUBLISHER" in c.latched()
        c.clear()
        c.settle()
    c.timing(c.finish(oracle=False))
    evidence.set(publisher_conflict_s=json.dumps(delays, sort_keys=True))


# ------------------------------------------------------------------ motion consistency (SVO-MOB-014, SAF-012)
def moving(name, n, **params):
    clear = params.pop("clear", None)
    return {"fault": name, "trigger": {"at_moving_frame": n}, "params": params, **({"clear": {"duration_us": clear}} if clear else {})}


@pytest.mark.parametrize("name, fault, code, wheel, limit", [
    ("stall-left", moving("wheel_stall", 30, wheel="left"), "FLT-BASE-NOMOTION", 0, 1.0), ("stall-both", moving("wheel_stall", 30), "FLT-BASE-NOMOTION", None, 1.0),
    ("overspeed-right", moving("external_motion", 30, wheel="right", counts_per_s=2400), "FLT-BASE-TRACK", 1, 0.3),
    ("reversed-left", moving("reversed_feedback_sign", 30, wheel="left"), "FLT-BASE-TRACK", 0, 0.3)])
def test_measured_motion_that_contradicts_the_target(chain, evidence, name, fault, code, wheel, limit):
    """The simulator changes one wheel under a running authorization at a fixed frame. The driver detects it from encoder replies, inhibits
    itself and the supervisor latches. The limit starts at the first contradicting frame; a frame has 33 ms and a sample one cycle."""
    c = chain(motor_faults=[{**fault, "clear": {"duration_us": 4_000_000}}])
    c.drive(NAVIGATION, seconds=0.0, name=name)
    t, s = c.until(lambda s: code in {f.code for f in s.latched_faults}, 6.0, code)
    detail = next(f for f in s.latched_faults if f.code == code)
    b = c.base()
    flags = {"FLT-BASE-NOMOTION": b.no_motion_events, "FLT-BASE-TRACK": b.tracking_events}
    assert flags[code] >= 1 and "counts/frame" in detail.detail
    c.windows[-1]["end"] = t + LATENCY
    time.sleep(0.5)
    assert c.status().active_source.value == NONE
    if "BASE-NOMOTION" in code:
        assert "motor power is not sensed" in detail.reason
    time.sleep(3.6)
    c.up.speed["navigation"] = None
    c.clear()
    c.settle()
    c.drive(NAVIGATION, seconds=0.5, name="after-clear")
    trace = c.finish()
    onset = events(c.motor, "FAULT_ACTIVATED")[0][0]
    zero = next(x for x, cmd, y in trace if cmd == "m" and y == (0, 0) and x > onset)
    # reversal and overspeed need a few frames to exceed the bound: the wheel model has 80 ms, the controller reacts in 33 ms
    slack = {"stall-left": 0.08, "stall-both": 0.08, "overspeed-right": 0.0, "reversed-left": 0.35}[name]
    assert limit - CYCLE <= zero - onset <= limit + slack + 3 * CYCLE + LATENCY, zero - onset
    evidence.set(onset_to_zero_s=round(zero - onset, 4), onset_to_latch_s=round(t - onset, 4),
                 **({f"criterion SVO-MOB-014 zero <= {limit + CYCLE:.3f}": "MET" if zero - onset <= limit + CYCLE else "NOT MET"}
                    if code == "FLT-BASE-NOMOTION" else {}))                 # the criterion names no limit for FLT-BASE-TRACK


@pytest.mark.parametrize("case", ["never-authorized", "after-a-stop"])
def test_wheels_that_turn_without_a_command(chain, evidence, case):
    """SVO-SAF-012, SVO-MOB-014: the wheels are turned from outside while inhibited, or do not stop after a release. The alert states that
    software cannot remove motor power."""
    push = {"fault": "external_motion", "params": {"wheel": "both", "counts_per_s": 400}, "clear": {"duration_us": 5_000_000}}
    c = chain(motor_faults=[{**push, "trigger": {"at_command": 500} if case == "never-authorized" else {"at_moving_frame": 40}}])
    if case == "after-a-stop":
        c.drive(NAVIGATION, (0.05, 0.0), 1.2)
        t_stop = c.release(NAVIGATION)
    _, s = c.until(lambda s: "FLT-BASE-UNCMD" in {f.code for f in s.latched_faults}, 40.0, "FLT-BASE-UNCMD")
    t = next(stamp_s(m.header) for _, m in c.up.seen["/safety/status"] if "FLT-BASE-UNCMD" in {f.code for f in m.latched_faults})
    text = next(f.reason for f in s.latched_faults if f.code == "FLT-BASE-UNCMD")
    assert "software cannot remove motor power" in text and "physical intervention" in text
    assert not c.request(MANUAL).accepted
    r = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-BASE-UNCMD"])
    assert not r.accepted                                                    # they still turn
    assert c.status().motion_status.measured_motion == C.MEASURED_MOVING
    if case == "after-a-stop":
        c.until(lambda s: s.stop_evidence.measured_cessation == s.stop_evidence.CESSATION_NOT_CONFIRMED, 4.0, "no cessation", after=t_stop + 2.5)
    time.sleep(5.5)
    c.clear()
    trace = c.finish()
    onset = events(c.motor, "FAULT_ACTIVATED")[0][0] if case == "never-authorized" else next(
        x for x, cmd, y in trace if cmd == "m" and y == (0, 0) and x > t_stop)
    assert 0.3 - CYCLE <= t - onset <= 0.3 + 4 * CYCLE + LATENCY, t - onset
    if case == "never-authorized":
        assert set(targets(trace)) == {(0, 0)}
    evidence.set(onset_to_latch_s=round(t - onset, 4),
                 **{"criterion SVO-MOB-014 latch <= 0.333": "MET" if t - onset <= 0.3 + CYCLE else "NOT MET"})


# ------------------------------------------------------------------------- stop, latches, serial faults
def test_software_stop_timing_and_latches_across_a_supervisor_restart(chain, evidence):
    """Ten software stops with motion at different phases; the latch and its reason survive a crash of the supervisor."""
    c = chain()
    for k in range(10):
        c.drive((MANUAL, NAVIGATION)[k % 2], (0.10, 0.0), 0.15 + 0.013 * k, f"stop-{k}")
        t = time.time()
        assert c.up.call("stop", caller="e2_any_node", reason=f"trial {k}").accepted
        c.forbid(t + 0.17 + LATENCY)
        c.trial("software-stop", t, 0.0, path=0.17, criterion={"SVO-SAF-008": ("zero_executed", 0.17)})
        time.sleep(0.2)
        assert c.latched() == {"FLT-OP-STOP"}
        if k < 9:
            c.clear({"FLT-OP-STOP"})
    kept = c.status().latched_faults[0]
    c.kill("supervisor")
    before = time.time()
    c.start("supervisor")
    _, s = c.until(lambda s: s.epoch > 0 and bool(s.latched_faults), 30.0, "latches after the restart", after=before)
    f = next(f for f in s.latched_faults if f.code == "FLT-OP-STOP")
    assert (f.code, f.time, f.reason, f.detail) == (kept.code, kept.time, kept.reason, kept.detail) and "trial 9" in f.detail
    c.recover(clear=False)
    assert not c.request(MANUAL).accepted
    c.clear()
    c.new_mission()
    c.settle()
    assert c.status().system_mode == S.MODE_MONITORING                       # clearing starts nothing
    c.timing(c.finish())


@pytest.mark.parametrize("boot_ms", [5, 1000])
def test_a_reset_of_the_motor_nano_under_a_running_authorization(chain, evidence, boot_ms):
    """Interval from the reset to the poll that reveals it and to the first zero or silence, and the targets in between."""
    c = chain(motor_faults=[{"fault": "reset", "trigger": {"at_moving_frame": 30}, "params": {"boot_silent_ms": boot_ms}}])
    c.drive(NAVIGATION, seconds=0.0)
    want = {"FLT-BASE-RESTART", "FLT-BASE-COMM"}
    t, s = c.until(lambda s: want & {f.code for f in s.latched_faults}, 6.0, "reset latched")
    c.windows[-1]["end"] = t + LATENCY
    time.sleep(2.5)
    assert c.base().resets_detected == 1 and "FLT-BASE-RESTART" in c.latched()
    r = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=sorted(c.latched()))
    assert not r.accepted                                                    # the driver stays faulted until it is restarted
    trace = c.finish()
    reset = events(c.motor, "RESET")[-1][0]
    after = [(round(x - reset, 4), cmd, y) for x, cmd, y in trace if x > reset]
    nonzero = [a for a in after if a[1] == "m" and a[2] != (0, 0)]
    reveal = next(a[0] for a in after if a[1] == "e")
    assert len(nonzero) <= 1 and all(n[0] <= 4 * CYCLE + LATENCY for n in nonzero)
    evidence.set(reset_to_revealing_poll_s=reveal, reset_to_latch_s=round(t - reset, 4), targets_after_reset=len(nonzero))


@pytest.mark.parametrize("case", ["slow-replies", "partial-write"])
def test_authority_lost_while_the_port_is_busy(chain, run_dir, evidence, case):
    """Loss of the supervisor while every reply takes 12 ms; a target of which the host accepted 4 bytes only (OD-INC3B-01): no byte
    follows it, the zero is not reported as issued, the supervisor latches and the simulated auto-stop ends the previous target."""
    if case == "slow-replies":
        c = chain(motor_faults=[{"fault": "late_reply", "trigger": {"at_moving_frame": 5}, "params": {"delay_ms": 12}}])
        for k in range(3):
            c.drive(NAVIGATION, seconds=0.3 + 0.017 * k)
            t = c.kill("supervisor")
            c.forbid(t + 0.30 + STOP_BOUND + LATENCY)
            c.trial("supervisor-slow-replies", t, 0.30, path=2 * CYCLE + 0.02)
            time.sleep(0.8)
            c.start("supervisor")
            c.until(lambda s: "FLT-SUP-RESTART" in {f.code for f in s.latched_faults}, 30.0, "restart", after=t + 0.8)
            c.recover()
            c.clear()
            c.settle()
        c.timing(c.finish())
        return
    host = HostFaults(run_dir, "motor-host")
    c = chain(env={"motor_nano_driver": host.env})
    c.drive(NAVIGATION, seconds=0.4)
    host.cut_next_target(4)
    t, s = c.until(lambda s: "FLT-BASE-COMM" in {f.code for f in s.latched_faults}, 3.0, "FLT-BASE-COMM")
    c.windows[-1]["end"] = t
    time.sleep(1.0)
    b, s = c.base(), c.status()
    assert b.driver_state == b.STATE_FAULT_COMM and b.zero_command == b.ZERO_NOT_ISSUED and s.stop_evidence.zero_command == s.stop_evidence.ZERO_NOT_ISSUED
    assert s.stop_evidence.measured_cessation == s.stop_evidence.CESSATION_CONFIRMATION_UNAVAILABLE
    assert s.motion_status.measured_motion == C.MEASURED_UNAVAILABLE
    trace = c.finish()
    log = host.log()
    cut = next(i for i, e in enumerate(log) if e.get("fault") == "short_write")
    assert [e for e in log[cut + 1:] if "write" in e] == []
    last = [x for x, cmd, _ in trace if cmd == "m"][-1]
    stop = next(x for x, e in events(c.motor, "AUTO_STOP") if x > last)
    assert 0.5 < stop - last <= 0.52
    evidence.set(auto_stop_after_last_target_s=round(stop - last, 4))


# ---------------------------------------------------------------------------- identities (C7)
def test_a_divergent_host_and_a_late_one(chain, run_dir, evidence):
    """SVO-CFG-004, C7 against C14. The Pi starts late: navigation is refused, manual driving is not affected. Then a Pi with
    another motion-relevant configuration appears: latched, and no request is accepted."""
    other = qualified_inputs(run_dir / "other", accept={**POWER, "drive.wheel_radius": (0.0345, "m", "CAL-ODOM-01")})
    c = chain(absent=("peer",))
    c.drive(MANUAL, (0.10, 0.0), 0.5, "manual-without-pi")
    c.release(MANUAL)
    assert not [m for _, m in c.up.seen["/system/runtime_identity"] if m.host == "pi"]
    r = c.request(NAVIGATION)
    assert not r.accepted and any(x.startswith("C7: ") and "pi" in x for x in r.reasons), list(r.reasons)
    peer = c.start("peer")
    c.drive(NAVIGATION, seconds=0.5, name="navigation-after-the-pi-joined")
    t = time.time()
    # The evidence identity of the run is that of its two hosts. The divergent process is the stimulus: it writes no
    # artifact of its own, and what it published is recorded below.
    c.start("peer", inputs=other, label="divergent", artifact_file="")
    t_latch, s = c.until(lambda s: "FLT-CFG" in {f.code for f in s.latched_faults}, 30.0, "divergence", after=t)
    c.windows[-1]["end"] = t_latch + STOP_BOUND + LATENCY
    f = next(f for f in s.latched_faults if f.code == "FLT-CFG")
    assert "host pi" in f.detail and "motion-relevant" in f.detail
    assert not c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-CFG"]).accepted
    assert not c.request(MANUAL).accepted
    published = {m.configuration_identity.value for _, m in c.up.seen["/system/runtime_identity"] if m.host == "pi"}
    divergent = c.running["peer"].identity()["configuration_sha256"]
    assert published == {peer.identity()["configuration_sha256"], divergent} and len(published) == 2
    evidence.set(divergent_configuration_identity=divergent)
    c.running["peer"] = peer
    c.finish()


def test_a_host_with_another_interface_version_is_refused(chain):
    """SVO-IF-005 (part): the identity of the Pi names interface version 2.0.0. It is a synthetic message; everything that judges it is not."""
    from billiebot_common.qos import Q_LATCHED
    from billiebot_interfaces.msg import RuntimeIdentity
    c = chain()
    c.drive(NAVIGATION, seconds=0.4)
    m = next(m for _, m in c.up.seen["/system/runtime_identity"] if m.host == "pi")
    m.interface_version.version, m.interface_version.definitions_sha256 = "2.0.0", "0" * 64
    publisher = c.up.node.create_publisher(RuntimeIdentity, "/system/runtime_identity", Q_LATCHED)
    t = time.time()
    publisher.publish(m)
    c.forbid(t + 0.1 + STOP_BOUND + LATENCY)
    _, s = c.until(lambda s: "FLT-CFG" in {f.code for f in s.latched_faults}, 3.0, "version conflict", after=t)
    assert "host pi: interface 2.0.0" in next(f.detail for f in s.latched_faults if f.code == "FLT-CFG")
    r = c.request(NAVIGATION)
    assert not r.accepted and any(x.startswith("C7: ") and "interface 2.0.0" in x for x in r.reasons), list(r.reasons)
    c.finish()


def test_the_qos_of_the_live_endpoints(chain):
    """Offered and requested QoS as discovered: every pair is compatible, IF-ROS-03 and -04 have one publisher each."""
    from rclpy.qos import QoSCompatibility, qos_check_compatible
    c = chain()
    node = c.up.node
    seen = {}
    for topic, publisher, readers in (("/safety/motion_authorization", "safety_supervisor", {"motion_arbiter", "motor_nano_driver"}),
                                      ("/motion/cmd_authorized", "motion_arbiter", {"motor_nano_driver"}), ("/base/status", "motor_nano_driver", {"safety_supervisor"}),
                                      ("/sensor_nano/status", "sensor_nano_driver", {"safety_supervisor"}), ("/safety/status", "safety_supervisor", set()),
                                      ("/motion/cmd_manual", None, {"motion_arbiter"}), ("/motion/cmd_nav", None, {"motion_arbiter"}),
                                      ("/operator/heartbeat", None, {"safety_supervisor"})):
        pubs = [e for e in node.get_publishers_info_by_topic(topic)]
        subs = [e for e in node.get_subscriptions_info_by_topic(topic)]
        if publisher:
            assert [e.node_name for e in pubs] == [publisher], topic
        assert readers <= {e.node_name for e in subs}, topic
        for p in pubs:
            for s in subs:
                if s.node_name in readers:
                    result, why = qos_check_compatible(p.qos_profile, s.qos_profile)
                    assert result == QoSCompatibility.OK, (topic, s.node_name, why)
        seen[topic] = [round(e.qos_profile.deadline.nanoseconds * 1e-9, 4) for e in pubs]
    assert seen["/safety/motion_authorization"] == [0.2] and seen["/motion/cmd_authorized"] == [pytest.approx(2 / 30, abs=1e-3)]
    c.finish()
