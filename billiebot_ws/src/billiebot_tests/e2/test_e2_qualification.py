"""E2: what a physical qualification record permits, and the commissioning boundary in front of a simulated device (#91).

Three kinds of evidence, kept apart:
  * record evaluation: the installed resolver, run as its command, on run-local synthetic records. It says what a record would permit; no process runs under it;
  * nonphysical refusal: the installed nodes under a record that would permit something. They refuse the whole snapshot, whatever it says. This shows
    nothing about a single prerequisite;
  * downstream controls with the synthetic eligibility provider (e2/synthetic_eligibility), marked so. They show what follows a grant, never C6.

No record here is a qualification, an acceptance or an activity authorization. Nothing here is evidence for DD-01, VO-06 or any ladder row.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

from billiebot_common.config.identity import snapshot_digest
from billiebot_common.runtime_identity import build_info
from billiebot_interfaces.msg import BaseStatus, NodeStatus, SafetyStatus
from billiebot_tests.e2_harness.chain import HOST, LATENCY, MANUAL, NAVIGATION, NONE, PEER, POWER, STOP_BOUND, Chain
from billiebot_tests.e2_harness.drivers import events, qualified_inputs, synthetic, wire
from billiebot_tests.e2_harness.processes import wait_for
from billiebot_tests.e2_harness.simulators import start_simulator

bc, stamp = synthetic.bc, synthetic.stamp
NO_IDENTITY = "no node runs: the resolver's output and the boundary's journal are the evidence"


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


def resolve(inputs: dict[str, str], out: Path) -> dict:
    """The installed command, in a process of its own."""
    argv = ["ros2", "run", "billiebot_common", "resolve_config", "--output-dir", str(out), "--host-role", "jetson"]
    argv += [a for k, v in inputs.items() for a in (f"--{k.replace('_', '-')}", v)]
    p = subprocess.run(argv, capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    return json.loads((out / "effective/identity.json").read_text())


# --------------------------------------------------------------------------- record evaluation
NOT = {"satisfied": False, "evidence": None}
RECORDS = {                                                  # case -> (changes of qualified_inputs, unmet for MANUAL, unmet for MISSION)
    "control": ({}, set(), set()),
    "no record": ({"omit": ("pqr",)}, None, None),
    "manual only (v1)": ({"pqr": dict(qualification_stage="v1", authorized_modes={"manual": True, "mission": False})}, set(), None),
    "no acceptance": ({"history": False}, {"owner_acceptance"}, {"owner_acceptance"}),
    "other calibration": ({"pqr": dict(calibration_status__accepted_calibration_sha256="0" * 64)}, {"accepted_calibration_record"}, {"accepted_calibration_record"}),
    "other configuration": ({"pqr": dict(configuration_identity__motion_relevant_sha256="0" * 64)}, {"configuration_identity"}, {"configuration_identity"}),
    "other firmware": ({"firmware": {"motor_nano": {"source_commit": "abc1234", "build": "another"}}}, {"firmware_applicability"}, {"firmware_applicability"}),
    "other DD-01 hardware": ({"firmware": {"hardware": {**bc.HARDWARE_RUNNING, "dd01_identity": "another"}}}, {"hardware_applicability"}, {"hardware_applicability"}),
    "restart prevention not shown": ({"pqr": dict(electrical_safety_prerequisites__restart_prevention=NOT)}, {"electrical.restart_prevention"},
                                     {"electrical.restart_prevention"}),
    "one wheel without negative feedback": ({"pqr": dict(motor_direction_encoder_sign__right__internal_negative_feedback=NOT)}, {"internal_negative_feedback"},
                                            {"internal_negative_feedback"}),
    "policy not derived": ({"policy": {"basis": None}}, {"power.policy_thresholds"}, {"power.policy_thresholds"}),
    "no route": ({"pqr": dict(environmental_restrictions__route_ids=[])}, set(), {"environment.mission_area"})}


def test_the_installed_resolver_names_each_failing_prerequisite(run_dir, evidence):
    """V2-SAF-022, V2-MOB-016 (record level). One element at a time against both modes; the complete table is E1's."""
    evidence.no_identity(NO_IDENTITY)
    seen = {}
    for k, (name, (kw, manual, mission)) in enumerate(RECORDS.items()):
        kw = dict(kw)
        history = kw.pop("history", True)
        d = run_dir / f"case{k}"
        inputs = qualified_inputs(d, modes=True, **{"accept": POWER, "policy": {}, **kw})
        if not history:
            (d / "pqr.history.yaml").unlink()
        q = resolve(inputs, d / "out")["status"]["qualification"]
        for mode, want in (("manual", manual), ("mission", mission)):
            assert q[f"{mode}_authorized"] is (want == set()), (name, mode, q["reasons"])
            if want:
                assert set(q["modes"][mode]["unmet"]) == want, (name, mode, q["modes"][mode])
        seen[name] = [q["manual_authorized"], q["mission_authorized"], q["reasons"][:2]]
    (run_dir / "records.json").write_text(json.dumps(seen, indent=1))
    evidence.set(records=len(seen))


