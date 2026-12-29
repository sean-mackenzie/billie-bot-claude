"""E1 tests: strict YAML, registry schema, site configuration, secrets exclusion and PQR status."""

from __future__ import annotations

import json
import re
import types
from pathlib import Path

import pytest
import yaml

from billiebot_common.config import calibration_layers as cl
from billiebot_common.config import pqr, strict_yaml
from billiebot_common.config.resolver import ResolutionError, ResolverInputs, resolve_configuration, write_outputs
from billiebot_common.config.schema import Schema
from billiebot_common.config.site import SCHEMA_PATH as SITE_SCHEMA, SiteError, check_change_classes, load_site

from conftest import (ELECTRICAL, FIRMWARE_RUNNING, HARDWARE_RUNNING, NOW, QUALIFIED_ACCEPTED, REGISTRY, acc_rec, accepted_file, add_policy_owner,
                      dump, ovr_rec, override_file, area, entry, pqr_doc, pqr_file, qualified_changes, unqualified_wheels, sha256, site_doc, site_file)

pytestmark = pytest.mark.usefixtures("recorded_resolutions")

PKG = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ 8 duplicate YAML keys etc.
def test_strict_yaml_rejects_duplicate_keys_aliases_and_merges():
    with pytest.raises(strict_yaml.StrictYamlError, match="duplicate key 'a' at lines 1 and 3"):
        strict_yaml.loads("a: 1\nb: 2\na: 3\n")
    with pytest.raises(strict_yaml.StrictYamlError, match="duplicate key 'x'"):
        strict_yaml.loads("top:\n  x: 1\n  x: 1\n")
    with pytest.raises(strict_yaml.StrictYamlError, match="aliases"):
        strict_yaml.loads("a: &v 1\nb: *v\n")
    assert strict_yaml.loads("a: {b: [1, 2]}\n") == {"a": {"b": [1, 2]}}


def test_duplicate_key_in_registry_fails(root):
    p = root / REGISTRY
    p.write_text(p.read_text() + "\nschema_version: 2\n")
    with pytest.raises(ResolutionError, match="duplicate key 'schema_version'"):
        resolve_configuration(ResolverInputs(root, now=NOW))


def test_duplicate_key_in_accepted_calibration_fails(root, tmp_path):
    p = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    p.write_text(p.read_text() + "entries: {}\n")
    with pytest.raises(ResolutionError, match="duplicate key 'entries'"):
        resolve_configuration(ResolverInputs(root, accepted=p, now=NOW))


# ------------------------------------------------------------------ registry schema, 7 duplicate owners
def test_real_registry_is_valid_and_complete(repo_root):
    reg = cl.load_registry(repo_root)
    assert cl.registry_errors(reg) == []
    for pid, spec in reg["parameters"].items():
        assert spec["change_class"] in ("RT", "RS", "RQ", "EA"), pid
        for k in ("kind", "unit", "required", "motion_relevant", "calibration_eligible", "override_eligible", "nominal"):
            assert k in spec, (pid, k)
        if spec["change_class"] == "EA" or spec["nominal"]["owner"] in cl.NO_OVERRIDE_OWNERS:
            assert spec["override_eligible"] is False, pid
    cal = set(cl.calibration_parameters(reg))
    assert {"drive.wheel_radius", "drive.wheel_separation", "drive.encoder_counts_per_wheel_rev", "drive.motor_signs",
            "drive.encoder_signs", "power.battery_divider_ratio", "power.adc_reference_voltage", "frames.imu_link.rpy",
            "frames.thermal_link.rpy", "frames.oakd_link.rpy"} <= cal


@pytest.mark.parametrize("mutate, fragment", [
    (lambda r: r["parameters"]["drive.wheel_separation"]["nominal"].update(key="drive_geometry.wheel_radius.value"),
     "two owners"),
    (lambda r: r["parameters"]["drive.wheel_radius"].update(colour="red"), "unknown registry fields"),
    (lambda r: r["parameters"]["safety.lease_validity"].update(override_eligible=True), "never be override-eligible"),
    (lambda r: r["parameters"]["drive.motor_signs"].update(override_eligible=True), "never be override-eligible"),
    (lambda r: r["parameters"]["drive.wheel_radius"].update(change_class="XX"), "change_class"),
    (lambda r: r["parameters"]["drive.wheel_radius"]["nominal"].update(owner="nobody"), "not declared"),
    (lambda r: r["parameters"]["drive.wheel_radius"]["ros_parameters"].append({"node": "motor_nano_driver", "name": "wheel_separation"}),
     "already set from"),
    (lambda r: r["parameters"]["mission.duration_budget"].pop("range"), "tracked bounds"),
])
def test_registry_rejects_structural_errors(repo_root, mutate, fragment):
    reg = cl.load_registry(repo_root)
    mutate(reg)
    assert any(fragment in e for e in cl.registry_errors(reg))


def test_the_sw_register_is_not_read_at_runtime():
    """V2-CFG-002: no code reads the design document or a register derived from it."""
    for py in (PKG / "billiebot_common").rglob("*.py"):
        text = py.read_text()
        assert "SYSTEM_SOFTWARE_DESIGN" not in text and "docs/design" not in text, py


def test_geometry_calibration_slots_are_null(repo_root):
    geom = yaml.safe_load((repo_root / cl.GEOMETRY_REL).read_text())
    for pid, key in cl.IN_FILE_CALIBRATION_SLOTS.items():
        try:
            assert cl.get_path(geom, key) is None, key
        except KeyError:
            pass
    assert cl.check_ownership(repo_root, cl.load_registry(repo_root)) == []


# ------------------------------------------------------------------ 18 site validation
def test_valid_site_is_loaded(full_root, tmp_path):
    res = resolve_configuration(ResolverInputs(full_root, site=site_file(tmp_path, site_doc(full_root)), host_role="pi", now=NOW))
    st = res.identity["shared"]["site"]
    assert st["status"] == "ESTABLISHED" and st["site_id"] == "test_site" and "test_map" in st["maps"]
    assert res.effective["mission.duration_budget"]["value"] == 1800.0
    assert res.effective["mission.duration_budget"]["source"]["file"] == "site configuration"
    assert res.identity["host"]["site_host"] == {"console_enabled": True}
    assert res.identity["status"]["site"] == {"secrets": "ABSENT", "qualified_for_missions": True}
    assert res.identity["status"]["constraints"]["budget.patrol_observation_budget_within_duration"]["status"] == "SATISFIED"


