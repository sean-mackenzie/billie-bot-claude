"""Rigid-body transform mathematics.

Notation
--------
``T_A_B`` is a 4x4 homogeneous matrix that maps coordinates expressed in frame B into frame A:

    p_A = T_A_B @ p_B

Equivalently, the columns of ``T_A_B[:3, :3]`` are B's unit axes expressed in A and
``T_A_B[:3, 3]`` is B's origin expressed in A. Composition chains inner indices:
``T_A_C = T_A_B @ T_B_C``. The relative pose of a child with respect to a parent, both known in a
global frame G, is ``T_parent_child = inv(T_G_parent) @ T_G_child``.

Orientation conventions
-----------------------
* Roll/pitch/yaw follow URDF: fixed (extrinsic) X, then Y, then Z, i.e.
  ``R = Rz(yaw) @ Ry(pitch) @ Rx(roll)``. This equals SciPy's ``Rotation.from_euler('xyz', ...)``
  (lower-case = extrinsic); the test-suite cross-checks this.
* Quaternions are reported in ROS order ``[x, y, z, w]`` and canonicalised to ``w >= 0``.
* Rotation matrices remain the unambiguous representation; RPY is derived for reporting and URDF.

Translations are carried in metres internally (Onshape API units); millimetre and degree helpers
exist only for human-readable reports.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .errors import GeometryError


class TransformError(GeometryError):
    """Malformed or non-rigid transform."""


class ReflectionError(TransformError):
    """Left-handed coordinate system / improper rotation (det(R) < 0)."""


ORTHO_TOL = 1e-6
DET_TOL = 1e-6
BOTTOM_ROW_TOL = 1e-9
SINGULARITY_TOL = 1e-7
RECONSTRUCTION_TOL = 1e-6  # must exceed SINGULARITY_TOL (gimbal-lock residual scales with cos(pitch))

MM_PER_M = 1000.0


def m_to_mm(value: float) -> float:
    return float(value) * MM_PER_M


def mm_to_m(value: float) -> float:
    return float(value) / MM_PER_M


def rad_to_deg(value: float) -> float:
    return math.degrees(float(value))


def deg_to_rad(value: float) -> float:
    return math.radians(float(value))


# --------------------------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------------------------


def validate_rotation(R, ortho_tol: float = ORTHO_TOL, det_tol: float = DET_TOL) -> np.ndarray:
    R = np.asarray(R, dtype=float)
    if R.shape != (3, 3):
        raise TransformError(f"rotation must be 3x3, got shape {R.shape}")
    if not np.all(np.isfinite(R)):
        raise TransformError("rotation contains non-finite values")
    det = float(np.linalg.det(R))
    if det < 0.0:
        raise ReflectionError(f"det(R) = {det:.6f} < 0: reflection / left-handed coordinate system rejected")
    ortho_err = float(np.max(np.abs(R.T @ R - np.eye(3))))
    if ortho_err > ortho_tol:
        raise TransformError(f"rotation is not orthonormal: max|R^T R - I| = {ortho_err:.3e} > {ortho_tol:.1e}")
    if abs(det - 1.0) > det_tol:
        raise TransformError(f"det(R) = {det:.9f} differs from +1 by more than {det_tol:.1e}")
    return R


def as_matrix4(values) -> np.ndarray:
    """Accept 16 row-major values (Onshape occurrence transform layout) or a 4x4 array."""
    try:
        arr = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as exc:
        raise TransformError(f"transform is not numeric: {exc}") from None
    if arr.shape == (16,):
        arr = arr.reshape(4, 4)  # Onshape stores the 4x4 matrix row-major
    if arr.shape != (4, 4):
        raise TransformError(f"transform must have 16 values or be 4x4, got shape {arr.shape}")
    return arr


def validate_transform(T, ortho_tol: float = ORTHO_TOL, det_tol: float = DET_TOL) -> np.ndarray:
    T = as_matrix4(T)
    if not np.all(np.isfinite(T)):
        raise TransformError("transform contains non-finite values")
    if np.max(np.abs(T[3] - np.array([0.0, 0.0, 0.0, 1.0]))) > BOTTOM_ROW_TOL:
        raise TransformError(f"transform bottom row must be [0, 0, 0, 1], got {T[3].tolist()}")
    validate_rotation(T[:3, :3], ortho_tol, det_tol)
    return T


# --------------------------------------------------------------------------------------------
# Construction and composition
# --------------------------------------------------------------------------------------------


def make_transform(R=None, t=None) -> np.ndarray:
    T = np.eye(4)
    if R is not None:
        T[:3, :3] = np.asarray(R, dtype=float)
    if t is not None:
        T[:3, 3] = np.asarray(t, dtype=float)
    return T


def invert(T) -> np.ndarray:
    T = as_matrix4(T)
    R, t = T[:3, :3], T[:3, 3]
    Ti = np.eye(4)
    Ti[:3, :3] = R.T
    Ti[:3, 3] = -R.T @ t
    return Ti


def relative(T_global_parent, T_global_child) -> np.ndarray:
    """T_parent_child = inv(T_global_parent) @ T_global_child."""
    return invert(T_global_parent) @ as_matrix4(T_global_child)


def compose(*transforms) -> np.ndarray:
    out = np.eye(4)
    for T in transforms:
        out = out @ as_matrix4(T)
    return out


def from_axes(origin, x_axis, y_axis=None, z_axis=None, ortho_tol: float = ORTHO_TOL) -> np.ndarray:
    """Build T from a coordinate system given as origin and axis vectors (Onshape mate-connector CS).

    When ``y_axis`` is supplied it is used as given (not recomputed), so a left-handed input is
    detected and rejected rather than silently repaired.
    """
    x = np.asarray(x_axis, dtype=float)
    z = np.asarray(z_axis, dtype=float)
    if x.shape != (3,) or z.shape != (3,):
        raise TransformError("coordinate-system axes must be 3-vectors")
    y = np.cross(z, x) if y_axis is None else np.asarray(y_axis, dtype=float)
    if y.shape != (3,):
        raise TransformError("coordinate-system y axis must be a 3-vector")
    o = np.asarray(origin, dtype=float)
    if o.shape != (3,):
        raise TransformError("coordinate-system origin must be a 3-vector")
    R = np.column_stack([x, y, z])
    if not (np.all(np.isfinite(R)) and np.all(np.isfinite(o))):
        raise TransformError("coordinate system contains non-finite values")
    validate_rotation(R, ortho_tol=ortho_tol, det_tol=max(ortho_tol, DET_TOL))
    return make_transform(R, o)


def rot_x(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def rot_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def rot_z(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def rpy_to_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """URDF fixed-axis convention: R = Rz(yaw) @ Ry(pitch) @ Rx(roll)."""
    return rot_z(yaw) @ rot_y(pitch) @ rot_x(roll)


def matrix_to_rpy(R, singularity_tol: float = SINGULARITY_TOL) -> tuple[float, float, float, bool]:
    """Inverse of :func:`rpy_to_matrix`. Returns (roll, pitch, yaw, singular).

    At pitch = +/-90 deg roll and yaw are coupled; the convention used here sets roll = 0 and
    carries the whole rotation in yaw. The reconstruction is still exact (verified by
    :func:`pose_report`), only the split between roll and yaw is a convention.
    """
    R = validate_rotation(R)
    sin_pitch = -R[2, 0]
    sin_pitch = max(-1.0, min(1.0, sin_pitch))
    pitch = math.asin(sin_pitch)
    cos_pitch = math.sqrt(max(0.0, 1.0 - sin_pitch * sin_pitch))
    if cos_pitch > singularity_tol:
        roll = math.atan2(R[2, 1], R[2, 2])
        yaw = math.atan2(R[1, 0], R[0, 0])
        singular = False
    else:
        roll = 0.0
        yaw = math.atan2(-R[0, 1], R[1, 1])
        singular = True
    return _wrap(roll), pitch, _wrap(yaw), singular


def _wrap(angle: float) -> float:
    """Wrap to (-pi, pi]."""
    wrapped = math.atan2(math.sin(angle), math.cos(angle))
    return math.pi if wrapped == -math.pi else wrapped


def matrix_to_quaternion_xyzw(R) -> np.ndarray:
    """Shepperd's method; canonical sign w >= 0 (first non-zero component positive if w == 0)."""
    m = validate_rotation(R)
    trace = m[0, 0] + m[1, 1] + m[2, 2]
    if trace > 0.0:
        s = math.sqrt(trace + 1.0) * 2.0
        w = 0.25 * s
        x = (m[2, 1] - m[1, 2]) / s
        y = (m[0, 2] - m[2, 0]) / s
        z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2.0
        w = (m[2, 1] - m[1, 2]) / s
        x = 0.25 * s
        y = (m[0, 1] + m[1, 0]) / s
        z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2.0
        w = (m[0, 2] - m[2, 0]) / s
        x = (m[0, 1] + m[1, 0]) / s
        y = 0.25 * s
        z = (m[1, 2] + m[2, 1]) / s
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2.0
        w = (m[1, 0] - m[0, 1]) / s
        x = (m[0, 2] + m[2, 0]) / s
        y = (m[1, 2] + m[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w], dtype=float)
    q /= np.linalg.norm(q)
    if q[3] < -1e-15:
        q = -q
    elif abs(q[3]) <= 1e-15:
        first = next((v for v in q[:3] if abs(v) > 1e-15), 0.0)
        if first < 0:
            q = -q
    return q


