"""E1 tests: build stamp, runtime identity collection and IF-ROS-26 message conversion (SW §30.5; #98).

Build-stamp cases use throw-away git repositories in a temporary directory. Configuration snapshots
come from the resolver on the SYNTHETIC configuration roots of conftest.py. Firmware records and
model assets here are synthetic fixtures, labelled as such; none is a deployment record.
"""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from billiebot_common.config import identity as cfg_identity
from billiebot_common.config import pqr
from billiebot_common.config.resolver import ResolverInputs, resolve_configuration, write_outputs
from billiebot_common.runtime_identity import build_info, collector
from billiebot_common.runtime_identity.collector import IdentityError, collect, write_artifact

from conftest import (FIRMWARE_RUNNING, HARDWARE_RUNNING, MARK, NOW, QUALIFIED_ACCEPTED, accepted_file, add_policy_owner, dump, ovr_rec,
                      override_file, pqr_doc, pqr_file, qualified_changes, resolved, sha256, site_doc, site_file)

PKG = Path(__file__).resolve().parents[1]
IV = ("2.0.0", "0" * 64)
SECRET = "Sup3r-Secret-Passphrase-Do-Not-Leak"


# ----------------------------------------------------------------------------- build stamp
def git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-c", f"safe.directory={repo}", "-c", "init.defaultBranch=main", "-C", str(repo), *args],
                          check=True, capture_output=True, text=True, env=env).stdout.strip()