@pytest.mark.parametrize("changes, fragment", [
    ({"network__multicast": True}, "multicast must be false"),
    ({"network__dds_peers": [{"host": "jetson", "address": "192.0.2.300"}]}, "IPv4"),
    ({"console__port": 80}, "below the minimum"),
    ({"time_zone": "Mars/Olympus"}, "IANA"),
    ({"routes__loop__map_id": "other_map"}, "not a declared map identity"),
    ({"routes__loop__extra": 1}, "unknown key 'extra'"),
    ({"degraded_monitoring": {}}, "no policy for map 'test_map'"),
    ({"degraded_monitoring__test_map__policy": "IGNORE"}, "is not one of"),
    ({"mission_budgets__duration_budget": {"value": 30, "unit": "s"}}, "outside the tracked bounds"),
    ({"mission_budgets__duration_budget": {"value": 30, "unit": "min"}}, "unit 'min' is wrong"),
    ({"mission_budgets__navigation_leg_budget": {"value": float("nan"), "unit": "s"}}, "finite"),
    ({"mission_budgets__wheel_radius": {"value": 0.03, "unit": "m"}}, "unknown key 'wheel_radius'"),
    ({"mission_budgets__duration_budget": None}, "missing required key 'duration_budget'"),
    ({"maps__test_map__yaml_sha256": "0" * 64}, "map identity mismatch"),
    ({"maps__test_map__yaml": "../outside.yaml"}, "not found under the configuration root"),
    ({"routes__loop__waypoints": []}, "at least 1"),
    ({"secrets__file": "secrets.txt"}, "does not match"),
])
def test_site_errors(full_root, tmp_path, changes, fragment):
    doc = site_doc(full_root, **changes)
    with pytest.raises(ResolutionError) as exc:
        resolve_configuration(ResolverInputs(full_root, site=site_file(tmp_path, doc), now=NOW))
    assert fragment in "\n".join(exc.value.errors)


def test_budget_relation_violation(full_root, tmp_path):
    doc = site_doc(full_root, mission_budgets__search_observation_budget={"value": 1200, "unit": "s"},
                   mission_budgets__duration_budget={"value": 600, "unit": "s"})
    with pytest.raises(ResolutionError, match="search_observation_budget_within_duration"):
        resolve_configuration(ResolverInputs(full_root, site=site_file(tmp_path, doc), now=NOW))


def test_site_placeholders_are_not_qualified(full_root, tmp_path):
    doc = site_doc(full_root, routes__loop__placeholder=True)
    res = resolve_configuration(ResolverInputs(full_root, site=site_file(tmp_path, doc), now=NOW))
    assert res.identity["status"]["site"]["qualified_for_missions"] is False
    assert res.identity["shared"]["site"]["placeholders"] == ["routes.loop"]


def test_site_example_validates_but_cannot_be_used(repo_root):
    path = PKG / "examples" / "site.example.yaml"
    assert Schema.load(SITE_SCHEMA).validate(strict_yaml.load(path)) == []
    with pytest.raises(SiteError, match="illustrative"):
        load_site(path, repo_root, cl.load_registry(repo_root), "pi")


# ------------------------------------------------------------------ 19 change classes
def test_site_change_classes():
    schema = Schema.load(SITE_SCHEMA)
    assert check_change_classes(schema) == []
    classes = schema.doc["change_classes"]
    assert classes["mission_budgets"] == "RQ" and classes["time_zone"] == "RT"
    assert "EA" not in classes.values()
    schema.doc["change_classes"]["routes"] = "EA"
    assert any("routes" in e for e in check_change_classes(schema))


def test_identity_differs_between_hosts_only_in_host_part(full_root, tmp_path):
    site = site_file(tmp_path, site_doc(full_root))
    pi = resolve_configuration(ResolverInputs(full_root, site=site, host_role="pi", now=NOW)).identity
    jet = resolve_configuration(ResolverInputs(full_root, site=site, host_role="jetson", now=NOW)).identity
    assert pi["shared_sha256"] == jet["shared_sha256"] and pi["host_sha256"] != jet["host_sha256"]


# ------------------------------------------------------------------ 20 secrets exclusion
SECRET = "Sup3r-Secret-Passphrase-Do-Not-Leak"


def test_secrets_never_reach_outputs_logs_or_identity(full_root, tmp_path, capsys):
    site = site_file(tmp_path, site_doc(full_root))
    (site.parent / "test_site.secrets.yaml").write_text(f"console_passphrase: {SECRET}\n")
    res = resolve_configuration(ResolverInputs(full_root, site=site, now=NOW))
    assert res.identity["status"]["site"]["secrets"] == "PRESENT"
    out = write_outputs(res, tmp_path / "rt")
    for f in out.rglob("*"):
        if f.is_file():
            assert SECRET not in f.read_text(), f
    import hashlib
    for h in (hashlib.sha256(SECRET.encode()).hexdigest(), hashlib.sha256(f"console_passphrase: {SECRET}\n".encode()).hexdigest()):
        assert h not in json.dumps(res.identity)
    assert SECRET not in json.dumps(res.identity) + "".join(res.warnings) + capsys.readouterr().out


@pytest.mark.parametrize("content, fragment", [
    (f"console_passphrase: {SECRET}\ntoken: {SECRET}\n", "unknown key 'token'"),
    ("other: 1\n", "missing key 'console_passphrase'"),
    ("console_passphrase: ''\n", "non-empty"),
    (f"console_passphrase: [{SECRET}\n", "not valid YAML"),
])
def test_invalid_secrets_file_errors_never_quote_values(full_root, tmp_path, content, fragment):
    site = site_file(tmp_path, site_doc(full_root))
    (site.parent / "test_site.secrets.yaml").write_text(content)
    with pytest.raises(ResolutionError) as exc:
        resolve_configuration(ResolverInputs(full_root, site=site, now=NOW))
    assert fragment in str(exc.value)
    assert SECRET not in str(exc.value)


