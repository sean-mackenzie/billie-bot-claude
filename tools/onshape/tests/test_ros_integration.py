"""Robot-description checks via the xacro Python package (skipped when xacro is unavailable).

These expand the ACTIVE xacro read-only and a CANDIDATE built in a temporary directory. They do
not replace check_urdf / robot_state_publisher in ROS 2 Humble (see README 'ROS verification').
"""

from __future__ import annotations

import pytest
import synthetic
from conftest import REPO

from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.generate import build_candidate, dump_yaml
import yaml

from billiebot_onshape.ros_check import (ACTIVE_ARG_SETS, ARG_SETS, Urdf, description_mappings, expand, parse_urdf, run_ros_checks,
                                         tree_problems, xacro_available)

pytestmark = [pytest.mark.ros, pytest.mark.skipif(not xacro_available(), reason="xacro not installed (pip install -e '.[ros]')")]

DESC = REPO / "billiebot_ws/src/billiebot_description"
OVERLAY = REPO / "tools/onshape/ros_overlay"
FRAME_IDS = ["imu_link", "laser_frame", "oakd_link_optical", "thermal_link_optical"]   # NoIR excluded (D-2)


@pytest.mark.parametrize("state", ["legacy", "integrated"])
def test_active_description_is_a_valid_tree(state, legacy_repo, integrated_repo):
    desc = (legacy_repo if state == "legacy" else integrated_repo) / "billiebot_ws/src/billiebot_description"
    maps = description_mappings(desc)
    assert bool(maps) == (state == "integrated")   # the integrated xacro reads config/geometry.yaml
    for args in ACTIVE_ARG_SETS.values():
        u = parse_urdf(expand(desc / "urdf" / "billiebot.urdf.xacro", {**args, **maps}))
        assert tree_problems(u) == []


def _candidate(cfg, mutate=None):
    ex = compute_extraction(synthetic.raw_data(mutate), cfg)
    text = dump_yaml(build_candidate(ex, True, []))
    urdfs: dict[str, str] = {}
    desc = cfg.repo_root / "billiebot_ws/src/billiebot_description"
    checks = {c.id: c for c in run_ros_checks(cfg.repo_root, desc, OVERLAY, text, FRAME_IDS, urdf_out=urdfs)}
    return ex, yaml.safe_load(text), urdfs, checks


@pytest.mark.parametrize("state", ["legacy", "integrated"])
def test_candidate_from_synthetic_cad(state, legacy_cfg, integrated_cfg):
    _, _, urdfs, checks = _candidate(legacy_cfg if state == "legacy" else integrated_cfg)
    for cid in ("ROS-01", "ROS-02", "ROS-03", "ROS-04", "ROS-05", "ROS-06", "ROS-07", "ROS-09"):
        assert checks[cid].status == "PASS", (cid, checks[cid].detail)
    assert checks["ROS-08"].status == "NOT TESTED"   # synthetic candidate: never credited with container evidence
    # legacy: the candidate adds base_footprint (D-1); integrated: it already exists, nothing is added
    assert ("base_footprint" in checks["ROS-04"].detail) == (state == "legacy")
    assert set(urdfs) == set(ARG_SETS)


def test_current_profile_has_no_noir_and_legacy_opt_in_is_isolated(cfg):
    _, geom, urdfs, _ = _candidate(cfg)
    assert "noir_link" not in geom["frames"] and geom["hardware_profile"]["components"]["noir_camera"]["status"] == "excluded"
    for name in ("defaults", "all_sensors_and_imu", "no_sensors", "sim"):
        assert "noir_link" not in parse_urdf(urdfs[name]).links
    legacy = parse_urdf(urdfs["legacy_noir_opt_in"])
    assert {"noir_link", "noir_link_optical"} <= set(legacy.links)
    assert legacy.joints["noir_joint"]["xyz"] == [0.10325, 0.115, 0.1235]   # from config/legacy/noir_camera.yaml only


def test_urdf_collision_and_inertial_model(cfg):
    from billiebot_onshape.model_checks import urdf_checks

    ex, geom, urdfs, _ = _candidate(cfg)
    checks = {c.id: c for c in urdf_checks(ex, geom, urdfs)}
    for cid in ("COL-URDF-01", "COL-URDF-02", "COL-URDF-03", "INERT-02", "INERT-03", "MASS-URDF-01", "MASS-URDF-02", "MASS-URDF-03",
                "MASS-URDF-04"):
        assert checks[cid].status == "PASS", (cid, checks[cid].detail)
    assert all(c.status == "PASS" for k, c in checks.items() if k.startswith("INERT-01-"))


def test_gazebo_caster_friction_survives_lumping(cfg):
    """sdformat applies mu1/mu2 only in element-text form to a collision named after its link (SIM-09 finding)."""
    import xml.etree.ElementTree as ET

    _, _, urdfs, _ = _candidate(cfg)
    root = ET.fromstring(urdfs["sim"])
    ext = [g for g in root.findall("gazebo") if g.get("reference") == "caster_wheel"]
    assert ext and ext[0].find("mu1").text.strip() == "0.0" and ext[0].find("mu1").get("value") is None
    caster = next(lk for lk in root.findall("link") if lk.get("name") == "caster_wheel")
    assert [c.get("name") for c in caster.findall("collision")] == ["caster_wheel_collision"]
    assert any(p.get("filename") == "ignition-gazebo-diff-drive-system" for p in root.iter("plugin"))
    assert not any(p.get("filename") == "ignition-gazebo-diff-drive-system" for p in ET.fromstring(urdfs["defaults"]).iter("plugin"))


def test_tree_problems_detects_multiple_parents_and_duplicates():
    u = Urdf(links=["base_link", "a", "a"], joints={
        "j1": {"parent": "base_link", "child": "a", "type": "fixed", "xyz": [0, 0, 0], "rpy": [0, 0, 0], "axis": None},
        "j2": {"parent": "a", "child": "a", "type": "fixed", "xyz": [0, 0, 0], "rpy": [0, 0, 0], "axis": None},
    }, duplicate_links=["a"])
    problems = tree_problems(u)
    assert any("duplicate" in p for p in problems) and any("more than one parent" in p for p in problems)