@pytest.fixture
def repo(tmp_path) -> Path:
    r = tmp_path / "repo"
    (r / "pkg").mkdir(parents=True)
    git(r, "init", "-q")
    (r / ".gitignore").write_text("ignored.txt\n")
    (r / "pkg" / "a.txt").write_text("a\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "one")
    return r


def test_clean_tagged_complete_clone(repo):
    git(repo, "tag", "v-test-1")
    git(repo, "tag", "a-test-0")
    s = build_info.capture(repo / "pkg")
    head = git(repo, "rev-parse", "HEAD")
    assert s["repository_commit"] == {"status": "ESTABLISHED", "value": head, "detail": ""}
    assert s["repository_tag"]["value"] == "a-test-0,v-test-1"
    assert s["source_tree_state"]["value"] == "clean"
    assert (s["detached"], s["shallow"]) == (False, False)


def test_untagged_complete_clone_is_untagged(repo):
    s = build_info.capture(repo / "pkg")
    assert s["repository_tag"]["status"] == "UNTAGGED"
    el = collector._build_elements(s)
    assert el["repository_tag"]["status"] == collector.NOT_APPLICABLE and el["repository_tag"]["value"] == ""


@pytest.mark.parametrize("change", ["tracked", "untracked", "staged"])
def test_modified_trees(repo, change):
    if change == "tracked":
        (repo / "pkg" / "a.txt").write_text("changed\n")
    elif change == "untracked":
        (repo / "pkg" / "new.txt").write_text("n\n")
    else:
        (repo / "pkg" / "b.txt").write_text("b\n")
        git(repo, "add", "pkg/b.txt")
    s = build_info.capture(repo / "pkg")
    assert s["source_tree_state"]["value"] == "modified" and "1 modified" in s["source_tree_state"]["detail"]


def test_ignored_files_leave_the_tree_clean(repo):
    (repo / "ignored.txt").write_text("x\n")
    assert build_info.capture(repo / "pkg")["source_tree_state"]["value"] == "clean"


def test_detached_head(repo):
    head = git(repo, "rev-parse", "HEAD")
    git(repo, "checkout", "-q", "--detach", head)
    s = build_info.capture(repo / "pkg")
    assert s["detached"] is True and s["repository_commit"]["value"] == head
    assert "detached HEAD" in s["repository_commit"]["detail"]


def test_shallow_clone_without_tags_does_not_claim_untagged(repo, tmp_path):
    git(repo, "tag", "v-test-1")
    (repo / "pkg" / "a.txt").write_text("two\n")
    git(repo, "commit", "-qam", "two")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--depth", "1", "--no-tags", f"file://{repo}", str(clone)], check=True)
    (clone / "pkg").mkdir(exist_ok=True)
    s = build_info.capture(clone / "pkg")
    assert s["shallow"] is True and s["repository_commit"]["status"] == "ESTABLISHED"
    assert s["repository_tag"]["status"] == "NOT_ESTABLISHED" and "shallow" in s["repository_tag"]["detail"]


def test_missing_git(repo):
    s = build_info.capture(repo / "pkg", git="/nonexistent/git")
    assert all(s[k]["status"] == "NOT_ESTABLISHED" and "not available" in s[k]["detail"]
               for k in ("repository_commit", "repository_tag", "source_tree_state"))


def test_not_a_repository(tmp_path):
    (tmp_path / "plain").mkdir()
    s = build_info.capture(tmp_path / "plain")
    assert s["repository_commit"]["status"] == "NOT_ESTABLISHED" and "not built from a git repository" in s["repository_commit"]["detail"]


def test_unborn_head(tmp_path):
    r = tmp_path / "empty"
    r.mkdir()
    git(r, "init", "-q")
    s = build_info.capture(r)
    assert s["repository_commit"]["status"] == "NOT_ESTABLISHED" and "unborn" in s["repository_commit"]["detail"]


def test_inconsistent_metadata(repo):
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/does-not-exist\n")
    (repo / ".git" / "refs" / "heads" / "main").unlink(missing_ok=True)
    s = build_info.capture(repo / "pkg")
    assert s["repository_commit"]["status"] == "NOT_ESTABLISHED"


def test_caller_git_environment_cannot_redirect_the_stamp(repo, tmp_path, monkeypatch):
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q")
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    s = build_info.capture(repo / "pkg")
    assert s["repository_commit"]["status"] == "ESTABLISHED"


def test_stamp_round_trip_and_invalid_stamps(repo, tmp_path):
    s = build_info.capture(repo / "pkg")
    build_info.write(s, tmp_path / "s.json")
    assert build_info.load(tmp_path / "s.json") == s
    assert build_info.load(tmp_path / "missing.json") is None
    (tmp_path / "bad.json").write_text(json.dumps({"format": "other"}))
    assert build_info.load(tmp_path / "bad.json") is None
    (tmp_path / "junk.json").write_text("{")
    assert build_info.load(tmp_path / "junk.json") is None


def test_no_stamp_is_ever_written_into_the_source_tree():
    assert not (PKG / "billiebot_common" / "runtime_identity" / build_info.STAMP_FILE).exists()
    setup = (PKG / "setup.py").read_text()
    assert "self.build_lib" in setup and "StampedBuild" in setup


pytestmark = pytest.mark.usefixtures("configuration_evidence")  # conftest: the identity each test resolved


# ---------------------------------------------------------------------------- collection
@pytest.fixture
def snapshot(full_root, tmp_path, configuration_evidence):
    def make(**kw):
        kw.setdefault("now", NOW)
        out = tmp_path / f"rt-{len(list(tmp_path.glob('rt-*')))}"
        res = resolve_configuration(ResolverInputs(full_root, **kw))
        resolved(configuration_evidence, res.identity)
        return write_outputs(res, out), res.identity
    return make


def stamp(commit="c" * 40, tag="ESTABLISHED", tree="clean"):
    return {"format": build_info.FORMAT, "stamped_at": "2027-01-10T11:00:00+00:00", "git_version": "git version x",
            "detached": True, "shallow": False,
            "repository_commit": {"status": "ESTABLISHED", "value": commit, "detail": "detached HEAD"},
            "repository_tag": ({"status": "ESTABLISHED", "value": "v-test", "detail": ""} if tag == "ESTABLISHED"
                               else {"status": tag, "value": "", "detail": "x"}),
            "source_tree_state": {"status": "ESTABLISHED", "value": tree, "detail": ""}}


def run(eff, ident, **kw):
    kw.setdefault("host", "e1-host-a")
    kw.setdefault("data_source", "MOCK")
    kw.setdefault("configuration_identity", ident["configuration_sha256"])
    kw.setdefault("snapshot_identity", cfg_identity.snapshot_digest(ident))  # as the launch computes it
    kw.setdefault("interface_version", IV)
    kw.setdefault("env", {})
    kw.setdefault("stamp", stamp())
    kw.setdefault("now", NOW)
    return collect(eff, **kw)


def test_default_configuration_identity_artifact(snapshot):
    eff, ident = snapshot()
    a = run(eff, ident, deployment_profile="dev-e2")
    e = a["elements"]
    assert list(e) == list(collector.ELEMENTS)
    assert e["configuration_identity"]["value"] == ident["configuration_sha256"]
    assert e["shared_configuration_identity"]["value"] == ident["shared_sha256"]
    assert e["motion_configuration_identity"]["value"] == ident["motion_relevant_sha256"]
    assert e["cad_baseline"]["value"] == ident["shared"]["cad_baseline"]["tag"]
    assert e["repository_commit"]["value"] == "c" * 40 and e["source_tree_state"]["value"] == "clean"
    expected_not = {"deployment_profile", "motor_nano_firmware", "sensor_nano_firmware", "calibration_identity",
                    "detector_model", "acoustic_model", "acoustic_class_map", "map_identity", "system_time"}
    assert {k for k, v in e.items() if v["status"] == "NOT_ESTABLISHED"} == expected_not
    assert "dev-e2" in e["deployment_profile"]["detail"] and "#97" in e["deployment_profile"]["detail"]
    assert e["override_status"] == {"status": "ESTABLISHED", "value": "none", "source": collector.SNAPSHOT, "detail": ""}
    assert e["host_software"]["status"] == "ESTABLISHED" and "python=" in e["host_software"]["value"]
    assert "INC-7" in e["system_time"]["detail"] and "plausible" in e["system_time"]["detail"]
    q = a["qualification"]
    assert q["record_status"] == pqr.RECORD_NOT_ESTABLISHED and not q["manual_authorized"] and not q["mission_authorized"]
    assert q["mission_scope"] == pqr.MISSION_NOT_PERMITTED
    assert all(v["value"] == "" for v in e.values() if v["status"] != "ESTABLISHED")
    assert a["data_source"] == "MOCK" and a["interface_version"]["version"] == "2.0.0"


def test_without_a_build_stamp_the_build_identity_is_not_established(snapshot):
    eff, ident = snapshot()
    e = run(eff, ident, stamp=None)["elements"]
    for k in ("repository_commit", "repository_tag", "source_tree_state"):
        assert e[k]["status"] == "NOT_ESTABLISHED" and "never used instead" in e[k]["detail"]


def test_collection_never_runs_git(snapshot, monkeypatch):
    eff, ident = snapshot()

    def forbidden(*a, **k):
        raise AssertionError("runtime collection must not consult a checkout")
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    assert run(eff, ident, stamp=stamp(commit="d" * 40))["elements"]["repository_commit"]["value"] == "d" * 40


@pytest.mark.parametrize("data_source, with_record, status", [
    ("MOCK", True, "NOT_ESTABLISHED"), ("SIMULATED", True, "NOT_ESTABLISHED"), ("REPLAY", True, "NOT_ESTABLISHED"),
    ("PHYSICAL", False, "NOT_ESTABLISHED"), ("PHYSICAL", True, "ESTABLISHED")])
def test_firmware_identity_only_from_a_deployment_record_on_a_physical_host(snapshot, data_source, with_record, status):
    eff, ident = snapshot(firmware_identity=FIRMWARE_RUNNING if with_record else None)
    e = run(eff, ident, data_source=data_source)["elements"]
    assert e["motor_nano_firmware"]["status"] == e["sensor_nano_firmware"]["status"] == status
    if status == "ESTABLISHED":
        assert e["motor_nano_firmware"]["value"] == "source_commit=abc1234;build=test-build"
    else:
        assert e["motor_nano_firmware"]["value"] == ""


def test_record_stating_a_device_not_established(snapshot):
    eff, ident = snapshot(firmware_identity={"motor_nano": None, "sensor_nano": FIRMWARE_RUNNING["sensor_nano"]})
    e = run(eff, ident, data_source="PHYSICAL")["elements"]
    assert e["motor_nano_firmware"]["status"] == "NOT_ESTABLISHED" and e["sensor_nano_firmware"]["status"] == "ESTABLISHED"


def test_the_firmware_record_is_status_only_and_leaves_identities_unchanged(full_root, configuration_evidence):
    a = resolved(configuration_evidence, resolve_configuration(ResolverInputs(full_root, now=NOW)).identity)
    b = resolved(configuration_evidence,
                 resolve_configuration(ResolverInputs(full_root, firmware_identity=FIRMWARE_RUNNING, now=NOW)).identity)
    for k in ("configuration_sha256", "shared_sha256", "host_sha256", "motion_relevant_sha256"):
        assert a[k] == b[k]
    assert a["status"]["firmware_identity_record"] is None and b["status"]["firmware_identity_record"] == FIRMWARE_RUNNING


@pytest.mark.parametrize("tamper", ["shared", "host", "motion", "top"])
def test_a_tampered_snapshot_is_refused(snapshot, tamper):
    eff, ident = snapshot()
    doc = json.loads((eff / "identity.json").read_text())
    if tamper == "shared":
        doc["shared"]["cad_baseline"]["tag"] = "other"
    elif tamper == "host":
        doc["host"]["host_role"] = "pi"
    elif tamper == "motion":
        doc["motion_relevant"]["cad_baseline"] = "other"
    else:
        doc["configuration_sha256"] = "0" * 64
    (eff / "identity.json").write_text(json.dumps(doc))
    with pytest.raises(IdentityError, match="integrity"):
        run(eff, ident)


def test_snapshot_must_be_the_launch_resolution(snapshot):
    eff, ident = snapshot()
    with pytest.raises(IdentityError, match="not the one this launch resolved"):
        run(eff, ident, configuration_identity="f" * 64)
    with pytest.raises(IdentityError, match="not started from a resolution"):
        run(eff, ident, configuration_identity=None)
    with pytest.raises(IdentityError, match="unreadable"):
        run(eff.parent / "nowhere", ident)


@pytest.mark.parametrize("field, value", [("host", ""), ("host", "a b"), ("host", "x" * 65), ("host", None),
                                          ("data_source", "UNKNOWN"), ("data_source", ""), ("data_source", "mock")])
def test_host_and_data_source_must_be_explicit(snapshot, field, value):
    eff, ident = snapshot()
    with pytest.raises(IdentityError):
        run(eff, ident, **{field: value})


def test_two_synthetic_hosts(full_root, tmp_path, snapshot):
    site = site_file(tmp_path, site_doc(full_root))
    ea, ia = snapshot(site=site, host_role="jetson")
    eb, ib = snapshot(site=site, host_role="pi")
    a = run(ea, ia, host="e1-jetson")["elements"]
    b = run(eb, ib, host="e1-pi")["elements"]
    assert a["shared_configuration_identity"] == b["shared_configuration_identity"]
    assert a["configuration_identity"]["value"] != b["configuration_identity"]["value"]
    assert a["map_identity"]["status"] == "ESTABLISHED" and a["map_identity"]["value"].startswith("test_map:yaml=")


def test_active_override_is_reported_with_author_reason_expiry(full_root, tmp_path, snapshot):
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.0345)})
    eff, ident = snapshot(override=ovr)
    e = run(eff, ident)["elements"]["override_status"]
    assert e["value"] == "active" and "drive.wheel_radius: author test" in e["detail"] and "2027-01-10T18:00:00" in e["detail"]


