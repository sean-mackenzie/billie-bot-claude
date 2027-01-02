"""E2: every class A fault from its trigger to the operator's clearance, class B and C, cancellation and the latch record (#90).

The installed supervisor, arbiter and drivers with the simulated Nanos of the chain (test_e2_safety_chain.py). A trigger is either real for
this environment (a device, process or topic does it) or comes from a named substitute for a producer that does not exist yet; what is
judged is always the decision of the installed supervisor and the wire of the simulated Motor Nano, never the substitute's own statement.

Not evidence of the missing producers (console, mission manager, navigation, thermal, acoustic, store) nor of any physical stop.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Callable

import pytest
import yaml

from billiebot_common.qos import NOMINAL_RATE_HZ, q_cmd
from billiebot_interfaces.msg import BaseStatus, MissionStatusV2, MotionCommand, PowerStatus, SafetyStatus
from billiebot_tests.e2_harness import battery
from billiebot_tests.e2_harness.chain import GATEWAY, LATENCY, MANUAL, NAVIGATION, NONE, PI_NODE, POWER, STOP_BOUND, Chain
from billiebot_tests.e2_harness.drivers import Driver, HostFaults, qualified_inputs

S = SafetyStatus
STOP = "FLT-OP-STOP"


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


# ----------------------------------------------------------------------------------- the matrix
def push(n, wheel, speed, seconds=None):
    return {"fault": "external_motion", "trigger": {"at_signal": n}, "params": {"wheel": wheel, "counts_per_s": speed},
            **({"clear": {"duration_us": round(seconds * 1e6)}} if seconds else {})}


def stall(n):
    return {"fault": "wheel_stall", "trigger": {"at_signal": n}, "params": {"wheel": "left"}, "clear": {"duration_us": 2_500_000}}


def reset(n):
    return {"fault": "reset", "trigger": {"at_signal": n}, "params": {"boot_silent_ms": 5}}


def crash(c):
    c.kill("supervisor")
    c.start("supervisor")


# A crash leaves the endpoint of the dead process to DDS for 10 s. One code of each producer goes through it, the others through an orderly
# stop: the record that must survive is the same file, written when the fault was latched.
CRASHED = {"FLT-SUP-RESTART", "FLT-SUP-LOSS", "FLT-BASE-UNCMD", "FLT-PWR-CRITICAL"}


def restart(c, code) -> float:
    """Returns the time after which a status is the new supervisor's."""
    if code in CRASHED:
        t = time.time() + 0.5
        crash(c)
        return t
    c.running["supervisor"].stop()
    t = time.time()
    c.start("supervisor")
    return t


def silence_heartbeat(c):
    c.up.silent.add("heartbeat")


def rogue(c):
    c.rogue = c.up.node.create_publisher(MotionCommand, "/motion/cmd_authorized", q_cmd(NOMINAL_RATE_HZ["/motion/cmd_authorized"]))


def restart_motor_driver(c):
    c.running["motor_nano_driver"].stop()
    c.start("motor_nano_driver")


def diverge(c):
    other = qualified_inputs(c.run_dir / "other", accept={**POWER, "drive.wheel_radius": (0.0345, "m", "CAL-ODOM-01")})
    c.good_peer = c.running["peer"]
    c.start("peer", inputs=other, label="divergent", artifact_file="")


def converge(c):
    """The other configuration is gone. A supervisor that has seen it stays with its conflict; one that starts now has not."""
    c.running["peer"].stop()
    c.running["peer"] = c.good_peer
    c.kill("supervisor")
    c.start("supervisor")
    session(c)


def end_mission(c):
    c.up.mission = (c.up.mission[0], False)
    c.up.emit("mission")


def over(name, **fields):
    return lambda c: c.up.over.__setitem__(name, fields)


