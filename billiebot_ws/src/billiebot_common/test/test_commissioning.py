"""The commissioning authorization boundary (commissioning.py; V2-SAF-023; ICP §12.1; #91).

Records, entries and AARs are SYNTHETIC and run-local. They authorize nothing on any robot.
"""

import copy
import json
import os
import types

import pytest
from billiebot_common import commissioning as cm
from billiebot_common.config import pqr
from billiebot_common.config.identity import snapshot_digest
from billiebot_common.config.resolver import ResolverInputs, resolve_configuration, write_outputs
from billiebot_common.runtime_identity import build_info
from conftest import (BASIC, FIRMWARE_RUNNING, HARDWARE_RUNNING, NOW, QUALIFIED_ACCEPTED, accepted_file, command, dump, entry, motor_entry, override_file,
                      ovr_rec, pqr_doc, pqr_file, qualified_changes, resolved, sha256, unqualified_wheels)

COMMIT = "a" * 40
ENV = {"BILLIEBOT_NON_PHYSICAL": "1"}
T0 = NOW.timestamp()
MOTION: dict = {}
ZERO, NONZERO = command("m", "ZERO_ONLY"), command("m", "NONZERO", 6.0, 2.0)


class Clock:
    def __init__(self):
        self.wall, self.mono = T0, 1000.0

    def step(self, s):
        self.wall += s
        self.mono += s


@pytest.fixture(autouse=True)
def _software(monkeypatch):
    el = lambda v: {"status": "ESTABLISHED", "value": v, "detail": ""}  # noqa: E731
    monkeypatch.setattr(build_info, "load", lambda path=None, errors=None: {"repository_commit": el(COMMIT), "source_tree_state": el("clean")})


@pytest.fixture
def world(full_root, tmp_path, configuration_evidence):
    """Builds snapshot, AAR and request for one entry; every part can be changed. The record is a v0 record unless vo06."""
    state = tmp_path / "state"
    state.mkdir()
    clock = Clock()

    def build(e=None, *, vo06=True, record=None, accepted=QUALIFIED_ACCEPTED, history=True, firmware=FIRMWARE_RUNNING, hardware=HARDWARE_RUNNING, override=None):
        e = e or entry()
        acc = accepted_file(tmp_path, accepted) if accepted else None
        key = sha256(acc) if acc else None                   # the root is the same in every test: resolved once per process
        if key not in MOTION:
            MOTION[key] = resolve_configuration(ResolverInputs(full_root, accepted=acc, now=NOW)).identity["motion_relevant_sha256"]
        msha = MOTION[key]
        base = qualified_changes(msha, sha256(acc)) if acc else {}
        doc = pqr_doc(**{**base, "identity": {"record_version": 0, "date": "2027-01-08T00:00:00Z", "accepted_by": "test", "supersedes": None, "change_summary": "s"},
                         "qualification_stage": "v0", "authorized_modes": {"manual": False, "mission": False},
                         "authorized_commissioning_activities": [e],
                         **({} if vo06 else {"motor_direction_encoder_sign": unqualified_wheels()}), **(record or {})})
        rec = pqr_file(tmp_path / "pqr.yaml", doc, history)
        res = resolve_configuration(ResolverInputs(full_root, accepted=acc, pqr=rec, firmware_identity=firmware, hardware_identity=hardware, override=override, now=NOW))
        eff = write_outputs(res, tmp_path / f"rt-{len(list(tmp_path.glob('rt-*')))}")
        ident = resolved(configuration_evidence, res.identity)
        fw = firmware or {}
        aar = {"schema_version": 1, "illustrative": False, "record_id": "AAR-TEST-1", "activity": e["activity"],
               "procedure": {"file": "synthetic.md", "revision": "1"},
               "configuration": {"physical_configuration": "PC-1", "source_commit": COMMIT, "deployment_profile": e["profile"],
                                 "configuration_sha256": ident["configuration_sha256"], "motor_nano": fw.get("motor_nano"), "sensor_nano": fw.get("sensor_nano"),
                                 **(hardware or {"harness_identity": None, "dd01_identity": None}), "accepted_calibration_sha256": sha256(acc) if acc else None,
                                 "pqr_version": 0, "pqr_sha256": sha256(rec)},
               "tool": e["tool"], "devices": list(e["devices"]), "commands": copy.deepcopy(e["commands"]),
               "preconditions": [{"row": p, "evidence": "synthetic"} for p in e["preconditions"]],
               "operating_limits": {"supply_voltage": None, "supply_current": None, "speed": None}, "physical_restrictions": ["synthetic"],
               "validity": {"not_before": "2027-01-10T00:00:00Z", "not_after": "2027-01-10T18:00:00Z", "max_duration": {"value": 40.0, "unit": "s"}},
               "owner_approval": {"name": "test", "date": "2027-01-09T00:00:00Z", "reference": "issue #103 (synthetic)"}, "evidence_required": ["synthetic"]}
        req = cm.Request(e["activity"], e["profile"], e["tool"], tuple(e["devices"]), "MOCK")
        w = types.SimpleNamespace(eff=eff, ident=ident, aar=aar, req=req, clock=clock, state=state, aar_path=tmp_path / "aar.yaml", record=rec, env=ENV)

        def admit(**kw):
            dump(w.aar_path, w.aar)
            w.session = cm.admit(kw.pop("req", w.req), **{**dict(effective_dir=w.eff, configuration_identity=w.ident["configuration_sha256"],
                            snapshot_identity=snapshot_digest(w.ident), aar_path=w.aar_path, state_dir=w.state, env=w.env,
                            wall=lambda: clock.wall, mono=lambda: clock.mono), **kw})
            return w.session

        def journal():
            """What is on the disk when the session's storage has done what it was given."""
            assert w.session is None or w.session.settle(10.0)
            return [json.loads(x) for x in (state / "commissioning_journal.jsonl").read_text().splitlines()]
        w.admit, w.journal, w.session = admit, journal, None
        w.consumed = lambda: sorted(p.name for p in state.glob("*.consumed.json"))
        return w
    return build


