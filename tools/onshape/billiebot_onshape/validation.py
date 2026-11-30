"""Automated validation of an extraction. Every check reports PASS, WARN, FAIL, NOT TESTED or
NOT APPLICABLE; a check is never reported as passed unless it was actually evaluated."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .extraction import Extraction
from .frames import AMBIGUOUS, DERIVED, INVALID, OPTIONAL_MISSING, REQUIRED_MISSING, UNRESOLVED_PARENT
from .transforms import (
    angle_between_lines,
    angle_between_vectors,
    rotation_angle,
    rotation_angle_between,
    standard_optical_rotation,
)

PASS, WARN, FAIL, NOT_TESTED, NA = "PASS", "WARN", "FAIL", "NOT TESTED", "NOT APPLICABLE"
STATUS_ORDER = [FAIL, WARN, NOT_TESTED, PASS, NA]


@dataclass
class Check:
    id: str
    category: str
    title: str
    status: str
    detail: str
    data: dict[str, Any] = field(default_factory=dict)


class _Collector:
    def __init__(self) -> None:
        self.checks: list[Check] = []

    def add(self, cid: str, category: str, title: str, status: str, detail: str, **data: Any) -> None:
        self.checks.append(Check(cid, category, title, status, detail, data))


def _deg(rad: float) -> float:
    return math.degrees(rad)


def run_validation(ex: Extraction, ros_integration: list[Check] | None = None) -> list[Check]:
    c = _Collector()
    cfg = ex.config
    tol = lambda s, n: cfg.tol(s, n)  # noqa: E731
    frames = ex.frames

    # ---- API / metadata ----------------------------------------------------------------------
    api_records = [r for r in ex.raw.records if r.source == "api"]
    cached = [r for r in ex.raw.records if r.source == "cache"]
    if api_records:
        c.add("API-01", "API", "Authentication and document read access", PASS,
              f"{len(api_records)} live read-only GET request(s) succeeded during this run"
              + (f"; {len(cached)} immutable-version response(s) reused from the local cache "
                 f"(fetched {min(r.fetched_at for r in cached)})." if cached else "."))
    else:
        fetched = sorted({r.fetched_at for r in ex.raw.records if r.fetched_at})
        c.add("API-01", "API", "Authentication and document read access", NOT_TESTED,
              "All responses came from the local cache (offline or cached run); live access was not exercised in this run"
              + (f" (cache fetched {fetched[0]} .. {fetched[-1]})." if fetched else "."))
    ref = cfg.ref
    c.add("API-02", "API", "Immutable version reference", PASS if ref.wvm == "v" else (WARN if cfg.allow_workspace else FAIL),
          f"Reference type '{ref.wvm}' ({'immutable version' if ref.wvm == 'v' else 'mutable - not a reproducible baseline'}).")
    root = (ex.raw.assembly or {}).get("rootAssembly") or {}
    schema_ok = bool(root.get("occurrences")) and bool(root.get("instances"))
    c.add("API-03", "API", "Assembly definition structure", PASS if schema_ok and not ex.model.problems else (WARN if schema_ok else FAIL),
          f"{len(root.get('instances') or [])} root instances, {len(ex.model.occurrences)} occurrences, "
          f"{len(ex.model.connectors)} mate connectors, {len(ex.model.mates)} mates"
          + (f"; problems: {'; '.join(ex.model.problems)}" if ex.model.problems else "."))
    bad_occ = [o.name_path for o in ex.model.occurrences.values() if o.error]
    c.add("API-04", "API", "Occurrence transforms (row-major 4x4, metres) are finite rigid transforms",
          FAIL if bad_occ else PASS, ("invalid: " + ", ".join(bad_occ)) if bad_occ else f"All {len(ex.model.occurrences)} occurrence transforms validated (orthonormal, det=+1, bottom row [0,0,0,1]).")

    # ---- Frame inventory -----------------------------------------------------------------------
    req_missing = [k for k, f in frames.items() if f.status in (REQUIRED_MISSING,)]
    req_bad = [k for k, f in frames.items() if f.spec.required and f.status in (AMBIGUOUS, INVALID, UNRESOLVED_PARENT)]
    c.add("FRM-01", "Frames", "Required frames present and resolved", FAIL if (req_missing or req_bad) else PASS,
          ("missing: " + ", ".join(f"{frames[k].spec.connector} -> {k}" for k in req_missing) if req_missing else "all required frames resolved")
          + ("; unresolved: " + ", ".join(req_bad) if req_bad else ""), missing=req_missing, unresolved=req_bad)
    opt_missing = [k for k, f in frames.items() if f.status == OPTIONAL_MISSING]
    derived = [k for k, f in frames.items() if f.status == DERIVED]
    c.add("FRM-02", "Frames", "Optional frames", WARN if opt_missing or derived else PASS,
          ("absent (optional): " + ", ".join(frames[k].spec.connector for k in opt_missing) if opt_missing else "all optional frames present")
          + ("; derived by convention (not in CAD): " + ", ".join(derived) if derived else ""))
    ambiguous = [k for k, f in frames.items() if f.status == AMBIGUOUS]
    names = [r.name for r in ex.model.connectors if not r.suppressed]
    dupes = sorted({n for n in names if names.count(n) > 1})
    c.add("FRM-03", "Frames", "Connector names unique", FAIL if ambiguous else (WARN if dupes else PASS),
          ("ambiguous mapped connectors: " + ", ".join(ambiguous) + "; " if ambiguous else "")
          + (("duplicate names (unmapped): " + ", ".join(dupes)) if dupes else "no duplicate connector names"))
    unmapped_frames = [r.connector.name for r in ex.inventory if r.classification == "unmapped_frame"]
    other = [f"{r.connector.name} [{r.classification}]" for r in ex.inventory if r.classification in ("datum", "mount", "other")]
    c.add("FRM-04", "Frames", "Unexpected / unmapped connectors", WARN if unmapped_frames else PASS,
          ("unmapped frame_* connectors: " + ", ".join(unmapped_frames) + ". " if unmapped_frames else "No unmapped frame_* connectors. ")
          + ("Other connectors (inventory only): " + ", ".join(other) if other else ""))
    invalid = [f"{r.name} ({r.error})" for r in ex.model.connectors if r.error]
    c.add("FRM-05", "Frames", "Connector ownership and coordinate systems resolved (no identity fallback)",
          FAIL if invalid else PASS, "; ".join(invalid) if invalid else
          f"All {len(ex.model.connectors)} connectors resolved to assembly space via T_G_owner @ T_owner_connector; every CS is right-handed and orthonormal.")
    recon = [f.pose.rpy_reconstruction_error_rad for f in frames.values() if f.pose is not None]
    singular = [k for k, f in frames.items() if f.pose is not None and f.pose.singular]
    max_recon = max(recon) if recon else None
    c.add("FRM-06", "Frames", "RPY / quaternion reconstruction agrees with rotation matrices",
          NOT_TESTED if max_recon is None else (PASS if max_recon <= tol("numerical", "rpy_reconstruction_rad") else FAIL),
          "no resolved frames" if max_recon is None else
          f"max geodesic error {max_recon:.2e} rad over {len(recon)} frames" + (f"; gimbal-lock frames (roll set to 0): {', '.join(singular)}" if singular else ""))
    _tree_check(c, ex)

    # ---- Coordinate system ---------------------------------------------------------------------
    base = frames.get("base_link")
    if base is None or base.T_global is None:
        c.add("CS-01", "Coordinate system", "frame_base_link equals the Onshape global frame", FAIL, "frame_base_link unresolved")
    else:
        t = float(np.linalg.norm(base.T_global[:3, 3])) * 1000.0
        a = _deg(rotation_angle(base.T_global[:3, :3]))
        ok = t <= tol("mechanical", "base_identity_translation_mm") and a <= tol("mechanical", "base_identity_rotation_deg")
        detail = f"|t| = {t:.4f} mm, rotation = {a:.4f} deg (general formula T_B_X = inv(T_G_B) T_G_X applied regardless)."
        if not ok:
            owner = base.connector.owner_label if base.connector else "?"
            detail += (f" Discrepancy: connector is owned by {owner}; if owned by the assembly origin this is a CAD geometry "
                       "inconsistency (connector offset from origin), otherwise check the owner occurrence placement.")
        c.add("CS-01", "Coordinate system", "frame_base_link equals the Onshape global frame (expected identity)", PASS if ok else FAIL, detail)
    chassis = frames.get("chassis")
    if chassis is not None and chassis.T_parent is not None:
        t = float(np.linalg.norm(chassis.T_parent[:3, 3])) * 1000.0
        a = _deg(rotation_angle(chassis.T_parent[:3, :3]))
        ok = t <= tol("mechanical", "chassis_identity_translation_mm") and a <= tol("mechanical", "chassis_identity_rotation_deg")
        c.add("CS-02", "Coordinate system", "chassis coincides with base_link (expected identity)", PASS if ok else FAIL, f"|t| = {t:.4f} mm, rotation = {a:.4f} deg.")
    else:
        c.add("CS-02", "Coordinate system", "chassis coincides with base_link", FAIL, "frame_chassis unresolved")
    fp = frames.get("base_footprint")
    if fp is not None and fp.pose_base is not None:
        xy = float(np.linalg.norm(fp.pose_base.xyz_m[:2])) * 1000.0
        level = _deg(angle_between_vectors(fp.pose_base.R[:, 2], [0, 0, 1]))
        yaw = _deg(rotation_angle(fp.pose_base.R))
        ok = xy <= tol("mechanical", "base_identity_translation_mm") and yaw <= tol("mechanical", "footprint_level_deg")
        c.add("CS-03", "Coordinate system", "base_footprint is the ground projection of base_link", PASS if ok else FAIL,
              f"xy offset {xy:.4f} mm, z = {fp.pose_base.xyz_m[2] * 1000:.3f} mm, tilt {level:.4f} deg, total rotation {yaw:.4f} deg.")
    else:
        c.add("CS-03", "Coordinate system", "base_footprint is the ground projection of base_link", FAIL, "frame_base_footprint unresolved")

    _wheel_checks(c, ex)
    _ground_checks(c, ex)
    _sensor_checks(c, ex)
    _mass_checks(c, ex)
    _nav_checks(c, ex)
    for chk in ros_integration or []:
        c.checks.append(chk)
    if not ros_integration:
        c.add("ROS-01", "ROS integration", "Candidate robot description expands and forms a valid TF tree", NOT_TESTED,
              "Run `billiebot-onshape generate` with the optional xacro dependency installed, or the ROS 2 commands in the README.")
    _calibration_items(c)
    return c.checks


def _tree_check(c: _Collector, ex: Extraction) -> None:
    exported = [f for f in ex.frames.values() if f.spec.ros_frame and f.spec.urdf in ("consumed", "derived", "new") and not f.spec.excluded]
    names = [f.spec.ros_frame for f in exported]
    dup = sorted({n for n in names if names.count(n) > 1})
    roots = [f.spec.ros_frame for f in exported if f.spec.parent is None]
    orphan = [f.spec.ros_frame for f in exported if f.spec.parent is not None and f.spec.parent not in names]
    ok = not dup and len(roots) == 1 and not orphan
    c.add("FRM-07", "Frames", "Candidate frame tree: unique names, single root, exactly one parent each",
          PASS if ok else FAIL,
          f"{len(exported)} frames, root {roots}" + (f"; duplicates {dup}" if dup else "") + (f"; orphans {orphan}" if orphan else ""))


def _wheel_checks(c: _Collector, ex: Extraction) -> None:
    cfg = ex.config
    tol = lambda n: cfg.tol("mechanical", n)  # noqa: E731
    L, R = ex.frames.get("left_wheel"), ex.frames.get("right_wheel")
    for res in (L, R, ex.frames.get("datum_left_axle"), ex.frames.get("datum_right_axle")):
        if res is None:
            continue
        name = res.spec.connector
        if res.T_global is None:
            c.add(f"WHL-01-{name}", "Wheels", f"{name}: stationary joint reference", FAIL, "; ".join(res.notes) or "unresolved")
            continue
        if res.owner_rigid:
            status, detail = PASS, f"owner {res.connector.owner_label} is rigidly fixed to base_link"
        elif res.spec.orientation_policy == "axis_only":
            status = PASS
            detail = (f"owner {res.connector.owner_label} can rotate about the axle; orientation rebuilt from the spin axis and "
                      f"base_link +X (CAD spin {res.cad_spin_about_axis_deg:+.3f} deg ignored)")
        else:
            status, detail = FAIL, f"owner {res.connector.owner_label} is not fixed and the frame uses its full CAD orientation"
        c.add(f"WHL-01-{name}", "Wheels", f"{name}: stationary joint reference", status, detail)
        if res.axis_error_deg is not None:
            ok = res.axis_error_deg <= tol("axis_alignment_deg")
            c.add(f"WHL-02-{name}", "Wheels", f"{name}: spin axis direction", PASS if ok else FAIL,
                  f"local {res.spec.axis_local} is {res.axis_error_deg:.4f} deg from expected {res.spec.axis_expected_in_parent} in {res.spec.parent}"
                  + ("" if ok else " (axis reversed or misaligned)"))
    if L is None or R is None or L.pose is None or R.pose is None:
        c.add("WHL-03", "Wheels", "Driven wheel joint axes", FAIL, "wheel frames unresolved")
        return
    ja_l = L.pose.R @ np.asarray(L.spec.joint_axis or [0, 0, 1], float)
    ja_r = R.pose.R @ np.asarray(R.spec.joint_axis or [0, 0, -1], float)
    same = _deg(angle_between_vectors(ja_l, ja_r))
    to_left = _deg(angle_between_vectors(ja_l, [0, 1, 0]))
    # Positive rotation about +Y moves the top of the wheel forward (+X): forward rolling.
    top = np.array([0.0, 0.0, 1.0])
    fwd_l = float(np.cross(ja_l, top)[0])
    fwd_r = float(np.cross(ja_r, top)[0])
    ok = same <= tol("axis_alignment_deg") and to_left <= tol("axis_alignment_deg") and fwd_l > 0 and fwd_r > 0
    c.add("WHL-03", "Wheels", "Effective joint axes (URDF axis in parent): positive motion = forward rolling", PASS if ok else FAIL,
          f"left {np.round(ja_l, 6).tolist()}, right {np.round(ja_r, 6).tolist()} in base_link; angle between {same:.4f} deg; "
          f"positive joint velocity drives the contact point {'backward (robot forward)' if ok else 'inconsistently'}. "
          "Motor/encoder signs are firmware concerns and were not changed.")
    pl, pr = L.pose.xyz_m * 1000, R.pose.xyz_m * 1000
    ok_x = max(abs(pl[0]), abs(pr[0])) <= tol("wheel_center_x_mm")
    ok_z = max(abs(pl[2]), abs(pr[2])) <= tol("wheel_center_z_mm")
    ok_sign = pl[1] > 0 > pr[1]
    c.add("WHL-04", "Wheels", "Wheel centres: x ~ 0, z ~ 0, left y > 0, right y < 0", PASS if (ok_x and ok_z and ok_sign) else FAIL,
          f"left ({pl[0]:.3f}, {pl[1]:.3f}, {pl[2]:.3f}) mm, right ({pr[0]:.3f}, {pr[1]:.3f}, {pr[2]:.3f}) mm")
    sym = abs(pl[1] + pr[1])
    c.add("WHL-05", "Wheels", "Left/right symmetry about base_link", PASS if sym <= tol("wheel_symmetry_mm") else FAIL,
          f"|y_left + y_right| = {sym:.4f} mm")
    axis_l, axis_r = L.pose.R[:, 2], R.pose.R[:, 2]
    coll = _deg(angle_between_lines(axis_l, axis_r))
    d = (L.pose.xyz_m - R.pose.xyz_m)
    offset = float(np.linalg.norm(d - np.dot(d, axis_l) * axis_l)) * 1000.0
    ok = coll <= tol("wheel_axes_collinear_deg") and offset <= tol("wheel_axis_offset_mm")
    c.add("WHL-06", "Wheels", "Driven wheel axes collinear", PASS if ok else FAIL,
          f"angle between axle lines {coll:.4f} deg, line offset {offset:.4f} mm")
    dl, dr = ex.frames.get("datum_left_axle"), ex.frames.get("datum_right_axle")
    if dl and dr and dl.pose and dr.pose:
        dd = max(float(np.linalg.norm(dl.pose.xyz_m - L.pose.xyz_m)), float(np.linalg.norm(dr.pose.xyz_m - R.pose.xyz_m))) * 1000
        c.add("WHL-07", "Wheels", "Axle datums coincide with wheel joint frames", PASS if dd <= tol("wheel_frame_vs_geometry_mm") else WARN,
              f"max distance {dd:.4f} mm")
    mob = ex.mobility
    if mob is None:
        return
    for wheel, frame in ((mob.left, L), (mob.right, R)):
        if wheel.center_base is None or frame.pose_base is None:
            c.add(f"WHL-08-{wheel.side}", "Wheels", f"{wheel.side} wheel frame at wheel mid-plane", NOT_TESTED, "; ".join(wheel.notes))
            continue
        dist = float(np.linalg.norm(wheel.center_base - frame.pose_base.xyz_m)) * 1000
        c.add(f"WHL-08-{wheel.side}", "Wheels", f"{wheel.side} wheel frame origin at the wheel geometric centre (on axis, mid-width)",
              PASS if dist <= tol("wheel_frame_vs_geometry_mm") else FAIL, f"distance {dist:.4f} mm")
    for wheel in (mob.left, mob.right, mob.caster):
        comp = wheel.component
        cyl = comp.cylinder if comp else None
        if cyl is None or cyl.radius_bbox_error_m is None:
            c.add(f"WHL-09-{wheel.side}", "Wheels", f"{wheel.side} radius: cylinder face vs bounding box", NOT_TESTED, "; ".join(wheel.notes) or "geometry unavailable")
            continue
        err = cyl.radius_bbox_error_m * 1000
        c.add(f"WHL-09-{wheel.side}", "Wheels", f"{wheel.side} radius: cylinder face vs bounding box",
              PASS if err <= tol("wheel_radius_agreement_mm") else FAIL,
              f"r = {cyl.radius_m * 1000:.3f} mm (largest coaxial cylindrical face), bbox half extents {[round(h * 1000, 3) for h in cyl.bbox_half_extents_m]} mm, width {cyl.width_m * 1000:.3f} mm")
    if mob.left.radius_m is not None and mob.right.radius_m is not None:
        dr_ = abs(mob.left.radius_m - mob.right.radius_m) * 1000
        c.add("WHL-10", "Wheels", "Left and right nominal radii agree", PASS if dr_ <= tol("left_right_radius_mm") else FAIL, f"|r_L - r_R| = {dr_:.4f} mm")
    if mob.axle_midpoint_base is not None:
        mid = float(np.linalg.norm(mob.axle_midpoint_base)) * 1000
        c.add("WHL-11", "Wheels", "Axle midpoint (from wheel geometry) at base_link origin", PASS if mid <= tol("wheel_symmetry_mm") else FAIL,
              f"|midpoint| = {mid:.4f} mm; derived wheel separation {mob.wheel_separation_m * 1000:.3f} mm")


def _ground_checks(c: _Collector, ex: Extraction) -> None:
    mob = ex.mobility
    if mob is None:
        c.add("GND-01", "Ground plane", "Ground-contact consistency", NOT_TESTED, "mobility geometry unavailable")
        return
    tol = ex.config.tol("mechanical", "ground_plane_mm")
    g = {k: v * 1000 for k, v in mob.ground_z.items()}
    ref = g.get("base_footprint")
    if ref is None:
        c.add("GND-01", "Ground plane", "Driven wheel contact vs base_footprint", FAIL, "base_footprint unresolved")
        return
    for key, title in (("left", "Left wheel bottom"), ("right", "Right wheel bottom"), ("caster", "Caster contact")):
        if key not in g:
            c.add(f"GND-{key}", "Ground plane", f"{title} vs base_footprint", NOT_TESTED, "geometry unavailable")
            continue
        dz = g[key] - ref
        c.add(f"GND-{key}", "Ground plane", f"{title} on the base_footprint plane", PASS if abs(dz) <= tol else FAIL,
              f"{title.lower()} z = {g[key]:.3f} mm, base_footprint z = {ref:.3f} mm, difference {dz:+.3f} mm (tolerance {tol} mm). "
              + ("Caster contact assumes a horizontal caster axle (lowest point = centre - r)." if key == "caster" else ""))


def _sensor_checks(c: _Collector, ex: Extraction) -> None:
    cfg = ex.config
    tol = lambda n: cfg.tol("mechanical", n)  # noqa: E731
    std = standard_optical_rotation()
    for body, optical in (("oakd_link", "oakd_link_optical"), ("noir_link", "noir_link_optical"), ("thermal_link", "thermal_link_optical")):
        b, o = ex.frames.get(body), ex.frames.get(optical)
        cid = f"SEN-OPT-{body}"
        if b is not None and b.spec.excluded:
            continue  # excluded hardware: reported once as NOT APPLICABLE by HW-02
        if b is None or b.pose is None:
            c.add(cid, "Sensors", f"{optical}: CAD optical frame vs ROS convention", NOT_TESTED, f"{body} not resolved in CAD")
            continue
        if o is None or not o.present_in_cad or o.pose is None:
            c.add(cid, "Sensors", f"{optical}: CAD optical frame vs ROS convention", NA if o and o.status == DERIVED else NOT_TESTED,
                  "no optical connector in CAD; the xacro derives it with rpy(-pi/2, 0, -pi/2)")
            continue
        ang = _deg(rotation_angle_between(o.pose.R, std))
        trans = float(np.linalg.norm(o.pose.xyz_m)) * 1000
        double = _deg(rotation_angle_between(o.pose.R, std @ std))
        ok = ang <= tol("optical_rotation_deg") and trans <= tol("optical_translation_mm")
        c.add(cid, "Sensors", f"{optical}: CAD body->optical equals rpy(-pi/2, 0, -pi/2)", PASS if ok else FAIL,
              f"rotation error {ang:.4f} deg, translation {trans:.4f} mm (a doubly-applied rotation would show {double:.1f} deg from the "
              "double-rotation pattern instead). The xacro keeps deriving the optical joint; CAD optical frames are used for validation only.")
        existing = ex.existing_frames.get(optical)
        if existing is not None:
            ex_rpy = existing.value.get("rpy") or [0, 0, 0]
            from .transforms import rpy_to_matrix
            e_ang = _deg(rotation_angle_between(rpy_to_matrix(*ex_rpy), std))
            c.add(f"SEN-OPTX-{body}", "Sensors", f"{optical}: existing xacro optical joint uses the standard rotation once",
                  PASS if e_ang <= tol("optical_rotation_deg") else FAIL, f"{existing.source}: rpy {ex_rpy} (error {e_ang:.4f} deg)")
    for name in ("oakd_link", "thermal_link"):
        f = ex.frames.get(name)
        if f is None or f.pose_base is None:
            continue
        x = f.pose_base.R[:, 0]
        down = _deg(math.asin(max(-1.0, min(1.0, -x[2]))))
        yaw = _deg(math.atan2(x[1], x[0]))
        c.add(f"SEN-BORE-{name}", "Sensors", f"{name}: boresight (+X) points forward", PASS if x[0] > 0 else FAIL,
              f"boresight in base_link {np.round(x, 5).tolist()}: {down:+.3f} deg below horizontal, yaw {yaw:+.3f} deg")
    lid = ex.frames.get("laser_frame")
    if lid is not None and lid.pose_base is not None:
        det = float(np.linalg.det(lid.pose_base.R))
        level = _deg(angle_between_vectors(lid.pose_base.R[:, 2], [0, 0, 1]))
        yaw = _deg(math.atan2(lid.pose_base.R[1, 0], lid.pose_base.R[0, 0]))
        ok = det > 0 and level <= tol("lidar_level_deg")
        c.add("SEN-LIDAR-01", "Sensors", "laser_frame is right-handed, level, +Z up", PASS if ok else FAIL,
              f"det(R) = {det:+.6f}, tilt {level:.4f} deg, yaw of +X {yaw:+.3f} deg. No angular reflection is applied; the native "
              "clockwise scan convention is handled by the driver (verify physically: CAL-LIDAR-01).")
    imu = ex.frames.get("imu_link")
    if imu is not None and imu.pose_base is not None:
        R = imu.pose_base.R
        c.add("SEN-IMU-01", "Sensors", "imu_link is a valid right-handed frame (nominal)", PASS if np.linalg.det(R) > 0 else FAIL,
              f"imu +X -> {np.round(R[:, 0], 4).tolist()}, +Y -> {np.round(R[:, 1], 4).tolist()}, +Z -> {np.round(R[:, 2], 4).tolist()} in base_link. "
              "Firmware applies no axis remap (BNO055 default P1); agreement with the chip's sensing axes is unverified (CAL-IMU-01).")
    mic = ex.frames.get("mic_link")
    mics = [ex.frames.get(f"mic_{i}") for i in range(4)]
    if mic is not None and mic.pose_base is not None and all(m is not None and m.present_in_cad and m.pose_base is not None for m in mics):
        centroid = np.mean([m.pose_base.xyz_m for m in mics], axis=0)  # type: ignore[union-attr]
        d = float(np.linalg.norm(centroid - mic.pose_base.xyz_m)) * 1000
        level = _deg(angle_between_vectors(mic.pose_base.R[:, 2], [0, 0, 1]))
        c.add("SEN-MIC-01", "Sensors", "mic_link origin at the microphone-array centre", PASS if d <= tol("mic_center_mm") else WARN,
              f"frame_mic_link is {d:.3f} mm from the centroid of frame_mic_0..3; array normal tilt {level:.3f} deg. "
              "DoA sign / zero reference unverified (CAL-MIC-01).")
    base_mm = ex.cad_quantities.get("oakd_stereo_baseline_mm")
    if base_mm is not None:
        doc = tol("oakd_documented_baseline_mm")
        c.add("SEN-OAKD-01", "Sensors", "OAK-D stereo baseline (CAD nominal) vs documented", PASS if abs(base_mm - doc) <= tol("oakd_baseline_mm") else WARN,
              f"CAD {base_mm:.3f} mm vs documented {doc} mm. Factory calibration remains authoritative.")
    used = {}
    for row in ex.sensor_params:
        if row.parameter in ("frame_id", "camera_frame", "thermal_frame", "imu_frame") and row.value:
            used[str(row.value)] = row.source
    excluded = cfg.excluded_frames
    legacy = {k: v for k, v in used.items() if k in excluded}
    used = {k: v for k, v in used.items() if k not in excluded}
    names = {f.spec.ros_frame for f in ex.frames.values() if f.spec.ros_frame and f.spec.urdf in ("consumed", "derived", "new") and not f.spec.excluded}
    missing = {k: v for k, v in used.items() if k not in names}
    c.add("SEN-ID-01", "Sensors", "Frame IDs stamped by sensor nodes exist in the candidate frame set", FAIL if missing else PASS,
          (("missing: " + ", ".join(f"{k} ({v})" for k, v in missing.items())) if missing else "checked: " + ", ".join(sorted(used)))
          + (f"; excluded-hardware (legacy) frame ids not applicable: {', '.join(sorted(legacy))}" if legacy else ""))


def _mass_checks(c: _Collector, ex: Extraction) -> None:
    ms = ex.mass
    if ms is None:
        c.add("MASS-01", "Mass", "Mass properties", NOT_TESTED, "mass model not computed")
        return
    cfg = ex.config
    comps = ex.components
    with_mass = [r for r in comps if r.mass_source != "missing"]
    c.add("MASS-01", "Mass", "Parts with mass properties", WARN if ms.missing_parts else PASS,
          f"{len(with_mass)}/{len(comps)} part occurrences have mass" + (f"; missing: {', '.join(ms.missing_parts)}" if ms.missing_parts else ""))
    by_src: dict[str, int] = {}
    for r in comps:
        by_src[r.mass_source] = by_src.get(r.mass_source, 0) + 1
    no_material = [r.occurrence.name_path for r in comps if r.mass_source == "explicit_override" and not r.material]
    c.add("MASS-02", "Mass", "Mass provenance (from Onshape metadata)", PASS,
          ", ".join(f"{k}: {v}" for k, v in sorted(by_src.items()))
          + (f". {len(no_material)} overridden parts have no material: their COM/inertia assume uniform density over the CAD geometry "
             "(accepted approximation for purchased electronics and printed parts, D-5.5)." if no_material else ""))
    confirmed_globs = [str(i.get("match")) for i in (cfg.components.get("confirmed_masses") or [])]
    from .config import glob_match as _gm

    def _confirmed(r) -> bool:
        return any(_gm(r.occurrence.name_path, g) for g in confirmed_globs)

    implied = [r for r in comps if r.density_source.startswith("implied") and r.density_kg_m3]
    dense = [f"{r.occurrence.name_path} ({r.density_kg_m3:,.0f} kg/m^3)" for r in implied
             if not _confirmed(r) and r.density_kg_m3 > cfg.tol("mass", "implausible_density_kg_m3")]
    notice = cfg.tol("inertia", "notice_density_kg_m3")
    limitation = sorted({f"{r.label} {r.mass_kg:.3f} kg over {r.volume_m3 * 1e6:.2f} cm^3 = {r.density_kg_m3:,.0f} kg/m^3"
                         for r in implied if _confirmed(r) and r.density_kg_m3 > notice})
    c.add("MASS-03", "Mass", "Override masses physically plausible for their CAD volume", WARN if dense else PASS,
          (("implausible (unconfirmed): " + "; ".join(dense)) if dense else "no unconfirmed override implies an implausible density")
          + (". Owner-confirmed masses accepted despite a high equivalent density over simplified CAD geometry (documented "
             "limitation; their COM/inertia assume uniform density over that geometry): " + "; ".join(limitation) if limitation else ""))
    asm = ms.onshape_assembly
    if asm is None:
        c.add("MASS-AGG-01", "Mass", "Aggregate vs Onshape assembly mass properties", NOT_TESTED, "assembly mass properties unavailable")
    else:
        dm = abs(ms.total_cad.mass - asm.mass) / max(asm.mass, 1e-12)
        dc = float(np.linalg.norm(ms.total_cad.com - asm.com)) * 1000
        di = float(np.linalg.norm(ms.total_cad.inertia - asm.inertia)) / max(float(np.linalg.norm(asm.inertia)), 1e-12)
        c.add("MASS-AGG-01", "Mass", "Aggregate mass equals Onshape assembly mass", PASS if dm <= cfg.tol("mass", "aggregate_mass_rel") else FAIL,
              f"per-part aggregate {ms.total_cad.mass:.6f} kg vs assembly endpoint {asm.mass:.6f} kg (relative {dm:.2e}). "
              "Confirms the assembly endpoint honours part mass overrides.")
        c.add("MASS-AGG-02", "Mass", "Aggregate COM equals Onshape assembly COM", PASS if dc <= cfg.tol("mass", "aggregate_com_mm") else FAIL,
              f"|delta COM| = {dc:.5f} mm; COM in base_link {np.round(ms.total_cad.com * 1000, 3).tolist()} mm")
        c.add("MASS-AGG-03", "Mass", "Aggregate inertia (parallel-axis) equals Onshape assembly inertia",
              PASS if di <= cfg.tol("mass", "aggregate_inertia_rel") else FAIL, f"relative Frobenius difference {di:.2e}")
        if ms.onshape_assembly_missing_count is not None:
            n_missing = len(ms.missing_parts)
            c.add("MASS-07", "Mass", "Missing-mass count agrees with Onshape", PASS if n_missing == ms.onshape_assembly_missing_count else WARN,
                  f"pipeline {n_missing}, Onshape massMissingCount {ms.onshape_assembly_missing_count}")
    link_sum = sum(lm.body.mass for lm in ms.links.values())
    supp = sum(float(i["mass_kg"]) for i in ms.supplemental_defined)
    assigned = [p for lm in ms.links.values() for p in lm.parts]
    dup = sorted({p for p in assigned if assigned.count(p) > 1})
    ok = abs(link_sum - (ms.total_cad.mass + supp)) < 1e-9 and not dup
    c.add("MASS-04", "Mass", "No double counting (each part in exactly one link; sub-assembly occurrences not counted)", PASS if ok else FAIL,
          f"sum of link masses {link_sum:.6f} kg = CAD parts {ms.total_cad.mass:.6f} kg + supplemental {supp:.6f} kg" + (f"; duplicated: {dup}" if dup else ""))
    c.add("MASS-05", "Mass", "Omitted minor hardware: every item defined or an accepted omission", WARN if ms.supplemental_undefined else PASS,
          f"{len(ms.supplemental_defined)} defined, {len(ms.supplemental_accepted)} accepted omissions (D-5, no invented mass: "
          + "; ".join(str(i.get("name")) for i in ms.supplemental_accepted) + f"), {len(ms.supplemental_undefined)} undefined"
          + (": " + "; ".join(str(i.get("name")) for i in ms.supplemental_undefined) if ms.supplemental_undefined else "")
          + f", {len(ms.supplemental_excluded)} excluded (" + "; ".join(str(i.get("name")) for i in ms.supplemental_excluded) + ")")
    c.add("MASS-06", "Mass", "Nominal CAD inertial model ready for integration (D-5)", PASS if ms.complete else FAIL,
          "every included CAD part has mass; omitted minor hardware is an accepted approximation; electronics/printed parts use "
          "uniform-density distributions (accepted, D-5.5). Physical validation outstanding (CAL-MASS-01)." if ms.complete else
          "included CAD parts without mass: " + ", ".join(ms.missing_parts))


def _nav_checks(c: _Collector, ex: Extraction) -> None:
    mob = ex.mobility
    if mob is None or mob.footprint is None:
        c.add("NAV-01", "Navigation", "Candidate footprint", NOT_TESTED, "envelope unavailable")
        return
    fp = mob.footprint
    c.add("NAV-01", "Navigation", "Footprint polygon contains the full projected robot envelope", PASS if fp.contains_all_points else FAIL,
          f"{len(fp.polygon)} vertices, margin {fp.margin_m} m, circumscribed radius {fp.circumscribed_radius_m:.4f} m")
    c.add("NAV-02", "Navigation", "Every part contributed to the envelope", WARN if mob.envelope_missing else PASS,
          ("missing geometry: " + ", ".join(mob.envelope_missing)) if mob.envelope_missing else "all parts contributed (wheels/caster as exact cylinders, others as part boxes)")
    radius_vals = ex.existing_params.get("robot_radius") or []
    if radius_vals:
        r = float(radius_vals[0].value)
        under = r < fp.circumscribed_radius_m
        c.add("NAV-02B", "Navigation", "ACTIVE Nav2 robot_radius vs the CAD envelope (motivation for D-4)", PASS,
              f"active robot_radius {r} m vs CAD circumscribed radius {fp.circumscribed_radius_m:.4f} m about base_link"
              + (" - the active circle UNDER-estimates the robot (front reaches x = %.3f m); the candidate replaces it with the "
                 "polygon (NAV-03..08)." % mob.extents["forward_m"] if under else ""))


CALIBRATION_ITEMS = [
    ("CAL-ODOM-01", "Effective wheel radius under load (straight-line floor test)"),
    ("CAL-ODOM-02", "Effective wheel separation / track width (rotation test / UMBmark)"),
    ("CAL-ENC-01", "Encoder ticks per wheel revolution (marked-rotation test); not a CAD quantity"),
    ("CAL-LIDAR-01", "RPLidar A1 angular zero reference and scan direction in ROS LaserScan"),
    ("CAL-IMU-01", "BNO055 data axes, orientation quaternion, angular-velocity and acceleration conventions vs imu_link "
                   "(mounting orientation itself is owner-confirmed, D-9)"),
    ("CAL-MIC-01", "XVF3800 direction-of-arrival sign and angular offset vs mic_link +X"),
    ("CAL-CAM-01", "OAK-D optical boresight / extrinsics vs CAD (factory stereo calibration authoritative; 5 deg pitch owner-confirmed)"),
    ("CAL-THERM-01", "MLX90640 (55 deg) optical boresight and extrinsics (5 deg pitch owner-confirmed)"),
    ("CAL-MASS-01", "As-built total mass / COM vs the nominal CAD inertial model"),
    ("CAL-DYN-01", "Simulated vs physical dynamics (acceleration, turning, caster behaviour)"),
]


def _calibration_items(c: _Collector) -> None:
    for cid, title in CALIBRATION_ITEMS:
        c.add(cid, "Physical calibration", title, NOT_TESTED, "Requires physical measurement on the robot; outstanding "
              "(engineering approval of the nominal value is not a calibration).")
    c.add("CAL-NOIR-01", "Physical calibration", "NoIR camera mount (legacy)", NA, "NoIR excluded from the hardware baseline (D-2).")


def summarize(checks: list[Check]) -> dict[str, int]:
    out = {s: 0 for s in STATUS_ORDER}
    for chk in checks:
        out[chk.status] = out.get(chk.status, 0) + 1
    return out


def integration_ready(ex: Extraction, checks: list[Check]) -> tuple[bool, list[str]]:
    """Integration readiness: no FAIL in CAD-derived checks and no missing required frames."""
    blocking = [f"{chk.id}: {chk.title} - {chk.detail}" for chk in checks if chk.status == FAIL]
    return (not blocking), blocking
