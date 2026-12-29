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
from billiebot_tests.e2_harness.chain import (CYCLE, FRONT, GATEWAY, LATENCY, MANUAL, MAP, NAVIGATION, NONE, POWER, REPLY, STOP_BOUND,
                                              SUPERVISOR_CYCLE, Chain, stamp_s)
from billiebot_tests.e2_harness import timing
from billiebot_tests.e2_harness.drivers import HostFaults, events, qualified_inputs, replies, repository_inputs, restarts
from billiebot_tests.e2_harness.resets import after_reset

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
        c.close()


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
    assert c.status().stop_evidence.navigation_cancellation == s.stop_evidence.NAVIGATION_CANCEL_CONFIRMED  # by the mission manager, since 4.0.0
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
#: producer that stops -> (condition, limit [s], latched codes). power: the age of the measurement (P-PWR-09), which the supervisor counts itself;
#: that of the status, 2.0 s, is reached later (OD-INC5-01)
SILENCE = {"heartbeat": ("C1", 2.0, {"FLT-SUP-LOSS"}), "power": ("C5", 1.0, set()), "mission": ("C9", 3.0, set()),
           "pose": ("C10", 2.0, set()), "tf": ("C10", 0.2, set()), "ekf": ("C10", 0.2, set()), "location": ("C10", 3.0, set()),
           "scan": ("C11", 0.5, set()), "costmaps": ("C11", 3.0, set()), "node:controller_server": ("C11", 3.0, set()),
           "dog": ("C12", 1.0, set()), "node:oakd_detector": ("C12", 3.0, set()), "node:thermal_camera": ("C14", 3.0, set())}
#: age that a healthy sample already states about its evidence; the limit applies to the sum
STATED = {"costmaps": 0.5, "dog": 0.05, "power": 0.05}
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
            c.trial(name, last, limit, criterion={"scan": {"SVO-NAV-012": ("zero_executed", 0.67)}, "dog": {"AN-08 estimate, dog state": ("zero_executed", 1.17)},
                                                  "heartbeat": {"AN-08 estimate, connection": ("zero_executed", 2.17)}}.get(name, {}))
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
    criteria = timing.Criteria()                                             # without the allowance above
    for name, values in late.items():
        for k, x in enumerate(values):
            criteria.add("SVO-SAF-015", "condition false after the limit", SUPERVISOR_CYCLE, x, LATENCY, f"{name}-{k}")
    evidence.set(condition_false_after_limit_s=json.dumps(late, sort_keys=True), **criteria.properties())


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
            c.trial(f"source-{name}", last, 0.25, criterion={"AN-08 estimate, source silent": ("zero_executed", 0.32)})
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
                criterion={"supervisor": {"SVO-SAF-004": ("arbiter_zero_published", 0.30 + CYCLE), "AN-08 estimate, supervisor lost": ("zero_executed", 0.34),
                                          "SVO-SAF-019 motion ends (arbiter layer)": ("first_stationary_sample", 0.30)},
                           "arbiter": {"SVO-SAF-004": ("zero_executed", 0.25 + CYCLE), "AN-08 estimate, arbiter lost": ("zero_executed", 0.29),
                                       "SVO-SAF-019 motion ends (driver layer)": ("first_stationary_sample", 0.25)},
                           # no encoder reading without the driver: when the wheels stop is not observed, only when the firmware ends the target
                           "motor_nano_driver": {"SVO-SAF-019 firmware layer, target ended": ("auto_stop_after_last_m", 0.5)}}[who])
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
    for x in out[who]:                                                      # the auto-stop is independent of the zero in every case
        assert x["auto_stop_after_last_m"] is None or 0.5 < x["auto_stop_after_last_m"] <= 0.52
        assert x["supervisor_result"].startswith("unavailable") == (who == "supervisor")
        if who == "motor_nano_driver":
            stop = x["firmware_auto_stop"]                                   # everything else comes from the next process
            assert all(y is None or y > stop for y in (x["zero_executed"], x["first_stationary_sample"])), x
        else:
            assert x["first_stationary_sample"] < x["second_stationary_sample"]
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
    c.cap(t_near + 0.2 + STOP_BOUND + LATENCY, 31, name="0.10 m/s near the dog")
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


# ------------------------------------------------------------- the reviewed sequences, end to end (INC4-F01 to -F05)
@pytest.mark.parametrize("d, counts", [(0.4, 0), (1.4, 31)])
def test_one_returning_dog_observation_acts_at_once(chain, d, counts):
    """INC4-F03: manual driving at 0.15 m/s, no dog state for 1.4 s, then exactly one message. 0.4 m: zero; 1.4 m: the near-dog limit."""
    c = chain()
    for k in range(3):
        c.drive(MANUAL, (0.15, 0.0), 0.3, f"returning-{k}")
        c.up.silent.add("dog")
        time.sleep(1.4 + 0.03 * k)
        assert max(c.base().target_cpf) > 40 and c.status().system_mode == S.MODE_MANUAL        # no dog awareness needed
        c.up.positions = d
        t = c.up.emit("dog")
        c.up.positions = None
        c.cap(t + 2 * CYCLE + 0.02 + LATENCY, counts, t + 0.9, f"one observation at {d} m")
        _, s = c.until(lambda s: s.active_envelope.envelope_id == (4 if counts == 0 else 2), 0.5, "protective envelope", after=t)
        time.sleep(0.9)
        s = c.status()
        assert s.system_mode == S.MODE_MANUAL and s.proximity_hold_active == (counts == 0)
        if counts == 0:
            c.forbid(t + 2 * CYCLE + 0.02 + LATENCY)
            time.sleep(0.5)
            assert not any(c.base().target_cpf) and c.up.call("confirm", caller=GATEWAY, session_id=c.up.session, operator_action_evidence="e2").accepted
            c.windows.append({"start": time.time(), "end": math.inf, "name": f"cleared-{k}", "source": MANUAL})
            c.until(lambda b: any(b.target_cpf), 2.0, "motion after the operator's confirmation", "/base/status", after=c.windows[-1]["start"])
        c.release(MANUAL)
        c.up.silent.discard("dog")
        c.settle()
    c.finish()


def test_an_area_clear_loses_against_one_returning_observation(chain):
    """INC4-F03: hold, 1.4 s without dog state, one message at 0.4 m and the confirmation right after it."""
    c = chain()
    c.drive(MANUAL, (0.10, 0.0), 0.3)
    c.up.positions = 0.5
    t = time.time()
    c.forbid(t + 0.2 + STOP_BOUND + LATENCY)
    c.until(lambda s: s.proximity_hold_active, 1.0, "hold", after=t)
    c.up.silent.add("dog")
    confirm = lambda: c.up.call("confirm", caller=GATEWAY, session_id=c.up.session, operator_action_evidence="e2: area clear")     # noqa: E731
    for k in range(3):
        time.sleep(1.4)
        c.up.positions = 0.4
        c.up.emit("dog")
        c.until(lambda s: "0.40 m" in c.condition("C13", s).reason, 0.5, "the observation", after=time.time() - 0.3)
        r = confirm()
        assert not r.accepted and r.hold_active and "0.40 m" in r.reasons[0], list(r.reasons)
    time.sleep(1.1)
    assert not any(c.base().target_cpf) and c.status().proximity_hold_active
    c.windows.append({"start": time.time(), "end": math.inf, "name": "nothing contradicts any more", "source": MANUAL})
    assert confirm().accepted
    time.sleep(0.6)
    c.finish()


def test_a_session_opened_just_after_the_limit_inherits_nothing(chain, evidence):
    """INC4-F04: B is opened, and its heartbeat sent, as soon as A's 2.0 s have passed, with fresh commands of B at once. Five trials.
    Whether the call or another event of the supervisor comes first cannot be forced from outside: every input applies the limit. The
    decision log tells it afterwards (session_open_found_the_expiry); the order as such is established in E1, test_session_expiry_order."""
    c = chain()
    for k in range(5):
        c.drive(MANUAL, (0.10, 0.0), 0.3, f"session-{k}")
        c.up.silent.add("heartbeat")
        time.sleep(0.05)
        last = c.up.emit("heartbeat")
        c.forbid(last + 2.0 + STOP_BOUND + LATENCY)
        time.sleep(max(0.0, last + 2.001 - time.time()))
        for _ in range(20):                                                  # refused while A is still alive
            r = c.up.call("open", caller=GATEWAY, operator_action_evidence="e2: B")
            if r.accepted:
                break
            assert "another session is active" in r.reasons
        assert r.accepted, list(r.reasons)
        c.up.session = r.session_id
        c.up.emit("heartbeat")
        c.up.silent.discard("heartbeat")
        t, s = c.until(lambda s: "FLT-SUP-LOSS" in {f.code for f in s.latched_faults}, 0.5, "FLT-SUP-LOSS", after=last + 1.9)
        assert t - last <= 2.0 + SUPERVISOR_CYCLE + LATENCY and s.active_source.value == NONE
        time.sleep(1.0)                                                       # B's operator keeps the control pressed
        assert not any(c.base().target_cpf) and c.latched() == {"FLT-SUP-LOSS"}
        assert not c.request(MANUAL).accepted
        c.clear({"FLT-SUP-LOSS"})
        c.settle()
        time.sleep(0.4)
        assert c.status().system_mode == S.MODE_MONITORING and not any(c.base().target_cpf)      # clearing moves nothing
    c.drive(MANUAL, (0.10, 0.0), 0.4, "a new request of B")
    c.finish()
    log = [json.loads(x[x.index("{"):]) for x in json.loads((c.run_dir / "chain.json").read_text())["decisions"]]
    lost = [x["monotonic"] for x in log if x["decision"].startswith("latched FLT-SUP-LOSS")]
    opened = {x["monotonic"] for x in log if x["decision"].startswith("session ") and x["decision"].endswith("opened")}
    assert len(lost) == 5
    evidence.set(session_open_found_the_expiry=f"{sum(x in opened for x in lost)}/5")