# --------------------------------------------------------------------------- nonphysical refusal
def finish_refused(c, evidence):
    """The configuration of the host is the one its host_monitor publishes. The supervisor's differs and is the one it refused: recorded apart."""
    ids = {n: c.running[n].identity()["configuration_sha256"] for n in ("monitor", "peer", "supervisor")}
    assert ids["supervisor"] != ids["monitor"]
    c.finish()
    evidence.set(configuration_identity=f"{HOST}={ids['monitor']};{PEER}={ids['peer']}", refused_configuration_identity=ids["supervisor"])


def test_no_installed_process_runs_under_a_record_that_permits_a_mode(chain, evidence):
    """The snapshot would authorize both modes. Supervisor, arbiter and driver are nonphysical: each refuses the snapshot, says so, and nothing moves."""
    c = chain(wait=False, eligible={}, absent=("supervisor", "arbiter", "motor_nano_driver"))
    inputs = qualified_inputs(c.run_dir / "permits", modes=True, accept=POWER, policy={})
    for name in ("supervisor", "arbiter", "motor_nano_driver"):
        c.start(name, inputs=inputs)
    text = "carries physical operational authorization"
    _, s = c.until(lambda s: any(text in f.detail for f in s.latched_faults), 30.0, "the refusal of the supervisor")
    assert s.system_mode == SafetyStatus.MODE_FAULT_LATCHED and not s.latched_faults[0].clearable
    q = c.running["supervisor"].identity()["status"]["qualification"]
    assert q["manual_authorized"] and q["mission_authorized"], "the record itself is complete: it is the process that may not use it"
    for name in ("safety_supervisor", "motion_arbiter", "motor_nano_driver"):
        c.until(lambda m, name=name: m.node_name == name and m.state == NodeStatus.STATE_FAULT and any(text in r for r in m.reasons), 30.0, name, "/system/node_status")
    c.up.speed.update(manual=(0.1, 0.0), navigation=(0.1, 0.0))
    for source in (MANUAL, NAVIGATION):
        assert not c.request(source).accepted
    time.sleep(1.0)
    assert c.base().driver_state == BaseStatus.STATE_CLOSED
    finish_refused(c, evidence)
    assert not events(c.motor, "CONNECT"), "the port was opened"


# --------------------------------------------------------------------------- downstream controls
def test_the_driver_refuses_without_accepted_wheel_evidence_whatever_was_granted(chain, run_dir):
    """V2-MOB-016, second layer. DOWNSTREAM CONTROL: the synthetic provider lets the supervisor grant. The driver reads the record for itself and
    executes nothing but zeros, because the negative feedback of one wheel is not shown."""
    wheels = {"left": bc.wheel(), "right": bc.wheel(feedback=False), "harness_identity": bc.HARNESS, "evidence": "synthetic"}
    c = chain(inputs=qualified_inputs(run_dir / "inputs", accept=POWER, pqr={"motor_direction_encoder_sign": wheels}))
    c.up.speed["manual"] = (0.10, 0.0)
    r = c.request(MANUAL)
    assert r.accepted
    time.sleep(1.5)
    assert c.status().active_source.value == MANUAL and any(m.linear_velocity for _, m in c.up.seen["/motion/cmd_authorized"])
    b = c.base()
    assert b.driver_state == BaseStatus.STATE_INHIBITED and any("qualification record" in x for x in b.reasons), list(b.reasons)
    trace = c.finish()
    assert {x for _, cmd, x in trace if cmd == "m"} <= {(0, 0)}


