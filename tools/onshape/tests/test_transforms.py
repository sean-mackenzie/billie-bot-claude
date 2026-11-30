"""Transform mathematics: conventions, round trips, singularities and rejection of bad input."""

from __future__ import annotations

import math

import numpy as np
import pytest

from billiebot_onshape import transforms as tf


def random_rotation(rng):
    q = rng.normal(size=4)
    return tf.quaternion_xyzw_to_matrix(q / np.linalg.norm(q))


def test_identity():
    rep = tf.pose_report(np.eye(4))
    assert np.allclose(rep.xyz_m, 0) and np.allclose(rep.rpy_rad, 0)
    assert np.allclose(rep.quaternion_xyzw, [0, 0, 0, 1])


def test_pure_translation_and_units():
    T = tf.make_transform(t=[0.134, -0.0, 0.218])
    rep = tf.pose_report(T)
    assert np.allclose(rep.xyz_mm, [134.0, 0.0, 218.0])
    assert tf.m_to_mm(0.034) == pytest.approx(34.0)
    assert tf.mm_to_m(310.0) == pytest.approx(0.31)


def test_degree_radian_conversion():
    assert tf.rad_to_deg(math.pi / 2) == pytest.approx(90.0)
    assert tf.deg_to_rad(-90.0) == pytest.approx(-math.pi / 2)


def test_pure_rotation_urdf_convention():
    R = tf.rpy_to_matrix(0.1, -0.2, 0.3)
    expected = tf.rot_z(0.3) @ tf.rot_y(-0.2) @ tf.rot_x(0.1)
    assert np.allclose(R, expected)
    roll, pitch, yaw, singular = tf.matrix_to_rpy(R)
    assert (roll, pitch, yaw) == pytest.approx((0.1, -0.2, 0.3)) and not singular


def test_rpy_matches_scipy_extrinsic_xyz():
    Rotation = pytest.importorskip("scipy.spatial.transform").Rotation
    rng = np.random.default_rng(1)
    for _ in range(200):
        rpy = rng.uniform(-math.pi, math.pi, 3)
        rpy[1] = rng.uniform(-1.5, 1.5)
        assert np.allclose(tf.rpy_to_matrix(*rpy), Rotation.from_euler("xyz", rpy).as_matrix(), atol=1e-12)


def test_quaternion_order_is_xyzw_and_matches_scipy():
    Rotation = pytest.importorskip("scipy.spatial.transform").Rotation
    R = tf.rot_z(math.pi / 2)
    q = tf.matrix_to_quaternion_xyzw(R)
    assert np.allclose(q, [0, 0, math.sqrt(0.5), math.sqrt(0.5)])  # x, y, z, w
    rng = np.random.default_rng(2)
    for _ in range(200):
        R = random_rotation(rng)
        q = tf.matrix_to_quaternion_xyzw(R)
        qs = Rotation.from_matrix(R).as_quat()  # SciPy scalar-last = xyzw
        assert np.allclose(q, qs, atol=1e-12) or np.allclose(q, -qs, atol=1e-12)
        assert q[3] >= 0 and abs(np.linalg.norm(q) - 1) < 1e-12


def test_combined_translation_rotation_and_relative():
    T_G_P = tf.make_transform(tf.rpy_to_matrix(0.0, 0.0, math.pi / 2), [1.0, 2.0, 0.0])
    T_P_C = tf.make_transform(tf.rpy_to_matrix(0.1, 0.0, 0.0), [0.5, 0.0, 0.2])
    T_G_C = T_G_P @ T_P_C
    assert np.allclose(tf.relative(T_G_P, T_G_C), T_P_C)
    # A point at the child origin is at T_G_P applied to [0.5, 0, 0.2]: rotated 90 deg about z.
    assert np.allclose(T_G_C[:3, 3], [1.0, 2.5, 0.2])
    assert np.allclose(tf.invert(T_G_C) @ T_G_C, np.eye(4))


