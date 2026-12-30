"""INC-5B regressions of the commissioning boundary and of acceptance dates (INC5-F01, -F02, -F07; #91; V2-SAF-022, -023).

Each test named `h0_*` failed on the unmodified code of 0c25dfe through the interface that code already had. Records, entries and AARs are SYNTHETIC and
run-local; they authorize nothing on any robot. Storage and clocks are the test's: nothing here depends on the real date or on how fast a disk is."""

import datetime as dt
import threading
import time

import pytest
import yaml
from billiebot_common import commissioning as cm
from billiebot_common.config import pqr
from billiebot_common.config.resolver import ResolverInputs, resolve_configuration
from conftest import (BASIC, FIRMWARE_RUNNING, HARDWARE_RUNNING, NOW, QUALIFIED_ACCEPTED, accepted_file, add_policy_owner, command, entry, history_doc,
                      motor_entry, pqr_doc, pqr_file, qualified_changes, resolved, sha256)
from test_commissioning import NONZERO, ZERO, _software, refused, world  # noqa: F401

PWM = command("o", "NONZERO", 60.0, 1.0)
BOTH = ["motor_nano", "sensor_nano"]


def released(w, *lines, **kw):
    """What a tool would have been allowed to write; [] when it was not even admitted."""
    try:
        s = w.admit(**kw)
    except cm.Refused:
        return []
    out = []
    for line in lines:
        try:
            out.append(s.authorize(line))
        except cm.Refused:
            pass
    return out


def asks(w, **change):
    return cm.Request(**{**w.req.__dict__, **change})


# ------------------------------------------------------------------ F01: the effective set after entry, AAR and request
@pytest.mark.parametrize("aar, request_", [(["sensor_nano"], ("sensor_nano",)), (BOTH, ("sensor_nano",)), (["sensor_nano"], tuple(BOTH))],
                         ids=["AAR and request", "request alone", "AAR alone"])
def test_h0_a_command_needs_its_own_device_at_every_layer(world, aar, request_):
    """CB-6 for both Nanos. Without the Motor Nano in the AAR or in the request there is nothing `m 1 1` may go to."""
    w = world(motor_entry(devices=BOTH))
    w.aar["devices"] = aar
    assert released(w, "e", "m 1 1", req=asks(w, devices=request_)) == []
    assert w.consumed() == [], "refused before anything is used up"


@pytest.mark.parametrize("commands", [BASIC, [command("e")]])
def test_h0_an_entry_that_lists_commands_names_their_device(world, commands):
    q = world(entry("CB-2", commands, devices=["sensor_nano"])).ident["status"]["qualification"]
    assert q["record_status"] == pqr.RECORD_INVALID and q["authorized_activities"] == []


@pytest.mark.parametrize("activity, listed, first", [("CB-5", [PWM], "o 1 0"), ("CB-5", [*BASIC, PWM], "o 0 -60"), ("CB-6", [*BASIC, PWM], "o 60 60")])
def test_h0_output_without_a_permitted_stop_is_refused_at_admission(world, activity, listed, first):
    """The entry lists zero `m`, the AAR leaves it out: the tool could start the output and not end it."""
    w = world(motor_entry(activity, [*BASIC, PWM, ZERO]))
    w.aar["commands"] = listed
    assert released(w, first, "m 0 0") == []
    assert w.consumed() == [] and w.journal()[-1]["decision"] == "REFUSED"


def test_a_permission_is_never_added_to_repair_an_aar(world):
    w = world(motor_entry("CB-5", [*BASIC, PWM, ZERO]))
    w.aar["commands"] = [PWM]
    refused(w.admit, "without m")
    w.aar["commands"] = [command("e"), command("r")]
    s = w.admit()
    refused(lambda: s.authorize(cm.STOP), "m is not permitted")
    refused(lambda: s.authorize("o 1 0"), "o is not permitted")


@pytest.mark.parametrize("devices, commands, lines", [
    (BOTH, [*BASIC, NONZERO], ["e", "m 6 -6", "m 0 0"]), (["motor_nano"], [*BASIC, NONZERO], ["m -1 0", "m 0 0"]), (["motor_nano"], [NONZERO], ["m 0 1", "m 0 0"]),
    (["motor_nano"], [*BASIC, ZERO], ["b", "m 0 0"]), (["motor_nano"], BASIC, ["b", "e", "r"]), (["motor_nano"], [command("e")], ["e"]), (["sensor_nano"], [], [])])