def battery_service(c):
    """A healthy voltage alone lets nobody clear a critical battery; a verified service after it does (INC5-F04, OD-INC5B3-01). Its evidence is synthetic."""
    c.up.over.pop("power")
    time.sleep(0.5)
    refused(c, "FLT-PWR-CRITICAL", "no verified service after it")
    battery.write_history(c.state_dir, boundary="e2-battery-service-2", resolves=battery.critical_event(c.state_dir))
    time.sleep(1.5)                                          # the supervisor looks once a second


def session(c):
    c.until(lambda s: s.epoch > 0, 30.0, "supervisor status", after=time.time())
    c.open()
    if "heartbeat" not in c.up.silent:
        c.until(lambda s: c.condition("C1", s).state == 1, 3.0, "a supervised session", after=time.time())


@dataclass(frozen=True)
class Case:
    trigger: Callable
    detail: str                                              # in the stored triggering values
    refusal: str = ""                                        # why a clear is refused while the cause lasts; '': an event that is over
    resolve: Callable = lambda c: None
    source: int = NAVIGATION                                 # under authority of this source; NONE: without any
    substitute: str = ""                                     # who stands in for a producer that does not exist
    before: Callable = lambda c: None                        # after the latch, before the refused clear
    also: tuple[str, ...] = ()                               # what else this event may truthfully latch
    again: bool = False                                      # an event: once more after the clearance
    chain: dict | None = None


UNCMD, RESTART, COMM, PUBLISHER = "FLT-BASE-UNCMD", "FLT-BASE-RESTART", "FLT-BASE-COMM", "FLT-ARB-PUBLISHER"
MATRIX = {
    STOP: Case(lambda c: c.up.call("stop", caller="e2_any_node", reason="matrix"), "e2_any_node: matrix", source=MANUAL, again=True),
    "FLT-SUP-LOSS": Case(silence_heartbeat, "operator heartbeat is", "no operator heartbeat received", lambda c: c.up.silent.discard("heartbeat"),
                         source=MANUAL, again=True),
    "FLT-ROLE-MOTOR": Case(lambda c: None, "another device", "role verification", lambda c: c.reconnect("motor"), source=NONE, also=(RESTART, COMM),
                           chain={"motor_faults": [{"fault": "wrong_role", "trigger": {"at_us": 0}}], "wait": False}),
    "FLT-ROLE-SENSOR": Case(lambda c: c.signal_sensor(), "Sensor Nano", "Sensor Nano", lambda c: c.reconnect("sensor"),
                            chain={"sensor_faults": [{"fault": "wrong_role", "trigger": {"at_signal": 1}}]}),
    COMM: Case(lambda c: c.signal_motor(), "", "motor driver fault|no valid wheel measurement", restart_motor_driver, also=(RESTART,),
               chain={"motor_faults": [{"fault": "no_reply", "trigger": {"at_signal": 1}, "clear": {"duration_us": 3_000_000}}]}),
    RESTART: Case(lambda c: c.signal_motor(), "(?i)reset", "motor driver fault", restart_motor_driver, source=MANUAL, also=(COMM,), again=True,
                  chain={"motor_faults": [reset(1), reset(2)]}),
    "FLT-BASE-NOMOTION": Case(lambda c: c.signal_motor(), "measured .* counts/frame", "wheels still move|still reports", lambda c: time.sleep(9.0),
                              before=lambda c: (time.sleep(2.2), c.signal_motor(), time.sleep(0.6)), also=(UNCMD,), again=True,
                              chain={"motor_faults": [stall(1), push(2, "both", 400, 12.0), stall(3)]}),
    "FLT-BASE-TRACK": Case(lambda c: c.signal_motor(), "measured .* counts/frame", "wheels still move|still reports", lambda c: time.sleep(9.0),
                           also=(UNCMD,), again=True, chain={"motor_faults": [push(1, "right", 2400, 12.0), push(2, "right", 2400, 2.0)]}),
    UNCMD: Case(lambda c: c.signal_motor(), "measured .* counts/frame", "wheels still move|still reports", lambda c: time.sleep(9.0), source=NONE,
                again=True, chain={"motor_faults": [push(1, "both", 400, 12.0), push(2, "both", 400, 2.0)]}),
    PUBLISHER: Case(rogue, r"\b(2|second) publishers?\b", "2 publishers|second publisher", lambda c: (c.up.node.destroy_publisher(c.rogue), time.sleep(0.5)), again=True),
    "FLT-SUP-RESTART": Case(crash, "previous supervisor process ended while it was authorizing motion", "a mission is still executing", end_mission,
                            also=(PUBLISHER,), again=True),
    "FLT-PWR-CRITICAL": Case(over("power", policy_state=PowerStatus.POLICY_CRITICAL, critical_latched=True, filtered_voltage=9.6), "9.60 V",
                             "still critical", battery_service, chain={"policy": {}},          # a hold time of 60 s: the shutdown is not due here
                             substitute="IF-ROS-16 and the service evidence of the harness; with battery_monitor: test_e2_battery_chain.py"),
    "FLT-NAV-FOREIGN": Case(over("mission", foreign_goal=MissionStatusV2.FOREIGN_GOAL_ACTIVE, foreign_goal_id="goal-from-rviz"), "goal-from-rviz",
                            "no later mission status states", lambda c: (c.up.over.pop("mission"), time.sleep(1.0)),
                            before=lambda c: (over("mission", foreign_goal=0)(c), time.sleep(0.6)),       # UNKNOWN is no evidence that it is gone
                            substitute="mission manager (INC-12): it reports the goal"),
    "FLT-CFG": Case(diverge, "host pi", "host pi", converge)}