@pytest.mark.parametrize("source", [MANUAL, NAVIGATION], ids=["manual", "navigation"])
def test_an_override_that_expires_while_driving_ends_eligibility_for_good(chain, run_dir, evidence, source):
    """V2-CFG-012, C7. DOWNSTREAM CONTROL. The record permits an override of the wheel radius; it expires while the wheels turn. Class B, no latch; no value
    changes in the running processes; every later request is refused until a restart with a new resolution."""
    ends = time.time() + 26.0
    ovr = bc.override_file(run_dir, {"drive.wheel_radius": bc.ovr_rec(0.0345, expires=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ends)), created_utc=stamp(-1))})
    ends = float(int(ends))
    c = chain(inputs=qualified_inputs(run_dir / "inputs", accept=POWER, override=ovr, pqr={"calibration_status__override_permitted": {"drive.wheel_radius": True}}))
    c.drive(source, seconds=0.2)
    assert time.time() < ends - 1.0, "the chain was ready too late for this test"
    before = c.running["supervisor"].identity()["motion_relevant_sha256"]
    _, s = c.until(lambda s: s.active_source.value == NONE and s.stop_evidence.authorization_revoked, 30.0, "the end of authority", after=ends - 0.5)
    c.forbid(ends + 0.1 + STOP_BOUND + LATENCY)
    e = s.stop_evidence
    assert list(e.cause_codes) == ["CND-CFG-EXPIRED"] and e.loss_class == e.CLASS_B_CONDITION and not s.latched_faults
    at = e.revoked_at.sec + e.revoked_at.nanosec * 1e-9
    assert -0.005 <= at - ends <= 0.1 + LATENCY
    time.sleep(1.0)
    c.new_mission()
    r = c.request(source)
    assert not r.accepted and any(x.startswith("C7") and "restart with a new resolution" in x for x in r.reasons), list(r.reasons)
    assert any("CND-CFG-EXPIRED" in x for x in c.base().reasons), "the driver applies the time as well"
    assert c.running["supervisor"].identity()["motion_relevant_sha256"] == before
    evidence.set(expiry_to_revocation_s=round(at - ends, 3))
    c.finish()


# ----------------------------------------------------------------------- the commissioning boundary
ZERO, TURN = bc.command("m", "ZERO_ONLY"), bc.command("m", "NONZERO", 20.0, 0.5)
STATE = {"validity__not_before": stamp(-12)}


def basic(**kw):
    return bc.entry(**{**STATE, **kw})


def motor(**kw):
    return bc.motor_entry(commands=[*bc.BASIC, TURN], **{**STATE, **kw})