def refused(call, fragment):
    with pytest.raises(cm.Refused) as e:
        call()
    assert any(fragment in r for r in e.value.reasons), e.value.reasons
    return e.value.reasons


# ------------------------------------------------------------------ admission
def test_control_admits_once_and_records_it_first(world):
    w = world()
    s = w.admit()
    first = w.journal()[0]
    assert (first["event"], first["decision"], first["record_id"]) == ("ADMISSION", "ADMITTED", "AAR-TEST-1") and w.consumed() == ["AAR-TEST-1.consumed.json"]
    assert [s.authorize(x) for x in "ber"] == ["b", "e", "r"]
    assert [(j["line"], j["decision"]) for j in w.journal()[1:] if j["event"] == "COMMAND"] == [("b", "ALLOWED"), ("e", "ALLOWED"), ("r", "ALLOWED")]
    s.finish()
    refused(lambda: s.authorize("e"), "COMPLETED")
    reasons = refused(w.admit, "used before")
    assert len(reasons) == 1, "nothing else stands against it"


def _aar(**changes):
    def f(w):
        for path, v in changes.items():
            *up, last = path.split("__")
            cur = w.aar
            for k in up:
                cur = cur[k]
            cur[last] = v
    return f


CONFIGURATION = {"source_commit": "b" * 40, "configuration_sha256": "0" * 64, "motor_nano": None, "sensor_nano": None, "harness_identity": "x", "dd01_identity": None,
                 "accepted_calibration_sha256": None, "pqr_version": 1, "pqr_sha256": "0" * 64}