def quaternion_xyzw_to_matrix(q) -> np.ndarray:
    x, y, z, w = (float(v) for v in q)
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if not math.isfinite(n) or n < 1e-12:
        raise TransformError("quaternion has zero or non-finite norm")
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def rotation_angle(R) -> float:
    """Rotation angle (rad, in [0, pi]) of a rotation matrix, computed via its quaternion."""
    q = matrix_to_quaternion_xyzw(R)
    return 2.0 * math.atan2(float(np.linalg.norm(q[:3])), abs(float(q[3])))


def rotation_angle_between(Ra, Rb) -> float:
    """Geodesic angle between two orientations (rad). Immune to Euler-angle wrapping."""
    return rotation_angle(np.asarray(Ra, float).T @ np.asarray(Rb, float))


def angle_between_vectors(a, b) -> float:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na < 1e-15 or nb < 1e-15:
        raise TransformError("cannot take the angle of a zero-length vector")
    return math.atan2(float(np.linalg.norm(np.cross(a, b))), float(np.dot(a, b)))


def angle_between_lines(a, b) -> float:
    """Angle between undirected lines, in [0, pi/2]."""
    angle = angle_between_vectors(a, b)
    return min(angle, math.pi - angle)


def clean(value, eps: float = 1e-12):
    """Zero out numerical noise (e.g. 1.2e-19 from CAD) and normalise -0.0, preserving shape."""
    arr = np.asarray(value, dtype=float).copy()
    arr[np.abs(arr) < eps] = 0.0
    arr = arr + 0.0
    return arr