def test_secret_files_are_ignored_by_git(repo_root):
    patterns = (repo_root / ".gitignore").read_text().splitlines()
    assert "*.secrets.yaml" in patterns and "*.calibration-override.yaml" in patterns
    example = (PKG / "examples" / "site.secrets.example.yaml").read_text()
    assert re.search(r"console_passphrase: \"<set locally; never committed>\"", example)
    assert not (PKG / "examples" / "site.secrets.example.yaml").name.endswith(".secrets.yaml"), "the template stays tracked"


# ------------------------------------------------------------------ 23 PQR status (INC1-F01)
def _pqr(tmp_path, doc, name="pqr.yaml") -> Path:
    return pqr_file(tmp_path / name, doc)


def _q(root, **kw) -> dict:
    kw.setdefault("now", NOW)
    kw.setdefault("hardware_identity", HARDWARE_RUNNING)
    return resolve_configuration(ResolverInputs(root, **kw)).identity["status"]["qualification"]


@pytest.fixture
def qualified(full_root, tmp_path):
    """A fully consistent SYNTHETIC qualification: accepted calibration of the battery path and signs,
    synthetic battery policy parameters, and a record that states every prerequisite with evidence."""
    add_policy_owner(full_root)
    acc = accepted_file(tmp_path, QUALIFIED_ACCEPTED)
    msha = resolve_configuration(ResolverInputs(full_root, accepted=acc, now=NOW)).identity["motion_relevant_sha256"]

    def doc(**changes):
        return pqr_doc(**qualified_changes(msha, sha256(acc), **changes))

    def q(record=None, **kw):
        kw.setdefault("accepted", acc)
        kw.setdefault("firmware_identity", FIRMWARE_RUNNING)
        return _q(full_root, pqr=_pqr(tmp_path, record if record is not None else doc()), **kw)
    return types.SimpleNamespace(root=full_root, accepted=acc, motion_sha=msha, doc=doc, q=q)


def test_pqr_not_established_by_default(full_root):
    q = _q(full_root)
    assert q["record_status"] == pqr.RECORD_NOT_ESTABLISHED
    assert not q["manual_authorized"] and not q["mission_authorized"]
    assert q["modes"]["manual"] == {"declared": None, "qualified": False, "unmet": ["record"]}


def test_named_but_missing_pqr_is_not_established_and_resolution_succeeds(full_root, tmp_path):
    q = _q(full_root, pqr=tmp_path / "absent.yaml")
    assert q["record_status"] == pqr.RECORD_NOT_ESTABLISHED and not q["manual_authorized"]


@pytest.mark.parametrize("changes, fragment", [
    ({"identity__record_version": 0}, "version 0 authorizes no operational mode"),
    ({"illustrative": True}, "illustrative"),
    ({"authorized_modes__manual": "yes"}, "expected true or false"),
    ({"identity__supersedes": 5}, "supersedes"),
    ({"extra": 1}, "unknown key 'extra'"),
    # internally inconsistent: a claim without the basis it needs
    ({"motor_direction_encoder_sign__evidence": None}, "needs the VO-06 evidence"),
    ({"motor_direction_encoder_sign__harness_identity": None}, "needs the harness identity"),
    ({"startup_reset_behaviour": {"established": True, "evidence": None}}, "established without an evidence"),
    ({"electrical_safety_prerequisites__independent_stop": {"satisfied": True, "evidence": None}}, "independent_stop: satisfied without"),
    ({"power_system_qualification__evidence": None}, "accepted without an evidence"),
    ({"authorized_commissioning_activities": [entry(), entry()]}, "listed twice"),
    ({"environmental_restrictions": area(billie_free_in_area=True)}, "Billie"),
])
def test_invalid_or_inconsistent_pqr_is_reported_not_raised(full_root, tmp_path, changes, fragment):
    q = _q(full_root, pqr=_pqr(tmp_path, pqr_doc(**changes)), firmware_identity=FIRMWARE_RUNNING)
    assert q["record_status"] == pqr.RECORD_INVALID and not q["manual_authorized"] and not q["mission_authorized"]
    assert q["authorized_activities"] == [], "an invalid record authorizes nothing, commissioning included"
    assert any(fragment in r for r in q["reasons"]), q["reasons"]


def test_malformed_pqr_yaml_is_invalid(full_root, tmp_path):
    bad = tmp_path / "pqr.yaml"
    bad.write_text("identity: [unclosed\n")
    assert _q(full_root, pqr=bad)["record_status"] == pqr.RECORD_INVALID


def test_incomplete_record_declaring_manual_is_not_qualified(full_root, tmp_path):
    """Regression of INC1-F01: the default synthetic record declares MANUAL, matches firmware and
    configuration, but names no accepted calibration, has unestablished start-up behaviour,
    unsatisfied electrical prerequisites, unaccepted policy thresholds and no envelope. The previous
    evaluator reported manual_authorized for it."""
    msha = resolve_configuration(ResolverInputs(full_root, now=NOW)).identity["motion_relevant_sha256"]
    q = _q(full_root, pqr=_pqr(tmp_path, pqr_doc(configuration_identity__motion_relevant_sha256=msha)),
           firmware_identity=FIRMWARE_RUNNING)
    assert (q["record_status"], q["firmware_match"], q["configuration_match"]) == (
        pqr.RECORD_VALID, pqr.MATCH_MATCHED, pqr.MATCH_MATCHED), q["reasons"]
    assert not q["manual_authorized"], "an incomplete record must not be reported as qualifying MANUAL"
    assert q["declared_modes"] == {"manual": True, "mission": False} and not q["modes"]["manual"]["qualified"]
    unmet = set(q["modes"]["manual"]["unmet"])
    assert {"accepted_calibration_record", "startup_reset_behaviour", "electrical.isolation_method",
            "electrical.defined_startup_states", "electrical.independent_stop", "power.policy_thresholds",
            "power.battery_calibration", "motor_direction_encoder_sign", "qualified_operating_envelope"} <= unmet
    assert q["prerequisites"]["firmware_applicability"]["status"] == pqr.SATISFIED
    assert "record-level" in q["scope"] and q["authorized_activities"] == ["CB-2"]