class Bench:
    """One simulated Motor Nano and the files of sessions with it."""

    def __init__(self, procs, run_dir, evidence):
        self.procs, self.run_dir, self.n = procs, run_dir, 0
        self.state = run_dir / "state"
        self.state.mkdir()
        f = run_dir / "motor-scenario.yaml"
        f.write_text(yaml.safe_dump({"scenario_id": "commissioning", "device": "motor_nano", "synthetic": True, "seed": 5, "config": {"boot_silent_ms": 500}, "faults": []}))
        self.sim = start_simulator(procs, "motor-sim", scenario=f)
        evidence.scenario(self.sim)
        evidence.no_identity(NO_IDENTITY)
        bad: list = []
        st = build_info.load(errors=bad)
        assert st is not None and st["source_tree_state"]["value"] == "clean", "build the workspace from a clean commit: the boundary admits nothing else"
        self.commit = st["repository_commit"]["value"]

    def session(self, entry, steps=(), aar=None, request=None, kill_after=None, during=None, **inputs):
        """Resolves with this entry in the record, writes the AAR (with `aar` changed) and runs the adapter. Returns its result."""
        self.n += 1
        d = self.run_dir / f"s{self.n}"
        pqr = {"authorized_commissioning_activities": [entry] if entry else [], **inputs.pop("pqr", {})}
        given = qualified_inputs(d, accept=POWER, pqr=pqr, **inputs)
        ident = resolve(given, d / "out")
        entry = entry or basic()
        fw = ident["status"].get("firmware_identity_record") or {}
        hw = ident["status"].get("hardware_identity_record") or {}
        q = ident["status"]["qualification"]
        doc = {"schema_version": 1, "illustrative": False, "record_id": f"AAR-E2-{self.n}", "activity": entry["activity"],
               "procedure": {"file": "synthetic.md", "revision": "1"},
               "configuration": {"physical_configuration": "PC-1", "source_commit": self.commit, "deployment_profile": entry["profile"],
                                 "configuration_sha256": ident["configuration_sha256"], "motor_nano": fw.get("motor_nano"), "sensor_nano": fw.get("sensor_nano"),
                                 "harness_identity": hw.get("harness_identity"), "dd01_identity": hw.get("dd01_identity"),
                                 "accepted_calibration_sha256": ident["shared"]["accepted_calibration"].get("sha256"),
                                 "pqr_version": q["record_version"] or 0, "pqr_sha256": q["record_sha256"] or "0" * 64},
               "tool": entry["tool"], "devices": list(entry["devices"]), "commands": copy.deepcopy(entry["commands"]),
               "preconditions": [{"row": p, "evidence": "synthetic"} for p in entry["preconditions"]],
               "operating_limits": {"supply_voltage": None, "supply_current": None, "speed": None}, "physical_restrictions": ["synthetic"],
               "validity": {"not_before": stamp(-1), "not_after": stamp(1), "max_duration": {"value": 30.0, "unit": "s"}},
               "owner_approval": {"name": "test", "date": stamp(-2), "reference": "issue #91 (synthetic, E2 only)"}, "evidence_required": ["synthetic"]}
        for path, value in (aar or {}).items():
            *up, last = path.split("__")
            cur = doc
            for k in up:
                cur = cur[k]
            cur[last] = value
        bc.dump(d / "aar.yaml", doc)
        self.files = d
        plan = {"request": {"activity": entry["activity"], "profile": entry["profile"], "tool": entry["tool"], "devices": entry["devices"], "data_source": "MOCK",
                            **(request or {})},
                "admit": {"effective_dir": str(d / "out"), "configuration_identity": ident["configuration_sha256"], "snapshot_identity": snapshot_digest(ident),
                          "aar_path": str(d / "aar.yaml"), "state_dir": str(self.state)},
                "port": str(self.sim.path), "endpoint_dir": str(self.sim.run_dir), "steps": [[None, 0.7], *steps], "result": str(d / "result.json")}
        (d / "plan.json").write_text(json.dumps(plan))
        p = self.procs.start(f"adapter{self.n}", [sys.executable, "-m", "billiebot_tests.e2_harness.commissioning_adapter", str(d / "plan.json")])
        if during is not None:
            during(d)
        if kill_after is not None:
            time.sleep(kill_after)
            p.kill()
        else:
            p.wait(40.0)
            assert p.returncode() in (0, 3), p.output()[-2000:]
        self.inputs = given
        return json.loads((d / "result.json").read_text())

    def journal(self):
        return [json.loads(x) for x in (self.state / "commissioning_journal.jsonl").read_text().splitlines()]

    def audit(self):
        """What the device received, against what the boundary allowed: the same lines in the same order. The boundary's word is not used for the first."""
        received = [e["detail"] for _, e in events(self.sim, "COMMAND")]
        got = [" ".join(str(x) for x in (d["cmd"], d["argv1"], d["argv2"]) if x not in (None, "")) for d in received]
        allowed = [r["line"] for r in self.journal() if r["event"] == "COMMAND" and r["decision"] == "ALLOWED"]
        assert got == allowed, (got, allowed)
        return got


@pytest.fixture
def bench(procs, run_dir, evidence):
    return Bench(procs, run_dir, evidence)


REFUSALS = {                                                 # case -> (entry, arguments of session, what the refusal says)
    "no entry": (None, {}, "no entry for CB-2"),
    "no acceptance of the record": (basic(), dict(history=False), "not shown to be the accepted one"),
    "another activity in the AAR": (basic(), dict(aar=dict(activity="CB-1")), "the AAR is for CB-1"),
    "another tool": (basic(), dict(request=dict(tool="other_tool")), "tool 'other_tool' is not the one authorized"),
    "another device": (basic(), dict(request=dict(devices=["sensor_nano"])), "exceed those of the AAR"),
    "another profile": (basic(), dict(request=dict(profile="jetson_operational")), "profile"),
    "more than the entry": (basic(), dict(aar=dict(commands=[*bc.BASIC, ZERO])), "the AAR lists m, the entry does not"),
    "an AAR that is over": (basic(), dict(aar=dict(validity__not_after=stamp(-0.5))), "outside its validity"),
    "an entry not yet valid": (basic(validity__not_before=stamp(5)), {}, "the entry is outside its validity"),
    "another configuration": (basic(), dict(aar=dict(configuration__configuration_sha256="0" * 64)), "configuration_sha256 is not the one"),
    "another software commit": (basic(), dict(aar=dict(configuration__source_commit="b" * 40)), "source_commit is not the one"),
    "an illustrative AAR": (basic(), dict(aar=dict(illustrative=True)), "illustrative"),
    "no evidence for a precondition": (basic(), dict(aar=dict(preconditions=[{"row": "L-99", "evidence": "x"}])), "no evidence for the preconditions"),
    "wheels not qualified": (motor(), dict(pqr=dict(motor_direction_encoder_sign=bc.unqualified_wheels())), "not in force"),
    "negative feedback of one wheel not shown": (motor(), dict(pqr=dict(motor_direction_encoder_sign={
        "left": bc.wheel(), "right": bc.wheel(feedback=False), "harness_identity": bc.HARNESS, "evidence": "synthetic"})), "not in force"),
    "other hardware": (motor(), dict(firmware={"hardware": {**bc.HARDWARE_RUNNING, "dd01_identity": "another"}}), "not in force")}


