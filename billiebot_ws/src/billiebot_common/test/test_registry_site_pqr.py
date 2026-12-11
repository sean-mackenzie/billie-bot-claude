"""E1 tests: strict YAML, registry schema, site configuration, secrets exclusion and PQR status."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from billiebot_common.config import calibration_layers as cl
from billiebot_common.config import pqr, strict_yaml
from billiebot_common.config.resolver import ResolutionError, ResolverInputs, resolve_configuration, write_outputs
from billiebot_common.config.schema import Schema
from billiebot_common.config.site import SCHEMA_PATH as SITE_SCHEMA, SiteError, check_change_classes, load_site

from conftest import (FIRMWARE_RUNNING, NOW, REGISTRY, acc_rec, accepted_file, dump, ovr_rec, override_file,
                      pqr_doc, site_doc, site_file)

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
    (lambda r: r["parameters"]["drive.wheel_radius"]["ros_parameters"].append({"node": "base_bridge", "name": "wheel_separation"}),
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


# ------------------------------------------------------------------ 23 PQR status
def _pqr(tmp_path, doc) -> Path:
    return dump(tmp_path / "pqr.yaml", doc)


def test_pqr_not_established_by_default(full_root):
    q = resolve_configuration(ResolverInputs(full_root, now=NOW)).identity["status"]["qualification"]
    assert q["record_status"] == pqr.RECORD_NOT_ESTABLISHED
    assert not q["manual_authorized"] and not q["mission_authorized"]


@pytest.mark.parametrize("changes, fragment", [
    ({"identity__record_version": 0}, "version 0 authorizes no operational mode"),
    ({"illustrative": True}, "illustrative"),
    ({"authorized_modes__manual": "yes"}, "expected true or false"),
    ({"identity__supersedes": 5}, "supersedes"),
    ({"extra": 1}, "unknown key 'extra'"),
])
def test_invalid_pqr_is_reported_not_raised(full_root, tmp_path, changes, fragment):
    doc = pqr_doc(**changes)
    res = resolve_configuration(ResolverInputs(full_root, pqr=_pqr(tmp_path, doc), now=NOW))
    q = res.identity["status"]["qualification"]
    assert q["record_status"] == pqr.RECORD_INVALID and not q["manual_authorized"]
    assert any(fragment in r for r in q["reasons"]), q["reasons"]


def test_pqr_match_states(full_root, tmp_path):
    first = resolve_configuration(ResolverInputs(full_root, now=NOW)).identity
    msha = first["motion_relevant_sha256"]
    path = _pqr(tmp_path, pqr_doc(configuration_identity__motion_relevant_sha256=msha))
    # firmware identity not established: valid record, no authorization
    q = resolve_configuration(ResolverInputs(full_root, pqr=path, now=NOW)).identity["status"]["qualification"]
    assert (q["record_status"], q["firmware_match"], q["configuration_match"]) == (pqr.RECORD_VALID, pqr.MATCH_NOT_ESTABLISHED, pqr.MATCH_MATCHED)
    assert not q["manual_authorized"] and q["authorized_activities"] == ["CA-1"]
    # firmware matches: manual authorized, mission not (record does not authorize it)
    q = resolve_configuration(ResolverInputs(full_root, pqr=path, firmware_identity=FIRMWARE_RUNNING, now=NOW)).identity["status"]["qualification"]
    assert q["manual_authorized"] and not q["mission_authorized"]
    # a motion-relevant configuration change makes it mismatched (but resolution still succeeds)
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    q = resolve_configuration(ResolverInputs(full_root, pqr=path, accepted=acc, firmware_identity=FIRMWARE_RUNNING,
                                             now=NOW)).identity["status"]["qualification"]
    assert q["configuration_match"] == pqr.MATCH_MISMATCHED and not q["manual_authorized"]
    # an override not permitted by the record breaks the match; a permitted one does not
    ovr = override_file(tmp_path, {"drive.wheel_radius": ovr_rec(0.035)})
    q = resolve_configuration(ResolverInputs(full_root, pqr=path, override=ovr, firmware_identity=FIRMWARE_RUNNING,
                                             now=NOW)).identity["status"]["qualification"]
    assert q["configuration_match"] == pqr.MATCH_MISMATCHED
    permitted = _pqr(tmp_path, pqr_doc(configuration_identity__motion_relevant_sha256=msha,
                                       calibration_status__override_permitted={"drive.wheel_radius": True}))
    q = resolve_configuration(ResolverInputs(full_root, pqr=permitted, override=ovr, firmware_identity=FIRMWARE_RUNNING,
                                             now=NOW)).identity["status"]["qualification"]
    assert q["configuration_match"] == pqr.MATCH_MATCHED and q["manual_authorized"]
    # other firmware: mismatched
    other = {**FIRMWARE_RUNNING, "motor_nano": {"source_commit": "0000000", "build": "x"}}
    q = resolve_configuration(ResolverInputs(full_root, pqr=path, firmware_identity=other, now=NOW)).identity["status"]["qualification"]
    assert q["firmware_match"] == pqr.MATCH_MISMATCHED and not q["manual_authorized"]


def test_three_failure_classes_stay_distinct(full_root, tmp_path):
    """Resolution failure blocks start-up; missing calibration inhibits a function; a PQR mismatch
    only blocks operational authorization."""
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