def test_legitimate_subsets_stay_admitted(world, devices, commands, lines):
    w = world(motor_entry(devices=BOTH))
    w.aar.update(devices=devices, commands=commands)
    s = w.admit(req=asks(w, devices=tuple(devices)))
    assert [s.authorize(x) for x in lines] == lines
    if not commands:
        for line in ("b", "e", "m 0 0", "m 1 1"):
            refused(lambda line=line: s.authorize(line), "not permitted")


def test_only_the_devices_of_the_session_are_opened(world):
    w = world(motor_entry(devices=BOTH))
    s = w.admit(req=asks(w, devices=("motor_nano",)))
    opened = []
    refused(lambda: s.dispatch("e", lambda line: True), "not been opened")
    refused(lambda: s.open("sensor_nano", lambda: opened.append("sensor_nano")), "not a device of this session")
    assert opened == [] and s.open("motor_nano", lambda: opened.append("motor_nano") or "port", endpoint="/dev/pts/7") == "port"
    refused(lambda: s.open("motor_nano", lambda: opened.append("again")), "already open")
    assert opened == ["motor_nano"] and s.dispatch("e", lambda line: True)
    assert [(j["decision"], j.get("endpoint")) for j in w.journal() if j["event"] == "OPEN" and j["device"] == "motor_nano"][0] == ("OPENED", "/dev/pts/7")


def test_nothing_is_opened_while_the_wheels_turn(world):
    """An opener can block for any time, and the stop would wait behind it."""
    w = world(motor_entry(devices=BOTH))
    s, opened = w.admit(req=asks(w, devices=tuple(BOTH))), []
    s.open("motor_nano", lambda: opened.append("motor_nano"))
    s.dispatch("m 5 5", lambda line: True)
    refused(lambda: s.open("sensor_nano", lambda: opened.append("too early")), "output is not zero")
    assert s.dispatch(cm.STOP, lambda line: True)
    s.open("sensor_nano", lambda: opened.append("sensor_nano"))
    assert opened == ["motor_nano", "sensor_nano"]


def test_monitoring_and_restrictions_of_both_layers_are_in_force(world):
    s = (w := world()).admit()
    assert s.monitoring == ("synthetic monitoring",) and s.restrictions == ("synthetic restriction", "synthetic")
    first = w.journal()[0]
    assert first["monitoring"] == ["synthetic monitoring"] and first["restrictions"] == ["synthetic restriction", "synthetic"] and first["devices"] == ["motor_nano"]


# ------------------------------------------------------------------ F02: time that passes while the permission is recorded
class Slow:
    """The flush of a file takes `s` seconds of the session's clock, from the n-th one on."""

    def __init__(self, monkeypatch, w, s):
        self.real, self.w, self.s = cm.os.fsync, w, s
        monkeypatch.setattr(cm.os, "fsync", self)

    def __call__(self, fd):
        self.real(fd)
        self.w.clock.step(self.s)


@pytest.mark.parametrize("before, ok", [(0.38, True), (0.40, False), (0.49, False)])
def test_h0_a_target_is_not_released_after_its_burst(world, monkeypatch, before, ok):
    """0.500 s of burst, 0.100 s of storage delay. H0 released the target at 0.590 s."""
    w = world(motor_entry("CB-6", [*BASIC, command("m", "NONZERO", 6.0, 0.5)]))
    s = w.admit()
    s.authorize("m 5 5")
    w.clock.step(before)
    Slow(monkeypatch, w, 0.1)
    if ok:
        assert s.authorize("m 4 4") == "m 4 4" and not s.stop_due()
    else:
        refused(lambda: s.authorize("m 4 4"), "burst")
        assert s.stop_due() and s.authorize(cm.STOP) == cm.STOP and not s.stop_due()


@pytest.mark.parametrize("line", ["m 4 4", "e"])
@pytest.mark.parametrize("before, ok", [(2.79, True), (2.80, False), (2.89, False)])
def test_h0_nothing_is_released_after_the_session(world, monkeypatch, line, before, ok):
    """2.900 s of session. H0 released a target at 2.990 s."""
    w = world(motor_entry())
    w.aar["validity"]["max_duration"]["value"] = 2.9
    s = w.admit()
    w.clock.step(before)
    Slow(monkeypatch, w, 0.1)
    if ok:
        assert s.authorize(line) == line
    else:
        refused(lambda: s.authorize(line), "duration is over")
        assert s.state == cm.ENDED and s.authorize(cm.STOP) == cm.STOP