def test_a_replaced_navigation_pipeline_takes_its_command_with_it(chain):
    """INC4-F01: the producer's context is that of another process instance from now on, and no further Twist follows. The held Twist
    would last 0.25 s by its age. A Twist of the new pipeline moves again; the authorization has not changed."""
    c = chain()
    for k in range(4):
        c.drive(NAVIGATION, (0.10, 0.0), 0.3 + 0.013 * k, f"pipeline-{k}")
        t_twist = c.up.times["navigation"][-1]
        while c.up.times["navigation"][-1] == t_twist:                        # directly after a Twist: it has almost all its life left
            time.sleep(0.001)
        c.up.speed["navigation"] = None
        time.sleep(0.02)
        now = c.up.node.get_clock().now().nanoseconds
        c.up.over["context"] = {"instance_id": f"e2-navigation-{k + 2}", "output_valid_from.sec": now // 10**9, "output_valid_from.nanosec": now % 10**9}
        t = c.up.emit("context")
        c.forbid(t + 2 * CYCLE + 0.02 + LATENCY)
        c.trial("pipeline-replaced", t, 0.0, path=2 * CYCLE + 0.02)
        time.sleep(0.6)
        s = c.status()
        assert s.system_mode == S.MODE_MISSION and not any(c.base().target_cpf)
        c.up.speed["navigation"] = (0.10, 0.0)
        c.windows.append({"start": time.time(), "end": math.inf, "name": f"new-pipeline-{k}", "source": NAVIGATION})
        c.until(lambda b: any(b.target_cpf), 1.0, "motion by the new pipeline", "/base/status", after=c.windows[-1]["start"])
        c.release(NAVIGATION)
        c.settle()
    c.timing(c.finish())


def test_a_navigation_context_without_a_producer_identity_moves_nothing(chain, evidence):
    """INC4B-F01. A context that is valid but for an empty instance_id: from the start of an authorization with Twists at 20 Hz, then in
    place of the current one while a Twist is held and none follows, then six times directly before the proper context of the same
    producer, so that the arbiter's executor finds both at once."""
    c = chain()
    up = c.up
    nothing = lambda t: [x for x in up.seen["/motion/cmd_authorized"] if stamp_s(x[1].header) > t                     # noqa: E731
                         and (x[1].linear_velocity, x[1].angular_velocity) != (0.0, 0.0)] == []
    up.over["context"] = {"instance_id": ""}
    up.emit("context")                                                       # in place of the one the arbiter has
    time.sleep(0.1)
    t = c.grant(NAVIGATION, (0.10, 0.0), "nameless from the start")
    c.windows[-1]["silent"] = True
    time.sleep(1.0)
    assert c.status().system_mode == S.MODE_MISSION and nothing(t) and not any(c.base().target_cpf)
    c.windows[-1]["end"] = time.time()
    del up.over["context"]                                                   # the same producer, now with its name
    c.windows.append({"start": up.emit("context"), "end": math.inf, "name": "named", "source": NAVIGATION})
    c.until(lambda b: any(b.target_cpf), 1.0, "motion with a named producer", "/base/status", after=c.windows[-1]["start"])
    delays = []
    for k, name in enumerate(("", " ") + ("",) * 6):
        time.sleep(0.5 + 0.013 * k)
        last = up.times["navigation"][-1]
        while up.times["navigation"][-1] == last:                            # directly after a Twist: it has almost all its life left
            time.sleep(0.001)
        up.speed["navigation"] = None
        time.sleep(0.02)
        bound = up.bound[2]
        t = up.emit("context", instance_id=name)
        if k >= 2:                                                           # restored at once, with its old boundary, and no Twist
            up.emit("context", **{"output_valid_from.sec": bound // 10**9, "output_valid_from.nanosec": bound % 10**9})
        else:
            up.over["context"] = {"instance_id": name}
        c.forbid(t + 2 * CYCLE + 0.02 + LATENCY)
        c.trial("nameless-context", t, 0.0, path=2 * CYCLE + 0.02)
        time.sleep(0.6)
        assert c.status().system_mode == S.MODE_MISSION and nothing(t + LATENCY) and not any(c.base().target_cpf)
        up.over.pop("context", None)
        up.emit("context")
        time.sleep(0.1)
        assert nothing(t + LATENCY)                                          # the held Twist is not taken up again
        up.speed["navigation"] = (0.10, 0.0)
        c.windows.append({"start": time.time(), "end": math.inf, "name": f"fresh-twist-{k}", "source": NAVIGATION})
        c.until(lambda b: any(b.target_cpf), 1.0, "motion by a fresh Twist", "/base/status", after=c.windows[-1]["start"])
        delays.append(round(c.up.seen["/base/status"][-1][0] - c.windows[-1]["start"], 3))
    c.timing(c.finish())
    evidence.set(motion_after_a_fresh_twist_s=json.dumps(delays))


def test_a_heartbeat_that_waited_past_the_limit_does_not_save_the_session(chain, run_dir, evidence):
    """INC4B-F02. The supervisor is held up from 1.83 s after the last heartbeat on; the next one arrives at 1.93 s and waits; at 2.03 s the
    process runs again. Six trials, both sources. The order in which the executor then starts its callbacks is recorded, not chosen: this
    rclpy starts the timers that are due before any subscription of the same round, so the heartbeat is not expected to come first. That
    order, the one of the finding, is forced in E1 only (test_decision_time.py). Two controls: released at 1.95 s, the same waiting
    heartbeat keeps the session."""
    host = HostFaults(run_dir, "supervisor")
    c = chain(env={"supervisor": host.env})
    at = lambda t: time.sleep(max(0.0, t - time.time()))                                                               # noqa: E731
    ages, controls = [], []
    for k in range(8):
        control = k in (0, 7)
        c.drive(MANUAL if control or k % 2 else NAVIGATION, (0.10, 0.0), 0.3, f"waiting-{k}")
        c.up.silent.add("heartbeat")
        time.sleep(0.05)
        last = c.up.emit("heartbeat")
        if not control:
            c.forbid(last + 2.0 + STOP_BOUND + LATENCY)
        at(last + 1.83)
        host.stall()
        at(last + 1.93)
        waits = c.up.emit("heartbeat")
        at(last + (1.95 if control else 2.03))
        freed = host.release()
        if control:
            c.up.silent.discard("heartbeat")
            time.sleep(0.6)
            assert waits - last < freed - last < 2.0, "the stimulus did not occur"
            assert c.status().system_mode == S.MODE_MANUAL and any(c.base().target_cpf) and not c.latched()
            controls.append(round(freed - last, 4))
            c.release(MANUAL)
            c.settle()
            continue
        assert waits < last + 2.0 < freed, "the stimulus did not occur"
        ages.append(round(freed - last, 4))
        t, s = c.until(lambda s: "FLT-SUP-LOSS" in {f.code for f in s.latched_faults}, 0.5, "FLT-SUP-LOSS", after=last + 1.9)
        e = s.stop_evidence
        assert s.active_source.value == NONE and e.revoked_at.sec + e.revoked_at.nanosec * 1e-9 >= freed - 0.005    # revoked when it was decided
        assert not [m for _, m in c.up.seen["/safety/motion_authorization"] if stamp_s(m.header) > freed and m.source.value != NONE]
        c.up.silent.discard("heartbeat")
        time.sleep(1.0)
        assert c.latched() == {"FLT-SUP-LOSS"} and not any(c.base().target_cpf) and not c.request(MANUAL).accepted
        c.clear({"FLT-SUP-LOSS"})
        c.settle()
        time.sleep(0.3)
        assert c.status().system_mode == S.MODE_MONITORING and not any(c.base().target_cpf)
    c.finish()
    held = [x for x in host.log() if x.get("fault") == "stall"]
    assert len(held) == 8 and all(0.05 < x["t"] - x["since"] < 0.25 for x in held)
    order = []
    for x in host.log():
        if x.get("fault") == "stall":
            order.append([])
        elif "started" in x and order:
            order[-1].append(x["started"])
    order = [x[:x.index("/operator/heartbeat") + 1] for x in order]           # up to and including the heartbeat that waited
    assert len(order) == 8
    evidence.set(heartbeat_age_when_released_s=json.dumps(ages), control_ages_s=json.dumps(controls), started_callbacks=json.dumps(order),
                 heartbeat_before_the_overdue_tick=sum("_tick" not in x for x in order))


def test_a_stop_is_not_confirmed_while_statuses_are_missing(chain, run_dir, evidence):
    """INC4B-F03. Every second BaseStatus is lost between the driver and everybody else, from before the release on. All that arrive
    after the wheels stand report standing wheels, and none can show what the lost ones said. Complete again, two of them confirm."""
    host = HostFaults(run_dir, "motor-host")
    c = chain(env={"motor_nano_driver": host.env})
    waited = []
    for k in range(3):
        c.drive((NAVIGATION, MANUAL)[k % 2], (0.10, 0.0), 0.4, f"lossy-{k}")
        host.lose_statuses(True)
        time.sleep(0.2)
        t = c.release((NAVIGATION, MANUAL)[k % 2])
        time.sleep(1.6)
        rows = [m for x, m in c.up.seen["/base/status"] if x > t + 1.0]
        assert len(rows) >= 5 and all(m.measured_valid and max(map(abs, m.measured_cpf)) < 1.0 for m in rows), "the wheels do not stand"
        assert all(b.status_sequence - a.status_sequence >= 2 for a, b in zip(rows, rows[1:])), "the stimulus did not occur"
        late = [s.stop_evidence.measured_cessation for x, s in c.up.seen["/safety/status"] if x > t + 0.1]
        assert late and S().stop_evidence.CESSATION_CONFIRMED not in late, late
        whole = time.time()
        host.lose_statuses(False)
        at, s = c.until(lambda s: s.stop_evidence.measured_cessation == s.stop_evidence.CESSATION_CONFIRMED, 1.0, "confirmed", after=t)
        assert at > whole
        waited.append(round(at - whole, 4))
        c.settle()
    c.finish()
    evidence.set(confirmed_after_the_loss_ended_s=json.dumps(waited), statuses_lost=sum(x.get("fault") == "lose_statuses" for x in host.log()))


@pytest.mark.parametrize("case", ["not a number", "motion under a repeated stamp", "invalid with a new stamp", "older than its stamp"])
def test_a_stop_is_not_confirmed_while_statuses_contradict_themselves(chain, run_dir, evidence, case):
    """INC4B2-F03, INC4B3-F02. All statuses arrive, and every second one is changed on its way out of the driver process so that it contradicts
    itself; the others report standing wheels. The wheels of the simulator do stand. Consistent again, two of them confirm."""
    host = HostFaults(run_dir, "motor-host")
    c = chain(env={"motor_nano_driver": host.env})
    waited = []
    for k in range(2):
        source = (NAVIGATION, MANUAL)[k % 2]
        c.drive(source, (0.10, 0.0), 0.4, f"contradiction-{k}")
        t = c.release(source)                                                # then, while they coast: during motion C4 ends the authorization
        host.contradict(case)
        time.sleep(1.6)
        c.altered = {(x["instance"], x["sequence"]) for x in host.log() if x.get("fault") == "contradict"}
        rows = [m for x, m in c.up.seen["/base/status"] if x > t + 1.0]
        assert len(rows) >= 10 and all(b.status_sequence == a.status_sequence + 1 for a, b in zip(rows, rows[1:])), "a status is missing"
        changed = [(m.instance_id, m.status_sequence) in c.altered for m in rows]
        assert all(a != b for a, b in zip(changed, changed[1:])), "the stimulus did not occur"
        assert all(not m.measured_valid or max(map(abs, m.measured_cpf)) < 1.0 for m, x in zip(rows, changed) if not x), "the wheels do not stand"
        late = [s.stop_evidence.measured_cessation for x, s in c.up.seen["/safety/status"] if x > t + 0.1]
        assert late and S().stop_evidence.CESSATION_CONFIRMED not in late, late
        whole = time.time()
        host.contradict(None)
        at, s = c.until(lambda s: s.stop_evidence.measured_cessation == s.stop_evidence.CESSATION_CONFIRMED, 1.0, "confirmed", after=t)
        assert at > whole
        waited.append(round(at - whole, 4))
        c.settle()
    c.altered = {(x["instance"], x["sequence"]) for x in host.log() if x.get("fault") == "contradict"}
    c.finish()
    evidence.set(confirmed_after_the_contradictions_ended_s=json.dumps(waited), statuses_changed=len(c.altered))


def test_a_command_that_arrives_after_the_zero_of_its_cycle_starts_with_the_handshake(chain, run_dir, evidence):
    """INC4B2-F01 on the installed driver. It is active at a zero target. In the forced starts its serial thread goes on, after the zero of
    the cycle is computed, only when the first command with motion is there; that ordering is recorded in the process. In the others the
    command comes at any phase, and the record says whether it met the same gap. finish() judges the wire: every start after its own
    acknowledged `m 0 0`. The frames of the simulated controller show that it does not take the displacement for speed."""
    host = HostFaults(run_dir, "motor-host", watch_targets=True)
    c = chain(env={"motor_nano_driver": host.env}, motor_config={"trace_frames": True})
    began = []
    for source, sign in ((MANUAL, 1), (NAVIGATION, -1)):
        key = "navigation" if source == NAVIGATION else "manual"
        c.settle()
        c.grant(source, (0.0, 0.0), f"zero, then motion: {key}")
        c.until(lambda b: b.driver_state == BaseStatus.STATE_ACTIVE and not any(b.target_cpf), 2.0, "active at zero", "/base/status", after=c.windows[-1]["start"])
        for k in range(12):
            forced = k % 2 == 0
            if forced:
                host.late_command(True)
                time.sleep(0.15)
            else:
                time.sleep(0.01 + 0.0037 * k)
            t = time.time()
            c.up.speed[key] = (0.12 * sign, 0.0)
            c.until(lambda b: any(b.target_cpf), 1.5, "motion", "/base/status", after=t)
            began.append({"t": t, "forced": forced})
            if forced:
                host.late_command(False)
            time.sleep(0.35)
            t = time.time()
            c.up.speed[key] = (0.0, 0.0)
            c.until(lambda b: not any(b.target_cpf) and b.driver_state == BaseStatus.STATE_ACTIVE, 1.5, "zero target", "/base/status", after=t + 0.15)
            time.sleep((0.02, 0.6, 0.2)[k % 3])                              # still coasting, at rest, in between
        c.release(source)
    assert not c.latched()
    c.finish()
    met = [x for x in host.log() if x.get("update_after_target") == [0, 0] and (x["v"], x["w"]) != (0.0, 0.0)]
    starts = restarts(c.motor)
    w0 = c.motor.summary()["wall_start_epoch_s"]
    frames = [json.loads(x) for x in (c.motor.run_dir / "frames.jsonl").read_text().splitlines()]
    for s in starts:
        n = next(i for i, f in enumerate(frames) if w0 + f["t_us"] * 1e-6 >= s["t"] and any(f["target"]))
        turned = [abs(frames[j]["enc"][i] - frames[j - 1]["enc"][i]) for i in (0, 1) for j in (n - 1, n)]
        assert max(map(abs, frames[n]["prev_input"])) <= sum(turned) + 1, (s, frames[n])
    first = [next(s["t"] for s in starts if s["t"] >= b["t"]) for b in began]
    hit = [any(b["t"] <= x["t"] <= s for x in met) for b, s in zip(began, first)]
    forced = sum(h for h, b in zip(hit, began) if b["forced"])               # a command between two of the thread's waits meets no gap
    assert len(starts) >= len(began) == 24 and forced >= 8, f"the stimulus occurred in {forced} of 12 forced starts"
    evidence.set(starts_with_a_late_command_forced=f"{forced}/12",
                 starts_with_a_late_command_by_chance=f"{sum(h for h, b in zip(hit, began) if not b['forced'])}/12",
                 command_to_target_s=json.dumps([round(s - b["t"], 4) for s, b in zip(first, began)]))


def test_a_grant_is_judged_after_the_latch_record_is_written(chain, run_dir, evidence):
    """INC4B2-F02 on the installed supervisor, whose record lies on a disk here. The flush of the record is slowed down by a stated time
    or fails (e2/host_faults). What decides is the age of the evidence when the write has ended, not when the request came. Controls: the
    same storage undisturbed, 0.05 s within the limit, and 0.34 s for a source whose evidence outlasts it."""
    host = HostFaults(run_dir, "supervisor")
    c = chain(env={"supervisor": host.env}, durable=True)
    up, log, refused = c.up, [], []

    def ask(name, source, age=None, delay=0.0, fail=""):
        """One request; the last heartbeat is `age` old then (None: they go on). Returns the answer."""
        c.settle(source=source)
        up.speed["navigation" if source == NAVIGATION else "manual"] = (0.10, 0.0)
        time.sleep(0.3)
        last = None
        if age is not None:
            up.silent.add("heartbeat")
            time.sleep(0.02)
            last = up.emit("heartbeat")
            time.sleep(max(0.0, last + age - 0.02 - time.time()))
        if delay or fail:
            host.disk(delay / 2, fail)                       # the record and its witness: two files are flushed
        if last is not None:
            time.sleep(max(0.0, last + age - time.time()))
        t = time.time()
        r = c.request(source)
        done = time.time()
        up.silent.discard("heartbeat")
        up.emit("heartbeat")
        if delay or fail:
            host.disk()
        log.append({"case": name, "source": source, "heartbeat_age_s": None if last is None else round(t - last, 4), "delay_s": delay, "fail": fail,
                    "t": t, "answer_after_s": round(done - t, 4), "accepted": r.accepted, "epoch": r.epoch, "reasons": list(r.reasons)})
        return t, done, r

    def grants(name, source, **kw):
        t, _, r = ask(name, source, **kw)
        assert r.accepted and r.epoch, (name, list(r.reasons), c.describe())
        c.windows.append({"start": t, "end": math.inf, "name": name, "source": source})
        c.until(lambda b: any(b.target_cpf), 1.0, "motion", "/base/status", after=t)
        time.sleep(0.3)
        assert c.status().active_source.value == source
        c.release(source)

    def refuses(name, source, *why, **kw):
        t, done, r = ask(name, source, **kw)
        text = "; ".join(r.reasons)
        assert not r.accepted and r.epoch == 0 and all(x in text for x in why), (name, text)
        time.sleep(0.8)                                                      # everything is in order again, and commands arrive
        assert c.status().active_source.value == NONE and not any(c.base().target_cpf) and not c.latched(), (name, c.describe())
        refused.append((name, t, time.time()))
        return text

    late = "request again"
    for source in (MANUAL, NAVIGATION):
        grants("undisturbed", source)
        grants("0.05 s, within the limit", source, age=1.80, delay=0.05)
        refuses("heartbeat, 0.12 s", source, "C1", late, age=1.90, delay=0.12)
        refuses("heartbeat, 0.34 s", source, "C1", late, age=1.75, delay=0.34)
        refuses("the flush of the file fails", source, "latch record not written", fail="file")
        refuses("the flush of the directory fails", source, "latch record not written", fail="directory")
        grants("undisturbed again", source)
    text = refuses("localization, 0.34 s", NAVIGATION, "C10", late, delay=0.34)
    assert "C1:" not in text
    grants("0.34 s, no evidence expires", MANUAL, delay=0.34)
    c.finish()
    leases = [(stamp_s(m.header), m.source.value, m.validity_duration) for _, m in up.seen["/safety/motion_authorization"]]
    for name, a, b in refused:                                               # not one lease, however short
        assert not [x for x in leases if a <= x[0] <= b and (x[1] != NONE or x[2] > 0.0)], name
        assert [x for x in leases if a <= x[0] <= b], name
    done = [x for x in host.log() if x.get("fault") == "disk"]
    assert sum(x["failed"] for x in done) >= 4 and {0.025, 0.06, 0.17} <= {x["delay_s"] for x in done}, "the stimulus did not occur"
    (c.run_dir / "requests.json").write_text(json.dumps({"requests": log, "refused": refused, "leases": leases, "flushes": done}, indent=1))
    evidence.set(requests=json.dumps([{k: x[k] for k in ("case", "source", "heartbeat_age_s", "answer_after_s", "accepted")} for x in log]))


def test_a_twist_from_before_the_return_of_its_context_moves_nothing(chain, evidence):
    """INC4B2-F04. The context loses its producer and the arbiter commands zero. Then one Twist is published, and a few milliseconds later the
    context returns: of the same producer, mission and interval, with its old boundary. The arbiter takes a context when it arrives, and Twists
    with each output, which is periodic and also follows a context at once, so that a Twist published directly after a cycle is still in its queue when the context is back. The stamps
    of its commands show in which trials no output lay between the two. The Twist is refused, and a fresh one moves."""
    c = chain()
    up, delays, gaps, waited = c.up, [], [], 0
    commands = up.seen["/motion/cmd_authorized"]
    c.drive(NAVIGATION, (0.10, 0.0), 0.4, "bound")
    for k in range(10):
        time.sleep(0.2 + 0.013 * k)
        with up._lock:
            up.speed["navigation"] = None
            up.silent.add("context")
        time.sleep(0.02)
        bound = up.bound[2]
        up.over["context"] = {"output_valid_from.sec": bound // 10**9, "output_valid_from.nanosec": bound % 10**9}
        t0 = up.emit("context", instance_id="")
        c.forbid(t0 + 2 * CYCLE + 0.02 + LATENCY)
        c.until(lambda m: (m.linear_velocity, m.angular_velocity) == (0.0, 0.0), 0.5, "zero", "/motion/cmd_authorized", after=t0)
        n = len(commands)
        while len(commands) == n:                                            # directly after a cycle
            time.sleep(0.0005)
        with up._lock:
            up.speed["navigation"] = (0.10, 0.0)
            twist = up.emit("navigation")
            up.speed["navigation"] = None
        time.sleep(0.002 + 0.001 * (k % 5))
        back = up.emit("context")
        time.sleep(0.4)
        gaps.append([round(x - t0, 4) for x in (twist, back)])
        cycles = [stamp_s(m.header) for _, m in commands]
        waited += not any(twist < x < back for x in cycles)
        got = [m for _, m in commands if stamp_s(m.header) > t0 + LATENCY]
        assert len(got) >= 8 and all((m.linear_velocity, m.angular_velocity) == (0.0, 0.0) for m in got), (k, gaps[-1])
        assert c.status().system_mode == S.MODE_MISSION and not any(c.base().target_cpf)
        up.speed["navigation"] = (0.10, 0.0)                                 # the binding is in force: a fresh Twist moves
        c.windows.append({"start": time.time(), "end": math.inf, "name": f"fresh-{k}", "source": NAVIGATION})
        c.until(lambda b: any(b.target_cpf), 1.0, "motion by a fresh Twist", "/base/status", after=c.windows[-1]["start"])
        delays.append(round(time.time() - c.windows[-1]["start"], 3))
        up.silent.discard("context")
        up.over.pop("context", None)
    c.finish()
    assert waited >= 5, f"the stimulus occurred in {waited} of 10 trials"
    evidence.set(twist_and_return_after_the_loss_s=json.dumps(gaps), motion_after_a_fresh_twist_s=json.dumps(delays),
                 context_returned_while_the_twist_waited=f"{waited}/10")


def test_a_context_that_expires_and_returns_between_two_outputs_takes_the_held_twist_with_it(chain, evidence):
    """INC4B3-F01. The producer of the context is silent until its last one is 3.0 s old, while Twists and the lease go on. A few
    milliseconds later the same producer states the same binding again; no Twist follows. The last context is sent 10 ms after an output, so
    that the limit, 90 cycles later, falls between two outputs too. The stamps of the outputs show in which trials none lay between
    the end and the return and the Twist was in use just before. After the return every output is zero, and a fresh Twist moves."""
    c = chain()
    up, rows, delays = c.up, [], []
    commands, still = up.seen["/motion/cmd_authorized"], lambda m: (m.linear_velocity, m.angular_velocity) == (0.0, 0.0)
    c.drive(NAVIGATION, (0.10, 0.0), 0.3, "bound")
    for k in range(6):
        with up._lock:
            up.silent.add("context")
        n = len(commands)
        while len(commands) == n:
            time.sleep(0.0005)
        time.sleep(0.010)
        end = up.emit("context") + 3.0
        time.sleep(end - 0.040 - time.time())
        with up._lock:
            twist = up.emit("navigation")
            up.speed["navigation"] = None
        time.sleep(max(end + 0.006 - time.time(), 0.0))
        back = up.emit("context")
        c.forbid(back + 2 * CYCLE + 0.02 + LATENCY)
        time.sleep(0.4)
        outputs = [(stamp_s(m.header), m) for _, m in commands]
        before, after = [x for x in outputs if x[0] <= end][-1], [x for x in outputs if x[0] > back]
        first = next(x for x, m in after if still(m))
        rows.append({"twist": round(twist - end, 4), "last_output": round(before[0] - end, 4), "returned": round(back - end, 4), "zero": round(first - end, 4),
                     "between": sum(end < x <= back for x, _ in outputs), "held": before[1].input_present and not still(before[1])})
        assert first <= back + CYCLE + LATENCY and len(after) >= 8 and all(still(m) for x, m in after if x >= first), rows[-1]
        assert not any(m.input_present for x, m in after if x >= first), rows[-1]
        assert c.status().system_mode == S.MODE_MISSION and not any(c.base().target_cpf)
        up.speed["navigation"] = (0.10, 0.0)                                 # the binding is in force: a fresh Twist moves
        c.windows.append({"start": time.time(), "end": math.inf, "name": f"fresh-{k}", "source": NAVIGATION})
        c.until(lambda b: any(b.target_cpf), 1.0, "motion by a fresh Twist", "/base/status", after=c.windows[-1]["start"])
        delays.append(round(time.time() - c.windows[-1]["start"], 3))
        up.silent.discard("context")
    c.finish()
    met = sum(r["held"] and not r["between"] and r["returned"] > 0.0 for r in rows)
    evidence.set(context_expiry_trials=json.dumps(rows), motion_after_a_fresh_twist_s=json.dumps(delays), expired_and_returned_between_two_outputs=f"{met}/6")
    assert met >= 3, f"the stimulus occurred in {met} of 6 trials: {rows}"


def test_every_start_begins_with_the_controller_at_rest(chain, run_dir, evidence):
    """OD-INC4B-01 on the installed driver: `m 0 0`, its `OK` and the first target on the wire, the PID frames RevB computes from
    them and what the wheels do. Before the starts: nothing; a slow push from outside that is no fault (2 counts/frame, in the wheels'
    direction, for some 2 s after the release); coasting; a stop of the other direction; silence of the source under a running
    authorization. That the firmware alone does surge is shown by billiebot_sim/test/test_motor_nano_restart.py."""
    c = chain(motor_config={"trace_frames": True}, motor_faults=[
        {"fault": "external_motion", "trigger": {"at_moving_frame": 45}, "params": {"wheel": "both", "counts_per_s": 60}, "clear": {"duration_us": 2_500_000}}])
    c.drive(NAVIGATION, (0.03, 0.0), 1.3, "slow; then turned from outside")
    c.release(NAVIGATION)
    time.sleep(3.0)
    for name, source, speed, pause in (("after the push", NAVIGATION, (0.20, 0.0), 1.2), ("after coasting", MANUAL, (-0.15, 0.0), 1.2),
                                       ("back to forward", NAVIGATION, (0.20, 0.0), 1.2), ("pivot", MANUAL, (0.0, 0.6), 1.2),
                                       ("before the silence", NAVIGATION, (0.15, 0.0), 0.0)):
        c.settle()
        c.drive(source, speed, 0.7, name)
        if pause:
            c.release(source)
            time.sleep(pause)
    c.up.speed["navigation"] = None                                          # the lease goes on; the target ends by command freshness
    time.sleep(1.2)
    c.up.speed["navigation"] = (0.15, 0.0)
    time.sleep(0.8)
    c.release(NAVIGATION)
    assert not c.latched()
    c.finish()
    w0 = c.motor.summary()["wall_start_epoch_s"]
    frames = [json.loads(x) for x in (c.motor.run_dir / "frames.jsonl").read_text().splitlines()]
    starts = restarts(c.motor)
    assert len(starts) == 7, starts
    out = []
    for s in starts:
        n = next(i for i, f in enumerate(frames) if w0 + f["t_us"] * 1e-6 >= s["t"] and any(f["target"]))
        part = frames[n - 3:n + 12]
        moved = [[b["enc"][i] - a["enc"][i] for i in (0, 1)] for a, b in zip(part, part[1:])]
        first = part[3]
        rested = max(abs(x) for d in moved[:2] for x in d) == 0
        out.append({"zero": s["zero"] - s["t"], "ok": s["ok"] - s["t"], "target": s["target"], "wheels_at_rest": rested,
                    "frames": [{"after_target_s": round(w0 + f["t_us"] * 1e-6 - s["t"], 4), "output": f["output"], "input": f["prev_input"], "counts": d}
                               for f, d in zip(part[3:], moved[2:])]})
        for i in (0, 1):                                                     # the speed it takes is that of this frame and the last, not of the pause
            assert abs(first["prev_input"][i]) <= sum(abs(d[i]) for d in moved[1:3]) + 1, out[-1]
            if rested and s["target"][i]:
                sign = math.copysign(1, s["target"][i])
                assert all(f["output"][i] * sign >= 0 for f in part[3:]) and all(d[i] * sign >= 0 for d in moved[2:]), out[-1]
    assert sum(x["wheels_at_rest"] for x in out) >= 5
    (c.run_dir / "restarts.json").write_text(json.dumps(out, indent=1))
    evidence.set(first_frame_outputs=json.dumps([x["frames"][0]["output"] for x in out]), first_frame_inputs=json.dumps([x["frames"][0]["input"] for x in out]))


def test_an_operator_input_ages_from_its_receipt_at_the_gateway(chain, evidence):
    """INC4-F02: every ManualCommand is published fresh. With an input of 0.10 s ago they drive, and IF-ROS-03 carries the origin; with
    one of 1.0 s ago, or a stamp from the future or none, nothing moves."""
    c = chain()
    c.up.held["manual"] = 0.10
    c.drive(MANUAL, (0.10, 0.0), 0.8, "input 0.10 s old")
    origins = {round(t - 0.10, 2) for t in c.up.times["manual"]}
    used = [m for _, m in c.up.seen["/motion/cmd_authorized"][-15:] if m.input_present]
    assert used and all(m.input_age >= 0.099 for m in used)
    for m in used:
        stamp = m.input_stamp.sec + m.input_stamp.nanosec * 1e-9
        assert any(abs(stamp - o) <= 0.012 for o in origins) and abs(stamp_s(m.header) - stamp - m.input_age) < 0.01
    for name, change in (("1.0 s old", 1.0), ("future", -0.2), ("none", None)):
        t = time.time()
        if change is None:
            c.up.over["manual"] = {"header.stamp.sec": 0, "header.stamp.nanosec": 0}
        else:
            c.up.held["manual"] = change
        c.forbid(t + 0.25 + STOP_BOUND + LATENCY)
        time.sleep(1.2)
        assert c.status().system_mode == S.MODE_MANUAL and not any(c.base().target_cpf), name
        t = time.time()
        c.up.over.pop("manual", None)
        c.up.held["manual"] = 0.004
        c.windows.append({"start": t, "end": math.inf, "name": f"after {name}", "source": MANUAL})
        c.until(lambda b: any(b.target_cpf), 1.0, "motion with a current input", "/base/status", after=t)
    c.finish()


def test_one_stationary_sample_before_the_feedback_ends_confirms_no_stop(chain):
    """INC4-F05: after a stop the simulator answers `e` until the wheels stand, then no more. Whether one or two stationary samples were
    on the wire is read from the simulator's record; the supervisor may say confirmed only with two."""
    c = chain(motor_faults=[{"fault": "no_reply", "trigger": {"at_moving_frame": 45}, "params": {"request": "e"}}])
    c.drive(NAVIGATION, (0.10, 0.0), 0.0)
    t, _ = c.until(lambda s: "FLT-BASE-COMM" in {f.code for f in s.latched_faults}, 6.0, "FLT-BASE-COMM")
    c.windows[-1]["end"] = t + LATENCY
    time.sleep(1.5)
    e = c.status().stop_evidence
    assert e.measured_cessation == e.CESSATION_CONFIRMATION_UNAVAILABLE and math.isnan(e.cessation_delay)
    assert c.status().motion_status.measured_motion == C.MEASURED_UNAVAILABLE and e.zero_command >= e.ZERO_ISSUED
    trace = c.finish()
    zero = next(x for x, cmd, y in trace if cmd == "m" and y == (0, 0) and x > c.windows[-1]["start"] + 0.5)
    assert timing.stationary(timing.intervals(replies(c.motor)), zero)[1] is None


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
        c.trial(f"publisher-{name}", t0, 1.0, criterion={"SVO-SAF-002": ("revocation_published", 1.0 + SUPERVISOR_CYCLE)})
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
def moving(name, n, clear=None, **params):
    return {"fault": name, "trigger": {"at_moving_frame": n}, "params": params, **({"clear": {"duration_us": clear}} if clear else {})}


FLAGS = {"FLT-BASE-NOMOTION": "no_motion", "FLT-BASE-TRACK": "tracking_fault", "FLT-BASE-UNCMD": "uncommanded_motion"}


def stages(c, trace, onset, code, holds, seconds, only_after=False):
    """OD-INC4-05: the separate instants of one detected fault, relative to its initiating event. The evidence comes from the
    simulator's encoder replies, not from the driver; `only_after`: an interval that contains the event belongs to it only in part.
    When the driver detected and inhibited is what it logged at that instant: the stamp of its status is an encoder time (INC4B-F04)."""
    rows = [r for r in timing.intervals(replies(c.motor)) if not only_after or r.begin >= onset]
    seen = timing.sustained(rows, onset, holds, seconds)
    t_base, b = next((t, m) for t, m in c.up.seen["/base/status"] if stamp_s(m.header) > onset and any(getattr(m, FLAGS[code])))
    log = c.decisions("motor_nano_driver")
    detected = next(t for t, d in log if t > onset and d["decision"] == f"detected {code}")
    inhibited = next((t for t, d in log if t >= detected and d["decision"] == "inhibited"), None)
    after_that = next((t for t, m in c.up.seen["/base/status"] if t >= t_base and m.driver_state == m.STATE_INHIBITED), None)
    if inhibited is not None and after_that is not None and inhibited > after_that:
        inhibited = None                                                     # of a later authorization: it was inhibited already
    s = next(m for _, m in c.up.seen["/safety/status"] if stamp_s(m.header) > onset and code in {f.code for f in m.latched_faults})
    latch = next(f.time for f in s.latched_faults if f.code == code)
    zero = next((t for t, cmd, y in trace if cmd == "m" and y == (0, 0) and t > (onset + 0.05 if only_after else onset)), None)
    lasts = seen.pop("evidence_lasts")
    r = {**seen, "driver_sample": stamp_s(b.header), "driver_detected": detected, "driver_inhibited": inhibited, "driver_status_received": t_base,
         "zero_executed": zero, "supervisor_latch": latch.sec + latch.nanosec * 1e-9, "latch_published": stamp_s(s.header)}
    r = {k: None if v is None else v - onset for k, v in r.items()}
    r["evidence_lasts"] = lasts
    # The two measure the same turning between different instants, up to 10 ms apart at each end: where one needs an interval more,
    # the other may not. A decision without evidence or a cycle late would be outside.
    assert -CYCLE - 0.012 <= r["driver_detected"] - r["evidence_complete"] <= 2 * CYCLE + 0.012 and lasts >= seconds, r
    assert r["driver_sample"] - 0.002 <= r["driver_detected"] <= r["driver_status_received"] + c.decision_error, r
    return r


def report_stages(c, name, svo, trials, bound, keys):
    criteria = timing.Criteria()
    for k, r in enumerate(trials):
        for key in keys:
            criteria.add(svo, key, bound, r[key], LATENCY + CYCLE, f"{c.run_dir.name}/chain.json {name} trial {k}",
                         c.decision_error if key.startswith("driver") else timing.ACROSS)
    c.record(criteria, {"stages": {name: trials}})
    c.evidence.set(**{f"stages_{name}": json.dumps([{k: None if v is None else round(v, 4) for k, v in r.items()} for r in trials])})


@pytest.mark.parametrize("name, fault, code, holds, limit", [
    ("stall-left", ("wheel_stall", dict(wheel="left")), "FLT-BASE-NOMOTION", lambda a, b: abs(a) < 1, 1.0),
    ("stall-both", ("wheel_stall", {}), "FLT-BASE-NOMOTION", lambda a, b: abs(a) < 1 or abs(b) < 1, 1.0),
    ("overspeed-right", ("external_motion", dict(wheel="right", counts_per_s=2400)), "FLT-BASE-TRACK", lambda a, b: b > 1.5 * 31 + 6, 0.3),
    ("reversed-left", ("reversed_feedback_sign", dict(wheel="left")), "FLT-BASE-TRACK", lambda a, b: a < 0 or a > 1.5 * 31 + 6, 0.3),
    ("one-count-backwards", ("external_motion", dict(wheel="left", counts_per_s=-40)), "FLT-BASE-TRACK", lambda a, b: a < 0, 0.3)],
    ids=["stall-left", "stall-both", "overspeed-right", "reversed-left", "one-count-backwards"])
def test_measured_motion_that_contradicts_the_target(chain, evidence, name, fault, code, holds, limit):
    """The simulator changes one wheel under a running authorization at a fixed frame, three trials. The driver detects it from encoder
    replies, inhibits itself and the supervisor latches. OD-INC4-05: each stage is reported from the fault's onset, and the
    criterion is compared from there; the asserted bound allows for the sampling, which begins at an unrelated instant.
    one-count-backwards: one count per cycle (-0.99 counts/frame), sometimes two, against a target of 5 (INC4-F06). At 40 counts/s every
    cycle has one; at 31 a short cycle can have none, and an interval without a count has no sign.
    In overspeed-right the wheel is turned far while the driver is inhibited; each following start is one that would have begun with
    a reversal without the driver's own zero (OD-INC4B-01)."""
    kind, params = fault
    slow, count = name == "one-count-backwards", 3
    c = chain(motor_faults=[moving(kind, n, clear=2_500_000, **params) for n in (30, 131, 233)[:count]])
    for k in range(count):
        if slow:
            c.grant(NAVIGATION, (0.015, 0.0), f"{name}-{k}")
        else:
            c.drive(NAVIGATION, (0.10, 0.0), 0.0, f"{name}-{k}")
        t0 = c.windows[-1]["start"]
        t, s = c.until(lambda s: code in {f.code for f in s.latched_faults}, 8.0, code, after=t0)
        detail = next(f for f in s.latched_faults if f.code == code)
        assert any(getattr(c.base(), FLAGS[code])) or c.base().driver_state == BaseStatus.STATE_INHIBITED
        assert "counts/frame" in detail.detail
        c.windows[-1]["end"] = t + LATENCY
        time.sleep(0.5)
        assert c.status().active_source.value == NONE
        if code == "FLT-BASE-NOMOTION":
            assert "motor power is not sensed" in detail.reason
        time.sleep(2.2)
        c.up.speed["navigation"] = None
        c.clear()
        c.settle()
    c.drive(NAVIGATION, (0.10, 0.0), seconds=0.4, name="after-clear")
    trace = c.finish()
    again = [m.measured_cpf for t, m in c.up.seen["/base/status"] if t > c.windows[-1]["start"] and m.measured_valid]
    assert max(x[1] for x in again) > 6 and min(min(x) for x in again) > -1        # no reversal at the start
    evidence.set(restart_after_the_fault_min_cpf=round(float(min(min(x) for x in again)), 1))
    onsets = [t for t, _ in events(c.motor, "FAULT_ACTIVATED")]
    assert len(onsets) == count
    trials = [stages(c, trace, onset, code, holds, limit) for onset in onsets]
    # reversal and overspeed need a few frames to exceed the bound: the wheel model has 80 ms, the controller reacts in 33 ms
    slack = {"reversed-left": 0.35}.get(name, 0.0)
    for r in trials:
        assert limit - CYCLE - 0.005 <= r["zero_executed"] <= limit + slack + 3 * CYCLE + LATENCY, r
    # The matrix names a limit for FLT-BASE-NOMOTION; that for FLT-BASE-TRACK is P-SAF-04 and is compared in the same way.
    report_stages(c, name, "SVO-MOB-014" if code == "FLT-BASE-NOMOTION" else "P-SAF-04 (no limit in SVO-MOB-014)", trials, limit + CYCLE,
                  ("evidence_complete", "driver_detected", "zero_executed", "supervisor_latch", "latch_published"))


#: case -> (terminal fault, bytes of its one zero that the host accepts, target, begin of the 0.4 s pushes [ms after the fault, about])
TERMINAL = {
    "comm-refused-late": ("COMM", 0, 2, [1500]), "comm-part-late": ("COMM", 4, 31, [1500]), "comm-whole-late": ("COMM", None, 31, [1500]),
    "comm-refused-early": ("COMM", 0, 2, [250]), "comm-part-early": ("COMM", 4, 2, [250]), "comm-refused-retained": ("COMM", 0, 31, [1500]),
    "comm-part-coast": ("COMM", 4, 31, []), "reset-refused-early": ("RESET", 0, 31, [250]), "reset-refused-coast": ("RESET", 0, 31, [])}


@pytest.mark.parametrize("case", sorted(TERMINAL))
def test_motion_after_a_terminal_fault_whatever_became_of_its_zero(chain, run_dir, evidence, case):
    """OD-INC4B6-01 (Option B), OD-INC4B6-02, INC4B6-F01 through the installed supervisor and arbiter. The replies to the targets are lost and the
    controller runs them, or it resets right after it has executed one, so that nothing drives the wheels though the driver must allow for it.
    The host refuses the driver's one zero, accepts four bytes of it, or all. A push of 0.4 s follows, soon or when the stop has long been
    confirmed. A target of 2 counts/frame that runs on does not move the wheels of the model, so that only the push does; one of 31 that runs on
    is qualifying motion itself. Bytes come from the host, execution, replies and wheels from the simulator, conclusions from the installed
    processes; the record is written before any judgement."""
    kind, accepted, target, pushes = TERMINAL[case]
    comm = kind == "COMM"
    host = HostFaults(run_dir, "motor-host")
    request = f"m {target} {target}"
    faults = [{"fault": "no_reply", "trigger": {"at_moving_frame": 90}, "params": {"request": request}} if comm else
              {"fault": "reset", "trigger": {"at_moving_frame": 90}, "params": {"boot_silent_ms": 5, "request": request}}]
    since = "after_no_reply_us" if comm else "after_reset_us"
    faults += [{"fault": "external_motion", "trigger": {since: 1000 * (x + 25)}, "clear": {"duration_us": 400_000},
                "params": {"wheel": "both", "counts_per_s": 400}} for x in pushes]
    c = chain(motor_faults=faults, env={"motor_nano_driver": host.env})
    c.grant(NAVIGATION, (0.006 if target == 2 else 0.10, 0.0))
    c.until(lambda b: any(b.target_cpf) and b.command_acknowledged, 5.0, "a running target", "/base/status", after=c.windows[-1]["start"])
    if accepted is not None:
        host.cut_next_zero(accepted)                                         # beyond the zero of the start
    code, state = ("FLT-BASE-COMM", BaseStatus.STATE_FAULT_COMM) if comm else ("FLT-BASE-RESTART", BaseStatus.STATE_FAULT_RESET)
    t, _ = c.until(lambda s: code in {f.code for f in s.latched_faults}, 8.0, code)
    c.windows[-1]["end"] = t + LATENCY
    time.sleep(2.8)
    s, b, codes = c.status(), c.base(), c.latched()
    only = only_the_reset(c, *(["FLT-BASE-UNCMD"] if pushes else [])) if not comm else codes == {code, *(["FLT-BASE-UNCMD"] if pushes else [])}
    refused = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=sorted(codes))
    assert not refused.accepted and code in c.latched()                      # that of the movement can be cleared: the wheels stand again
    assert not c.request(NAVIGATION).accepted and not c.request(MANUAL).accepted
    trace = c.finish()

    # the record, before any judgement: [ms] after the driver entered the fault
    log = c.decisions("motor_nano_driver")
    t0 = next(x for x, d in log if d["decision"] == f"FAULT_{kind}")
    ms = lambda x: round((x - t0) * 1e3, 1)                                                        # noqa: E731
    sim = [(ms(x), y["kind"], y["detail"]) for x, y in events(c.motor, "COMMAND", "REPLY", "REPLY_SUPPRESSED", "AUTO_STOP", "RESET", "FAULT_ACTIVATED",
                                                              "FAULT_CLEARED")]
    rows = timing.intervals(replies(c.motor))
    r = {"case": case, "driver": [(ms(x), d["decision"]) for x, d in log if ms(x) > -200],
         "host_writes": [(ms(x["t"]), x["write"]) for x in host.log() if "write" in x and ms(x["t"]) > -0.5],
         "replies_kept_back": [(x, d["request"]) for x, k, d in sim if k == "REPLY_SUPPRESSED"],
         "motor_commands": [(x, " ".join(y for y in ("m", d["argv1"], d["argv2"]) if y)) for x, k, d in sim if k == "COMMAND" and d["cmd"] == "m" and x > -200],
         "auto_stop_of_a_target": next((x for x, k, d in sim if k == "AUTO_STOP" and d["moving_before"] and x > -100), None),
         "resets": [x for x, k, d in sim if k == "RESET" and d["reason"] == "fault"],
         "push": [x for x, k, d in sim if k.startswith("FAULT_") and d["fault"] == "external_motion"],
         "intervals": [(ms(x.begin), ms(x.end), round(float(x.left), 2), round(float(x.right), 2)) for x in rows if -100 < ms(x.begin) < 2300],
         "supervisor": [(ms(x), d["decision"][:200]) for x, d in c.decisions("supervisor") if ms(x) > -100],
         "statuses": [(ms(stamp_s(m.header)), ms(x), m.driver_state, m.zero_command, m.measured_valid, [round(float(y), 2) for y in m.measured_cpf],
                       int(m.uncommanded_events)) for x, m in c.up.seen["/base/status"] if 0 < ms(x) < 2300],
         "reasons": sorted({y for x, m in c.up.seen["/base/status"] if x > t0 for y in m.reasons}),
         "latched": {f.code: [ms(f.time.sec + f.time.nanosec * 1e-9), f.detail] for f in s.latched_faults}}
    (run_dir / "terminal.json").write_text(json.dumps(r, indent=1))
    evidence.set(**{f"terminal_{k}": str(r[k]) for k in ("driver", "motor_commands", "auto_stop_of_a_target", "resets", "push", "latched")})

    # the stimulus
    late = [x for x, _ in r["host_writes"]]
    wrote = [w for _, w in r["host_writes"]]
    first = {None: ["m 0 0\r"], 0: [""], 4: ["m 0 ", "\r"]}[accepted]
    assert wrote[:len(first)] == first and set(wrote[len(first):]) == {"e\r"} and len(late) > 60                  # one zero at most, then polls
    before = [w for x, w in r["motor_commands"] if x < 0]
    assert before[-1] == request and [w for x, w in r["motor_commands"] if x > 0] == {None: ["m 0 0"], 0: [], 4: ["m 0"]}[accepted]
    ran_on = comm and accepted == 0                                          # up to the controller's own auto-stop
    last = [x for x, w in r["motor_commands"] if w == request][-1]
    assert (r["auto_stop_of_a_target"] is not None) == ran_on and (not ran_on or 500 < r["auto_stop_of_a_target"] - last <= 520)
    assert (len(r["replies_kept_back"]) >= 3 and not r["resets"]) if comm else len(r["resets"]) == 1
    # the movement, from the simulator's counts
    turning = lambda left, right: abs(left) >= 3 or abs(right) >= 3                                # noqa: E731
    own = timing.sustained([x for x in rows if x.begin >= t0 and ms(x.end) < (r["push"] or [1e9])[0]], t0, turning, 0.3)
    assert (own is not None) == (case == "comm-refused-retained"), "the retained target or the wheels running out are not what the case needs"
    if pushes:
        on, off = (t0 + x * 1e-3 for x in r["push"])
        pause = [x for x in rows if t0 < x.end <= on][-1]
        assert not turning(pause.left, pause.right), "the push is not apart from what was before"
        inside = timing.sustained([x for x in rows if x.begin >= on and x.end <= off], on, turning, 0.3)
        assert inside is not None, "evidence gap: no 0.3 s of adjoining intervals within the push"
        r["within_the_push_s"] = inside["evidence_lasts"]

    # the conclusions
    found = [x for x, what in r["driver"] if what == "detected FLT-BASE-UNCMD"]
    episodes = len(pushes) + (own is not None)
    assert len(found) == 2 * episodes == b.uncommanded_events, (r["driver"], r["push"])              # an event of each wheel per episode
    assert only, (sorted(codes), r["driver"])
    assert b.driver_state == state and not b.no_motion_events and not b.tracking_events
    after = [m for x, m in c.up.seen["/base/status"] if m.driver_state == state]
    e = s.stop_evidence
    want = e.ZERO_NOT_ISSUED if accepted is not None else e.ZERO_ISSUED      # its reply cannot be told from those that were lost
    assert e.authorization_revoked and e.zero_command == want == b.zero_command
    assert not any(m.command_accepted for m in after) and len(after) > 60
    assert not any(m.command_sent or any(m.target_cpf) for m in after[1:])   # the first can still state what that cycle sent before the fault
    latched = {k: t0 + x * 1e-3 for k, (x, _) in r["latched"].items()}
    leases = [m.source.value for _, m in c.up.seen["/safety/motion_authorization"] if stamp_s(m.header) > latched[code]]
    assert len(leases) > 20 and set(leases) == {NONE}
    if pushes:
        text = next(f.reason for f in s.latched_faults if f.code == "FLT-BASE-UNCMD")
        assert "software cannot remove motor power" in text and "physical intervention" in text
        detail = r["latched"]["FLT-BASE-UNCMD"][1]
        assert "motion authority withdrawn" in detail and "no motor command in this cycle" in detail and "0, 0" not in detail.split("driver:")[0]
        assert accepted == 4 and not comm or accepted is None or "target of the controller not known" in detail
        assert t0 + found[-1] * 1e-3 < off
        if pushes == [1500]:                                                 # by then the supervisor had confirmed this stop
            rest = [m for _, m in c.up.seen["/safety/status"] if t0 + 0.2 < stamp_s(m.header) < on]
            assert rest[-1].stop_evidence.measured_cessation == e.CESSATION_CONFIRMED
        onset = t0 if own is not None else on                                # the start of the movement that nothing authorizes any more
        trial = stages(c, trace, onset, "FLT-BASE-UNCMD", turning, 0.3, only_after=own is not None)
        r["stages"], r["onset"] = trial, ms(onset)
        (run_dir / "terminal.json").write_text(json.dumps(r, indent=1))
        report_stages(c, f"after a terminal fault, {case}", "SVO-MOB-014", [trial], 0.3 + CYCLE,
                      ("evidence_complete", "driver_detected", "supervisor_latch", "latch_published"))


@pytest.mark.parametrize("case", ["never-authorized", "after-a-stop"])
def test_wheels_that_turn_without_a_command(chain, evidence, case):
    """SVO-SAF-012, SVO-MOB-014: the wheels are turned from outside while inhibited, or do not stop after a release; three trials. The
    alert states that software cannot remove motor power."""
    idle = case == "never-authorized"
    push = lambda n, us: {"fault": "external_motion", "params": {"wheel": "both", "counts_per_s": 400}, "clear": {"duration_us": us},      # noqa: E731
                          "trigger": {"at_command" if idle else "at_moving_frame": n}}
    c = chain(motor_faults=[push(600, 3_000_000), push(900, 3_000_000), push(1207, 3_000_000)] if idle else
              [push(40, 5_500_000), push(140, 4_500_000), push(240, 4_500_000)])
    after, begins = 0.0, []
    for k in range(3):
        if not idle:
            c.drive(NAVIGATION, (0.05, 0.0), 1.2 if k == 0 else 4.0, f"pushed-{k}")
            after = c.release(NAVIGATION)
        t, s = c.until(lambda s: "FLT-BASE-UNCMD" in {f.code for f in s.latched_faults}, 40.0, "FLT-BASE-UNCMD", after=after)
        text = next(f.reason for f in s.latched_faults if f.code == "FLT-BASE-UNCMD")
        assert "software cannot remove motor power" in text and "physical intervention" in text
        if k == 0:
            assert not c.request(MANUAL).accepted
            r = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-BASE-UNCMD"])
            assert not r.accepted                                            # they still turn
            assert c.status().motion_status.measured_motion == C.MEASURED_MOVING
            if not idle:
                c.until(lambda s: s.stop_evidence.measured_cessation == s.stop_evidence.CESSATION_NOT_CONFIRMED, 4.0, "no cessation", after=after + 2.5)
        begins.append(after)
        time.sleep(3.0)
        c.clear()
        c.settle()
        after = time.time()
    if idle:                                                                 # the first motion after 3,600 counts from outside
        c.drive(NAVIGATION, (0.10, 0.0), 0.4, "authorized after the pushes")
        again = [m.measured_cpf for t, m in c.up.seen["/base/status"] if t > c.windows[-1]["start"] and m.measured_valid]
        assert min(min(x) for x in again) > -1
    trace = c.finish()
    pushed = [t for t, _ in events(c.motor, "FAULT_ACTIVATED")]
    onsets = pushed if idle else [next(x for x, cmd, y in trace if cmd == "m" and y == (0, 0) and x > t) for t in begins]
    assert len(onsets) == 3
    trials = [stages(c, trace, x, "FLT-BASE-UNCMD", lambda a, b: abs(a) >= 3 or abs(b) >= 3, 0.3, only_after=not idle) for x in onsets]
    for r in trials:
        assert 0.3 - CYCLE <= r["latch_published"] <= 0.3 + 4 * CYCLE + LATENCY, r
    if idle:
        assert set(targets(trace, 0.0, c.windows[-1]["start"])) == {(0, 0)}
    report_stages(c, case, "SVO-MOB-014", trials, 0.3 + CYCLE, ("evidence_complete", "driver_detected", "supervisor_latch", "latch_published"))


# ------------------------------------------------------------------------- stop, latches, serial faults
def test_software_stop_timing_and_latches_across_a_supervisor_restart(chain, evidence):
    """Ten software stops with motion at different phases; the latch and its reason survive a crash of the supervisor."""
    c = chain()
    for k in range(10):
        c.drive((MANUAL, NAVIGATION)[k % 2], (0.10, 0.0), 0.15 + 0.013 * k, f"stop-{k}")
        t = time.time()
        assert c.up.call("stop", caller="e2_any_node", reason=f"trial {k}").accepted
        c.forbid(t + 0.17 + LATENCY)
        c.trial("software-stop", t, 0.0, path=0.17, criterion={"SVO-SAF-008": ("zero_executed", 0.17), "AN-08 estimate, software stop": ("zero_executed", 0.17)})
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


def only_the_reset(c, *others):
    """The latched faults are the reset and `others`. If a cycle of the supervisor falls between the status of the poll whose reply the reset
    destroyed and the next one, it has also latched that there was no valid measurement: true, and before the reset was known."""
    at = lambda f: f.time.sec + f.time.nanosec * 1e-9                                              # noqa: E731
    found = {f.code: f for f in c.status().latched_faults}
    missed = found.pop("FLT-BASE-COMM", None)
    return set(found) == {"FLT-BASE-RESTART", *others} and (missed is None or (
        missed.detail == "C4: no valid wheel measurement" and at(missed) <= at(found["FLT-BASE-RESTART"])))


@pytest.mark.parametrize("boot_ms", [5, 1000])
def test_a_reset_of_the_motor_nano_under_a_running_authorization(chain, evidence, boot_ms):
    """Interval from the reset to the poll that reveals it and to the first zero or silence, and the targets in between. A short boot shows as
    a reset, which gets one zero (OD-INC4B4-01); a normal one is a communication fault first, whose zero the bootloader discards."""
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
    assert [a[2] for a in after if a[1] == "m" and a[0] >= reveal] == ([(0, 0)] if boot_ms == 5 else [])
    assert only_the_reset(c) if boot_ms == 5 else c.latched() == want         # and no missing motion of wheels that were stopped
    evidence.set(reset_to_revealing_poll_s=reveal, reset_to_latch_s=round(t - reset, 4), targets_after_reset=len(nonzero))


@pytest.mark.parametrize("case", ["acknowledged", "reply-lost", "refused", "pushed"])
def test_a_target_in_the_restarted_controller_under_a_running_mission(chain, run_dir, evidence, case):
    """INC4B4-F01 through the installed supervisor and arbiter. The reset destroys the reply to an `e`; the target of that cycle always reaches
    the restarted controller before the driver can know. One zero ends it (OD-INC4B4-01), or, when the host refuses that write, the
    controller's auto-stop. The supervisor latches the reset and nothing else, unless the wheels are turned by hand or go on turning under the
    target that no zero ended: both are motion without authority (OD-INC4B6-01, Option B)."""
    host = HostFaults(run_dir, "motor-host")
    at = 90 if case == "refused" else 30
    faults = [{"fault": "reset", "trigger": {"at_moving_frame": at}, "params": {"boot_silent_ms": 5, "request": "e"}}]
    if case == "reply-lost":
        faults.append({"fault": "no_reply", "trigger": {"at_moving_frame": at}, "params": {"request": "m 0 0"}})
    if case == "pushed":
        faults.append({"fault": "external_motion", "trigger": {"at_moving_frame": at}, "params": {"wheel": "both", "counts_per_s": 400}})
    c = chain(motor_faults=faults, env={"motor_nano_driver": host.env})
    c.drive(NAVIGATION, seconds=0.0)
    if case == "refused":
        host.cut_next_zero(0)
    t, _ = c.until(lambda s: "FLT-BASE-RESTART" in {f.code for f in s.latched_faults}, 8.0, "reset latched")
    c.windows[-1]["end"] = t + LATENCY
    time.sleep(2.8)                                                          # the old false FLT-BASE-NOMOTION came 1.8 s after the reset
    s, b, codes = c.status(), c.base(), c.latched()
    assert only_the_reset(c, *(["FLT-BASE-UNCMD"] if case in ("pushed", "refused") else [])), c.describe()
    assert b.uncommanded_events == 2 * (case in ("pushed", "refused"))
    refused = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=sorted(codes))
    assert not refused.accepted and not c.request(NAVIGATION).accepted and not c.request(MANUAL).accepted
    e = s.stop_evidence
    want = {"refused": e.ZERO_NOT_ISSUED, "reply-lost": e.ZERO_ISSUED}.get(case, e.ZERO_ACKNOWLEDGED)
    assert e.authorization_revoked and e.zero_command == want == b.zero_command
    assert (e.measured_cessation == e.CESSATION_CONFIRMED) == (case != "pushed")
    assert b.driver_state == BaseStatus.STATE_FAULT_RESET and not b.no_motion_events and not b.tracking_events
    c.finish()
    r = after_reset(c.motor, [(x, d["decision"]) for x, d in c.decisions("motor_nano_driver")])
    wall = [x for x, y in events(c.motor, "RESET") if y["detail"]["reason"] == "fault"][-1]
    r["supervisor"] = [(round((x - wall) * 1e3, 1), d["decision"][:90]) for x, d in c.decisions("supervisor") if x > wall]
    r["cessation_after_revocation_s"] = e.cessation_delay
    (run_dir / "reset.json").write_text(json.dumps(r, indent=1))
    evidence.set(**{f"reset_{k}_ms": str(v) for k, v in r.items() if k not in ("driver", "supervisor")})
    assert [x for _, x in r["targets_before_poll"]] == [(31, 31)] and not r["targets_after_poll"], r      # the stimulus, and its end
    if case == "refused":
        assert not r["zeros_after_poll"] and 500 < r["auto_stop_of_a_target"] - r["targets_before_poll"][0][0] <= 520
        found = next(x for x, what in r["driver"] if what == "detected FLT-BASE-UNCMD")
        assert r["targets_before_poll"][0][0] + 300 < found < r["auto_stop_of_a_target"] + 100
    else:
        assert len(r["zeros_after_poll"]) == 1 and r["zeros_after_poll"][0] - r["poll"] < (REPLY + LATENCY) * 1e3
        assert r["zeros_after_poll"][0] - r["targets_before_poll"][0][0] < 250 and r["auto_stop_of_a_target"] is None
    entered = next(x for x, what in r["driver"] if what == "FAULT_RESET")
    wrote = [x["write"] for x in host.log() if "write" in x and (x["t"] - wall) * 1e3 > entered - 0.5]
    assert wrote[0] == ("" if case == "refused" else "m 0 0\r") and set(wrote[1:]) == {"e\r"}


@pytest.mark.parametrize("case", ["part-pushed", "part", "whole-pushed"])
def test_motion_after_the_one_zero_of_a_reset(chain, run_dir, evidence, case):
    """INC4B5-F01 through the installed supervisor and arbiter. As above, the target of the cycle whose reply the reset destroys reaches the
    restarted controller. The host accepts four bytes of the driver's one zero and the CR before the next poll completes it, or accepts all of
    it. Then, once the wheels have run out, they are turned by hand for 0.4 s, less than it takes to see that with the auto-stop as the
    only end of the doubt. Each statement is taken from its own source: accepted bytes from the host, execution, reply and wheels from the
    simulator, conclusions from the logs and messages of the installed processes."""
    part, push = case.startswith("part"), case.endswith("pushed")
    host = HostFaults(run_dir, "motor-host")
    faults = [{"fault": "reset", "trigger": {"at_moving_frame": 90}, "params": {"boot_silent_ms": 5, "request": "e"}}]
    if push:
        faults.append({"fault": "external_motion", "trigger": {"after_reset_us": 320_000}, "clear": {"duration_us": 400_000},
                       "params": {"wheel": "both", "counts_per_s": 400}})
    c = chain(motor_faults=faults, env={"motor_nano_driver": host.env})
    c.drive(NAVIGATION, seconds=0.0)                                         # beyond the zero of the start
    if part:
        host.cut_next_zero(4)
    t, _ = c.until(lambda s: "FLT-BASE-RESTART" in {f.code for f in s.latched_faults}, 8.0, "reset latched")
    c.windows[-1]["end"] = t + LATENCY
    time.sleep(2.8)
    s, b, codes = c.status(), c.base(), c.latched()
    only = only_the_reset(c, *(["FLT-BASE-UNCMD"] if push else []))          # judged below; the end of the driver adds a latch
    statuses = [m for _, m in c.up.seen["/base/status"] if m.driver_state == BaseStatus.STATE_FAULT_RESET]
    refused = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=sorted(codes))
    assert not refused.accepted and not c.request(NAVIGATION).accepted and not c.request(MANUAL).accepted
    trace = c.finish()

    # the record, before any judgement
    log = c.decisions("motor_nano_driver")
    r = after_reset(c.motor, [(x, d["decision"]) for x, d in log])
    wall = [x for x, y in events(c.motor, "RESET") if y["detail"]["reason"] == "fault"][-1]
    ms = lambda x: round((x - wall) * 1e3, 1)                                                      # noqa: E731
    entered = next(x for x, what in r["driver"] if what == "FAULT_RESET")
    r["host_writes"] = [(ms(x["t"]), x["write"]) for x in host.log() if "write" in x and ms(x["t"]) > entered - 0.5]
    r["push"] = [ms(x) for x, y in events(c.motor, "FAULT_ACTIVATED", "FAULT_CLEARED") if y["detail"]["fault"] == "external_motion"]
    rows = timing.intervals(replies(c.motor))
    r["intervals"] = [(ms(x.begin), ms(x.end), round(float(x.left), 2), round(float(x.right), 2)) for x in rows if 0 < ms(x.begin) < 1500]
    r["supervisor"] = [(ms(x), d["decision"][:90]) for x, d in c.decisions("supervisor") if x > wall]
    r["statuses"] = [(ms(stamp_s(m.header)), ms(x), m.driver_state, m.zero_command, m.measured_valid, [round(float(y), 2) for y in m.measured_cpf], int(m.uncommanded_events))
                     for x, m in c.up.seen["/base/status"] if 0 < ms(x) < 1500]
    r["latched"], r["measured_cessation"] = sorted(codes), int(s.stop_evidence.measured_cessation)
    r["cessation_after_revocation_s"] = s.stop_evidence.cessation_delay
    (run_dir / "reset.json").write_text(json.dumps(r, indent=1))
    evidence.set(**{f"reset_{k}_ms": str(r[k]) for k in ("targets_before_poll", "poll", "zeros_after_poll", "zeros_after_poll_as_received", "zero_replies_sent",
                                                        "targets_after_poll", "auto_stop_of_a_target", "push")})

    # the stimulus: a retained target, one zero, ended as intended, and nothing after it but polls
    assert [x for _, x in r["targets_before_poll"]] == [(31, 31)] and not r["targets_after_poll"] and r["auto_stop_of_a_target"] is None, r
    zero, = r["zeros_after_poll"]
    answered, = r["zero_replies_sent"]
    assert r["zeros_after_poll_as_received"] == ["m 0" if part else "m 0 0"]
    first = ["m 0 ", "\r"] if part else ["m 0 0\r"]
    wrote = [w for _, w in r["host_writes"]]
    assert wrote[:len(first)] == first and set(wrote[len(first):]) == {"e\r"} and len(wrote) > 60
    turning = lambda left, right: abs(left) >= 3 or abs(right) >= 3                                # noqa: E731
    since = [x for x in rows if x.begin >= wall + zero * 1e-3]
    if push:
        on, off = (wall + x * 1e-3 for x in r["push"])
        coast = [x for x in since if x.end <= on][-1]
        assert not turning(coast.left, coast.right), "the push is not apart from the wheels running out"
        inside = timing.sustained([x for x in since if x.begin >= on and x.end <= off], on, turning, 0.3)
        assert inside is not None, "evidence gap: no 0.3 s of adjoining intervals within the push"
        r["within_the_push_s"] = inside["evidence_lasts"]
    else:
        assert timing.sustained(since, wall, turning, 0.3) is None

    # the conclusions
    assert only, (sorted(codes), r["driver"])
    completed = [x for x, what in r["driver"] if what.startswith("reset zero completed")]
    assert len(completed) == part and all(answered - 1 <= x <= answered + (REPLY + LATENCY) * 1e3 for x in completed)
    assert b.driver_state == BaseStatus.STATE_FAULT_RESET and not b.no_motion_events and not b.tracking_events and b.uncommanded_events == 2 * push
    e = s.stop_evidence
    want = e.ZERO_NOT_ISSUED if part else e.ZERO_ACKNOWLEDGED               # no `m 0 0` was written in full, whatever its beginning did
    assert e.authorization_revoked and e.zero_command == want and {m.zero_command for m in statuses} == {want}
    assert not any(m.command_accepted or any(m.target_cpf) for m in statuses) and len(statuses) > 60
    assert e.measured_cessation == e.CESSATION_CONFIRMED                     # of this stop; the push comes later
    latched = {f.code: f.time.sec + f.time.nanosec * 1e-9 for f in s.latched_faults}
    leases = [m.source.value for _, m in c.up.seen["/safety/motion_authorization"] if stamp_s(m.header) > latched["FLT-BASE-RESTART"]]
    assert len(leases) > 20 and set(leases) == {NONE}
    if push:
        text = next(f.reason for f in s.latched_faults if f.code == "FLT-BASE-UNCMD")
        assert "software cannot remove motor power" in text and "physical intervention" in text
        trial = stages(c, trace, on, "FLT-BASE-UNCMD", turning, 0.3)
        assert trial["driver_detected"] < off - on and trial["zero_executed"] is None
        report_stages(c, f"after a reset, {case}", "SVO-MOB-014", [trial], 0.3 + CYCLE, ("evidence_complete", "driver_detected", "supervisor_latch", "latch_published"))
        r["stages"] = trial
        (run_dir / "reset.json").write_text(json.dumps(r, indent=1))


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
    divergent = c.running["peer"].identity()["configuration_sha256"]
    # The observer of the test finds the new publisher independently of the supervisor, before it or after it.
    c.until(lambda m: m.host == "pi" and m.configuration_identity.value == divergent, 10.0, "the divergent identity, observed",
            "/system/runtime_identity", after=t)
    received = next(x for x, m in c.up.seen["/system/runtime_identity"] if m.host == "pi" and m.configuration_identity.value == divergent)
    evidence.set(observed_after_the_latch_s=round(received - t_latch, 4))
    published = {m.configuration_identity.value for _, m in c.up.seen["/system/runtime_identity"] if m.host == "pi"}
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