def test_fully_consistent_synthetic_record_is_qualified(qualified):
    q = qualified.q()
    assert q["record_status"] == pqr.RECORD_VALID
    assert all(p["status"] == pqr.SATISFIED for p in q["prerequisites"].values()), q["prerequisites"]
    assert q["manual_authorized"] and q["mission_authorized"]
    assert q["modes"]["manual"] == {"declared": True, "qualified": True, "unmet": []}
    assert (q["qualification_stage"], q["record_version"]) == ("v3", 5)
    assert q["mission_scope"] == pqr.MISSION_RESTRICTED_OPERATIONAL
    assert q["accepted_calibration_match"] == pqr.MATCH_MATCHED
    assert any("unrestricted autonomous operation is not qualified" in r for r in q["restrictions"])
    assert q["reasons"] == []


def test_policy_thresholds_are_not_established_without_their_parameters(full_root, tmp_path):
    """The committed policy file states no threshold: the policy is unresolved and blocks every operational mode, even if
    the record states acceptance."""
    acc = accepted_file(tmp_path, QUALIFIED_ACCEPTED)
    msha = resolve_configuration(ResolverInputs(full_root, accepted=acc, now=NOW)).identity["motion_relevant_sha256"]
    doc = pqr_doc(**qualified_changes(msha, sha256(acc)))
    q = _q(full_root, pqr=_pqr(tmp_path, doc), accepted=acc, firmware_identity=FIRMWARE_RUNNING)
    assert q["prerequisites"]["power.policy_thresholds"]["status"] == pqr.NOT_ESTABLISHED
    assert not q["manual_authorized"] and not q["mission_authorized"]
    assert q["modes"]["manual"]["unmet"] == ["power.policy_thresholds"]


@pytest.mark.parametrize("label, changes, prerequisite, status", [
    ("calibration identity missing", {"calibration_status__accepted_calibration_sha256": None},
     "accepted_calibration_record", pqr.NOT_ESTABLISHED),
    ("calibration identity mismatched", {"calibration_status__accepted_calibration_sha256": "e" * 64},
     "accepted_calibration_record", pqr.MISMATCHED),
    ("start-up and reset not established", {"startup_reset_behaviour": {"established": False, "evidence": None}},
     "startup_reset_behaviour", pqr.NOT_SATISFIED),
    ("isolation not satisfied", {"electrical_safety_prerequisites__isolation_method": {"satisfied": False, "evidence": None}},
     "electrical.isolation_method", pqr.NOT_SATISFIED),
    ("start-up states not satisfied",
     {"electrical_safety_prerequisites__defined_startup_states": {"satisfied": False, "evidence": None}},
     "electrical.defined_startup_states", pqr.NOT_SATISFIED),
    ("independent stop not satisfied",
     {"electrical_safety_prerequisites__independent_stop": {"satisfied": False, "evidence": None}},
     "electrical.independent_stop", pqr.NOT_SATISFIED),
    ("policy thresholds not accepted", {"power_system_qualification__policy_thresholds_accepted": False},
     "power.policy_thresholds", pqr.NOT_SATISFIED),
    ("battery calibration not accepted", {"power_system_qualification__battery_calibration_accepted": False},
     "power.battery_calibration", pqr.NOT_SATISFIED),
    ("signs not qualified", {"motor_direction_encoder_sign__left__qualified": False},
     "motor_direction_encoder_sign", pqr.NOT_SATISFIED),
    ("envelope missing", {"qualified_operating_envelope": {"speed": None, "acceleration": None}},
     "qualified_operating_envelope", pqr.NOT_ESTABLISHED),
    ("envelope zero", {"qualified_operating_envelope__speed": {"linear": {"value": 0.0, "unit": "m/s"},
                                                                "angular": {"value": 0.6, "unit": "rad/s"}}},
     "qualified_operating_envelope", pqr.NOT_SATISFIED),
    ("configuration identity missing", {"configuration_identity__motion_relevant_sha256": None},
     "configuration_identity", pqr.NOT_ESTABLISHED),
    ("configuration identity mismatched", {"configuration_identity__motion_relevant_sha256": "f" * 64},
     "configuration_identity", pqr.MISMATCHED),
    ("record names no firmware", {"firmware_applicability__sensor_nano": None},
     "firmware_applicability", pqr.MISMATCHED),
])
def test_each_unsatisfied_prerequisite_fails_closed(qualified, label, changes, prerequisite, status):
    q = qualified.q(qualified.doc(**changes))
    assert q["record_status"] == pqr.RECORD_VALID, label
    assert q["prerequisites"][prerequisite]["status"] == status, (label, q["prerequisites"][prerequisite])
    assert not q["manual_authorized"] and not q["mission_authorized"], label
    for mode in ("manual", "mission"):
        assert prerequisite in q["modes"][mode]["unmet"], (label, mode)
    assert any(r.startswith(prerequisite) for r in q["reasons"]), (label, q["reasons"])


def test_firmware_identity_not_established_or_mismatched(qualified):
    q = qualified.q(firmware_identity=None)
    assert q["firmware_match"] == pqr.MATCH_NOT_ESTABLISHED and not q["manual_authorized"]
    partial = {**FIRMWARE_RUNNING, "sensor_nano": None}
    q = qualified.q(firmware_identity=partial)
    assert q["firmware_match"] == pqr.MATCH_NOT_ESTABLISHED and not q["manual_authorized"]
    other = {**FIRMWARE_RUNNING, "motor_nano": {"source_commit": "0000000", "build": "x"}}
    q = qualified.q(firmware_identity=other)
    assert q["firmware_match"] == pqr.MATCH_MISMATCHED and not q["manual_authorized"]


