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
LATER = 6.0                                                  # hours. `stamp` counts from the import of the module, and a full pass takes more than one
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
EVIDENCE = synthetic.bc.pqr.STAGE_EVIDENCE
WHEELS = "motor_direction_encoder_sign__"


def history(change):
    """Rewrites the acceptance history that stands beside the record."""
    def f(d):
        p = d / "pqr.history.yaml"
        doc = yaml.safe_load(p.read_text())
        change(doc["records"])
        bc.dump(p, doc)
    return f


def last(**fields):
    return history(lambda rows: rows[-1].update(fields))


def text(content):
    return lambda d: (d / "pqr.yaml").write_text(content)


def stage(name, mission, without=(), **more):
    """A record of this stage with the evidence of the stage, and that of the floor, which this record permits."""
    return dict(qualification_stage=name, authorized_modes={"manual": name != "v0", "mission": mission}, stage_evidence={k: "synthetic" for k in (*EVIDENCE[name], "H-7F") if name != "v0" and k not in without}, **more)


def fw(**units):
    return {"firmware": units}


ALL = object()                                               # the same for both modes
# case -> (changes of qualified_inputs; `then`: of its files), what is unmet for MANUAL, for MISSION (ALL: the same; None: more than one thing), text of a reason
RECORDS = {
    # valid controls, one per stage
    "control v3": ({}, set(), set(), ""),
    "control v2": ({"pqr": stage("v2", True)}, set(), set(), ""),
    "control v1": ({"pqr": stage("v1", False)}, set(), {"declared_mode", "qualification_stage"}, ""),
    "control v0": ({"pqr": stage("v0", False)}, {"declared_mode", "qualification_stage"}, ALL, ""),
    "later version of a v1 record": ({"pqr": {**stage("v1", False), "identity": {"record_version": 9, "date": stamp(-12), "accepted_by": "test", "supersedes": 5, "change_summary": bc.MARK}}},
                                     set(), {"declared_mode", "qualification_stage"}, ""),
    "acceptance in another time zone": ({"then": last(accepted_utc=(synthetic.NOW - synthetic.dt.timedelta(minutes=5)).astimezone(
        synthetic.dt.timezone(synthetic.dt.timedelta(hours=14))).isoformat())}, set(), set(), ""),
    # the record itself: missing, malformed, inconsistent
    "no record": ({"omit": ("pqr",)}, {"record"}, ALL, "no physical qualification record"),
    "not YAML": ({"then": text("a: [")}, {"record"}, ALL, "pqr.yaml"),
    "a key twice": ({"then": text("schema_version: 2\nschema_version: 2\n")}, {"record"}, ALL, "duplicate"),
    "incomplete": ({"then": text("schema_version: 2\n")}, {"record"}, ALL, "missing"),
    "illustrative": ({"pqr": {"illustrative": True}}, {"record"}, ALL, "illustrative"),
    "claim without evidence": ({"pqr": {"electrical_safety_prerequisites__independent_stop": {"satisfied": True, "evidence": None}}}, {"record"}, ALL, "without an evidence reference"),
    "v1 declares MISSION": ({"pqr": stage("v1", True)}, {"record"}, ALL, "does not permit MISSION"),
    "v0 declares MANUAL": ({"pqr": {**stage("v0", False), "authorized_modes": {"manual": True, "mission": False}}}, {"record"}, ALL, "does not permit MANUAL"),
    "Billie free in the area": ({"pqr": {"environmental_restrictions__billie_free_in_area": True}}, {"record"}, ALL, "Billie"),
    # acceptance and dates
    "no history": ({"then": lambda d: (d / "pqr.history.yaml").unlink()}, {"owner_acceptance"}, ALL, "no acceptance history"),
    "malformed history": ({"then": lambda d: (d / "pqr.history.yaml").write_text("records: x\n")}, {"owner_acceptance"}, ALL, "not usable"),
    "accepted with other content": ({"then": last(record_sha256="0" * 64)}, {"owner_acceptance"}, ALL, "other content"),
    "accepted by someone else": ({"then": last(accepted_by="another")}, {"owner_acceptance"}, ALL, "different people"),
    "not in the history": ({"then": history(lambda rows: rows.pop())}, {"owner_acceptance"}, ALL, "not accepted"),
    "superseded": ({"then": history(lambda rows: rows.append({**rows[-1], "record_version": 6, "supersedes": 5, "record_sha256": "1" * 64}))}, {"owner_acceptance"}, ALL,
                   "superseded by 6"),
    "accepted in the future": ({"then": last(accepted_utc=stamp(LATER))}, {"owner_acceptance"}, ALL, "after the time of this evaluation"),
    "dated in the future": ({"pqr": {"identity__date": stamp(LATER)}, "then": last(accepted_utc=stamp(LATER + 1))}, {"owner_acceptance"}, ALL, "after the time of this evaluation"),
    "accepted before it was written": ({"pqr": {"identity__date": stamp(-1)}, "then": last(accepted_utc=stamp(-2))}, {"owner_acceptance"}, ALL, "after its acceptance"),
    "calibration accepted in the future": ({"ahead": True}, {"accepted_calibration_record"}, ALL, "after the time of this evaluation"),
    # applicability to what is installed
    "other Motor Nano firmware": (fw(motor_nano={"source_commit": "abc1234", "build": "another"}), {"firmware_applicability"}, ALL, "motor_nano"),
    "other Sensor Nano firmware": (fw(sensor_nano={"source_commit": "0000000", "build": "test-build"}), {"firmware_applicability"}, ALL, "sensor_nano"),
    "Sensor Nano firmware not known": (fw(sensor_nano=None), {"firmware_applicability"}, ALL, "not established"),
    "no deployment record": ({"omit": ("firmware_identity",)}, {"firmware_applicability", "hardware_applicability"}, ALL, "no deployment record"),
    "other DD-01 arrangement": (fw(hardware={**bc.HARDWARE_RUNNING, "dd01_identity": "another"}), {"hardware_applicability"}, ALL, "DD-01"),
    "other harness": (fw(hardware={**bc.HARDWARE_RUNNING, "harness_identity": "another"}), {"hardware_applicability"}, ALL, "harness"),
    "harness not known": (fw(hardware={**bc.HARDWARE_RUNNING, "harness_identity": None}), {"hardware_applicability"}, ALL, "not established"),
    "other configuration": ({"pqr": dict(configuration_identity__motion_relevant_sha256="0" * 64)}, {"configuration_identity"}, ALL, "differs from the record"),
    "no configuration named": ({"pqr": dict(configuration_identity__motion_relevant_sha256=None)}, {"configuration_identity"}, ALL, "names no motion-relevant"),
    "an override that is not permitted": ({"ovr": True}, {"configuration_identity"}, ALL, "overrides not permitted"),
    "other calibration": ({"pqr": dict(calibration_status__accepted_calibration_sha256="0" * 64)}, {"accepted_calibration_record"}, ALL, "accepted-calibration"),
    "no calibration named": ({"pqr": dict(calibration_status__accepted_calibration_sha256=None)}, {"accepted_calibration_record"}, ALL, "names no accepted-calibration"),
    # evidence of the stage
    "v3 without H-9": ({"pqr": stage("v3", True, without=("H-9",))}, {"stage_evidence"}, ALL, "H-9"),
    "v2 without E3 navigation": ({"pqr": stage("v2", True, without=("E3-NAVIGATION",))}, {"stage_evidence"}, ALL, "E3-NAVIGATION"),
    "v1 without RP": ({"pqr": stage("v1", False, without=("RP",))}, {"stage_evidence"}, {"declared_mode", "qualification_stage", "stage_evidence"}, "RP"),
    "v1 on the floor without H-7F": ({"pqr": stage("v1", False, without=("H-7F",))}, {"stage_evidence"}, {"declared_mode", "qualification_stage", "stage_evidence"}, "H-7F"),
    # wheels
    "left wheel not qualified": ({"pqr": {WHEELS + "left__qualified": False}}, {"motor_direction_encoder_sign"}, ALL, "both wheels"),
    "right wheel not qualified": ({"pqr": {WHEELS + "right__qualified": False}}, {"motor_direction_encoder_sign"}, ALL, "both wheels"),
    "left without negative feedback": ({"pqr": {WHEELS + "left__internal_negative_feedback": NOT}}, {"internal_negative_feedback"}, ALL, "left"),
    "right without negative feedback": ({"pqr": {WHEELS + "right__internal_negative_feedback": NOT}}, {"internal_negative_feedback"}, ALL, "right"),
    "other motor sign": ({"pqr": {WHEELS + "right__motor_sign": -1}}, {"wheel_signs"}, ALL, "motor and encoder signs"),
    "other encoder sign": ({"pqr": {WHEELS + "left__encoder_sign": -1}}, {"wheel_signs"}, ALL, "motor and encoder signs"),
    # start-up, electrical, power, envelope, environment
    "start-up not established": ({"pqr": dict(startup_reset_behaviour={"established": False, "evidence": None})}, {"startup_reset_behaviour"}, ALL, "start-up"),
    **{f"{k} not shown": ({"pqr": {f"electrical_safety_prerequisites__{k}": NOT}}, {f"electrical.{k}"}, ALL, k) for k in bc.ELECTRICAL},
    "floor without its stop": ({"pqr": dict(electrical_safety_prerequisites__stop_configurations=["OC-B"])}, {"electrical.surface"}, ALL, "FLOOR without"),
    "stand without its stop": ({"pqr": dict(electrical_safety_prerequisites__stop_configurations=["OC-F"])}, {"electrical.surface"}, ALL, "STAND without"),
    "floor without operational restart evidence": ({"pqr": dict(electrical_safety_prerequisites__restart_prevention_operational_evidence=None)}, {"electrical.surface"}, ALL,
                                                   "restart-prevention evidence"),
    "battery calibration not stated": ({"pqr": dict(power_system_qualification__battery_calibration_accepted=False)}, {"power.battery_calibration"}, ALL, "battery"),
    "battery calibration not in effect": ({"accept": None}, {"power.battery_calibration"}, ALL, "no accepted calibration in effect"),
    "thresholds not stated": ({"pqr": dict(power_system_qualification__policy_thresholds_accepted=False)}, {"power.policy_thresholds"}, ALL, "thresholds"),
    "thresholds not derived": ({"policy": {"basis": None}}, {"power.policy_thresholds"}, ALL, "power.policy_thresholds"),
    "no speed limit": ({"pqr": dict(qualified_operating_envelope__speed=None)}, {"qualified_operating_envelope"}, ALL, "envelope"),
    "no room": ({"pqr": dict(environmental_restrictions__rooms=[])}, {"environment.operating_area"}, ALL, "room"),
    "no map": ({"pqr": dict(environmental_restrictions__map_ids=[])}, set(), {"environment.mission_area"}, "map"),
    "no route": ({"pqr": dict(environmental_restrictions__route_ids=[])}, set(), {"environment.mission_area"}, "route")}