def stamp_s(f) -> float:
    return f.time.sec + f.time.nanosec * 1e-9


def latch(c, code, after, timeout_s=15.0):
    _, s = c.until(lambda s: code in {f.code for f in s.latched_faults}, timeout_s, code, after=after)
    return next(f for f in s.latched_faults if f.code == code), s


def same(a, b):
    return (a.code, a.time, a.reason, a.detail, a.fault_class) == (b.code, b.time, b.reason, b.detail, b.fault_class)


def refused(c, code, why, **request):
    r = c.up.call("clear", **{"caller": GATEWAY, "session_id": c.up.session, "fault_codes": [code], **request})
    text = "; ".join([*r.reasons, *(x.reason for x in r.refused)])
    assert not r.accepted and code in c.latched() and re.search(why, text), (code, text)
    return text


def no_motion(c, source, seconds=1.0):
    """The commands go on and nothing moves by itself."""
    for name in ("manual", "navigation"):
        c.up.speed[name] = (0.10, 0.0)
    time.sleep(seconds)
    s = c.status()
    assert s.active_source.value == NONE and s.system_mode == S.MODE_MONITORING and not s.latched_faults and not any(c.base().target_cpf)


@pytest.mark.parametrize("code", sorted(MATRIX))
def test_class_a(chain, evidence, code):
    """V2-SAF-007, -010 (SW §23.6, §23.7): trigger, revocation and outcome; stored code, time, reason and values; refusals of an unauthorized caller, a stale
    session and a lasting cause; a crash or an orderly stop of the supervisor in between; clearance per code by the operator; nothing moves until requested."""
    x = MATRIX[code]
    c = chain(**(x.chain or {}))
    if x.source != NONE:
        c.drive(x.source, name=code)
    elif (x.chain or {}).get("wait") is False:
        session(c)
        c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-CFG"])      # the first start without a record
    t0 = time.time()
    x.trigger(c)
    f, s = latch(c, code, 0.0 if x.chain and x.chain.get("wait") is False else t0 - 0.01, 30.0)
    assert f.fault_class == f.CLASS_A_LATCHING and f.reason and re.search(x.detail, f.detail), (f.reason, f.detail)
    assert t0 - 60 < stamp_s(f) <= time.time() and s.system_mode == S.MODE_FAULT_LATCHED and s.active_source.value == NONE
    if x.source != NONE:
        c.forbid(stamp_s(f) + 0.30 + STOP_BOUND + LATENCY)
    e = s.stop_evidence
    if x.source != NONE and code != "FLT-SUP-RESTART":       # there it ended with the process that had granted it
        assert e.authorization_revoked and e.loss_class == e.CLASS_A_LATCHING and {code, *x.also} >= set(e.cause_codes) and e.cause_codes, list(e.cause_codes)
        assert e.required_outcome.value == (e.required_outcome.ABORTED_SAFETY if x.source == NAVIGATION else e.required_outcome.NONE)
    if code != "FLT-SUP-RESTART":
        end_mission(c)                                       # what a mission manager does when authority ends
    x.before(c)
    # On record, with what it was.
    c.until(lambda s: s.latch_record_current, 3.0, "a current latch record", after=time.time())
    stored = {r["code"]: r for r in json.loads((c.state_dir / "safety_latches.json").read_text())["latches"]}[code]
    assert (stored["time_ns"], stored["reason"], stored["detail"]) == (f.time.sec * 10**9 + f.time.nanosec, f.reason, f.detail)
    if code == "FLT-SUP-RESTART":
        session(c)
    refused(c, code, "only operator_gateway", caller="mission_manager")
    refused(c, code, "not the active supervision session", session_id="another")
    if x.refusal and code != "FLT-SUP-LOSS":                 # its heartbeat is asked for below, in a new session
        refused(c, code, x.refusal)
        assert not next(y for y in c.status().latched_faults if y.code == code).clearable
    # A crash or a stop does not clear it, and the former session clears nothing.
    old, c.up.session = c.up.session, ""
    g, _ = latch(c, code, restart(c, code), 30.0)
    assert same(f, g), (f, g)
    session(c)
    refused(c, code, "not the active supervision session", session_id=old)
    if x.refusal:
        # Until the restarted supervisor has heard every node it names what it has not heard; it refuses all the while.
        for _ in range(30):
            if re.search(x.refusal, refused(c, code, "")):
                break
            time.sleep(0.1)
        refused(c, code, x.refusal)
    assert not c.request(MANUAL).accepted
    x.resolve(c)
    time.sleep(0.5)
    g, _ = latch(c, code, time.time(), 20.0)
    assert same(f, g), "resolving the cause clears nothing"
    seen = c.latched()
    c.clear(allowed={code, *x.also, PUBLISHER})              # PUBLISHER: DDS keeps the endpoint of the crashed supervisor for its lease
    if code != "FLT-SUP-RESTART":
        assert seen <= {code, *x.also, PUBLISHER}, seen
    c.settle()
    no_motion(c, x.source)
    c.new_mission()
    c.drive(x.source or MANUAL, name="after a new request")
    if x.again:
        if x.source == NONE:
            c.release(MANUAL)
            c.settle()
        t0 = time.time()
        x.trigger(c)
        g, _ = latch(c, code, t0 + (0.5 if code == "FLT-SUP-RESTART" else -0.01), 30.0)
        assert stamp_s(g) > stamp_s(f), "a new event has its own time"
        c.forbid(stamp_s(g) + 0.30 + STOP_BOUND + LATENCY)
        if code == "FLT-SUP-LOSS":
            c.up.silent.discard("heartbeat")
        if code == PUBLISHER:
            c.up.node.destroy_publisher(c.rogue)
    evidence.set(fault=code, producer=x.substitute or "this environment", trigger_to_latch_s=round(stamp_s(f) - t0, 3) if not x.again else "", detail=f.detail[:200])
    c.finish()