@pytest.mark.parametrize("change, fragment", [
    (_aar(illustrative=True), "illustrative"), (_aar(activity="CB-3"), "is for CB-3"), (_aar(tool="other"), "tool"),
    (_aar(configuration__deployment_profile="pi_commissioning"), "profile"), (_aar(devices=["motor_nano", "sensor_nano"]), "devices"),
    (_aar(devices=["sensor_nano"]), "devices"), (_aar(commands=[*BASIC, ZERO]), "lists m"), (_aar(commands=[BASIC[0], BASIC[0]]), "twice"),
    (_aar(preconditions=[{"row": "L-1", "evidence": "x"}]), "L-6"), (_aar(validity__not_after="2027-01-10T12:00:00Z"), "AAR is outside"),
    (_aar(validity__not_before="2027-01-10T12:00:01Z"), "AAR is outside"), (_aar(owner_approval__date="2027-01-11T00:00:00Z"), "future"),
    (_aar(owner_approval__reference="said so"), "invalid"), (_aar(preconditions=[]), "invalid"), (_aar(extra=1), "invalid"),
    (_aar(record_id="../AAR-1"), "invalid"),
    *[(_aar(**{f"configuration__{k}": v}), f"{k} is not the one") for k, v in CONFIGURATION.items()]])
def test_each_deviation_of_the_aar_refuses_and_does_not_use_it_up(world, change, fragment):
    w = world()
    change(w)
    refused(w.admit, fragment)
    assert w.consumed() == [] and w.journal()[-1]["decision"] == "REFUSED"


def test_the_entry_and_the_aar_do_not_replace_each_other(world):
    w = world()
    w.aar_path.unlink(missing_ok=True)
    refused(lambda: w.admit(aar_path=w.aar_path.with_name("absent.yaml")), "no usable activity authorization record")
    w = world(record={"authorized_commissioning_activities": []})
    refused(w.admit, "no entry for CB-2")
    assert w.consumed() == []


@pytest.mark.parametrize("kw, fragment", [
    (dict(history=None), "accepted one"), (dict(record={"illustrative": True}), "no valid physical"),
    (dict(e=entry(applicability__motor_nano={"source_commit": "abcdef0", "build": "other"})), "motor_nano firmware"),
    (dict(e=entry(applicability__dd01_identity="other")), "dd01_identity"), (dict(e=entry(applicability__motion_relevant_sha256="0" * 64)), "motion-relevant"),
    (dict(e=entry(validity={"not_before": "2027-01-10T12:00:01Z", "not_after": None})), "entry is outside"),
    (dict(e=entry(validity={"not_before": "2027-01-01T00:00:00Z", "not_after": "2027-01-10T12:00:00Z"})), "entry is outside"),
    (dict(e=motor_entry(), vo06=False), "non-zero m"), (dict(e=motor_entry(), hardware={"harness_identity": "other", "dd01_identity": "test-dd01"}), "harness_identity"),
    (dict(e=motor_entry(), firmware=None), "motor_nano firmware")])
def test_an_entry_that_is_not_in_force_refuses(world, kw, fragment):
    w = world(**kw)
    refused(w.admit, fragment)
    assert w.consumed() == []


@pytest.mark.parametrize("part", ["left", "right"])
def test_nonzero_m_needs_internal_negative_feedback_of_both_channels(world, part):
    signs = qualified_changes("0" * 64, "0" * 64)["motor_direction_encoder_sign"]
    signs[part]["internal_negative_feedback"] = {"satisfied": False, "evidence": None}
    refused(world(motor_entry(), record={"motor_direction_encoder_sign": signs}).admit, "internal_negative_feedback")


def test_who_asks_is_compared(world):
    w = world()
    for change, fragment in ((dict(tool="x"), "tool"), (dict(profile="pi_commissioning"), "profile"), (dict(devices=()), "devices"), (dict(devices=("lidar",)), "devices"),
                             (dict(activity="CB-9"), "no entry"), (dict(data_source="REAL"), "data_source"), (dict(data_source="PHYSICAL"), "non-physical")):
        r = cm.Request(**{**w.req.__dict__, **change})
        refused(lambda r=r: w.admit(req=r), fragment)
    refused(lambda: w.admit(configuration_identity="0" * 64), "not the one this launch resolved")
    refused(lambda: w.admit(snapshot_identity="0" * 64), "snapshot identity")
    assert w.consumed() == []