SCOPES = {"control v3": "RESTRICTED_OPERATIONAL", "control v2": "INTEGRATED_VERIFICATION_ONLY", "control v1": "NOT_PERMITTED", "control v0": "NOT_PERMITTED"}


def evaluate_record(d, kw):
    """The installed resolver on this case."""
    kw = dict(kw)
    then, ovr, ahead = kw.pop("then", None), kw.pop("ovr", False), kw.pop("ahead", False)
    d.mkdir()
    if ovr:
        kw["override"] = bc.override_file(d, {"drive.wheel_radius": bc.ovr_rec(0.0345, expires=stamp(LATER), created_utc=stamp(-1))})
    if (changes := kw.get("pqr")) and "identity__date" in changes:
        kw["pqr"] = {**{k: v for k, v in changes.items() if k != "identity__date"},
                     "identity": {"record_version": 5, "date": changes["identity__date"], "accepted_by": "test", "supersedes": 4, "change_summary": bc.MARK}}
    if ahead:                                                # the record names this calibration record: only the date is wrong
        before = synthetic.accepted

        def later(*a, **k):
            p = before(*a, **k)
            doc = yaml.safe_load(p.read_text())
            for name in POWER:
                doc["entries"][name]["accepted_utc"] = stamp(LATER)
            bc.dump(p, doc)
            return p
        synthetic.accepted = later
        try:
            inputs = qualified_inputs(d, modes=True, **{"accept": POWER, "policy": {}, **kw})
        finally:
            synthetic.accepted = before
    else:
        inputs = qualified_inputs(d, modes=True, **{"accept": POWER, "policy": {}, **kw})
    if then is not None:
        then(d)
    return resolve(inputs, d / "out")["status"]["qualification"]