def test_declared_calibration_never_substitutes_for_the_record(qualified, tmp_path):
    """The record states battery calibration and sign qualification, and names the accepted record,
    but the accepted record in effect lacks those entries: no qualification."""
    partial = accepted_file(tmp_path / "partial", {"drive.wheel_separation": acc_rec(0.31)})
    msha = resolve_configuration(ResolverInputs(qualified.root, accepted=partial, now=NOW)).identity["motion_relevant_sha256"]
    doc = pqr_doc(**qualified_changes(msha, sha256(partial)))
    q = qualified.q(doc, accepted=partial)
    assert q["accepted_calibration_match"] == pqr.MATCH_MATCHED
    assert q["prerequisites"]["power.battery_calibration"]["status"] == pqr.NOT_SATISFIED
    assert q["prerequisites"]["motor_direction_encoder_sign"]["status"] == pqr.NOT_SATISFIED
    assert not q["manual_authorized"]
    # no accepted calibration at all, although the record names one
    q = _q(qualified.root, pqr=_pqr(tmp_path, qualified.doc()), firmware_identity=FIRMWARE_RUNNING)
    assert q["prerequisites"]["accepted_calibration_record"]["status"] == pqr.NOT_SATISFIED
    assert not q["manual_authorized"]


def test_mode_specific_qualification(qualified):
    q = qualified.q(qualified.doc(authorized_modes={"manual": True, "mission": False}))
    assert q["manual_authorized"] and not q["mission_authorized"]
    assert q["modes"]["mission"]["unmet"] == ["declared_mode"]
    q = qualified.q(qualified.doc(environmental_restrictions=area(surfaces=["STAND", "FLOOR"], rooms=["a"])))
    assert q["manual_authorized"] and not q["mission_authorized"]
    assert q["modes"]["mission"]["unmet"] == ["environment.mission_area"]
    assert q["prerequisites"]["environment.mission_area"]["applies_to"] == ["mission"]


def test_unrestricted_autonomy_is_never_qualified(qualified):
    """independent_stop covers the restricted, supervised envelope (ICP OD-03); no record field
    qualifies unrestricted autonomous operation, and the restriction is always reported."""
    for q in (qualified.q(), _q(qualified.root)):
        assert any("unrestricted autonomous operation is not qualified" in r for r in q["restrictions"])


def test_version_zero_authorizes_commissioning_without_circular_prerequisites(full_root, tmp_path):
    """A version-0 record (no mode, nothing qualified, no firmware or configuration identity yet)
    is valid and lists its commissioning activities; they do not require the qualification they
    establish (SW §23.9, §23.10; V2-SAF-023)."""
    doc = pqr_doc(identity={"record_version": 0, "date": "2027-01-08T00:00:00Z", "accepted_by": "test",
                            "supersedes": None, "change_summary": "synthetic v0"},
                  qualification_stage="v0",
                  firmware_applicability={"motor_nano": None, "sensor_nano": None, "match_basis": "deployment_record"},
                  hardware_applicability={"harness_identity": None, "dd01_identity": None},
                  motor_direction_encoder_sign=unqualified_wheels(),
                  power_system_qualification={"battery_calibration_accepted": False, "policy_thresholds_accepted": False,
                                              "evidence": None},
                  authorized_modes={"manual": False, "mission": False},
                  authorized_commissioning_activities=[entry(), entry("CB-3", [], devices=["sensor_nano"])])
    q = _q(full_root, pqr=_pqr(tmp_path, doc))
    assert q["record_status"] == pqr.RECORD_VALID and q["record_version"] == 0
    assert q["authorized_activities"] == ["CB-2", "CB-3"]
    assert [a["in_force"] for a in q["activities"]] == [True, True]
    assert not q["manual_authorized"] and not q["mission_authorized"]
    assert q["modes"]["manual"]["unmet"][:2] == ["record_version", "declared_mode"]
    assert not any(r.split(":")[0] in q["prerequisites"] for r in q["reasons"]), \
        "no mode is declared, so no operational prerequisite is raised as a reason"


# ------------------------------------------------------------------ PQR qualification stages (INC1B-F01)
# ICP §17.2: v0 commissioning only, v1 MANUAL only, v2 MISSION for integrated verification only,
# v3 MISSION restricted operational. The stage is its own field, not the record version.
def _ident(version, supersedes):
    return {"record_version": version, "date": "2027-01-08T00:00:00Z", "accepted_by": "test",
            "supersedes": supersedes, "change_summary": "synthetic"}


def test_stage_v0_lists_commissioning_entries_but_qualifies_no_mode(qualified):
    """Every prerequisite stated, at a later record version: a v0 record still qualifies neither mode,
    and its commissioning entries are listed without circular prerequisites (V2-SAF-023)."""
    q = qualified.q(qualified.doc(qualification_stage="v0", identity=_ident(3, 2),
                                  authorized_modes={"manual": False, "mission": False},
                                  authorized_commissioning_activities=[entry("CB-4", []), entry("CB-9", [], devices=["rgbd"])]))
    assert (q["record_status"], q["qualification_stage"], q["record_version"]) == (pqr.RECORD_VALID, "v0", 3)
    assert q["authorized_activities"] == ["CB-4", "CB-9"]
    assert not q["manual_authorized"] and not q["mission_authorized"]
    assert q["mission_scope"] == pqr.MISSION_NOT_PERMITTED
    for m in ("manual", "mission"):
        assert q["modes"][m]["unmet"] == ["declared_mode", "qualification_stage"], q["modes"][m]
    assert all(p["status"] == pqr.SATISFIED for p in q["prerequisites"].values()), "the stage alone withholds the modes"


def test_stage_v1_qualifies_manual_only(qualified):
    q = qualified.q(qualified.doc(qualification_stage="v1", authorized_modes={"manual": True, "mission": False}))
    assert q["record_status"] == pqr.RECORD_VALID and q["qualification_stage"] == "v1"
    assert q["manual_authorized"] and not q["mission_authorized"]
    assert q["modes"]["manual"] == {"declared": True, "qualified": True, "unmet": []}
    assert q["modes"]["mission"]["unmet"] == ["declared_mode", "qualification_stage"]
    assert q["mission_scope"] == pqr.MISSION_NOT_PERMITTED
    # the v1 prerequisites still apply
    q = qualified.q(qualified.doc(qualification_stage="v1", authorized_modes={"manual": True, "mission": False},
                                  electrical_safety_prerequisites__independent_stop={"satisfied": False, "evidence": None}))
    assert not q["manual_authorized"] and "electrical.independent_stop" in q["modes"]["manual"]["unmet"]