@pytest.mark.parametrize("over", ["AAR", "entry", "duration", "override"])
def test_h0_an_admission_that_outlasts_its_authorization_is_refused(world, monkeypatch, tmp_path, over):
    """The use of the AAR is recorded durably first; that took 3 s, and 2 s were left."""
    from conftest import override_file, ovr_rec
    end = "2027-01-10T12:00:02Z"
    kw = {}
    if over == "override":
        kw["override"] = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035, expires=end)})
    e = entry(validity={"not_before": "2027-01-01T00:00:00Z", "not_after": end}) if over == "entry" else entry()
    w = world(e, **kw)
    if over == "AAR":
        w.aar["validity"]["not_after"] = end
    elif over == "duration":
        w.aar["validity"]["max_duration"]["value"] = 2.0
    real = cm._consume

    def slow(*a):
        real(*a)
        w.clock.step(3.0)
    monkeypatch.setattr(cm, "_consume", slow)
    refused(w.admit, "consumed")
    assert w.consumed() == ["AAR-TEST-1.consumed.json"] and w.journal()[-1]["decision"] in ("REFUSED", "WITHDRAWN")


@pytest.mark.parametrize("what", ["identity.json", "aar.yaml"])
def test_h0_a_file_that_changes_during_the_record_is_found(world, monkeypatch, what):
    w = world(motor_entry())
    s = w.admit()
    real = cm.os.fsync

    def change(fd):
        real(fd)
        path = w.aar_path if what == "aar.yaml" else w.eff / what
        path.write_text(path.read_text() + "\n")
    monkeypatch.setattr(cm.os, "fsync", change)
    refused(lambda: s.authorize("m 1 1"), "changed")


class Blocked:
    """Storage that stands still: every read, write and flush of the module waits until `free` is set. Each access is noted with its thread."""

    def __init__(self, monkeypatch):
        self.free, self.threads, self.entered = threading.Event(), [], threading.Event()
        write, sha, fsync = cm._Journal.write, cm._sha, cm.os.fsync
        monkeypatch.setattr(cm._Journal, "write", lambda j, *a, **k: (self.wait(), write(j, *a, **k))[1])
        monkeypatch.setattr(cm, "_sha", lambda p: (self.wait(), sha(p))[1])
        monkeypatch.setattr(cm.os, "fsync", lambda fd: (self.wait(), fsync(fd))[1])

    def wait(self):
        self.threads.append(threading.current_thread().name)
        self.entered.set()
        assert self.free.wait(20.0), "the test left the storage blocked"


def within(seconds, call, name="tool"):
    """The result of the call, made in a thread of its own; fails when it does not return."""
    out = []
    t = threading.Thread(target=lambda: out.append(call()), name=name, daemon=True)
    t.start()
    t.join(seconds)
    return out[0] if out else "BLOCKED"


def test_h0_the_stop_does_no_file_work_of_its_own(world, monkeypatch):
    """H0 read two files and wrote one line before it gave the stop."""
    s = (w := world(motor_entry())).admit()
    s.authorize("m 5 5")
    storage = Blocked(monkeypatch)
    w.clock.step(2.0)
    try:
        assert within(1.0, s.stop_due) is True, "the end of the burst waits for the storage"
        assert within(1.0, lambda: s.authorize(cm.STOP)) == cm.STOP, "the stop waits for the storage"
        assert "tool" not in storage.threads
    finally:
        storage.free.set()


@pytest.mark.parametrize("line", ["m 4 4", "m 0 5", "m -3 0"])
def test_h0_the_stop_passes_a_blocked_permission_and_nothing_follows_it(world, monkeypatch, line):
    """The wheels turn and the next target waits for the storage. The stop is given in another thread; when the storage returns the target must not appear."""
    s = (w := world(motor_entry())).admit()
    s.authorize("m 5 5")
    storage, wire = Blocked(monkeypatch), []

    def refresh():
        try:
            wire.append(s.authorize(line))
        except cm.Refused as exc:
            wire.append(exc.reasons)
    t = threading.Thread(target=refresh, daemon=True)
    t.start()
    assert storage.entered.wait(5.0)
    w.clock.step(1.0)
    try:
        assert within(1.0, lambda: s.authorize(cm.STOP)) == cm.STOP
        wire.append(cm.STOP)
    finally:
        storage.free.set()
    t.join(5.0)
    assert not t.is_alive() and line not in wire, wire
    assert s.authorize("m 1 1") == "m 1 1", "a new permission of its own"


