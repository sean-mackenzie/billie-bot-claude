"""Geometric sensor self-occlusion analysis (D-7.8)."""

from __future__ import annotations

import numpy as np
import pytest

from billiebot_onshape.occlusion import Solid, urdf_solids
from billiebot_onshape.transforms import make_transform, rot_x


def test_ray_primitives():
    box = Solid("b", "o", "box", make_transform(np.eye(3), [1.0, 0, 0]), size=np.array([0.2, 0.2, 0.2]))
    assert box.ray(np.zeros(3), np.array([1.0, 0, 0])) == pytest.approx(0.9)
    assert box.ray(np.zeros(3), np.array([0, 1.0, 0])) is None
    assert box.ray(np.array([1.0, 0, 0]), np.array([1.0, 0, 0])) == 0.0          # origin inside
    sph = Solid("s", "o", "sphere", make_transform(np.eye(3), [0, 2.0, 0]), radius=0.5)
    assert sph.ray(np.zeros(3), np.array([0, 1.0, 0])) == pytest.approx(1.5)
    cyl = Solid("c", "o", "cylinder", make_transform(rot_x(np.pi / 2), [0, 0, 3.0]), radius=0.1, length=0.4)   # axis along -y
    assert cyl.ray(np.zeros(3), np.array([0, 0, 1.0])) == pytest.approx(2.9)
    assert cyl.ray(np.array([0, -1.0, 3.0]), np.array([0, 1.0, 0])) == pytest.approx(0.8)  # through the end cap
    assert cyl.contains(np.array([0, 0.1, 3.0])) and not cyl.contains(np.array([0, 0.3, 3.0]))


def test_urdf_solids_apply_joint_and_collision_origins():
    urdf = """<robot name="r"><link name="base_link"/>
      <joint name="j" type="fixed"><parent link="base_link"/><child link="a"/><origin xyz="1 0 0" rpy="0 0 0"/></joint>
      <link name="a"><visual name="v"><origin xyz="0 0 0.5"/><geometry><box size="0.1 0.1 0.1"/></geometry></visual></link></robot>"""
    solids, poses = urdf_solids(urdf, "visual")
    assert len(solids) == 1 and np.allclose(solids[0].T[:3, 3], [1.0, 0, 0.5]) and np.allclose(poses["a"][:3, 3], [1.0, 0, 0])


def test_artificial_occlusion_detected_for_an_enclosing_visual(cfg):
    import synthetic

    from billiebot_onshape.extraction import compute_extraction
    from billiebot_onshape.occlusion import analyse

    ex = compute_extraction(synthetic.raw_data(), cfg)
    laser = ex.frames["laser_frame"].pose_base.xyz_m
    urdf = f"""<robot name="r"><link name="base_link"/>
      <joint name="c" type="fixed"><parent link="base_link"/><child link="chassis"/></joint>
      <link name="chassis"><visual name="old_envelope"><origin xyz="0.12 0 0.1"/><geometry><box size="0.32 0.34 0.40"/></geometry></visual></link>
      <joint name="l" type="fixed"><parent link="chassis"/><child link="laser_frame"/><origin xyz="{laser[0]} {laser[1]} {laser[2]}"/></joint>
      <link name="laser_frame"/></robot>"""
    res = {r.sensor: r for r in analyse(ex, urdf)}
    lidar = res["lidar"]
    assert lidar.artificial_visual == lidar.rays and "old_envelope" in lidar.visual_blockers   # an all-enclosing box blinds the LiDAR
    assert lidar.physical == 0