def test_concurrent_faults_are_cleared_one_by_one(chain):
    """A critical battery, a foreign goal and two stops. The first stop keeps its time. Each clear removes what it names and nothing else; the mode stays
    latched until the last one; a request that mixes a cleared with a lasting cause says which."""
    c = chain(policy={})
    c.drive(NAVIGATION)
    t0 = time.time()
    over("power", policy_state=PowerStatus.POLICY_CRITICAL, critical_latched=True, filtered_voltage=9.6)(c)
    over("mission", foreign_goal=MissionStatusV2.FOREIGN_GOAL_ACTIVE, foreign_goal_id="g")(c)
    c.up.call("stop", caller="e2_a", reason="first")
    first, _ = latch(c, STOP, t0)
    c.forbid(stamp_s(first) + STOP_BOUND + LATENCY)
    c.up.call("stop", caller="e2_b", reason="second")
    c.until(lambda s: len(s.latched_faults) == 3, 3.0, "three faults", after=t0)
    again, _ = latch(c, STOP, time.time())
    assert same(first, again)
    everything = {STOP, "FLT-PWR-CRITICAL", "FLT-NAV-FOREIGN"}
    r = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=sorted(everything))
    assert set(r.cleared_codes) == {STOP} and {x.item for x in r.refused} == everything - {STOP}
    time.sleep(0.3)
    assert c.latched() == everything - {STOP} and c.status().system_mode == S.MODE_FAULT_LATCHED
    c.up.over.pop("mission")
    time.sleep(1.0)
    r = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-NAV-FOREIGN"])
    assert list(r.cleared_codes) == ["FLT-NAV-FOREIGN"] and not c.request(MANUAL).accepted
    battery_service(c)
    r = c.up.call("clear", caller=GATEWAY, session_id=c.up.session, fault_codes=["FLT-PWR-CRITICAL", "FLT-XYZ"])
    assert list(r.cleared_codes) == ["FLT-PWR-CRITICAL"] and [x.item for x in r.refused] == ["FLT-XYZ"]
    c.settle()
    no_motion(c, NAVIGATION)
    c.finish()