@pytest.mark.parametrize("limit", ["burst", "duration", "expiry", "abort"])
def test_a_blocked_permission_returns_when_the_stop_is_due(world, monkeypatch, limit):
    """A tool with one thread: the call itself comes back in time to send the stop."""
    w = world(motor_entry())
    if limit == "duration":
        w.aar["validity"]["max_duration"]["value"] = 1.5
    elif limit == "expiry":
        w.aar["validity"]["not_after"] = "2027-01-10T12:00:01.500Z"
    s = w.admit()
    s.authorize("m 5 5")
    storage, got = Blocked(monkeypatch), []

    def tool():
        try:
            got.append(s.authorize("m 4 4"))
        except cm.Refused as exc:
            got.append(exc.reasons[0])
            got.append(s.stop_due() and s.authorize(cm.STOP))
    t = threading.Thread(target=tool, daemon=True)
    t.start()
    assert storage.entered.wait(5.0)
    if limit == "abort":
        s.finish(cm.ABORTED, "the operator")
    else:
        w.clock.step(2.0 if limit == "burst" else 1.5)
    try:
        t.join(2.0)
        assert not t.is_alive() and got[1] == cm.STOP and {"burst": "burst", "duration": "duration", "expiry": "expired", "abort": "operator"}[limit] in got[0], got
        assert s.unlogged == 1, "the stop is not on record while the storage stands still"
    finally:
        storage.free.set()
    assert s.settle() and s.unlogged == 0
    assert [(j["line"], j["decision"]) for j in w.journal() if j["event"] == "COMMAND"] == [("m 5 5", "ALLOWED"), ("m 4 4", "REFUSED"), ("m 0 0", "ALLOWED")]


def test_the_journal_tells_intent_decision_and_write_apart(world):
    s = (w := world(motor_entry())).admit()
    s.open("motor_nano", lambda: None)
    sent = []
    assert s.dispatch("m 5 5", lambda x: sent.append(x) or True) and s.dispatch(cm.STOP, lambda x: sent.append(x) or True)
    s.authorize("e")
    refused(lambda: s.dispatch("m 7 7", lambda x: sent.append(x) or True), "magnitude")
    assert sent == ["m 5 5", "m 0 0"]
    rows = [(j["event"], j["line"], j.get("decision"), j.get("written")) for j in w.journal() if j.get("line")]
    assert rows == [("INTENT", "m 5 5", None, None), ("COMMAND", "m 5 5", "ALLOWED", True), ("COMMAND", "m 0 0", "ALLOWED", True), ("INTENT", "e", None, None),
                    ("COMMAND", "e", "ALLOWED", None), ("COMMAND", "m 7 7", "REFUSED", None)]


def test_a_stop_that_was_not_taken_whole_is_given_again(world):
    """What the device did with it is unknown: the output counts as on, until a whole stop was written. The beginning of `m 0 0` can only become `m 0 0`.
    (Until INC-5B2 this test also gave the stop after an unfinished `m 5 5`; see test_inc5b2_commissioning.py.)"""
    s = (w := world(motor_entry())).admit()
    s.open("motor_nano", lambda: None)
    assert s.dispatch("m 5 5", lambda line: True) and not s.stop_due()
    assert not s.dispatch(cm.STOP, lambda line: False) and s.state == cm.ABORTED and s.stop_due()
    refused(lambda: s.dispatch("m 1 1", lambda line: True), "over")

    def lost(line):
        raise OSError("port lost")
    with pytest.raises(OSError):
        s.dispatch(cm.STOP, lost)
    assert s.stop_due() and s.dispatch(cm.STOP, lambda line: True) and not s.stop_due()
    assert [j["written"] for j in w.journal() if j.get("line") == cm.STOP] == [False, False, True]


