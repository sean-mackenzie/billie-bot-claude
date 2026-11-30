"""Read-only parsing of the current BillieBot geometry from the repository."""

from __future__ import annotations

import math

import pytest

from billiebot_onshape.existing import existing_parameters, frame_pose, safe_eval


def test_safe_eval():
    assert safe_eval("-pi/2", {}) == pytest.approx(-math.pi / 2)
    assert safe_eval("a * 2 + 1", {"a": 3}) == 7
    with pytest.raises(ValueError):
        safe_eval("__import__('os')", {})


def test_existing_frame_poses(repo, cfg):
    lidar = frame_pose(repo, cfg.frame_by_ros("laser_frame").existing)
    assert lidar.value["xyz"] == pytest.approx([0.09, 0.0, 0.13575]) and lidar.value["parent"] == "chassis"
    assert lidar.line and lidar.file.endswith("billiebot.urdf.xacro")
    left = frame_pose(repo, cfg.frame_by_ros("left_wheel").existing)
    assert left.value["xyz"] == pytest.approx([0.0, 0.149, 0.0]) and left.value["rpy"][0] == pytest.approx(-math.pi / 2)
    assert left.value["axis"] == [0, 0, 1]
    thermal = frame_pose(repo, cfg.frame_by_ros("thermal_link").existing)
    assert thermal.value["rpy"] == pytest.approx([0.0, 0.2, 0.0])
    optical = frame_pose(repo, cfg.frame_by_ros("oakd_link_optical").existing)
    assert optical.value["rpy"] == pytest.approx([-math.pi / 2, 0, -math.pi / 2])


def test_existing_parameters(repo, cfg):
    params = existing_parameters(repo, cfg.existing)
    assert params["wheel_radius"][0].value == 0.034 and params["wheel_radius"][0].role == "operational"
    assert params["wheel_separation"][0].value == 0.298
    assert params["caster_radius"][0].value == pytest.approx(0.0525)
    assert params["chassis_box_size"][0].value == pytest.approx([0.28, 0.26, 0.09])
    assert params["chassis_mass"][0].value == pytest.approx(0.5)
    assert params["mic_link_mass"][0].value == pytest.approx(0.05)
    assert [v.value for v in params["robot_radius"]] == [0.18, 0.18]
    assert params["footprint"] == []  # not configured today