# ------------------------------------------------------------------- the navigation cancellation
@pytest.mark.parametrize("answer, result", [("late", "CONFIRMED"), ("refused", "REFUSED"), ("silent", "NOT_CONFIRMED")])
def test_revocation_never_waits_for_the_cancellation(chain, evidence, answer, result):
    """SW §23.8. The mission manager is a substitute that answers late, with a refusal, or not at all. Authority and the wheels end the same way each time
    (zero within 0.17 s); the cancellation, the zero, its acknowledgement and the measured cessation are separate statements."""
    M = MissionStatusV2
    c = chain()
    c.up.cancel = {"late": (M.CANCEL_CONFIRMED, 1.2), "refused": (M.CANCEL_REFUSED, 0.0), "silent": None}[answer]
    c.drive(NAVIGATION)
    t = time.time()
    assert c.up.call("stop", caller="e2", reason=answer).accepted
    c.forbid(t + 0.17 + LATENCY)
    c.trial(f"cancellation-{answer}", t, 0.0, path=0.17, criterion={"SVO-SAF-008": ("zero_executed", 0.17)})
    E = c.status().stop_evidence
    _, s = c.until(lambda s: s.stop_evidence.measured_cessation == E.CESSATION_CONFIRMED, 2.0, "measured cessation", after=t)
    e = s.stop_evidence
    assert e.zero_command == BaseStatus.ZERO_ACKNOWLEDGED and e.cancellation_request == 1
    if answer != "refused":
        assert e.navigation_cancellation == E.NAVIGATION_CANCEL_REQUESTED, "said while it is not known"
    want = getattr(E, f"NAVIGATION_CANCEL_{result}")
    at, s = c.until(lambda s: s.stop_evidence.navigation_cancellation == want, 5.0, result, after=t)
    assert s.stop_evidence.required_outcome.value == s.stop_evidence.required_outcome.ABORTED_SAFETY and s.stop_evidence.required_outcome.mission_id == "mission-1"
    evidence.set(cancellation=result, cancellation_known_after_s=round(at - t, 3), cessation_delay_s=round(e.cessation_delay, 3))
    c.timing(c.finish())