def test_what_was_not_recorded_is_counted_and_leaves_a_gap(world, monkeypatch):
    s = (w := world(motor_entry())).admit()
    s.authorize("m 5 5")
    s.settle()
    real = cm.os.write
    monkeypatch.setattr(cm.os, "write", lambda fd, data: real(fd, data[:20]))          # the disk is full in the middle of a line
    assert s.authorize(cm.STOP) == cm.STOP
    s.settle()
    assert s.unlogged == 1 and [r["line"] for r in s.lost] == [cm.STOP]
    monkeypatch.undo()
    refused(lambda: s.authorize("e"), "journal")
    s.close()
    text = (w.state / "commissioning_journal.jsonl").read_text().splitlines()
    import json
    rows = []
    for line in text:
        try:
            rows.append(json.loads(line))
        except ValueError:
            rows.append(None)
    assert rows.count(None) == 1, "the torn line stands alone; what follows is whole"
    seq = [r["seq"] for r in rows if r]
    assert seq == sorted(seq) and set(range(seq[-1] + 1)) - set(seq) == {s.lost[0]["seq"]}
    assert rows[-1]["lost"] == 1


def test_close_does_not_wait_for_ever(world, monkeypatch):
    s = (w := world(motor_entry())).admit()
    s.authorize("m 5 5")
    storage = Blocked(monkeypatch)
    s.authorize(cm.STOP)
    t0 = time.monotonic()
    s.close(wait=0.2)
    assert time.monotonic() - t0 < 2.0 and s.unlogged == 1 and s.state == cm.ABORTED
    storage.free.set()


@pytest.mark.parametrize("change", ["wall back", "wall forward", "wall back over the expiry"])
def test_clock_changes_extend_nothing(world, change):
    w = world(motor_entry())
    w.aar["validity"]["not_after"] = "2027-01-10T12:00:10Z"
    s = w.admit()
    s.authorize("m 5 5")
    w.clock.step(1.0)
    w.clock.wall += {"wall back": -3600.0, "wall forward": 3600.0, "wall back over the expiry": -86400.0 * 365}[change]
    if change != "wall back":                                # forward past the end, or back before anything of this session was valid (INC-5B2, INC5-F07)
        assert s.stop_due() and s.state == cm.ENDED and s.authorize(cm.STOP)
        refused(lambda: s.authorize("m 5 5"), "expired" if change == "wall forward" else "set back")
    else:
        assert not s.stop_due() and s.authorize("m 0 0")
        w.clock.step(9.0)
        refused(lambda: s.authorize("m 5 5"), "expired")