@pytest.mark.parametrize("part", [0, 1, 2])
def test_the_installed_resolver_names_each_failing_prerequisite(run_dir, evidence, part):
    """V2-SAF-022, V2-MOB-016, INC5-F07 (record level). One element at a time, missing, malformed, mismatched, too late or not permitted, against both modes. Each case
    names exactly its prerequisite for exactly the modes it applies to; the controls of the stages authorize what the stage permits."""
    evidence.no_identity(NO_IDENTITY)
    seen, wrong = {}, {}
    for k, (name, (kw, manual, mission, reason)) in enumerate(list(RECORDS.items())[part::3]):
        q = evaluate_record(run_dir / f"case{k}", kw)
        want = {"manual": manual, "mission": manual if mission is ALL else mission}
        got = {m: set(q["modes"][m]["unmet"]) for m in want}
        ok = got == want and all(q[f"{m}_authorized"] is (not want[m]) for m in want) and reason in "; ".join(q["reasons"]) \
            and (name not in SCOPES or q["mission_scope"] == SCOPES[name])
        seen[name] = {"manual_authorized": q["manual_authorized"], "mission_authorized": q["mission_authorized"], "unmet": q["modes"], "stage": q["qualification_stage"],
                      "record_version": q["record_version"], "reasons": q["reasons"]}
        if not ok:
            wrong[name] = {"unmet": {m: sorted(x) for m, x in got.items()}, "reasons": q["reasons"][:4]}
    (run_dir / "records.json").write_text(json.dumps(seen, indent=1))
    evidence.set(records=len(seen))
    assert not wrong, json.dumps(wrong, indent=1)