def test_manual_only_record_declaring_mission_is_invalid(qualified):
    """Regression of INC1B-F01: a record at the manual-only stage that declares MISSION, with every
    prerequisite stated and a mission map, must not establish mission qualification."""
    q = qualified.q(qualified.doc(qualification_stage="v1"))
    assert q["record_status"] == pqr.RECORD_INVALID
    assert not q["mission_authorized"] and not q["manual_authorized"], "an inconsistent record fails closed"
    assert q["authorized_activities"] == []
    assert any("stage v1 does not permit MISSION" in r for r in q["reasons"]), q["reasons"]


@pytest.mark.parametrize("version, supersedes", [(1, 0), (2, 1), (7, 6), (40, 39)])
def test_new_record_version_does_not_advance_the_stage(qualified, version, supersedes):
    """A new version of a manual-only record stays manual-only, whatever its number."""
    q = qualified.q(qualified.doc(qualification_stage="v1", identity=_ident(version, supersedes),
                                  authorized_modes={"manual": True, "mission": False}))
    assert (q["record_version"], q["qualification_stage"]) == (version, "v1")
    assert q["manual_authorized"] and not q["mission_authorized"]
    q = qualified.q(qualified.doc(qualification_stage="v1", identity=_ident(version, supersedes)))
    assert q["record_status"] == pqr.RECORD_INVALID and not q["mission_authorized"]


def test_integrated_verification_and_restricted_operational_mission_stay_distinct(qualified):
    v2, v3 = qualified.q(qualified.doc(qualification_stage="v2")), qualified.q(qualified.doc(qualification_stage="v3"))
    assert v2["mission_authorized"] and v3["mission_authorized"] and v2["manual_authorized"] and v3["manual_authorized"]
    assert v2["mission_scope"] == pqr.MISSION_INTEGRATED_VERIFICATION == "INTEGRATED_VERIFICATION_ONLY"
    assert v3["mission_scope"] == pqr.MISSION_RESTRICTED_OPERATIONAL == "RESTRICTED_OPERATIONAL"
    assert any("integrated verification only" in r and "not restricted operational" in r for r in v2["restrictions"])
    assert not any("restricted operational for MV-01" in r for r in v2["restrictions"])
    assert any("restricted operational for MV-01" in r for r in v3["restrictions"])
    for q in (v2, v3):
        assert any("unrestricted autonomous operation is not qualified" in r for r in q["restrictions"])


@pytest.mark.parametrize("stage", ["v2", "v3"])
@pytest.mark.parametrize("label, changes, prerequisite", [
    ("no mission map", {"environmental_restrictions": area(surfaces=["STAND", "FLOOR"], rooms=["a"], route_ids=["loop"], floor_types=["hard"])}, "environment.mission_area"),
    ("independent stop", {"electrical_safety_prerequisites__independent_stop": {"satisfied": False, "evidence": None}},
     "electrical.independent_stop"),
    ("configuration identity", {"configuration_identity__motion_relevant_sha256": "f" * 64}, "configuration_identity"),
    ("policy thresholds", {"power_system_qualification__policy_thresholds_accepted": False}, "power.policy_thresholds"),
])
def test_mission_stages_keep_every_prerequisite(qualified, stage, label, changes, prerequisite):
    q = qualified.q(qualified.doc(qualification_stage=stage, **changes))
    assert q["record_status"] == pqr.RECORD_VALID, label
    assert not q["mission_authorized"] and prerequisite in q["modes"]["mission"]["unmet"], (label, q["modes"]["mission"])
    assert q["mission_scope"] == pqr.MISSION_SCOPE[stage], "the scope states what the stage permits, not that it is met"


def test_restricted_operational_stage_reports_its_environmental_restrictions(qualified):
    q = qualified.q(qualified.doc(environmental_restrictions=area(surfaces=["STAND", "FLOOR"], rooms=["room-a"], map_ids=["test_map"],
                                                                        route_ids=["loop"], floor_types=["hard"])))
    assert q["qualification_stage"] == "v3" and q["mission_authorized"]
    assert "maps: ['test_map']" in q["restrictions"] and "floor types: ['hard']" in q["restrictions"]
    assert "Billie may not be free in the operating area (R-7)" in q["restrictions"]


@pytest.mark.parametrize("changes, fragment", [
    ({"qualification_stage": "v4"}, "is not one of"),
    ({"qualification_stage": "V1"}, "is not one of"),
    ({"qualification_stage": 1}, "qualification_stage"),
    ({"qualification_stage": None}, "qualification_stage"),
    ({"qualification_stage": "v0"}, "stage v0 does not permit MANUAL"),
    ({"qualification_stage": "v0", "authorized_modes": {"manual": False, "mission": True}}, "stage v0 does not permit MISSION"),
    ({"qualification_stage": "v1", "authorized_modes": {"manual": True, "mission": True}}, "stage v1 does not permit MISSION"),
    ({"identity": _ident(0, None), "authorized_modes": {"manual": False, "mission": False}},
     "must be qualification stage v0"),
    ({"identity": _ident(0, None), "qualification_stage": "v3", "authorized_modes": {"manual": False, "mission": False}},
     "must be qualification stage v0"),
])
def test_invalid_or_inconsistent_stage_fails_closed(full_root, tmp_path, changes, fragment):
    q = _q(full_root, pqr=_pqr(tmp_path, pqr_doc(**changes)), firmware_identity=FIRMWARE_RUNNING)
    assert q["record_status"] == pqr.RECORD_INVALID, q["reasons"]
    assert not q["manual_authorized"] and not q["mission_authorized"] and q["authorized_activities"] == []
    assert any(fragment in r for r in q["reasons"]), q["reasons"]


def test_missing_stage_fails_closed(full_root, tmp_path):
    doc = pqr_doc()
    del doc["qualification_stage"]
    q = _q(full_root, pqr=_pqr(tmp_path, doc), firmware_identity=FIRMWARE_RUNNING)
    assert q["record_status"] == pqr.RECORD_INVALID and not q["manual_authorized"]
    assert any("missing required key 'qualification_stage'" in r for r in q["reasons"]), q["reasons"]