def test_nested_occurrence_composition():
    T_root_sub = tf.make_transform(tf.rot_z(0.4), [0.2, 0.0, 0.01])
    T_sub_part = tf.make_transform(tf.rot_x(-0.3), [0.0, 0.05, 0.0])
    T_part_conn = tf.make_transform(tf.rot_y(0.2), [0.01, 0.0, 0.02])
    chained = tf.compose(T_root_sub, T_sub_part, T_part_conn)
    assert np.allclose(chained, T_root_sub @ T_sub_part @ T_part_conn)


def test_rpy_reconstruction_random():
    rng = np.random.default_rng(3)
    for _ in range(500):
        T = tf.make_transform(random_rotation(rng), rng.normal(size=3))
        rep = tf.pose_report(T)
        assert rep.rpy_reconstruction_error_rad < 1e-9
        assert tf.rotation_angle_between(tf.rpy_to_matrix(*rep.rpy_rad), T[:3, :3]) < 1e-9


@pytest.mark.parametrize("pitch", [math.pi / 2, -math.pi / 2])
@pytest.mark.parametrize("roll,yaw", [(0.0, 0.0), (0.3, -1.2), (-2.0, 2.5)])
def test_euler_singularities(pitch, roll, yaw):
    R = tf.rpy_to_matrix(roll, pitch, yaw)
    r, p, y, singular = tf.matrix_to_rpy(R)
    assert singular
    assert r == 0.0
    assert tf.rotation_angle_between(R, tf.rpy_to_matrix(r, p, y)) < 1e-7
    tf.pose_report(tf.make_transform(R))  # must not raise


def test_near_singularity_still_exact():
    R = tf.rpy_to_matrix(0.7, math.pi / 2 - 1e-8, -0.4)
    rep = tf.pose_report(tf.make_transform(R))
    assert rep.rpy_reconstruction_error_rad < 1e-6


def test_reflection_rejected():
    R = np.diag([1.0, 1.0, -1.0])
    with pytest.raises(tf.ReflectionError):
        tf.validate_rotation(R)
    with pytest.raises(tf.ReflectionError):
        tf.from_axes([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, -1])  # left-handed CS as Onshape would send it


@pytest.mark.parametrize("bad", [
    np.full((4, 4), np.nan),
    np.array([[1, 0.1, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float),   # not orthonormal
    np.array([[2, 0, 0, 0], [0, 2, 0, 0], [0, 0, 2, 0], [0, 0, 0, 1]], float),     # scaled
    np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 1, 1]], float),     # bad bottom row
    list(range(15)),                                                              # wrong size
    ["a"] * 16,                                                                   # not numeric
])
def test_malformed_transforms_rejected(bad):
    with pytest.raises(tf.TransformError):
        tf.validate_transform(bad)


def test_row_major_layout():
    values = [1, 0, 0, 0.1, 0, 1, 0, 0.2, 0, 0, 1, 0.3, 0, 0, 0, 1]
    T = tf.validate_transform(values)
    assert np.allclose(T[:3, 3], [0.1, 0.2, 0.3])


def test_angle_wrapping_uses_geodesic_distance():
    a = tf.rpy_to_matrix(0, 0, math.radians(179))
    b = tf.rpy_to_matrix(0, 0, math.radians(-179))
    assert math.degrees(tf.rotation_angle_between(a, b)) == pytest.approx(2.0)


def test_optical_rotation_maps_axes():
    R = tf.standard_optical_rotation()
    assert np.allclose(R[:, 2], [1, 0, 0])   # optical z = body x (boresight)
    assert np.allclose(R[:, 0], [0, -1, 0])  # optical x = image right = body -y
    assert np.allclose(R[:, 1], [0, 0, -1])  # optical y = image down = body -z


def test_clean_removes_cad_noise():
    assert np.array_equal(tf.clean([1.2246467991473531e-19, -0.0, 0.5]), [0.0, 0.0, 0.5])