# --------------------------------------------------------------------------------- class C
def test_degraded_functions_are_reported_and_stop_nothing(chain):
    """V2-SAF-008 (part): the thermal node reports a fault, acoustic, store and clock have no producer here, and the IMU stops. Each is reported with its reason; both sources
    keep their authority. What a mission does about it is the mission manager's (SW §29.3)."""
    c = chain(sensor_faults=[{"fault": "rate_change", "trigger": {"at_signal": 1}, "params": {"record": "I", "period_us": 60_000_000}}])
    c.up.over[f"node:{PI_NODE}"] = {"state": 3, "reasons": ["no frames"]}        # the harness's stand-in for the Pi is this node; it stays alive
    c.drive(MANUAL)
    t = c.signal_sensor()
    c.until(lambda s: any(x.startswith("DEG-IMU") for x in s.degraded_functions), 5.0, "DEG-IMU", after=t)
    s = c.status()
    assert {x.split(":")[0] for x in s.degraded_functions} == {"DEG-THERMAL", "DEG-ACOUSTIC", "DEG-STORE", "DEG-TIME", "DEG-IMU"}
    assert all(len(x.split(": ", 1)[1]) > 5 for x in s.degraded_functions)
    time.sleep(1.0)
    assert c.status().active_source.value == MANUAL and any(c.base().target_cpf) and not c.latched()
    c.release(MANUAL)
    c.drive(NAVIGATION)
    assert c.status().active_source.value == NAVIGATION
    c.finish()


# --------------------------------------------------------------------------------- the record
@pytest.mark.parametrize("case", ["absent", "corrupt", "rolled-back", "crash-while-replacing"])
def test_a_latch_record_that_cannot_be_relied_on(chain, case):
    """V2-SAF-010: a supervisor that does not find its latest record starts latched with FLT-CFG and says why; what an old but whole record says
    stays latched too. The operator clears it; nothing clears itself. A temporary file of an interrupted replacement harms nothing."""
    c = chain(durable=True)
    record, witness = c.state_dir / "safety_latches.json", c.state_dir / "safety_latches.revision"
    c.up.call("stop", caller="e2", reason="on the older record")
    latch(c, STOP, 0.0)
    time.sleep(0.5)
    older = record.read_bytes()
    c.clear()
    time.sleep(0.3)
    c.running["supervisor"].stop()
    if case == "absent":
        record.unlink()
    elif case == "corrupt":
        record.write_bytes(record.read_bytes().replace(b'"epoch": ', b'"epoch": 1', 1))
    elif case == "rolled-back":
        assert record.read_bytes() != older
        record.write_bytes(older)                            # whole, with a valid digest
    else:
        (c.state_dir / ".safety_latches.json.999.tmp").write_bytes(older[:100])
    kept = witness.read_bytes()
    t = time.time()
    end_mission(c)
    c.up.session = ""
    c.start("supervisor")
    c.until(lambda s: s.epoch > 0, 30.0, "supervisor", after=t + 0.3)
    c.open()
    if case == "crash-while-replacing":
        time.sleep(1.0)
        assert "FLT-CFG" not in c.latched() and STOP not in c.latched()
    else:
        f, s = latch(c, "FLT-CFG", t + 0.3)
        assert {"absent": "no latch record", "corrupt": "not trusted", "rolled-back": "rolled back"}[case] in f.detail, f.detail
        assert (STOP in {x.code for x in s.latched_faults}) == (case == "rolled-back")
        assert not c.request(MANUAL).accepted
        assert json.loads(witness.read_text())["revision"] > json.loads(kept)["revision"], "no revision is used twice"
    c.clear()
    c.settle()
    c.new_mission()
    c.drive(MANUAL)
    c.finish()