# ------------------------------------------------------------------ F07: acceptance dates against one evaluation time
def utc(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


@pytest.fixture
def judged(full_root, tmp_path, configuration_evidence):
    """A record in which every prerequisite of both modes is stated, evaluated at a given time."""
    add_policy_owner(full_root)
    acc = accepted_file(tmp_path, QUALIFIED_ACCEPTED)
    kw = dict(accepted=acc, firmware_identity=FIRMWARE_RUNNING, hardware_identity=HARDWARE_RUNNING)
    msha = resolve_configuration(ResolverInputs(full_root, accepted=acc, now=NOW)).identity["motion_relevant_sha256"]

    def f(now=NOW, history=None, **changes):
        doc = pqr_doc(**{**qualified_changes(msha, sha256(acc)), "authorized_commissioning_activities": [entry()], **changes})
        doc["identity"]["date"] = changes.get("identity__date", "2027-01-08T00:00:00Z")
        rec = pqr_file(tmp_path / "pqr.yaml", doc)
        h = history_doc(doc["identity"], sha256(rec), accepted_utc="2027-01-09T00:00:00Z")
        if history is not None:
            history(h["records"])
        pqr_file(rec, doc, h)
        r = resolve_configuration(ResolverInputs(full_root, pqr=rec, now=now, **kw))
        return resolved(configuration_evidence, r.identity)["status"]["qualification"]
    return f


def dated(index, text):
    return lambda rows: rows[index].update(accepted_utc=text)


def permits(q):
    return q["manual_authorized"], q["mission_authorized"], q["authorized_activities"]


ALL, NOTHING = (True, True, ["CB-2"]), (False, False, [])


def test_the_control_permits_both_modes_and_the_activity(judged):
    assert permits(judged()) == ALL


def test_h0_a_record_accepted_in_the_future_permits_nothing(judged):
    """The reported case: evaluated at 2026-12-29T22:24:14Z, accepted at 2027-01-09T00:00:00Z."""
    q = judged(now=utc("2026-12-29T22:24:14Z"), history=dated(-1, "2027-01-09T00:00:00Z"))
    assert permits(q) == NOTHING and any("after the time of this evaluation" in r for r in q["reasons"]), q["reasons"]
    assert "owner_acceptance" in q["modes"]["manual"]["unmet"] and "owner_acceptance" in q["modes"]["mission"]["unmet"]


@pytest.mark.parametrize("accepted, ok", [("2027-01-10T12:00:00Z", True), ("2027-01-10T12:00:01Z", False), ("2027-01-10T11:59:59Z", True),
                                          ("2027-01-10T14:00:00+02:00", True), ("2027-01-10T14:00:01+02:00", False), ("2027-01-10T07:00:00-05:00", True),
                                          ("2027-01-10T07:00:01-05:00", False), ("2027-01-11T01:00:00+13:00", True)])
def test_h0_the_boundary_is_exact_and_an_instant_in_every_time_zone(judged, accepted, ok):
    assert permits(judged(history=dated(-1, accepted))) == (ALL if ok else NOTHING)


@pytest.mark.parametrize("what, history, changes", [
    ("an earlier version accepted in the future", lambda rows: [r.update(accepted_utc="2027-01-11T00:00:00Z") for r in rows], {}),
    ("accepted before it was dated", dated(-1, "2027-01-07T23:59:59Z"), {}),
    ("a record of the future", dated(-1, "2027-01-10T12:00:00Z"), {"identity__date": "2027-01-10T12:00:01Z"})])
def test_h0_inconsistent_dates_permit_nothing(judged, what, history, changes):
    q = judged(history=history, **changes)
    assert permits(q) == NOTHING and q["supersession"] != pqr.SUPERSESSION_CONSISTENT, q["reasons"]


def test_a_time_that_is_not_known_judges_no_acceptance(tmp_path):
    rec = pqr_file(tmp_path / "pqr.yaml", pqr_doc())
    for now in (None, dt.datetime(2027, 1, 10, 12, 0)):
        q = pqr.evaluate(rec, "0" * 64, [], None, now=now)
        assert q["supersession"] == pqr.SUPERSESSION_NOT_ESTABLISHED and any("time of this evaluation is not known" in r for r in q["reasons"])


@pytest.mark.parametrize("accepted, ok", [("2027-01-10T12:00:00Z", True), ("2027-01-10T12:00:01Z", False)])
def test_a_calibration_accepted_in_the_future_supports_no_mode_and_no_motor_entry(world, accepted, ok):
    q = world(motor_entry(), accepted={k: {**v, "accepted_utc": accepted} for k, v in QUALIFIED_ACCEPTED.items()}).ident["status"]["qualification"]
    assert q["prerequisites"]["accepted_calibration_record"]["status"] == ("SATISFIED" if ok else "NOT_ESTABLISHED")
    assert q["authorized_activities"] == (["CB-6"] if ok else []), q["reasons"]


def test_h0_a_clock_set_back_between_resolution_and_use_admits_nothing(world):
    w = world()
    w.clock.wall = utc("2026-12-29T22:24:14Z").timestamp()
    w.aar["validity"].update(not_before="2026-12-29T00:00:00Z", not_after="2026-12-30T00:00:00Z")
    w.aar["owner_approval"]["date"] = "2026-12-29T00:00:00Z"
    e = entry(validity={"not_before": "2026-12-01T00:00:00Z", "not_after": None})
    w2 = world(e)
    w2.aar["validity"], w2.aar["owner_approval"] = w.aar["validity"], w.aar["owner_approval"]
    refused(w2.admit, "accepted at")
    assert w2.consumed() == []


@pytest.mark.parametrize("base, seconds, ok", [("accepted", 0, True), ("accepted", -1, False), ("now", 0, True), ("now", 1, False)])
def test_h0_the_approval_lies_between_the_acceptance_it_names_and_now(world, base, seconds, ok):
    w = world()
    rows = yaml.safe_load(pqr.history_path(w.record).read_text())["records"]
    at = (utc(rows[-1]["accepted_utc"]) if base == "accepted" else NOW) + dt.timedelta(seconds=seconds)
    w.aar["owner_approval"]["date"] = at.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert released(w, "e") == (["e"] if ok else [])