def test_model_assets_are_hashed_only_when_explicit(snapshot, tmp_path):
    eff, ident = snapshot()
    model = tmp_path / "detector.onnx"
    model.write_bytes(b"SYNTHETIC E1 MODEL BYTES")
    e = run(eff, ident, assets={"detector_model": str(model), "acoustic_model": str(tmp_path / "missing.tflite"),
                                "acoustic_class_map": str(tmp_path)})["elements"]
    assert e["detector_model"]["value"] == hashlib.sha256(b"SYNTHETIC E1 MODEL BYTES").hexdigest()
    assert e["acoustic_model"]["status"] == "NOT_ESTABLISHED" and "not found" in e["acoustic_model"]["detail"]
    assert e["acoustic_class_map"]["status"] == "NOT_ESTABLISHED" and "not a regular file" in e["acoustic_class_map"]["detail"]
    with pytest.raises(IdentityError):
        run(eff, ident, assets={"yolo": str(model)})


def test_no_secret_or_secret_hash_in_the_artifact(full_root, tmp_path, snapshot):
    site = site_file(tmp_path, site_doc(full_root))
    (site.parent / "test_site.secrets.yaml").write_text(f"console_passphrase: {SECRET}\n")
    eff, ident = snapshot(site=site)
    text = json.dumps(run(eff, ident))
    assert SECRET not in text
    for h in (hashlib.sha256(SECRET.encode()).hexdigest(),
              hashlib.sha256(f"console_passphrase: {SECRET}\n".encode()).hexdigest()):
        assert h not in text