@pytest.mark.parametrize("stamp, fragment", [(None, "not established"), ("modified", "clean commit")])
def test_unidentified_software_is_refused(world, monkeypatch, stamp, fragment):
    w, good = world(), build_info.load()
    monkeypatch.setattr(build_info, "load", lambda path=None, errors=None: stamp and {**good, "source_tree_state": {"status": "ESTABLISHED", "value": stamp}})
    refused(w.admit, fragment)


def test_an_unwritable_state_directory_refuses(world, tmp_path):
    refused(lambda: world().admit(state_dir=tmp_path / "absent"), "no journal")


# ------------------------------------------------------------------ what no record may state
@pytest.mark.parametrize("e, fragment", [
    (entry("CA-1"), "not a commissioning activity"), (entry("CB-1"), "not a commissioning activity"), (entry("CB-2", [*BASIC, ZERO]), "m is not permitted"),
    (entry("CB-3"), "not permitted"), (motor_entry("CB-5", [*BASIC, NONZERO, command("o", "NONZERO", 60, 1.0)]), "non-zero m"),
    (motor_entry("CB-7", [*BASIC, NONZERO, command("o", "NONZERO", 60, 1.0)]), "o is not permitted"), (motor_entry("CB-6", BASIC), "m is not listed"),
    (motor_entry("CB-6", [*BASIC, command("m", "NONZERO")]), "needs its magnitude"), (motor_entry("CB-6", [*BASIC, command("m")]), "must be stated"),
    (motor_entry("CB-6", [*BASIC, command("m", "ZERO_ONLY", 1.0, 1.0)]), "zero has none"), (motor_entry("CB-6", [*BASIC, ZERO, command("u")]), "exact arguments"),
    (entry("CB-2", [command("b", "NONZERO", 1, 1)]), "no output"), (entry("CB-2", [BASIC[0], BASIC[0]]), "twice"),
    (entry("CB-2", [command("w")]), "one of"), (entry(preconditions=["L-1"]), "L-6"), (motor_entry(preconditions=["L-1", "L-6"]), "L-10"),
    (motor_entry(devices=["sensor_nano"]), "motor_nano"), (motor_entry(applicability__harness_identity=None), "identity it applies to"),
    (entry(validity={"not_before": "2027-01-02T00:00:00Z", "not_after": "2027-01-01T00:00:00Z"}), "ends before"), (entry(monitoring=[]), "monitoring")])
def test_an_impossible_entry_invalidates_the_record(world, e, fragment):
    q = world(e).ident["status"]["qualification"]
    assert q["record_status"] == pqr.RECORD_INVALID and q["authorized_activities"] == [] and any(fragment in r for r in q["reasons"]), q["reasons"]


# ------------------------------------------------------------------ commands
NOT_COMMANDS = ["", " e", "e ", "e\r", "e\rm 1 1", "E", "ee", "m", "m 0", "m 0 0 0", "m  0 0", "m 0  0", "m 0 0\r", "m 0 0\n", "m +0 0", "m -0 0", "m 00 0", "m 01 1", "m 1.0 1",
                "m 0x1 0", "m ٣ 0", "m 100000 0", "o", "u", "u 1:2:3", "u 1:2:3:4:5", None, 7, b"e"]


@pytest.mark.parametrize("line", NOT_COMMANDS)
def test_a_malformed_line_is_refused_and_logged(world, line):
    w = world(motor_entry())
    s = w.admit()
    refused(lambda: s.authorize(line), "not a command")
    assert w.journal()[-1]["decision"] == "REFUSED" and s.authorize("e") == "e", "a refused line does not end the session"