# --------------------------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------------------------


@dataclass
class PoseReport:
    T: np.ndarray
    xyz_m: np.ndarray
    rpy_rad: np.ndarray
    rpy_deg: np.ndarray
    quaternion_xyzw: np.ndarray
    R: np.ndarray
    singular: bool
    rpy_reconstruction_error_rad: float
    quaternion_norm_error: float

    @property
    def xyz_mm(self) -> np.ndarray:
        return self.xyz_m * MM_PER_M


def pose_report(T, reconstruction_tol: float = RECONSTRUCTION_TOL) -> PoseReport:
    """Derive every reported representation from T and verify they agree with it."""
    T = validate_transform(T)
    R = T[:3, :3]
    roll, pitch, yaw, singular = matrix_to_rpy(R)
    q = matrix_to_quaternion_xyzw(R)
    recon_err = rotation_angle_between(R, rpy_to_matrix(roll, pitch, yaw))
    quat_err = rotation_angle_between(R, quaternion_xyzw_to_matrix(q))
    if recon_err > reconstruction_tol or quat_err > reconstruction_tol:
        raise TransformError(
            f"orientation reconstruction failed (RPY error {recon_err:.3e} rad, quaternion error {quat_err:.3e} rad)"
        )
    rpy = clean(np.array([roll, pitch, yaw]))
    return PoseReport(
        T=T,
        xyz_m=clean(T[:3, 3]),
        rpy_rad=rpy,
        rpy_deg=clean(np.degrees(rpy)),
        quaternion_xyzw=clean(q),
        R=clean(R),
        singular=singular,
        rpy_reconstruction_error_rad=recon_err,
        quaternion_norm_error=abs(float(np.linalg.norm(q)) - 1.0),
    )


STANDARD_OPTICAL_RPY = (-math.pi / 2.0, 0.0, -math.pi / 2.0)


def standard_optical_rotation() -> np.ndarray:
    """Body (x fwd, y left, z up) -> optical (x right, y down, z fwd): rpy(-pi/2, 0, -pi/2)."""
    return rpy_to_matrix(*STANDARD_OPTICAL_RPY)