def test_qualification_is_the_snapshot_evaluation_carried_whole(full_root, tmp_path, snapshot):
    rec = pqr_file(tmp_path / "pqr.yaml", pqr_doc())
    eff, ident = snapshot(pqr=rec, firmware_identity=FIRMWARE_RUNNING)
    a = run(eff, ident, data_source="PHYSICAL")
    assert a["qualification"] == ident["status"]["qualification"]
    assert a["qualification"]["qualification_stage"] == "v1" and "modes" in a["qualification"]


def test_artifact_file_is_created_never_replaced(snapshot, tmp_path):
    eff, ident = snapshot()
    a = run(eff, ident)
    target = tmp_path / "identity-artifact.json"
    write_artifact(a, target)
    assert json.loads(target.read_text())["format"] == collector.FORMAT
    with pytest.raises(FileExistsError):
        write_artifact(a, target)


def test_element_rules():
    with pytest.raises(ValueError):
        collector.element("NOT_ESTABLISHED", "value")
    with pytest.raises(ValueError):
        collector.element("MAYBE")
    assert collector.system_time(dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc))["detail"].count("IMPLAUSIBLE") == 1
    assert MARK  # fixtures used here are synthetic (conftest.MARK)


def test_runtime_identity_launch_has_no_mock_option():
    """V2-SIM-002: the launch file declares no mock argument; host_monitor has no mock branch (the data
    source is an explicit label that selects no behaviour other than the firmware-identity rule)."""
    from billiebot_common.config.launch_support import INPUT_OPTIONS
    src = (PKG / "launch" / "runtime_identity.launch.py").read_text()
    node_args = ast.literal_eval(re.search(r"NODE_ARGS = (\([^)]*\))", src, re.S).group(1))
    declared = tuple(INPUT_OPTIONS) + node_args
    assert "DeclareLaunchArgument(n, default_value=\"\") for n in INPUT_OPTIONS + NODE_ARGS" in src
    assert "data_source" in declared and "host_id" in declared
    for name in declared:
        assert not re.search(r"mock|sim|fake|dummy|stub", name, re.I), name
    code = ast.parse((PKG / "billiebot_common" / "runtime_identity" / "host_monitor.py").read_text())
    names = {n.id for n in ast.walk(code) if isinstance(n, ast.Name)} | {
        n.attr for n in ast.walk(code) if isinstance(n, ast.Attribute)}
    assert not {n for n in names if re.search(r"mock|fake|stub", n, re.I)}



