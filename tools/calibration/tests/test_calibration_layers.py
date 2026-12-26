"""Tests for the calibration/override layer groundwork (EBR corrective action T07).

Layer files are synthetic test fixtures written to tmp_path. Their values are arbitrary test
numbers, not calibrations. Tests that need a modified repository work on a copy of the few files
involved; the real working tree is never modified.
"""

from __future__ import annotations

import copy
import datetime as dt
import shutil
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import calibration_layers as cl  # noqa: E402

NOW = dt.datetime(2027, 1, 10, 12, 0, tzinfo=dt.timezone.utc)
TAG = "billiebot-cad-ros-baseline-v1.0.0"
GEOM = "billiebot_ws/src/billiebot_description/config/geometry.yaml"
BASE = "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
FIRMWARE = "firmware/motor_nano/RevB/ROSArduinoBridge/ROSArduinoBridge.ino"


@pytest.fixture(scope="module")
def reg() -> dict:
    return cl.load_registry(REPO)


def accepted(tmp_path: Path, entries: dict, **top) -> cl.Layer:
    doc = {"schema_version": 1, "layer": "accepted_calibration", "illustrative": False, "baseline_tag": TAG,
           "entries": entries, **top}
    p = tmp_path / "accepted.yaml"
    p.write_text(yaml.safe_dump(doc))
    return cl.load_layer(p)


def override(tmp_path: Path, entries: dict, **top) -> cl.Layer:
    doc = {"schema_version": 1, "layer": "temporary_override", "illustrative": False, "entries": entries, **top}
    p = tmp_path / "x.calibration-override.yaml"
    p.write_text(yaml.safe_dump(doc))
    return cl.load_layer(p)


def acc_rec(value, unit="m", procedure="CAL-ODOM-02", **kw) -> dict:
    return {"value": value, "unit": unit, "procedure": procedure, "measured_utc": "2027-01-05T10:00:00Z",
            "evidence": "test-fixture", "accepted_by": "test", "accepted_utc": "2027-01-06T10:00:00Z", **kw}


def ovr_rec(value, unit="m", expires="2027-01-10T18:00:00Z", **kw) -> dict:
    return {"value": value, "unit": unit, "reason": "test", "author": "test",
            "created_utc": "2027-01-10T09:00:00Z", "expires_utc": expires, **kw}


# ------------------------------------------------------------------------------- nominal layer
def test_nominal_values_come_from_their_single_owner(reg) -> None:
    table, warnings = cl.resolve(REPO, reg, now=NOW)
    assert not warnings
    assert all(r.layer == "nominal" for r in table.values())
    assert table["drive.wheel_radius"].value == 0.034
    assert table["drive.wheel_separation"].value == 0.31
    assert table["drive.encoder_counts_per_wheel_rev"].value == 2000.0
    assert table["power.battery_divider_ratio"].value == 6.0
    assert table["power.adc_reference_voltage"].value == 5.0
    assert table["frames.imu_link.rpy"].value == pytest.approx([0.0, 0.0, -1.570796327])


def test_current_repository_satisfies_ownership_rules(reg) -> None:
    assert cl.check_ownership(REPO, reg) == []


# ---------------------------------------------------------------------------------- precedence
def test_accepted_calibration_overrides_nominal(reg, tmp_path) -> None:
    table, _ = cl.resolve(REPO, reg, accepted(tmp_path, {"drive.wheel_separation": acc_rec(0.321)}), now=NOW)
    r = table["drive.wheel_separation"]
    assert (r.value, r.layer, r.nominal) == (0.321, "accepted_calibration", 0.31)
    assert table["drive.wheel_radius"].layer == "nominal"


def test_override_beats_accepted_calibration_which_beats_nominal(reg, tmp_path) -> None:
    acc = accepted(tmp_path, {"drive.wheel_separation": acc_rec(0.321), "drive.wheel_radius": acc_rec(0.0335, procedure="CAL-ODOM-01")})
    ovr = override(tmp_path, {"drive.wheel_separation": ovr_rec(0.333)})
    table, _ = cl.resolve(REPO, reg, acc, ovr, now=NOW)
    assert (table["drive.wheel_separation"].value, table["drive.wheel_separation"].layer) == (0.333, "temporary_override")
    assert (table["drive.wheel_radius"].value, table["drive.wheel_radius"].layer) == (0.0335, "accepted_calibration")
    assert table["drive.encoder_counts_per_wheel_rev"].layer == "nominal"