@pytest.mark.parametrize("line", ["a 3", "c 5 1", "d 5", "p 5", "w 5 1", "x 9 255", "s 0 90", "t 0"])
def test_generic_pin_commands_are_never_permitted(world, line):
    refused(lambda: world(motor_entry()).admit().authorize(line), "no tool may issue")


@pytest.mark.parametrize("line", ["m 1 0", "m 0 1", "m -1 0", "m 0 -1", "m 6 6", "m -1 1"])
def test_zero_only_is_zero_on_both_wheels(world, line):
    pwm = command("o", "NONZERO", 60.0, 1.0)
    s = world(motor_entry("CB-5", [*BASIC, pwm, ZERO]), vo06=False).admit()
    refused(lambda: s.authorize(line), "only zero m")
    assert s.authorize("m 0 0") == "m 0 0" and s.authorize("o -60 0") == "o -60 0"


def test_cb_2_has_b_e_and_r_only(world):
    s = world().admit()
    for line in ("m 0 0", "m 1 1", "o 0 0", "u 1:2:3:4"):
        refused(lambda line=line: s.authorize(line), "not permitted in this session")


def test_magnitude_and_arguments(world):
    s = world(motor_entry("CB-6", [*BASIC, NONZERO, command("u", arguments=["20:12:0:50"])])).admit()
    assert s.authorize("m 6 -6") and s.authorize("u 20:12:0:50")
    refused(lambda: s.authorize("m 7 0"), "magnitude")
    refused(lambda: s.authorize("m 0 -7"), "magnitude")
    refused(lambda: s.authorize("u 20:12:0:51"), "arguments")


def test_the_aar_may_permit_less_never_more(world):
    w = world(motor_entry())
    w.aar["commands"] = [BASIC[1], command("m", "NONZERO", 3.0, 1.0)]
    s = w.admit()
    refused(lambda: s.authorize("m 4 0"), "magnitude")
    refused(lambda: s.authorize("b"), "not permitted")
    for more in (command("m", "NONZERO", 7.0, 1.0), command("m", "NONZERO", 6.0, 3.0), command("m", "NONZERO")):
        w.aar.update(record_id="AAR-TEST-2", commands=[more])
        refused(w.admit, "of m than" if more["max_magnitude"] else "no limit")
    w = world(motor_entry("CB-6", [*BASIC, ZERO]))
    w.aar.update(record_id="AAR-TEST-3", commands=[NONZERO])
    refused(w.admit, "more of m")


# ------------------------------------------------------------------ time, change and end
def test_burst(world):
    w = world(motor_entry())
    s = w.admit()
    s.authorize("m 5 5")
    w.clock.step(1.99)
    assert not s.stop_due() and s.authorize("m 4 4")
    w.clock.step(0.01)
    assert s.stop_due()
    refused(lambda: s.authorize("m 1 1"), "burst")
    s.authorize("m 0 0")
    assert not s.stop_due() and s.authorize("m 1 1")


@pytest.mark.parametrize("end", ["duration", "expiry", "clock back", "clock forward", "snapshot", "aar removed", "completed", "aborted", "journal"])
def test_after_the_end_only_the_stop_is_left(world, end):
    w = world(motor_entry())
    if end in ("expiry", "clock back"):
        w.aar["validity"]["not_after"] = "2027-01-10T12:00:10Z"
    s = w.admit()
    s.authorize("m 5 5")
    if end == "duration":
        w.clock.step(40.0)
    elif end == "expiry":
        w.clock.step(10.0)
    elif end == "clock back":
        w.clock.step(10.0)
        w.clock.wall -= 3600
    elif end == "clock forward":
        w.clock.wall += 7 * 3600
    elif end == "snapshot":
        (w.eff / "identity.json").write_text("{}")
    elif end == "aar removed":
        w.aar_path.unlink()
    elif end == "journal":
        s.settle()
        os.close(s._store._journal.fd)
    else:
        s.finish({"completed": cm.COMPLETED, "aborted": cm.ABORTED}[end])
    for line in ("m 1 1", "e"):
        with pytest.raises(cm.Refused):
            s.authorize(line)
    assert s.stop_due() and s.state != cm.ACTIVE
    w.clock.wall = T0
    assert s.authorize("m 0 0") == "m 0 0" and not s.stop_due() and s.settle() and s.unlogged == (end == "journal")
    with pytest.raises(cm.Refused):
        s.authorize("m 1 1")
    if end != "journal":
        assert [j["event"] for j in w.journal()].count("END") == 1
        s.close()
    refused(w.admit, "used before") if end not in ("snapshot", "clock forward") else None