# ------------------------------------------------ INC2-F02: complete snapshot binding (regression)
def _write(eff: Path, doc: dict) -> None:
    (eff / "identity.json").write_text(json.dumps(doc, indent=2, sort_keys=True))


def _status_tampers():
    def firmware(doc):
        doc["status"]["firmware_identity"] = "PROVIDED"
        doc["status"]["firmware_identity_record"] = {"motor_nano": {"source_commit": "abc1234", "build": "forged"},
                                                     "sensor_nano": None}

    def authorization(doc):
        q = doc["status"]["qualification"]
        q.update(record_status="RECORD_VALID", manual_authorized=True, qualification_stage="v1", record_version=1,
                 mission_scope="NOT_PERMITTED")
        q["modes"]["manual"]["qualified"] = True
        q.update(supersession="SUPERSESSION_CONSISTENT", acceptance_decision="forged")

    def activities(doc):
        doc["status"]["qualification"]["authorized_activities"] = ["CB-2", "CB-9"]

    def warnings(doc):
        doc["status"]["warnings"] = ["SYNTHETIC forged warning"]
    return {"firmware": firmware, "authorization": authorization, "activities": activities, "warnings": warnings}


@pytest.mark.parametrize("what", sorted(_status_tampers()))
def test_status_modified_without_changing_configuration_hashes_is_refused(snapshot, what):
    eff, ident = snapshot()
    doc = json.loads((eff / "identity.json").read_text())
    _status_tampers()[what](doc)
    _write(eff, doc)
    for k in ("configuration_sha256", "shared_sha256", "host_sha256", "motion_relevant_sha256"):
        assert doc[k] == ident[k]                      # the existing hashes do not see a status change
    with pytest.raises(IdentityError, match="snapshot identity differs"):
        run(eff, ident, data_source="PHYSICAL")