def test_permitted_override_keeps_association_unpermitted_breaks_it(qualified, tmp_path):
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035)})
    q = qualified.q(override=ovr)
    assert q["configuration_match"] == pqr.MATCH_MISMATCHED and not q["manual_authorized"]
    q = qualified.q(qualified.doc(calibration_status__override_permitted={"drive.wheel_radius": True}), override=ovr)
    assert q["configuration_match"] == pqr.MATCH_MATCHED and q["manual_authorized"]
    acc2 = accepted_file(tmp_path / "other", {**QUALIFIED_ACCEPTED, "drive.wheel_separation": acc_rec(0.321)})
    q = qualified.q(qualified.doc(calibration_status__accepted_calibration_sha256=sha256(acc2)), accepted=acc2)
    assert q["configuration_match"] == pqr.MATCH_MISMATCHED and not q["manual_authorized"], \
        "a motion-relevant change that the record does not name breaks the association"


def test_three_failure_classes_stay_distinct(full_root, tmp_path):
    """Resolution failure blocks start-up; missing calibration inhibits a function; a PQR problem
    only removes the record-level qualification, and monitoring-only start-up still resolves."""
    bad = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(-1.0)})
    with pytest.raises(ResolutionError):
        resolve_configuration(ResolverInputs(full_root, accepted=bad, now=NOW))
    mismatched = _pqr(tmp_path, pqr_doc(configuration_identity__motion_relevant_sha256="f" * 64))
    res = resolve_configuration(ResolverInputs(full_root, pqr=mismatched, firmware_identity=FIRMWARE_RUNNING, now=NOW))
    assert res.identity["status"]["qualification"]["configuration_match"] == pqr.MATCH_MISMATCHED
    assert not res.identity["status"]["calibration_gates"]["motion.operational"]["satisfied"]
    assert res.effective["drive.wheel_radius"]["value"] == 0.034


def test_no_accepted_calibration_or_pqr_is_created(repo_root):
    """INC-1 creates neither a real accepted-calibration file nor a PQR (IG-098, §23.9)."""
    assert not (repo_root / pqr.DEFAULT_REL).exists()
    assert not (repo_root / "hardware/calibration/accepted_calibration.yaml").exists()


# ------------------------------------------------------------------ acceptance and supersession (#91)
def _with_history(tmp_path, doc, change=None, root=None, **kw):
    """The evaluation of a record whose acceptance history was changed; change(rows) edits or returns the rows."""
    rec = pqr_file(tmp_path / "pqr.yaml", doc)
    beside = pqr.history_path(rec)
    if change is not None:
        h = yaml.safe_load(beside.read_text())
        h["records"] = change(h["records"]) or h["records"]
        dump(beside, h)
    return rec, beside


def _set(i, **kw):
    return lambda rows: rows[i].update(kw)


@pytest.mark.parametrize("label, change, state, fragment", [
    ("control", None, pqr.SUPERSESSION_CONSISTENT, ""),
    ("other content under an accepted version", _set(-1, record_sha256="1" * 64), pqr.SUPERSESSION_VIOLATED, "other content"),
    ("superseded", lambda r: [*r, {**r[-1], "record_version": 6, "supersedes": 5, "record_sha256": "2" * 64}], pqr.SUPERSESSION_VIOLATED, "superseded by 6"),
    ("not accepted", lambda r: r[:-1], pqr.SUPERSESSION_NOT_ESTABLISHED, "not accepted"),
    ("another predecessor", lambda r: [r[0], {**r[1], "record_version": 3}, {**r[2], "supersedes": 3}], pqr.SUPERSESSION_VIOLATED, "accepted before it is 3"),
    ("another person", _set(-1, accepted_by="somebody"), pqr.SUPERSESSION_VIOLATED, "different people"),
    ("no beginning", lambda r: r[1:], pqr.SUPERSESSION_NOT_ESTABLISHED, "does not begin with version 0"),
    ("not increasing", lambda r: [r[0], r[2], r[1]], pqr.SUPERSESSION_VIOLATED, "not a sequence"),
    ("dates go back", _set(0, accepted_utc="2028-01-01T00:00:00Z"), pqr.SUPERSESSION_VIOLATED, "not a sequence"),
    ("no decision", _set(-1, decision="looks good"), pqr.SUPERSESSION_NOT_ESTABLISHED, "not usable"),
    ("empty", lambda r: r.clear(), pqr.SUPERSESSION_NOT_ESTABLISHED, "not usable")])
def test_acceptance_and_order_come_from_the_history(qualified, tmp_path, label, change, state, fragment):
    rec, _ = _with_history(tmp_path, qualified.doc(authorized_commissioning_activities=[entry()]), change)
    q = _q(qualified.root, pqr=rec, accepted=qualified.accepted, firmware_identity=FIRMWARE_RUNNING)
    ok = state == pqr.SUPERSESSION_CONSISTENT
    assert (q["record_status"], q["supersession"]) == (pqr.RECORD_VALID, state), q["reasons"]
    assert q["manual_authorized"] is ok and q["mission_authorized"] is ok and bool(q["authorized_activities"]) is ok
    assert ok or (q["modes"]["manual"]["unmet"] == ["owner_acceptance"] and any(fragment in r for r in q["reasons"])), q["reasons"]
    assert (q["acceptance_decision"] or "").startswith("PR #905") is ok


def test_a_name_in_the_record_is_not_acceptance(qualified, tmp_path):
    rec, beside = _with_history(tmp_path, qualified.doc())
    beside.unlink()
    q = _q(qualified.root, pqr=rec, accepted=qualified.accepted, firmware_identity=FIRMWARE_RUNNING)
    assert q["supersession"] == pqr.SUPERSESSION_NOT_ESTABLISHED and not q["manual_authorized"] and not q["mission_authorized"]
    assert any("no acceptance history" in r for r in q["reasons"])


def test_a_rolled_back_record_is_recognized_and_a_reload_is_not_a_change(qualified, tmp_path):
    kw = dict(accepted=qualified.accepted, firmware_identity=FIRMWARE_RUNNING)
    old, _ = _with_history(tmp_path, qualified.doc())
    old_bytes = old.read_bytes()
    assert _q(qualified.root, pqr=old, **kw) == _q(qualified.root, pqr=old, **kw)
    new, beside = _with_history(tmp_path, qualified.doc(identity=_ident(6, 5)))
    assert _q(qualified.root, pqr=new, **kw)["manual_authorized"]
    new.write_bytes(old_bytes)
    q = _q(qualified.root, pqr=new, **kw)
    assert q["record_version"] == 5 and q["supersession"] == pqr.SUPERSESSION_VIOLATED and not q["manual_authorized"]