def test_a_stop_that_cannot_be_recorded_still_stops(chain, run_dir, evidence):
    """The disk fails while motion is authorized. The stop does not wait for it; the status says that the record is behind and why, and a clear is refused
    because it could not be put on record. When the disk works again the record is written and the operator can clear."""
    host = HostFaults(run_dir, "supervisor", watch_wheels=True)
    c = chain(env={"supervisor": host.env}, durable=True)
    c.drive(MANUAL)
    host.disk(0.4, "file")
    t = time.time()
    assert c.up.call("stop", caller="e2", reason="with a failing disk").accepted
    c.forbid(t + 0.17 + LATENCY)
    c.trial("software-stop-failing-disk", t, 0.0, path=0.17, held_up=True, criterion={"SVO-SAF-008": ("zero_executed", 0.17)})
    _, s = c.until(lambda s: s.storage_problem and not s.latch_record_current, 3.0, "the storage problem", after=t)
    assert "latch record not written" in s.storage_problem and STOP in {f.code for f in s.latched_faults}
    for _ in range(3):
        t = time.monotonic()
        refused(c, STOP, "latch record not written")
        assert time.monotonic() - t < 1.5, "the operator is answered: one write in progress and the one for the clear"
    time.sleep(2.5)
    host.disk()
    c.until(lambda s: s.latch_record_current and not s.storage_problem, 5.0, "a current record", after=time.time())
    assert STOP in {x["code"] for x in json.loads((c.state_dir / "safety_latches.json").read_text())["latches"]}
    c.clear()
    c.settle()
    r, = c.timing(c.finish())["software-stop-failing-disk"]
    assert r["supervisor_result"] == "confirmed", r          # with the record of watch_wheels nothing about it is left open (INC5B2-V01)
    evidence.set(**{f"standstill_{k}": r[f"supervisor_{k}"] if k == "pair" else round(r[f"supervisor_{k}"], 4) for k in ("decided", "publication_latency", "adjustment", "pair")})
    failed = [x["t"] for x in host.log() if x.get("fault") == "disk" and x["failed"]]
    assert len(failed) >= 5, "the stimulus did not occur"
    evidence.set(failed_flushes=len(failed), last_gaps_s=[round(b - a, 2) for a, b in zip(failed, failed[1:])][-2:])


def test_a_supervisor_without_a_valid_configuration_accepts_every_stop(chain, run_dir, evidence):
    """The snapshot is not the one named, so that the core cannot be constructed. The process stays, inhibits, grants and clears nothing, takes a stop from anyone with any
    code, and records it: the next supervisor with a valid configuration starts with both faults."""
    c = chain()
    c.drive(MANUAL)
    c.release(MANUAL)
    good = c.running["supervisor"]
    c.up.session = ""
    end_mission(c)
    good.stop()
    effective = run_dir / "supervisor1-config/effective"
    ident = json.loads((effective / "identity.json").read_text())
    params = {"effective_dir": str(effective), "configuration_identity": ident["configuration_sha256"], "snapshot_identity": "of another snapshot", "data_source": "MOCK",
              "host_id": "jetson", "peer_host_id": "pi", "state_dir": str(c.state_dir)}
    (run_dir / "invalid.yaml").write_text(yaml.safe_dump({"/**": {"ros__parameters": params}}))
    t = time.time()
    c.running["supervisor"] = Driver(c.procs.start("supervisor-invalid", ["ros2", "run", "billiebot_safety", "safety_supervisor", "--ros-args", "--params-file",
                                                                          str(run_dir / "invalid.yaml")]), effective / "identity.json")
    g, s = latch(c, "FLT-CFG", t + 0.3, 20.0)
    assert g.detail and s.system_mode == S.MODE_FAULT_LATCHED
    for code in ("", "no such code", "FLT-SUP-LOSS\x07", "x" * 300):
        assert c.up.call("stop", caller="", reason="", fault_code=code).accepted, code
    f, _ = latch(c, STOP, t)
    r = c.up.call("clear", caller=GATEWAY, session_id="", fault_codes=[STOP])
    assert not r.accepted and not c.request(MANUAL).accepted
    c.until(lambda s: s.latch_record_current, 3.0, "a current record", after=time.time())
    c.running["supervisor"].stop()
    t = time.time()
    c.start("supervisor")
    c.until(lambda s: s.epoch > 0 and {STOP, "FLT-CFG"} <= {x.code for x in s.latched_faults}, 30.0, "both faults", after=t + 0.3)
    c.open()
    c.clear()
    c.settle()
    c.new_mission()
    c.drive(MANUAL)
    c.finish()