def test_snapshot_with_the_same_configuration_identity_but_other_status_is_refused(snapshot, tmp_path):
    eff_a, ia = snapshot()
    eff_b, ib = snapshot(firmware_identity=FIRMWARE_RUNNING)   # synthetic record: status differs only
    assert ia["configuration_sha256"] == ib["configuration_sha256"]
    assert cfg_identity.snapshot_digest(ia) != cfg_identity.snapshot_digest(ib)
    with pytest.raises(IdentityError, match="snapshot identity differs"):
        run(eff_b, ia, data_source="PHYSICAL")         # B's files, A's launch parameters
    assert run(eff_a, ia)["snapshot_identity"] == cfg_identity.snapshot_digest(ia)


@pytest.mark.parametrize("value", [None, "", "f" * 63, "F" * 64, "not-a-digest"])
def test_missing_or_malformed_snapshot_identity_publishes_nothing(snapshot, value):
    eff, ident = snapshot()
    with pytest.raises(IdentityError, match="snapshot_identity"):
        run(eff, ident, snapshot_identity=value)


def test_snapshot_identity_is_the_written_snapshot_and_leaves_the_hashes_unchanged(snapshot, full_root):
    eff, ident = snapshot()
    written = json.loads((eff / "identity.json").read_text())
    assert cfg_identity.snapshot_digest(written) == cfg_identity.snapshot_digest(ident)
    assert "snapshot_sha256" not in written            # not stored beside the data it protects
    rebuilt = cfg_identity.build(written["shared"], written["host"], written["motion_relevant"])
    for k in ("configuration_sha256", "shared_sha256", "host_sha256", "motion_relevant_sha256"):
        assert rebuilt[k] == written[k]


def _consistent(eff: Path, doc: dict) -> str:
    """Write a modified snapshot and return ITS digest, as if the launch had resolved it: the checks of
    the status itself must then refuse it (defence beyond the digest)."""
    _write(eff, doc)
    return cfg_identity.snapshot_digest(doc)