def test_expired_override_falls_back_with_warning(reg, tmp_path) -> None:
    acc = accepted(tmp_path, {"drive.wheel_separation": acc_rec(0.321)})
    ovr = override(tmp_path, {"drive.wheel_separation": ovr_rec(0.333, expires="2027-01-10T11:00:00Z")})
    table, warnings = cl.resolve(REPO, reg, acc, ovr, now=NOW)
    assert table["drive.wheel_separation"].layer == "accepted_calibration"
    assert any("expired" in w.msg for w in warnings)


def test_vector_parameter(reg, tmp_path) -> None:
    acc = accepted(tmp_path, {"frames.imu_link.rpy": acc_rec([0.01, -0.02, -1.56], unit="rad", procedure="CAL-IMU-01")})
    table, _ = cl.resolve(REPO, reg, acc, now=NOW)
    assert table["frames.imu_link.rpy"].value == [0.01, -0.02, -1.56]


# --------------------------------------------------------------------------------- validation
@pytest.mark.parametrize("entries, fragment", [
    ({"drive.wheel_base": acc_rec(0.3)}, "unknown parameter"),
    ({"drive.wheel_separation": acc_rec(310, unit="mm")}, "unit"),
    ({"drive.wheel_separation": acc_rec(-0.3)}, "> 0"),
    ({"drive.wheel_separation": acc_rec(float("nan"))}, "finite"),
    ({"drive.wheel_separation": acc_rec(None)}, "null"),
    ({"frames.imu_link.rpy": acc_rec([0.0, 0.0], unit="rad", procedure="CAL-IMU-01")}, "3 finite"),
    ({"frames.imu_link.rpy": acc_rec([0.0, 0.0, 4.0], unit="rad", procedure="CAL-IMU-01")}, "[-pi, pi]"),
    ({"drive.wheel_separation": {k: v for k, v in acc_rec(0.32).items() if k != "evidence"}}, "evidence"),
    ({"drive.wheel_separation": acc_rec(0.32, measured_utc="2027-01-05T10:00:00")}, "timezone"),
    ({"drive.wheel_separation": acc_rec(0.32, accepted_utc="2027-01-01T00:00:00Z")}, "before measured"),
])
def test_invalid_accepted_records_are_rejected(reg, tmp_path, entries, fragment) -> None:
    with pytest.raises(ValueError, match="invalid") as exc:
        cl.resolve(REPO, reg, accepted(tmp_path, entries), now=NOW)
    assert fragment in str(exc.value)


def test_stale_calibration_against_other_baseline_is_rejected(reg, tmp_path) -> None:
    acc = accepted(tmp_path, {"drive.wheel_separation": acc_rec(0.32)}, baseline_tag="billiebot-cad-ros-baseline-v0.9.0")
    with pytest.raises(ValueError, match="stale"):
        cl.resolve(REPO, reg, acc, now=NOW)


@pytest.mark.parametrize("rec, fragment", [
    ({k: v for k, v in ovr_rec(0.3).items() if k != "expires_utc"}, "expires_utc"),
    (ovr_rec(0.3, expires="2027-01-10T08:00:00Z"), "after created_utc"),
])
def test_override_requires_a_valid_expiry(reg, tmp_path, rec, fragment) -> None:
    with pytest.raises(ValueError) as exc:
        cl.resolve(REPO, reg, override=override(tmp_path, {"drive.wheel_separation": rec}), now=NOW)
    assert fragment in str(exc.value)


def test_layer_in_wrong_slot_is_rejected(reg, tmp_path) -> None:
    with pytest.raises(ValueError, match="expected layer"):
        cl.resolve(REPO, reg, accepted=override(tmp_path, {"drive.wheel_separation": ovr_rec(0.3)}), now=NOW)


@pytest.mark.parametrize("name", ["accepted_calibration.example.yaml", "temporary_override.example.yaml"])
def test_illustrative_templates_validate_but_cannot_be_used(reg, name) -> None:
    layer = cl.load_layer(HERE.parent / "examples" / name)
    assert layer.data["illustrative"] is True
    assert [i for i in cl.validate_layer(layer, reg, TAG, NOW) if i.level == "ERROR"] == []
    slot = {"accepted_calibration": "accepted", "temporary_override": "override"}[layer.kind]
    with pytest.raises(ValueError, match="illustrative"):
        cl.resolve(REPO, reg, **{slot: layer}, now=NOW)


def test_templates_hold_no_values(reg) -> None:
    for f in (HERE.parent / "examples").glob("*.yaml"):
        for pid, rec in yaml.safe_load(f.read_text())["entries"].items():
            assert rec["value"] is None, f"{f.name}:{pid} must not carry a value"