@pytest.mark.parametrize("part", [0, 1])
def test_nothing_is_opened_without_both_authorizations(bench, evidence, part):
    """V2-SAF-023, V2-PWR-013: the entry of the record and the session's own AAR are needed, and neither replaces the other. Each refusal comes before the port is opened
    and is in the journal. Then the control, once; the same AAR a second time is refused."""
    names = list(REFUSALS)[part::2]
    for name in names:
        entry, kw, why = REFUSALS[name]
        kw = dict(kw)
        if kw.pop("history", True) is False:
            before = synthetic.direction_record
            synthetic.direction_record = lambda *a, **k: before(*a, history=False, **k)
            try:
                r = bench.session(entry, [["e", 0.1]], **kw)
            finally:
                synthetic.direction_record = before
        else:
            r = bench.session(entry, [["e", 0.1]], **kw)
        assert not r["admitted"] and why in "; ".join(r["reasons"]), (name, r["reasons"])
        assert bench.journal()[-1]["decision"] == "REFUSED"
    assert not list(bench.state.glob("*.consumed.json")), "a refusal consumes nothing"
    r = bench.session(basic(), [["e", 0.1]])
    assert r["admitted"] and r["steps"][0]["sent"] and r["state"] == "COMPLETED", r["reasons"]
    r = bench.session(basic(), [["e", 0.1]], aar=dict(record_id=f"AAR-E2-{bench.n}"))
    assert not r["admitted"] and "was used before" in r["reasons"][0]
    bench.sim.stop()
    assert bench.audit() == ["e"] and len(events(bench.sim, "CONNECT")) == 1, "only the admitted session opened the port"
    evidence.set(refusals=len(names) + 1)


def test_a_session_issues_only_what_is_listed(bench, evidence):
    """CB-2 lists `b`, `e` and `r` and no `m` at all, not even zero. Everything else is refused before it is written, spelling variants and pin commands included."""
    allowed = ["b", "e", "r", "e"]
    denied = ["m 0 0", "m 10 0", "m 0 -1", "o 0 0", "u 20:12:0:50", "E", " e", "e\r", "e\rm 50 50", "d 13", "a 0", "w 13 1", "x 13 255", "c 13 1", "p 5", "s 0 90", "t 0", "", "m"]
    r = bench.session(basic(), [[x, 0.05] for pair in zip(allowed, [denied[i::4] for i in range(4)]) for x in (pair[0], *pair[1])])
    assert r["admitted"] and [s["line"] for s in r["steps"] if s["sent"]] == allowed and all(s["reasons"] for s in r["steps"] if not s["sent"])
    bench.sim.stop()
    assert bench.audit() == allowed
    refused = [x["line"] for x in bench.journal() if x["event"] == "COMMAND" and x["decision"] == "REFUSED"]
    assert sorted(refused) == sorted(denied)
    evidence.set(refused_lines=len(refused))


def test_zero_only_is_not_a_target(bench):
    """`m 0 0` listed as ZERO_ONLY: a target on either wheel, in either direction, is refused although the wheels are qualified."""
    r = bench.session(bc.motor_entry("CB-5", [*bc.BASIC, ZERO], **STATE), [[x, 0.05] for x in ("m 0 0", "m 1 0", "m 0 1", "m -1 0", "m 0 -1", "m 1 1", "m 00 0", "m 0 0")])
    assert r["admitted"], r["reasons"]
    bench.sim.stop()
    assert bench.audit() == ["m 0 0", "m 0 0"]