@pytest.mark.parametrize("mutation, why", [
    (lambda s: s.update(firmware_identity="PROVIDED"), "disagree"),
    (lambda s: s.update(firmware_identity_record={"motor_nano": None, "sensor_nano": None}), "disagree"),
    (lambda s: s.update(firmware_identity="PROVIDED", firmware_identity_record={"motor_nano": None}), "malformed"),
    (lambda s: s.update(firmware_identity="PROVIDED", firmware_identity_record={
        "motor_nano": {"source_commit": "not hex", "build": "b"}, "sensor_nano": None}), "malformed"),
    (lambda s: s.update(firmware_identity="PROVIDED", firmware_identity_record={
        "motor_nano": {"source_commit": "abc1234", "build": ""}, "sensor_nano": None}), "malformed"),
    (lambda s: s.pop("firmware_identity_record"), "missing or malformed"),
    (lambda s: s["qualification"].update(record_status="RECORD_PROBABLY_FINE"), "unknown record status"),
    (lambda s: s["qualification"].update(manual_authorized=True), "without a valid record"),
    (lambda s: s["qualification"].update(authorized_activities=["CB-2"], activities=[{"activity": "CB-2", "in_force": True}], record_status="RECORD_INVALID"),
     "without a valid record"),
    (lambda s: s["qualification"].update(mission_scope="RESTRICTED_OPERATIONAL"), "without a valid record"),
    (lambda s: s["qualification"].update(manual_authorized="yes"), "not booleans"),
    (lambda s: s.pop("qualification"), "missing"),
])
def test_inconsistent_firmware_or_qualification_status_is_refused(snapshot, mutation, why):
    eff, ident = snapshot()
    doc = json.loads((eff / "identity.json").read_text())
    mutation(doc["status"])
    with pytest.raises(IdentityError, match=why):
        run(eff, ident, data_source="PHYSICAL", snapshot_identity=_consistent(eff, doc))


@pytest.mark.parametrize("mutation, why", [
    (lambda q: q.update(qualification_stage="v9"), "unknown qualification stage"),
    (lambda q: q.update(mission_scope="NOT_PERMITTED"), "disagrees with stage"),
    (lambda q: q.update(record_version=-1), "record version"),
    (lambda q: q["modes"]["manual"].update(qualified=False), "disagrees with its mode"),
    (lambda q: q.update(supersession="SUPERSESSION_VIOLATED"), "without the owner's acceptance"),
    (lambda q: q.update(acceptance_decision=None), "without the owner's acceptance"),
    (lambda q: q.update(hardware_match="FINE"), "supersession or hardware"),
    (lambda q: q["activities"][0].update(in_force=False), "commissioning entries"),
])
def test_valid_record_qualification_must_be_consistent(full_root, tmp_path, snapshot, mutation, why):
    eff, ident = _qualified_snapshot(full_root, tmp_path, snapshot)
    doc = json.loads((eff / "identity.json").read_text())
    mutation(doc["status"]["qualification"])
    with pytest.raises(IdentityError, match=why):
        run(eff, ident, data_source="PHYSICAL", snapshot_identity=_consistent(eff, doc))


def _qualified_snapshot(full_root, tmp_path, snapshot):
    """A fully consistent SYNTHETIC stage-v3 qualification (fixtures of test_registry_site_pqr)."""
    add_policy_owner(full_root)
    acc = accepted_file(tmp_path, QUALIFIED_ACCEPTED)
    msha = resolve_configuration(ResolverInputs(full_root, accepted=acc, now=NOW)).identity["motion_relevant_sha256"]
    rec = pqr_file(tmp_path / "qualified-pqr.yaml", pqr_doc(**qualified_changes(msha, sha256(acc))))
    eff, ident = snapshot(accepted=acc, pqr=rec, firmware_identity=FIRMWARE_RUNNING, hardware_identity=HARDWARE_RUNNING)
    q = ident["status"]["qualification"]
    assert q["manual_authorized"] and q["mission_authorized"], q["reasons"]
    return eff, ident


@pytest.mark.parametrize("data_source", ["MOCK", "SIMULATED", "REPLAY"])
def test_non_physical_identity_cannot_carry_physical_authorization(full_root, tmp_path, snapshot, data_source):
    eff, ident = _qualified_snapshot(full_root, tmp_path, snapshot)
    with pytest.raises(IdentityError, match="cannot carry physical operational authorization"):
        run(eff, ident, data_source=data_source)
    a = run(eff, ident, data_source="PHYSICAL")          # outside E2 a physical host may report it
    assert a["qualification"]["manual_authorized"] and a["qualification"] == ident["status"]["qualification"]