def test_a_record_revision_changes_the_record_identity_and_not_the_motion_identity(qualified, tmp_path):
    def ident(doc):
        return resolve_configuration(ResolverInputs(qualified.root, pqr=pqr_file(tmp_path / "pqr.yaml", doc), accepted=qualified.accepted,
                                                    firmware_identity=FIRMWARE_RUNNING, hardware_identity=HARDWARE_RUNNING, now=NOW)).identity
    a, b = ident(qualified.doc()), ident(qualified.doc(identity=_ident(6, 5)))
    assert a["motion_relevant_sha256"] == b["motion_relevant_sha256"] == qualified.motion_sha
    assert a["shared"]["pqr_record"]["sha256"] != b["shared"]["pqr_record"]["sha256"] and a["shared_sha256"] != b["shared_sha256"]
    assert a["configuration_sha256"] != b["configuration_sha256"] and a["host_sha256"] == b["host_sha256"]
    assert all(x["status"]["qualification"]["manual_authorized"] for x in (a, b))
    beside = pqr.history_path(tmp_path / "pqr.yaml")
    beside.write_text(beside.read_text() + "# a comment\n")
    c = resolve_configuration(ResolverInputs(qualified.root, pqr=tmp_path / "pqr.yaml", accepted=qualified.accepted, now=NOW)).identity
    assert c["shared_sha256"] != b["shared_sha256"], "the history is part of what the hosts must share"


# ------------------------------------------------------------------ every element against both modes (#91)
NO = {"satisfied": False, "evidence": None}
ELEMENTS = {
    "owner_acceptance": None,
    "hardware_applicability": dict(run=dict(hardware_identity={"harness_identity": "test-harness", "dd01_identity": "other"})),
    "stage_evidence": dict(drop="VO-09"),
    "firmware_applicability": dict(run=dict(firmware_identity={**FIRMWARE_RUNNING, "sensor_nano": None})),
    "configuration_identity": dict(configuration_identity__motion_relevant_sha256="f" * 64),
    "accepted_calibration_record": dict(calibration_status__accepted_calibration_sha256="f" * 64),
    "motor_direction_encoder_sign": dict(motor_direction_encoder_sign__left__qualified=False),
    "internal_negative_feedback": dict(motor_direction_encoder_sign__right__internal_negative_feedback=NO),
    "wheel_signs": dict(motor_direction_encoder_sign__right__motor_sign=1),
    "startup_reset_behaviour": dict(startup_reset_behaviour={"established": False, "evidence": None}),
    **{f"electrical.{k}": {f"electrical_safety_prerequisites__{k}": NO} for k in ELECTRICAL},
    "electrical.surface": dict(electrical_safety_prerequisites__stop_configurations=["OC-B"]),
    "power.battery_calibration": dict(power_system_qualification__battery_calibration_accepted=False),
    "power.policy_thresholds": dict(power_system_qualification__policy_thresholds_accepted=False),
    "qualified_operating_envelope": dict(qualified_operating_envelope__speed=None),
    "environment.operating_area": dict(environmental_restrictions__rooms=[]),
    "environment.mission_area": dict(environmental_restrictions__route_ids=[])}


@pytest.mark.parametrize("element", ELEMENTS)
def test_each_missing_element_is_named_and_refuses_the_modes_it_applies_to(qualified, tmp_path, element):
    change = dict(ELEMENTS[element] or {})
    run, drop = change.pop("run", {}), change.pop("drop", None)
    doc = qualified.doc()
    if drop:
        del doc["stage_evidence"][drop]
    for path, value in change.items():
        *up, last = path.split("__")
        cur = doc
        for k in up:
            cur = cur[k]
        cur[last] = value
    rec = pqr_file(tmp_path / "pqr.yaml", doc, None if element == "owner_acceptance" else True)
    q = _q(qualified.root, **{**dict(pqr=rec, accepted=qualified.accepted, firmware_identity=FIRMWARE_RUNNING), **run})
    assert q["record_status"] == pqr.RECORD_VALID, q["reasons"]
    assert q["modes"]["mission"]["unmet"] == [element] and not q["mission_authorized"]
    manual = element == "environment.mission_area"
    assert q["manual_authorized"] is manual and (manual or q["modes"]["manual"]["unmet"] == [element])
    assert any(r.startswith(element + ":") or "without" in r or "no acceptance" in r for r in q["reasons"]), q["reasons"]


def test_the_elements_are_all_the_prerequisites(qualified):
    assert set(qualified.q()["prerequisites"]) == set(ELEMENTS)


@pytest.mark.parametrize("surfaces, stops, operational, manual", [
    (["STAND"], ["OC-B"], None, True), (["STAND"], [], None, False), (["FLOOR"], ["OC-F"], "evidence", True), (["STAND", "FLOOR"], ["OC-B"], "evidence", False),
    (["FLOOR"], ["OC-F"], None, False), ([], ["OC-B", "OC-F"], "evidence", False)])
def test_stand_and_floor_have_their_own_conditions(qualified, surfaces, stops, operational, manual):
    doc = qualified.doc(qualification_stage="v1", authorized_modes={"manual": True, "mission": False},
                        environmental_restrictions=area(surfaces=surfaces, rooms=["a"]))
    doc["electrical_safety_prerequisites"].update(stop_configurations=stops, restart_prevention_operational_evidence=operational)
    q = qualified.q(doc)
    assert q["manual_authorized"] is manual, q["reasons"]
    assert any("stand only" in r for r in q["restrictions"]) is (surfaces == ["STAND"])
    if "FLOOR" in surfaces and manual:
        del doc["stage_evidence"]["H-7F"]
        assert qualified.q(doc)["modes"]["manual"]["unmet"] == ["stage_evidence"]


def test_a_mission_needs_the_floor(qualified):
    q = qualified.q(qualified.doc(environmental_restrictions=area(surfaces=["STAND"], rooms=["a"], map_ids=["test_map"], route_ids=["loop"])))
    assert q["record_status"] == pqr.RECORD_INVALID and any("floor" in r for r in q["reasons"])