# ------------------------------------------------------------------------- ownership conflicts
@pytest.fixture
def repo_copy(tmp_path) -> Path:
    dest = tmp_path / "repo"
    for rel in (cl.REGISTRY_REL, "tools/validation/cad_baseline_policy.yaml", GEOM, BASE, FIRMWARE):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, dest / rel)
    return dest


def test_consumer_copy_diverging_from_nominal_is_an_error(repo_copy, reg) -> None:
    p = repo_copy / BASE
    p.write_text(p.read_text().replace("wheel_separation: 0.31", "wheel_separation: 0.298"))
    issues = cl.check_ownership(repo_copy, reg)
    assert any(i.where == "drive.wheel_separation" and "differs from the nominal" in i.msg for i in issues)


def test_in_file_geometry_calibration_is_a_second_owner(repo_copy, reg) -> None:
    p = repo_copy / GEOM
    p.write_text(p.read_text().replace("calibration: {wheel_radius: null,", "calibration: {wheel_radius: 0.0335,"))
    issues = cl.check_ownership(repo_copy, reg)
    assert any(i.where == "drive.wheel_radius" and "only calibration owner" in i.msg for i in issues)
    with pytest.raises(ValueError):
        cl.resolve(repo_copy, reg, now=NOW)


@pytest.mark.parametrize("pid, old, new", [
    ("firmware.motor_nano.pid_interval", "#define PID_RATE           30", "#define PID_RATE           50"),
    ("firmware.motor_nano.auto_stop_interval", "#define AUTO_STOP_INTERVAL 500", "#define AUTO_STOP_INTERVAL 900"),
])
def test_firmware_constant_drift_is_an_error(repo_copy, reg, pid, old, new) -> None:
    """A mirrored code constant whose OWNER source changed is an error (the owner cannot be read)."""
    p = repo_copy / FIRMWARE
    assert old in p.read_text()
    p.write_text(p.read_text().replace(old, new))
    issues = cl.check_ownership(repo_copy, reg)
    assert any(i.level == "ERROR" and i.where == pid and "no longer found" in i.msg for i in issues)


def test_legacy_code_constant_drift_is_detected(repo_copy, reg) -> None:
    """A code literal listed as a legacy copy: found, then drifted. The registry lists none since the
    base_bridge ADC literal was retired (OD-INC3-01), so the entry and its source are synthetic."""
    reg = copy.deepcopy(reg)
    src = repo_copy / "legacy_node.py"
    reg["parameters"]["power.adc_reference_voltage"]["legacy_copies"] = [
        {"file": "legacy_node.py", "code_constant": 5.0, "pattern": "adc_val * 5.0 / 1023.0"}]
    src.write_text("v = adc_val * 5.0 / 1023.0\n")
    assert not [i for i in cl.check_ownership(repo_copy, reg) if i.where == "power.adc_reference_voltage"]
    src.write_text("v = adc_val * self.adc_ref / 1023.0\n")
    issues = cl.check_ownership(repo_copy, reg)
    assert any(i.where == "power.adc_reference_voltage" and "no longer found" in i.msg for i in issues)


def test_retired_driver_settings_have_one_registry_owner(reg) -> None:
    """OD-INC3-01: N and the signs are registry-held nominals; base_driver.yaml holds only the six
    protected fields and owns nothing."""
    p = reg["parameters"]
    assert p["drive.encoder_counts_per_wheel_rev"]["nominal"]["value"] == 2000.0
    assert "historical V1" in p["drive.encoder_counts_per_wheel_rev"]["nominal"]["provenance"]
    for pid in ("drive.motor_signs", "drive.encoder_signs"):
        assert p[pid]["nominal"]["owner"] == "registry" and p[pid]["nominal"]["value"] == [1, 1]
        assert "UNVERIFIED" in p[pid]["nominal"]["provenance"]
        assert p[pid]["change_class"] == "EA" and p[pid]["override_eligible"] is False and p[pid]["procedure"] == "VO-06"
    assert not [o for o, d in reg["owners"].items() if d.get("file") == BASE]
    assert yaml.safe_load((REPO / BASE).read_text()) == {"base_bridge": {"ros__parameters": {
        "wheel_radius": 0.034, "wheel_separation": 0.31, "odom_frame": "odom", "base_frame": "base_link",
        "left_joint_name": "left_wheel_joint", "right_joint_name": "right_wheel_joint"}}}


# -------------------------------------------------------------------------------------- CLI
def test_cli_check_ownership_and_resolve(capsys) -> None:
    assert cl.main(["--repo-root", str(REPO), "check-ownership"]) == 0
    assert cl.main(["--repo-root", str(REPO), "resolve", "--override", ""]) == 0
    out = capsys.readouterr().out
    assert "drive.wheel_separation" in out and "nominal" in out