def test_physical_is_refused_under_the_non_physical_contract(snapshot):
    eff, ident = snapshot(firmware_identity=FIRMWARE_RUNNING)
    contract = {collector.NON_PHYSICAL_ENV: "1"}
    with pytest.raises(IdentityError, match="non-physical execution contract"):
        run(eff, ident, data_source="PHYSICAL", env=contract)
    a = run(eff, ident, data_source="MOCK", env=contract)
    assert a["execution_contract"] == "NON_PHYSICAL"
    assert a["elements"]["motor_nano_firmware"]["status"] == "NOT_ESTABLISHED"
    assert run(eff, ident, data_source="PHYSICAL")["elements"]["motor_nano_firmware"]["status"] == "ESTABLISHED"


# --------------------------------------------------- INC2-F02: build-stamp validation (regression)
@pytest.mark.parametrize("change, fragment", [
    (lambda s: s["repository_commit"].update(value="C" * 40), "40-character"),
    (lambda s: s["repository_commit"].update(value="c" * 39), "40-character"),
    (lambda s: s["repository_tag"].update(value="v 1"), "tag names"),
    (lambda s: s["source_tree_state"].update(value="dirty"), "source_tree_state"),
    (lambda s: s["repository_tag"].update(status="UNTAGGED", value=""), None),   # complete clone: valid
    (lambda s: (s.update(shallow=True), s["repository_tag"].update(status="UNTAGGED", value="")), "untagged"),
    (lambda s: s["repository_tag"].update(status="NOT_ESTABLISHED", value="v1"), "a value on"),
    (lambda s: s["repository_commit"].update(status="NOT_ESTABLISHED", value=""), "without an established commit"),
    (lambda s: s["source_tree_state"].update(status="PROBABLY"), "unknown status"),
    (lambda s: s.pop("stamped_at"), "stamped_at"),
    (lambda s: s.update(detached="yes"), "detached"),
    (lambda s: s.pop("source_tree_state"), "missing or malformed"),
    (lambda s: s.update(format="other"), "not a build stamp"),
])
def test_malformed_build_stamp_establishes_no_identity(snapshot, change, fragment):
    eff, ident = snapshot()
    st = stamp()
    change(st)
    e = run(eff, ident, stamp=st)["elements"]
    if fragment is None:
        assert not build_info.problems(st)
        assert e["repository_tag"]["status"] == "NOT_APPLICABLE"
        return
    assert any(fragment in p for p in build_info.problems(st)), build_info.problems(st)
    for k in ("repository_commit", "repository_tag", "source_tree_state"):
        assert e[k]["status"] == "NOT_ESTABLISHED" and e[k]["value"] == "" and "malformed" in e[k]["detail"]


def test_malformed_installed_stamp_is_reported(tmp_path):
    p = tmp_path / build_info.STAMP_FILE
    bad = stamp(commit="zz")
    p.write_text(json.dumps(bad))
    errors: list[str] = []
    assert build_info.load(p, errors) is None and errors
    assert build_info.load(tmp_path / "absent.json", errors := []) is None and errors == []


def test_every_captured_repository_state_is_a_well_formed_stamp(repo, tmp_path):
    states = [build_info.capture(repo / "pkg")]                                    # clean, untagged
    git(repo, "tag", "v-e1")
    states.append(build_info.capture(repo / "pkg"))                               # clean, tagged
    (repo / "pkg" / "new.txt").write_text("x")
    states.append(build_info.capture(repo / "pkg"))                               # modified
    git(repo, "checkout", "-q", "--detach")
    states.append(build_info.capture(repo / "pkg"))                               # detached
    states.append(build_info.capture(repo / "pkg", git="/nonexistent/git"))       # missing git
    states.append(build_info.capture(tmp_path / "nowhere"))                       # not a repository
    clone = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{repo}", str(clone)], check=True,
                   capture_output=True)
    states.append(build_info.capture(clone))                                       # shallow
    for s in states:
        assert build_info.problems(s) == [], (s, build_info.problems(s))
    assert [s["source_tree_state"]["value"] for s in states[:3]] == ["clean", "clean", "modified"]