def test_the_matrix_has_every_prerequisite_of_the_evaluation(run_dir, evidence):
    """No prerequisite without a case that fails by it alone."""
    evidence.no_identity(NO_IDENTITY)
    q = evaluate_record(run_dir / "control", {})
    assert q["manual_authorized"] and q["mission_authorized"]
    alone = {x for _, manual, mission, _ in RECORDS.values() for want in (manual, mission) if want is not ALL and len(want) == 1 for x in want}
    assert alone == {"record", *q["prerequisites"]}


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

    def session(self, entry, steps=(), aar=None, request=None, kill_after=None, during=None, plan=None, codes=(0, 3), env=None, **inputs):
        """Resolves with this entry in the record, writes the AAR (with `aar` changed) and runs the adapter. Returns its result. codes: exit codes that are no error of the
        adapter (3: not admitted, 4: the port not opened)."""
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
               "validity": {"not_before": stamp(-1), "not_after": stamp(LATER), "max_duration": {"value": 30.0, "unit": "s"}},
               "owner_approval": {"name": "test", "date": stamp(-2), "reference": "issue #91 (synthetic, E2 only)"}, "evidence_required": ["synthetic"]}
        for path, value in (aar or {}).items():
            *up, last = path.split("__")
            cur = doc
            for k in up:
                cur = cur[k]
            cur[last] = value
        bc.dump(d / "aar.yaml", doc)
        self.files = d
        plan = {**(plan or {}), "request": {"activity": entry["activity"], "profile": entry["profile"], "tool": entry["tool"], "devices": entry["devices"], "data_source": "MOCK",
                            **(request or {})},
                "admit": {"effective_dir": str(d / "out"), "configuration_identity": ident["configuration_sha256"], "snapshot_identity": snapshot_digest(ident),
                          "aar_path": str(d / "aar.yaml"), "state_dir": str(self.state)},
                "port": str(self.sim.path), "endpoint_dir": str(self.sim.run_dir), "steps": [[None, 0.7], *steps], "result": str(d / "result.json")}
        (d / "plan.json").write_text(json.dumps(plan))
        p = self.procs.start(f"adapter{self.n}", [sys.executable, "-m", "billiebot_tests.e2_harness.commissioning_adapter", str(d / "plan.json")], env=env)
        if during is not None:
            during(d)
        if kill_after is not None:
            time.sleep(kill_after)
            p.kill()
        else:
            p.wait(40.0)
            assert p.returncode() in codes, p.output()[-2000:]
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
    "an entry not yet valid": (basic(validity__not_before=stamp(LATER)), {}, "the entry is outside its validity"),
    "another configuration": (basic(), dict(aar=dict(configuration__configuration_sha256="0" * 64)), "configuration_sha256 is not the one"),
    "another software commit": (basic(), dict(aar=dict(configuration__source_commit="b" * 40)), "source_commit is not the one"),
    "an illustrative AAR": (basic(), dict(aar=dict(illustrative=True)), "illustrative"),
    "no evidence for a precondition": (basic(), dict(aar=dict(preconditions=[{"row": "L-99", "evidence": "x"}])), "no evidence for the preconditions"),
    "wheels not qualified": (motor(), dict(pqr=dict(motor_direction_encoder_sign=bc.unqualified_wheels())), "not in force"),
    "negative feedback of one wheel not shown": (motor(), dict(pqr=dict(motor_direction_encoder_sign={
        "left": bc.wheel(), "right": bc.wheel(feedback=False), "harness_identity": bc.HARNESS, "evidence": "synthetic"})), "not in force"),
    "negative feedback of the left wheel not shown": (motor(), dict(pqr=dict(motor_direction_encoder_sign={"left": bc.wheel(feedback=False), "right": bc.wheel(), "harness_identity": bc.HARNESS, "evidence": "synthetic"})), "internal_negative_feedback"),
    "one wheel not qualified": (motor(), dict(pqr=dict(motor_direction_encoder_sign={"left": bc.wheel(), "right": bc.wheel(False), "harness_identity": bc.HARNESS, "evidence": "synthetic"})), "not in force"),
    "other wheel signs": (motor(), dict(pqr=dict(motor_direction_encoder_sign={"left": bc.wheel(motor=-1), "right": bc.wheel(), "harness_identity": bc.HARNESS, "evidence": "synthetic"})), "wheel_signs"),
    "other hardware": (motor(), dict(firmware={"hardware": {**bc.HARDWARE_RUNNING, "dd01_identity": "another"}}), "not in force"),
    "another harness": (motor(), dict(firmware={"hardware": {**bc.HARDWARE_RUNNING, "harness_identity": "another"}}), "not in force"),
    "other firmware": (motor(), dict(firmware={"motor_nano": {"source_commit": "abc1234", "build": "another"}}), "motor_nano firmware is not established"),
    "firmware not known": (motor(), dict(firmware={"motor_nano": None}), "motor_nano firmware is not established"),
    "an entry for another configuration": (motor(applicability__motion_relevant_sha256="0" * 64), {}, "motion-relevant configuration is not the one"),
    "an entry without a prerequisite of CB-6": (motor(preconditions=["L-1"]), {}, "RECORD_INVALID"),
    "an entry that is over": (basic(validity__not_after=stamp(-0.5)), {}, "the entry is outside its validity"),
    "an AAR not yet valid": (basic(), dict(aar=dict(validity__not_before=stamp(LATER - 1))), "outside its validity"),
    "an approval dated in the future": (basic(), dict(aar=dict(owner_approval__date=stamp(LATER))), "dated in the future"),
    "an approval older than the record": (basic(), dict(aar=dict(owner_approval__date=stamp(-24 * 60))), "older than the acceptance"),
    "another harness in the AAR": (basic(), dict(aar=dict(configuration__harness_identity="another")), "harness_identity is not the one"),
    "other firmware in the AAR": (basic(), dict(aar=dict(configuration__motor_nano={"source_commit": "abc1234", "build": "another"})), "motor_nano is not the one"),
    "another record version in the AAR": (basic(), dict(aar=dict(configuration__pqr_version=99)), "pqr_version is not the one"),
    "another accepted calibration in the AAR": (basic(), dict(aar=dict(configuration__accepted_calibration_sha256="0" * 64)), "accepted_calibration_sha256 is not the one"),
    "a malformed AAR": (basic(), dict(aar=dict(validity=None)), "activity authorization record invalid"),
    "a larger target than the entry": (motor(), dict(aar=dict(commands=[*bc.BASIC, bc.command("m", "NONZERO", 21.0, 0.5)])), "permits more of m than the entry"),
    "a longer burst than the entry": (motor(), dict(aar=dict(commands=[*bc.BASIC, bc.command("m", "NONZERO", 20.0, 0.6)])), "permits more of m than the entry")}


@pytest.mark.parametrize("part", [0, 1, 2, 3])
def test_nothing_is_opened_without_both_authorizations(bench, evidence, part):
    """V2-SAF-023, V2-PWR-013: the entry of the record and the session's own AAR are needed, and neither replaces the other. Each refusal comes before the port is opened
    and is in the journal. Then the control, once; the same AAR a second time is refused."""
    names = list(REFUSALS)[part::4]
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
