"""Comparison of the current software geometry with the CAD baseline (read-only)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from .extraction import Extraction
from .frames import EXCLUDED, REQUIRED_MISSING
from .transforms import rotation_angle_between, rpy_to_matrix

NO_CHANGE = "no change"
UPDATE = "update to CAD nominal (approved; in candidate)"
ADD = "add (approved; in candidate)"
RETAIN = "retain existing; no CAD value available"
DEFER = "review; do not change yet"
EXCLUDE = "remove from the current hardware profile; legacy opt-in only (D-2)"

GEOMETRY_TARGET = "billiebot_ws/src/billiebot_description/config/geometry.yaml (read by candidate xacro)"


@dataclass
class DiffRow:
    component: str
    parameter: str
    unit: str
    existing_value: Any
    cad_value: Any
    absolute_difference: float | None
    relative_difference: float | None
    source_file: str
    target: str
    proposed_action: str
    severity: str
    review_required: bool
    notes: str = ""


def _severity(abs_diff: float | None, thresholds: dict[str, float]) -> str:
    if abs_diff is None:
        return "n/a"
    if abs_diff < 1e-9:
        return "none"
    if abs_diff < thresholds["info"]:
        return "info"
    if abs_diff < thresholds["minor"]:
        return "minor"
    return "major"


def _rel(abs_diff: float | None, existing: float | None) -> float | None:
    if abs_diff is None or existing is None or abs(existing) < 1e-12:
        return None  # undefined for a zero (or missing) existing value
    return abs_diff / abs(existing)


def _action(sev: str) -> str:
    return NO_CHANGE if sev in ("none", "info") else UPDATE


def compare(ex: Extraction) -> list[DiffRow]:
    cmp_cfg = ex.config.validation.get("comparison") or {}
    th_t = cmp_cfg.get("translation_mm", {"info": 1.0, "minor": 5.0})
    th_r = cmp_cfg.get("rotation_deg", {"info": 0.5, "minor": 2.0})
    th_l = cmp_cfg.get("length_mm", {"info": 0.5, "minor": 2.0})
    th_m = cmp_cfg.get("mass_kg", {"info": 0.005, "minor": 0.05})
    rows: list[DiffRow] = []

    # ---- frame poses ---------------------------------------------------------------------------
    for spec in ex.config.frames:
        if spec.urdf not in ("consumed", "new", "derived") or not spec.ros_frame or spec.parent is None:
            continue
        res = ex.frames.get(spec.key)
        existing = ex.existing_frames.get(spec.key)
        comp = spec.component
        if spec.urdf == "derived":
            continue  # optical joints are validated (SEN-OPT*), not replaced
        if existing is None:
            if res is not None and res.pose is not None:
                rows.append(DiffRow(comp, f"{spec.ros_frame} pose (xyz mm / rpy deg)", "mm, deg", "",
                                    f"{_fmt(res.pose.xyz_mm, 3)} / {_fmt(res.pose.rpy_deg, 4)}", None, None,
                                    "(not defined in current software)", GEOMETRY_TARGET, ADD, "major", True,
                                    spec.notes or "new frame"))
            continue
        ex_xyz = np.asarray(existing.value.get("xyz") or [0, 0, 0], float) * 1000.0
        ex_rpy = np.asarray(existing.value.get("rpy") or [0, 0, 0], float)
        if spec.excluded:
            for i, axis in enumerate("xyz"):
                rows.append(DiffRow(comp, f"{spec.ros_frame}.{axis}", "mm", round(float(ex_xyz[i]), 4), "", None, None, existing.source,
                                    "billiebot_description/config/legacy/noir_camera.yaml (opt-in use_noir:=true)", EXCLUDE, "n/a", False,
                                    "excluded hardware: absent from CAD by design; legacy pose isolated from geometry.yaml"))
            continue
        if res is None or res.pose is None:
            missing = res is not None and res.status == REQUIRED_MISSING
            for i, axis in enumerate("xyz"):
                rows.append(DiffRow(comp, f"{spec.ros_frame}.{axis}", "mm", round(float(ex_xyz[i]), 4), "", None, None, existing.source,
                                    GEOMETRY_TARGET, RETAIN, "blocking" if missing else "n/a", True,
                                    f"{spec.connector} missing from the CAD assembly; existing value is a provisional placeholder"))
            continue
        cad_xyz = res.pose.xyz_mm
        parent_note = ""
        if existing.value.get("parent") and existing.value.get("parent") != spec.parent:
            parent_note = f"existing parent {existing.value.get('parent')!r} differs from mapped parent {spec.parent!r}"
        for i, axis in enumerate("xyz"):
            d = abs(float(cad_xyz[i] - ex_xyz[i]))
            sev = _severity(d, th_t)
            rows.append(DiffRow(comp, f"{spec.ros_frame}.{axis}", "mm", round(float(ex_xyz[i]), 4), round(float(cad_xyz[i]), 4),
                                round(d, 4), _round(_rel(d, float(ex_xyz[i]))), existing.source, GEOMETRY_TARGET,
                                _action(sev), sev, sev in ("minor", "major"), parent_note))
        ang = math.degrees(rotation_angle_between(rpy_to_matrix(*ex_rpy), res.pose.R))
        sev = _severity(ang, th_r)
        note = "geodesic angle between orientations (not Euler subtraction)"
        if res.cad_spin_about_axis_deg is not None:
            note += f"; orientation rebuilt from axle axis (CAD spin {res.cad_spin_about_axis_deg:+.3f} deg ignored)"
        rows.append(DiffRow(comp, f"{spec.ros_frame}.orientation", "deg",
                            f"rpy {_fmt(np.degrees(ex_rpy), 4)}", f"rpy {_fmt(res.pose.rpy_deg, 4)}",
                            round(ang, 4), None, existing.source, GEOMETRY_TARGET, _action(sev), sev, sev in ("minor", "major"), note))

    # ---- scalar parameters -----------------------------------------------------------------------
    mob = ex.mobility
    ms = ex.mass
    cad: dict[str, Any] = {}
    if mob is not None:
        cad["wheel_radius"] = mob.wheel_radius_m
        cad["wheel_separation"] = mob.wheel_separation_m
        cad["wheel_width"] = mob.left.width_m if mob.left.width_m is not None else None
        cad["caster_radius"] = mob.caster.radius_m
        plates = [pl for pl in (ex.collision.plates if ex.collision else []) if pl.center is not None]
        if plates:
            cad["chassis_box_size"] = {pl.name: pl.size for pl in plates}
            cad["chassis_box_center"] = {pl.name: pl.center for pl in plates}
        if mob.footprint is not None:
            cad["robot_radius"] = mob.footprint.circumscribed_radius_m
            cad["footprint"] = mob.footprint.polygon
    if ms is not None:
        for link, key in (("chassis", "chassis_mass"), ("laser_frame", "laser_frame_mass"), ("oakd_link", "oakd_link_mass"),
                          ("mic_link", "mic_link_mass"), ("left_wheel", "wheel_mass"), ("caster_wheel", "caster_mass")):
            if link in ms.links:
                cad[key] = ms.links[link].body.mass

    meta = {e["id"]: e for e in ex.config.existing.get("parameters") or []}
    for pid, values in ex.existing_params.items():
        entry = meta.get(pid, {})
        comp, unit = entry.get("component", pid), entry.get("unit", "")
        cad_val = cad.get(pid)
        if not values:
            if cad_val is not None and pid == "footprint":
                rows.append(DiffRow(comp, "footprint", "m", "", _fmt_poly(cad_val), None, None,
                                    "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml", "nav2_params.yaml local/global costmap `footprint`",
                                    ADD, "major", True, "CAD convex hull of the projected robot (D-4); replaces the circular robot_radius"))
            continue
        for val in values:
            rows.append(_param_row(pid, comp, unit, val, cad_val, th_l, th_m, mob))
    return rows


def _param_row(pid: str, comp: str, unit: str, val, cad_val, th_l, th_m, mob) -> DiffRow:
    target = {"operational": val.file, "description": GEOMETRY_TARGET, "simulation": GEOMETRY_TARGET}.get(val.role, val.file)
    if pid in ("chassis_box_size", "chassis_box_center"):
        ex_v = np.asarray(val.value, float)
        if cad_val is None:
            return DiffRow(comp, pid, "mm", _fmt(ex_v * 1000, 2), "", None, None, val.source, target, RETAIN, "n/a", True)
        text = "; ".join(f"{k.replace('chassis_', '').replace('_collision', '')} {_fmt(np.asarray(v) * 1000, 2)}" for k, v in cad_val.items())
        return DiffRow(comp, f"{pid} ({val.locator})", "mm", _fmt(ex_v * 1000, 2), text, None, None, val.source, target,
                       "replace the single box by the two CAD plate boxes (approved D-7; in candidate)", "major", True,
                       "five-primitive model: no all-enclosing box; plates from the named CAD parts")
    if pid.endswith("_mass"):
        ex_v = float(val.value) if val.value is not None else None
        if ex_v is None:
            return DiffRow(comp, pid, unit, ex_v, "", None, None, val.source, target, RETAIN, "n/a", True)
        if cad_val is None:
            return DiffRow(comp, f"{pid} ({val.locator})", unit, ex_v, "(in chassis)", None, None, val.source, target,
                           "remove the placeholder sensor-link inertial; the CAD mass is part of the chassis inertial (approved D-5)", "major", True,
                           "fixed sensors are allocated to the chassis rigid body (no double counting)")
        d = abs(cad_val - ex_v)
        sev = _severity(d, th_m)
        return DiffRow(comp, f"{pid} ({val.locator})", unit, ex_v, round(cad_val, 6), round(d, 6), _round(_rel(d, ex_v)), val.source, target,
                       "replace with the CAD inertial (approved D-5; in candidate)" if sev != "none" else NO_CHANGE, sev, sev in ("minor", "major"),
                       "nominal CAD inertial model: mass, COM and full inertia tensor per link")
    if pid == "robot_radius":
        ex_v = float(val.value)
        d = None if cad_val is None else abs(cad_val - ex_v)
        return DiffRow(comp, f"{pid} ({val.locator})", unit, ex_v, None if cad_val is None else round(cad_val, 4),
                       None if d is None else round(d, 4), _round(_rel(d, ex_v)), val.source, val.file,
                       "replace by `footprint` polygon (approved D-4; in candidate)", "major" if (cad_val or 0) > ex_v else "info", True,
                       "CAD value = circumscribed radius of the CAD footprint about base_link; base_link is near the REAR of the robot, so a circle is a poor fit")
    ex_v = float(val.value) if not isinstance(val.value, list) else float(val.value[0])
    if cad_val is None:
        return DiffRow(comp, f"{pid} ({val.locator})", unit, ex_v, "", None, None, val.source, target, RETAIN, "n/a", True)
    d = abs(float(cad_val) - ex_v)
    sev = _severity(d * 1000.0, th_l)
    note = ""
    if pid == "wheel_radius":
        note = "nominal CAD radius; the effective radius under load is a calibration quantity (CAL-ODOM-01)"
    elif pid == "wheel_separation":
        note = "centre-to-centre of the wheel mid-planes; effective track width is a calibration quantity (CAL-ODOM-02)"
    elif pid == "caster_radius":
        note = "existing value is an equivalent sphere placed above the true caster; CAD caster wheel r = 12 mm at its real centre"
    return DiffRow(comp, f"{pid} ({val.locator})", unit, ex_v, round(float(cad_val), 6), round(d, 6), _round(_rel(d, ex_v)),
                   val.source, target, _action(sev), sev, sev in ("minor", "major"), note)


def _fmt(values, nd: int) -> str:
    return "[" + ", ".join(f"{float(v):.{nd}f}" for v in values) + "]"


def _fmt_poly(poly) -> str:
    return "[" + ", ".join(f"[{p[0]:.4f}, {p[1]:.4f}]" for p in poly) + "]"


def _round(v: float | None, nd: int = 6) -> float | None:
    return None if v is None else round(v, nd)
