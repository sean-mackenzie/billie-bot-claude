"""Hardware profile: required / optional / excluded components, NoIR exclusion (D-2), legacy opt-in."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import synthetic
import yaml
from conftest import REPO
from synthetic import cs

from billiebot_onshape.config import load_config
from billiebot_onshape.errors import ConfigError
from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.frames import EXCLUDED, EXCLUDED_PRESENT
from billiebot_onshape.generate import build_candidate, dump_yaml, validate_geometry_schema
from billiebot_onshape.model_checks import hardware_checks, noir_runtime_checks
from billiebot_onshape.validation import FAIL, NA, PASS, WARN, integration_ready, run_validation

OVERLAY = REPO / "tools/onshape/ros_overlay"


def test_classification_required_optional_excluded(cfg):
    comps = cfg.hardware_components()
    assert {k for k, v in comps.items() if v["status"] == "excluded"} == {"noir_camera"}
    assert {"rplidar_a1", "oakd_lite", "mlx90640", "respeaker_xvf3800", "bno055_imu"} <= {k for k, v in comps.items() if v["status"] == "required"}
    noir = cfg.frame_by_ros("noir_link")
    assert noir.hardware == "noir_camera" and noir.excluded and noir.required is False
    assert cfg.frame_by_ros("laser_frame").hardware_status == "required" and cfg.frame_by_ros("laser_frame").required


def test_noir_absence_is_not_applicable_and_does_not_block_readiness(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    assert ex.frames["noir_link"].status == EXCLUDED
    hw = {c.id: c for c in hardware_checks(ex)}
    assert hw["HW-01"].status == PASS and hw["HW-02-noir_link"].status == NA and hw["HW-02-noir_link_optical"].status == NA
    checks = run_validation(ex)
    by = {c.id: c for c in checks}
    assert by["FRM-01"].status == PASS and by["CAL-NOIR-01"].status == NA
    ready, blocking = integration_ready(ex, checks + list(hw.values()))
    assert ready and blocking == []


def test_excluded_hardware_still_present_in_cad_is_flagged_not_used(cfg):
    def mutate(asm):
        asm["rootAssembly"]["features"].append({"id": "Fnoir", "featureType": "mateConnector", "suppressed": False,
                                                "featureData": {"name": "frame_noir_link", "occurrence": ["Ichassis"],
                                                                "mateConnectorCS": cs((0, 0, 100), (1, 0, 0), (0, 0, 1))}})
        return asm

    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    assert ex.frames["noir_link"].status == EXCLUDED_PRESENT
    assert {c.id: c for c in hardware_checks(ex)}["HW-02-noir_link"].status == WARN
    cand = build_candidate(ex, True, [])
    assert "noir_link" not in cand["frames"]   # never written to the operational geometry


def test_geometry_schema_rejects_excluded_frames(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    cand = yaml.safe_load(dump_yaml(build_candidate(ex, True, [])))
    assert validate_geometry_schema(cand) == []
    cand["frames"]["noir_link"] = dict(cand["frames"]["oakd_link"])
    assert any("excluded" in e for e in validate_geometry_schema(cand))


def test_sensor_frame_ids_of_excluded_hardware_not_required(cfg):
    from billiebot_onshape.cli import _frame_ids_used

    ex = compute_extraction(synthetic.raw_data(), cfg)
    assert "noir_link_optical" not in _frame_ids_used(ex)
    sen = {c.id: c for c in run_validation(ex)}["SEN-ID-01"]
    assert sen.status == PASS and "noir_link_optical" in sen.detail and "not applicable" in sen.detail


def _profile_dir(tmp_path, edit):
    cdir = tmp_path / "config"
    shutil.copytree(REPO / "tools/onshape/config", cdir)
    prof = yaml.safe_load((cdir / "hardware_profile.yaml").read_text())
    edit(prof)
    (cdir / "hardware_profile.yaml").write_text(yaml.safe_dump(prof))
    return cdir


def test_profile_validation(tmp_path):
    cdir = _profile_dir(tmp_path, lambda p: p["components"]["noir_camera"].pop("reason"))
    with pytest.raises(ConfigError, match="reason"):
        load_config(config_dir=cdir, repo_root=REPO)
    cdir2 = _profile_dir(tmp_path / "b", lambda p: p["components"]["noir_camera"].update(frames=["noir_link"]))
    fm = (cdir2 / "frame_mapping.yaml").read_text()
    (cdir2 / "frame_mapping.yaml").write_text(fm.replace("    required: false\n    hardware: noir_camera\n", "    required: false\n"))
    with pytest.raises(ConfigError, match="excluded"):   # optical child of an excluded body must be excluded too
        load_config(config_dir=cdir2, repo_root=REPO)


def test_reinstating_noir_makes_it_required_again(tmp_path):
    cdir = _profile_dir(tmp_path, lambda p: p["components"]["noir_camera"].update(status="required"))
    cfg = load_config(config_dir=cdir, repo_root=REPO, url=f"https://cad.onshape.com/documents/{synthetic.DID}/v/{synthetic.VID}/e/{synthetic.EID}")
    assert cfg.frame_by_ros("noir_link").required
    checks = {c.id: c for c in run_validation(compute_extraction(synthetic.raw_data(), cfg))}
    assert checks["FRM-01"].status == FAIL and "noir_link" in checks["FRM-01"].detail


def test_runtime_defaults_do_not_launch_noir_and_legacy_is_retained():
    checks = {c.id: c for c in noir_runtime_checks(REPO, OVERLAY)}
    assert checks["HW-03"].status == PASS and checks["HW-04"].status == PASS


def test_runtime_check_detects_unconditional_noir(tmp_path):
    overlay = tmp_path / "overlay"
    shutil.copytree(OVERLAY, overlay)
    f = overlay / "billiebot_bringup/launch/pi.launch.py"
    f.write_text(f.read_text().replace(", condition=IfCondition(LaunchConfiguration('use_noir'))", ""))
    assert {c.id: c for c in noir_runtime_checks(REPO, overlay)}["HW-03"].status == FAIL
    g = overlay / "billiebot_description/urdf/billiebot.urdf.xacro"
    shutil.copy2(OVERLAY / "billiebot_bringup/launch/pi.launch.py", f)
    g.write_text(g.read_text().replace('name="use_noir"   default="false"', 'name="use_noir"   default="true"'))
    assert {c.id: c for c in noir_runtime_checks(REPO, overlay)}["HW-03"].status == FAIL


def test_legacy_noir_pose_is_isolated_from_geometry():
    legacy = yaml.safe_load((OVERLAY / "billiebot_description/config/legacy/noir_camera.yaml").read_text())
    assert legacy["noir_link"]["status"] == "legacy_unvalidated" and legacy["noir_link"]["parent"] == "chassis"
    xacro = (OVERLAY / "billiebot_description/urdf/billiebot.urdf.xacro").read_text()
    noir_block = xacro[xacro.index('<xacro:if value="$(arg use_noir)">'):]
    noir_block = noir_block[:noir_block.index("</xacro:if>")]
    assert "legacy_noir" in noir_block and "G['noir_link']" not in xacro
