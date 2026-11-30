"""CAD inertial model (D-5): conventions, tensor math, validity and URDF reconstruction."""

from __future__ import annotations

import math

import numpy as np
import pytest
import synthetic

from billiebot_onshape.extraction import compute_extraction
from billiebot_onshape.generate import INERTIAL_LINKS, build_candidate
from billiebot_onshape.inertial import (
    compare_bodies,
    identify_conventions,
    inertia_problems,
    principal_moments,
    sig,
    tensor_from_dict,
    tensor_to_dict,
    urdf_mass_model,
)
from billiebot_onshape.mass import RigidBody, combine, transform_body
from billiebot_onshape.transforms import make_transform, rot_x, rot_z

TOL = {"min_mass_kg": 1e-6, "symmetry_abs": 1e-12, "min_principal_moment": 1e-12, "triangle_rel": 1e-9}


def box(m, a, b, c):
    return np.diag([m * (b * b + c * c) / 12, m * (a * a + c * c) / 12, m * (a * a + b * b) / 12])


def test_validity_checks():
    assert inertia_problems(1.0, np.zeros(3), box(1.0, 0.1, 0.2, 0.3), TOL) == []
    assert any("positive" in p for p in inertia_problems(0.0, np.zeros(3), box(1.0, 0.1, 0.2, 0.3), TOL))
    bad = box(1.0, 0.1, 0.2, 0.3)
    bad[0, 1] = 1e-3
    assert any("symmetric" in p for p in inertia_problems(1.0, np.zeros(3), bad, TOL))
    assert any("triangle" in p for p in inertia_problems(1.0, np.zeros(3), np.diag([0.001, 0.001, 0.01]), TOL))
    assert any("strictly positive" in p for p in inertia_problems(1.0, np.zeros(3), np.diag([0.0, 0.01, 0.01]), TOL))
    assert any("finite" in p for p in inertia_problems(1.0, np.array([np.nan, 0, 0]), box(1, .1, .1, .1), TOL))


def test_product_of_inertia_sign_convention():
    # Two 1 kg points at (1, 1, 0) and (-1, -1, 0): integral(x y dm) = 2 -> tensor Ixy = -2.
    pts = [RigidBody(1.0, np.array([1.0, 1.0, 0.0]), np.zeros((3, 3))), RigidBody(1.0, np.array([-1.0, -1.0, 0.0]), np.zeros((3, 3)))]
    c = combine(pts)
    assert c.inertia[0, 1] == pytest.approx(-2.0) and c.inertia[2, 2] == pytest.approx(4.0)
    assert tensor_to_dict(c.inertia)["ixy"] == pytest.approx(-2.0)   # URDF ixy is the tensor entry (same sign)


def test_rotation_and_parallel_axis():
    I = box(2.0, 0.3, 0.2, 0.1)
    R = rot_z(math.pi / 2) @ rot_x(math.pi / 6)
    body = transform_body(2.0, np.zeros(3), I, make_transform(R, [0.0, 0.0, 0.0]))
    assert np.allclose(body.inertia, R @ I @ R.T)
    assert np.allclose(principal_moments(body.inertia), principal_moments(I))     # rotation preserves principal moments
    moved = combine([RigidBody(2.0, np.array([0.5, 0.0, 0.0]), I)])
    assert np.allclose(moved.inertia, I)                                          # about its own COM: unchanged
    two = combine([RigidBody(2.0, np.array([0.5, 0.0, 0.0]), I), RigidBody(2.0, np.array([-0.5, 0.0, 0.0]), I)])
    assert two.inertia[1, 1] == pytest.approx(2 * (I[1, 1] + 2.0 * 0.25))


def test_significant_digit_rounding_keeps_small_inertias():
    assert sig(1.234567890123456e-7) == pytest.approx(1.23456789012e-7, rel=1e-12)
    assert sig(-0.0) == 0.0
    d = tensor_to_dict(box(0.018, 0.024, 0.024, 0.022))
    assert np.allclose(tensor_from_dict(d), box(0.018, 0.024, 0.024, 0.022), rtol=1e-11)


def test_conventions_identified_from_data(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    conv = identify_conventions(ex.components, ex.mass.onshape_assembly)
    assert conv["adopted_error"] < 1e-9 and conv["product_sign_error"] > 1e-4 and conv["origin_reference_error"] > 1e-4


def test_candidate_inertial_model(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    geom = build_candidate(ex, True, [])
    im = geom["inertial_model"]
    assert sorted(im["links"]) == sorted(INERTIAL_LINKS) and im["status"] == "approved_nominal_cad"
    total = sum(link["mass"] for link in im["links"].values())
    assert total == pytest.approx(ex.mass.total_cad.mass, rel=1e-12)
    for name, link in im["links"].items():
        assert inertia_problems(link["mass"], np.asarray(link["com"]), tensor_from_dict(link["inertia"]), TOL) == [], name
    # sensors are carried by the chassis: no sensor link has a mass of its own
    assert "laser_frame" not in im["links"] and "OAK-D Lite <1>" in im["links"]["chassis"]["parts"]


def test_inertia_independent_of_collision_geometry(cfg):
    ex = compute_extraction(synthetic.raw_data(), cfg)
    raw = synthetic.raw_data()
    key = next(k for k in raw.bbox if k.part_id == "Ptop")
    raw.bbox[key] = dict(raw.bbox[key], highZ=0.010)          # change only the plate's bounding box
    ex2 = compute_extraction(raw, cfg)
    assert not np.allclose(ex.collision.primitive("chassis_top_plate_collision").size, ex2.collision.primitive("chassis_top_plate_collision").size)
    assert np.allclose(ex.mass.links["chassis"].body.inertia, ex2.mass.links["chassis"].body.inertia)


def test_urdf_mass_model_reconstruction():
    urdf = """<robot name="r">
      <link name="base_link"/>
      <joint name="j" type="fixed"><parent link="base_link"/><child link="a"/><origin xyz="1 0 0" rpy="0 0 1.5707963267948966"/></joint>
      <link name="a"><inertial><origin xyz="0.5 0 0" rpy="0 0 0"/><mass value="2"/>
        <inertia ixx="1" ixy="0" ixz="0" iyy="2" iyz="0" izz="3"/></inertial></link>
      <joint name="w" type="continuous"><parent link="base_link"/><child link="b"/><origin xyz="0 0 0" rpy="0 0 0"/></joint>
      <link name="b"><inertial><mass value="1"/><inertia ixx="0.1" ixy="0" ixz="0" iyy="0.1" iyz="0" izz="0.1"/></inertial></link>
    </robot>"""
    m = urdf_mass_model(urdf)
    assert m.massless_links == ["base_link"] and m.total.mass == pytest.approx(3.0)
    a = m.inertials["a"].in_root()
    assert np.allclose(a.com, [1.0, 0.5, 0.0]) and np.allclose(np.diag(a.inertia), [2.0, 1.0, 3.0])
    expected = combine([a, RigidBody(1.0, np.zeros(3), np.eye(3) * 0.1)])
    assert compare_bodies(m.total, expected)["inertia_rel"] < 1e-12