def test_a_motor_session_is_limited_in_size_burst_and_time(bench, evidence):
    """CB-6 with a synthetic VO-06: at most 20 counts/frame for 0.5 s. The burst is ended by a zero at its end; the next one needs that zero. After the permitted
    duration nothing but the zero is written."""
    steps = [["m 20 20", 0.2], ["m 21 0", 0.05], ["m 0 -21", 0.05], ["m -20 0", 0.6], ["m 0 20", 0.3], ["m 0 0", 0.1], ["e", 0.05], ["m 5 5", 1.8], ["m 5 5", 0.05], ["e", 0.05],
             ["m 0 0", 0.05]]
    r = bench.session(motor(), steps, aar=dict(validity__max_duration={"value": 2.9, "unit": "s"}))
    assert r["admitted"], r["reasons"]
    bench.sim.stop()
    got = bench.audit()
    assert got == ["m 20 20", "m -20 0", "m 0 0", "m 0 20", "m 0 0", "e", "m 5 5", "m 0 0", "m 0 0"], got
    assert all("the session is over" in s["reasons"][0] for s in r["steps"][-3:-1]) and r["state"] == "ENDED" and r["reason"] == "the permitted duration is over"
    trace = [(t, x) for t, cmd, x in wire(bench.sim) if cmd == "m"]
    bursts, since = [], None
    for t, x in trace:
        if x != (0, 0):
            since = t if since is None else since
        elif since is not None:
            bursts.append(round(t - since, 3))
            since = None
    assert len(bursts) == 3 and since is None and max(bursts) <= 0.5 + 0.05, bursts
    evidence.set(bursts_s=json.dumps(bursts))


def test_a_changed_record_or_a_crash_ends_the_session(bench, evidence):
    """The AAR changes during a burst: the session ends and the output with it. Then the tool is killed during a burst: the firmware's own auto-stop ends the
    target, and the AAR is spent."""
    def started(d):
        wait_for(lambda: (d / "result.json").exists() and "m 10 10" in (d / "result.json").read_text(), 15.0, "the burst", 0.005)

    def change(d):
        started(d)
        with open(d / "aar.yaml", "a") as f:
            f.write("# edited\n")
        change.t = time.time()
    turn = [["m 10 10", 0.45], ["m 10 10", 0.05], ["e", 0.05]]
    r = bench.session(motor(), turn, during=change)
    assert r["state"] == "ENDED" and "changed" in r["reason"] and r["stops"][0]["t"] - change.t < 0.1 and not any(s["sent"] for s in r["steps"][1:])
    bench.session(motor(), [["m 10 10", 5.0]], during=started, kill_after=0.1)
    time.sleep(0.8)
    r = bench.session(motor(), turn, aar=dict(record_id=f"AAR-E2-{bench.n}"))
    assert not r["admitted"] and "was used before" in r["reasons"][0]
    bench.sim.stop()
    assert bench.audit() == ["m 10 10", "m 0 0", "m 10 10"]
    last = wire(bench.sim)[-1][0]
    ended = [t for t, _ in events(bench.sim, "AUTO_STOP") if t > last]
    assert ended and 0.5 <= ended[0] - last <= 0.52
    evidence.set(auto_stop_after_crash_s=round(ended[0] - last, 3))


def test_a_commissioning_entry_permits_no_operation(chain, run_dir, evidence):
    """The other direction: under a snapshot with a commissioning entry in force the operational nodes do not run in a nonphysical process, and the entry gives no mode."""
    inputs = qualified_inputs(run_dir / "entry", accept=POWER, pqr={"authorized_commissioning_activities": [basic()]})
    q = resolve(inputs, run_dir / "out")["status"]["qualification"]
    assert q["authorized_activities"] == ["CB-2"] and not q["manual_authorized"] and not q["mission_authorized"]
    c = chain(wait=False, eligible={}, absent=("supervisor", "motor_nano_driver"))
    c.start("supervisor", inputs=inputs)
    c.start("motor_nano_driver", inputs=inputs)
    _, s = c.until(lambda s: any("physical operational authorization" in f.detail for f in s.latched_faults), 30.0, "the refusal")
    assert not c.request(MANUAL).accepted and c.base().driver_state == BaseStatus.STATE_CLOSED
    time.sleep(0.5)
    finish_refused(c, evidence)
