"""Read-only parsing of the current BillieBot geometry from the repository."""

from __future__ import annotations

import math

import pytest

from billiebot_onshape.existing import (OPERATIONAL_GEOMETRY, existing_parameters, frame_pose, load_operational_geometry,
                                       operational_frame, safe_eval)


def test_safe_eval():
    assert safe_eval("-pi/2", {}) == pytest.approx(-math.pi / 2)
    assert safe_eval("a * 2 + 1", {"a": 3}) == 7
    with pytest.raises(ValueError):
        safe_eval("__import__('os')", {})


# ---- LEGACY (pre-application) baseline -------------------------------------------------------------


def test_existing_frame_poses(legacy_repo, cfg):
    """Baseline: LEGACY repository - literal xacro values, restricted arithmetic evaluator."""
    lidar = frame_pose(legacy_repo, cfg.frame_by_ros("laser_frame").existing)
    assert lidar.value["xyz"] == pytest.approx([0.09, 0.0, 0.13575]) and lidar.value["parent"] == "chassis"
    assert lidar.line and lidar.file.endswith("billiebot.urdf.xacro")
    left = frame_pose(legacy_repo, cfg.frame_by_ros("left_wheel").existing)
    assert left.value["xyz"] == pytest.approx([0.0, 0.149, 0.0]) and left.value["rpy"][0] == pytest.approx(-math.pi / 2)
    assert left.value["axis"] == [0, 0, 1]
    thermal = frame_pose(legacy_repo, cfg.frame_by_ros("thermal_link").existing)
    assert thermal.value["rpy"] == pytest.approx([0.0, 0.2, 0.0])
    optical = frame_pose(legacy_repo, cfg.frame_by_ros("oakd_link_optical").existing)
    assert optical.value["rpy"] == pytest.approx([-math.pi / 2, 0, -math.pi / 2])


def test_existing_parameters(legacy_repo, cfg):
    params = existing_parameters(legacy_repo, cfg.existing)
    assert params["wheel_radius"][0].value == 0.034 and params["wheel_radius"][0].role == "operational"
    assert params["wheel_separation"][0].value == 0.298
    assert params["caster_radius"][0].value == pytest.approx(0.0525)
    assert params["chassis_box_size"][0].value == pytest.approx([0.28, 0.26, 0.09])
    assert params["chassis_mass"][0].value == pytest.approx(0.5)
    assert params["mic_link_mass"][0].value == pytest.approx(0.05)
    assert [v.value for v in params["robot_radius"]] == [0.18, 0.18]
    assert params["footprint"] == [] and params["footprint_padding"] == []   # not configured before D-4


def test_unevaluable_legacy_expression_is_unresolved_not_zero(legacy_repo, cfg):
    xacro = legacy_repo / "billiebot_ws/src/billiebot_description/urdf/billiebot.urdf.xacro"
    xacro.write_text(xacro.read_text().replace('origin xyz="0.09 0.0 0.13575"', 'origin xyz="${somefunc(1)} 0.0 0.13575"'))
    lidar = frame_pose(legacy_repo, cfg.frame_by_ros("laser_frame").existing)
    assert lidar is not None and lidar.value is None and lidar.unresolved and "billiebot.urdf.xacro" in lidar.file


# ---- INTEGRATED (post-application) baseline ---------------------------------------------------------


def test_integrated_values_come_from_the_operational_geometry(integrated_repo, cfg):
    """Baseline: INTEGRATED repository - operational geometry.yaml is authoritative (never the candidate)."""
    geom, problem = load_operational_geometry(integrated_repo)
    assert problem is None and geom["status"] == "approved"
    lidar = operational_frame(integrated_repo, geom, "laser_frame")
    assert lidar.file == OPERATIONAL_GEOMETRY and lidar.value["xyz"] == pytest.approx([0.134, 0.0, 0.218])
    assert lidar.value["parent"] == "chassis" and lidar.value["calibrated"] is False and lidar.line
    assert operational_frame(integrated_repo, geom, "base_footprint").value["xyz"] == pytest.approx([0.0, 0.0, -0.034])
    assert operational_frame(integrated_repo, geom, "noir_link") is None                       # excluded hardware
    params = existing_parameters(integrated_repo, cfg.existing, geom)
    sep = {v.file.split("/")[-1]: v.value for v in params["wheel_separation"]}
    assert sep == {"geometry.yaml": pytest.approx(0.31), "base_driver.yaml": pytest.approx(0.31)}
    assert params["caster_radius"][0].value == pytest.approx(0.012)
    assert len(params["footprint"]) == 2 and all(isinstance(v.value, str) for v in params["footprint"])   # local + global
    assert [v.value for v in params["footprint_padding"]] == [0.01, 0.01]
    assert params["robot_radius"] == []                                                         # retired
    for pid in ("chassis_box_size", "chassis_box_center", "chassis_mass", "laser_frame_mass", "oakd_link_mass", "mic_link_mass"):
        assert params[pid] == [], pid                                                           # legacy-only parameters


def test_integrated_calibration_nominal_vs_active(integrated_repo):
    import yaml

    path = integrated_repo / OPERATIONAL_GEOMETRY
    geom = yaml.safe_load(path.read_text())
    entry = geom["frames"]["laser_frame"]
    entry["cad_nominal"] = {"xyz": list(entry["xyz"]), "rpy": list(entry["rpy"])}
    entry["calibration"] = {"xyz": [0.1355, 0.001, 0.2175], "rpy": [0.0, 0.0, 0.01], "method": "scan matching"}
    entry["xyz"], entry["rpy"] = [0.1355, 0.001, 0.2175], [0.0, 0.0, 0.01]
    val = operational_frame(integrated_repo, geom, "laser_frame")
    assert val.value["calibrated"] and val.value["xyz"] == pytest.approx([0.134, 0.0, 0.218])          # nominal compared
    assert val.value["active_xyz"] == [0.1355, 0.001, 0.2175]                                          # calibrated value kept


def test_missing_or_invalid_operational_geometry_is_unresolved(integrated_repo, cfg):
    path = integrated_repo / OPERATIONAL_GEOMETRY
    path.write_text("frames: [not, a, mapping]\n")
    geom, problem = load_operational_geometry(integrated_repo)
    assert problem                                                                                     # never silently accepted
    params = existing_parameters(integrated_repo, cfg.existing, geom or {})
    op = [v for v in params["wheel_radius"] if v.file == OPERATIONAL_GEOMETRY]
    assert op and op[0].value is None and op[0].unresolved                                             # not zero, not legacy 0.034