def test_without_m_there_is_no_stop_after_the_end(world):
    s = world().admit()
    s.finish()
    refused(lambda: s.authorize("m 0 0"), "over")


def test_an_expiring_override_ends_the_session(world, tmp_path):
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035, expires="2027-01-10T12:00:20Z")})
    w = world(override=ovr)
    s = w.admit()
    w.clock.step(19.9)
    assert s.authorize("e")
    w.clock.step(0.2)
    refused(lambda: s.authorize("e"), "over")


def test_a_failed_journal_admits_nothing_but_uses_the_record(world, monkeypatch):
    w = world()

    def broken(self, **record):
        raise OSError("disk full")
    monkeypatch.setattr(cm._Journal, "write", broken)
    refused(w.admit, "consumed")
    monkeypatch.undo()
    assert w.consumed() == ["AAR-TEST-1.consumed.json"]


def test_what_waits_for_the_disk_and_what_does_not(world, monkeypatch):
    """A permission is on the disk before it is given and brings the earlier lines with it; so is a refusal while nothing turns. Nothing else is
    flushed, and nothing that stops the output waits (test_inc5b_commissioning.py)."""
    real, synced = cm.os.fsync, []
    s = (w := world(motor_entry())).admit()
    path = w.state / "commissioning_journal.jsonl"
    monkeypatch.setattr(cm.os, "fsync", lambda fd: (synced.append(json.loads(path.read_text().splitlines()[-1])), real(fd))[1])

    def flushed():
        assert s.settle()
        out = [(j["event"], j.get("line"), j.get("decision")) for j in synced]
        synced.clear()
        return out
    assert s.authorize("m 5 5") and flushed() == [("INTENT", "m 5 5", None)]
    refused(lambda: s.authorize("m 999 0"), "magnitude")
    assert s.authorize("m 0 0") and flushed() == []
    refused(lambda: s.authorize("m 999 0"), "magnitude")
    assert flushed() == [("COMMAND", "m 999 0", "REFUSED")], "nothing turns"
    assert s.authorize("m 5 5") and flushed() == [("INTENT", "m 5 5", None)]
    w.clock.step(40.0)
    assert s.stop_due() and s.authorize("m 0 0") and flushed() == []
    assert [(j["event"], j.get("line"), j.get("decision")) for j in w.journal()[-2:]] == [("END", None, None), ("COMMAND", "m 0 0", "ALLOWED")]
    s.close()
    assert len(synced) == 1 and s.unlogged == 0


def test_a_disk_that_fails_later_ends_the_session(world, monkeypatch):
    """The lines that did not wait fail with the next permission: it is refused, and the stop is left."""
    s = world(motor_entry()).admit()
    s.authorize("m 5 5")
    s.authorize("m 0 0")

    def broken(fd):
        raise OSError("disk")
    monkeypatch.setattr(cm.os, "fsync", broken)
    refused(lambda: s.authorize("m 5 5"), "journal")
    assert s.state == cm.ENDED and s.authorize("m 0 0") == "m 0 0"
    s.settle()
    monkeypatch.undo()


def test_a_session_grants_no_mode(world):
    q = world(motor_entry()).ident["status"]["qualification"]
    assert q["authorized_activities"] == ["CB-6"] and not q["manual_authorized"] and not q["mission_authorized"]
