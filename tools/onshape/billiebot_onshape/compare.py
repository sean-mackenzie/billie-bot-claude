"""Comparison of the current software geometry with the CAD baseline (read-only).

Legacy repositories (pre-application) are compared parameter by parameter against the literal xacro
and ROS parameter values (the original D-1..D-10 migration). Integrated repositories (after `apply`)
are compared against the operational geometry.yaml - frames, drive geometry, the five collision
primitives, per-link inertials, both Nav2 footprints and padding, the hardware profile - so that a
comparison against the same CAD version reports no changes instead of repeating the migration.
Unresolvable current values are reported with severity "unresolved", never as matches."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from .extraction import Extraction
from .existing import OPERATIONAL_GEOMETRY, ExistingValue
from .frames import EXCLUDED, REQUIRED_MISSING
from .transforms import rotation_angle_between, rpy_to_matrix

NO_CHANGE = "no change"
UPDATE = "update to CAD nominal (approved; in candidate)"
ADD = "add (approved; in candidate)"
RETAIN = "retain existing; no CAD value available"
DEFER = "review; do not change yet"
EXCLUDE = "remove from the current hardware profile; legacy opt-in only (D-2)"
UNRESOLVED = "review: current software value could not be resolved"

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
    if abs_diff < 1e-6:   # below the stored representation (1 nm in metres, 1e-6 deg, 1e-6 kg): no change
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
        if ex.repo_mode == "integrated" and spec.excluded:
            comp_cfg = ((ex.operational_geometry or {}).get("hardware_profile") or {}).get("components", {}).get(spec.hardware or "", {})
            if existing is None and comp_cfg.get("status") == "excluded":
                rows.append(DiffRow(comp, f"{spec.ros_frame} (excluded hardware)", "", "excluded; not in operational geometry",
                                    "excluded", None, None, OPERATIONAL_GEOMETRY, "billiebot_description/config/legacy/noir_camera.yaml (opt-in)",
                                    NO_CHANGE, "none", False, "already excluded (D-2); the isolated legacy opt-in pose is intentional"))
            else:
                rows.append(DiffRow(comp, f"{spec.ros_frame} (excluded hardware)", "", "present in operational geometry" if existing else
                                    f"profile status {comp_cfg.get('status')!r}", "excluded", None, None, OPERATIONAL_GEOMETRY, GEOMETRY_TARGET,
                                    EXCLUDE, "major", True, "operational configuration does not match the excluded hardware profile"))
            continue
        if existing is not None and existing.unresolved:
            rows.append(DiffRow(comp, f"{spec.ros_frame} pose", "mm, deg", "", "" if res is None or res.pose is None else
                                f"{_fmt(res.pose.xyz_mm, 3)} / {_fmt(res.pose.rpy_deg, 4)}", None, None, existing.source, GEOMETRY_TARGET,
                                UNRESOLVED, "unresolved", True, existing.unresolved))
            continue
        if existing is None and ex.repo_mode == "integrated":
            rows.append(DiffRow(comp, f"{spec.ros_frame} pose (xyz mm / rpy deg)", "mm, deg", "(missing from operational geometry)",
                                "" if res is None or res.pose is None else f"{_fmt(res.pose.xyz_mm, 3)} / {_fmt(res.pose.rpy_deg, 4)}",
                                None, None, OPERATIONAL_GEOMETRY, GEOMETRY_TARGET, ADD, "major", True,
                                "frame expected by the robot description is absent from the operational geometry"))
            continue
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
        if existing.value.get("calibrated"):
            parent_note = (f"calibrated pose active ({_fmt(np.asarray(existing.value['active_xyz'], float) * 1000, 3)} mm) and retained; "
                           "the CAD nominal is compared with the recorded nominal")
        if existing.value.get("parent") and existing.value.get("parent") != spec.parent:
            parent_note = (parent_note + "; " if parent_note else "") + \
                f"existing parent {existing.value.get('parent')!r} differs from mapped parent {spec.parent!r}"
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

    if ex.repo_mode == "integrated":
        return rows + _integrated_rows(ex, th_t, th_r, th_l, th_m)

    # ---- scalar parameters (legacy architecture) -------------------------------------------------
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


# --------------------------------------------------------------------------------------------
# Integrated (post-application) architecture
# --------------------------------------------------------------------------------------------


def parse_polygon(value: Any) -> np.ndarray:
    """Nav2 footprint (YAML string or list) -> validated (n, 2) float array. Raises ValueError."""
    import yaml

    data = yaml.safe_load(value) if isinstance(value, str) else value
    if not isinstance(data, list) or len(data) < 3 or not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in data):
        raise ValueError(f"footprint is not a list of >= 3 [x, y] vertices: {value!r}")
    arr = np.asarray(data, dtype=float)
    if not np.all(np.isfinite(arr)):
        raise ValueError("footprint has non-finite coordinates")
    return arr


def polygon_distance(a: np.ndarray, b: np.ndarray) -> float | None:
    """Largest vertex displacement between two polygons under the best cyclic alignment (either
    orientation); None when the vertex counts differ."""
    if len(a) != len(b):
        return None
    best = math.inf
    for cand in (b, b[::-1]):
        for shift in range(len(cand)):
            best = min(best, float(np.max(np.linalg.norm(a - np.roll(cand, shift, axis=0), axis=1))))
    return best


def _scalar_row(comp, pid, unit, existing: ExistingValue, cad_val, th, scale=1000.0, note=""):
    if existing.unresolved:
        return DiffRow(comp, pid, unit, "", "" if cad_val is None else round(float(cad_val), 6), None, None, existing.source,
                       GEOMETRY_TARGET, UNRESOLVED, "unresolved", True, existing.unresolved)
    if cad_val is None:
        return DiffRow(comp, pid, unit, existing.value, "", None, None, existing.source, GEOMETRY_TARGET, RETAIN, "n/a", True, note)
    d = abs(float(cad_val) - float(existing.value))
    sev = _severity(d * scale, th)
    return DiffRow(comp, pid, unit, float(existing.value), round(float(cad_val), 6), round(d, 6), _round(_rel(d, float(existing.value))),
                   existing.source, GEOMETRY_TARGET, _action(sev), sev, sev in ("minor", "major"), note)


def _integrated_rows(ex: Extraction, th_t, th_r, th_l, th_m) -> list[DiffRow]:
    from .existing import OPERATIONAL_GEOMETRY as OG
    from .generate import effective_drive

    rows: list[DiffRow] = []
    geom = ex.operational_geometry or {}
    if ex.operational_problem:
        rows.append(DiffRow("Operational geometry", "geometry.yaml", "", "", "", None, None, OG, OG, UNRESOLVED, "unresolved", True,
                            ex.operational_problem))
    mob = ex.mobility
    cad = {}
    if mob is not None:
        cad = {"wheel_radius": mob.wheel_radius_m, "wheel_separation": mob.wheel_separation_m, "wheel_width": mob.left.width_m,
               "caster_radius": mob.caster.radius_m}
    effective = effective_drive(geom) if geom else {}
    calibration = ((geom.get("drive_geometry") or {}).get("calibration") or {})
    meta = {e["id"]: e for e in ex.config.existing.get("parameters") or []}
    for pid in ("wheel_radius", "wheel_separation", "wheel_width", "caster_radius"):
        comp, unit = meta.get(pid, {}).get("component", pid), meta.get(pid, {}).get("unit", "m")
        for val in ex.existing_params.get(pid) or []:
            if val.file == OG:   # nominal in the operational geometry vs CAD nominal
                rows.append(_scalar_row(comp, f"{pid} (nominal, {val.locator})", unit, val, cad.get(pid), th_l,
                                        note="nominal CAD value recorded in the operational geometry"))
            else:                # effective value in a ROS parameter file vs what the operational geometry prescribes
                expected = effective.get(pid)
                calibrated = calibration.get(pid) is not None
                if val.unresolved or expected is None:
                    rows.append(DiffRow(comp, f"{pid} (effective, {val.locator})", unit, val.value, expected, None, None, val.source,
                                        val.file, UNRESOLVED, "unresolved", True, val.unresolved or "no effective value in geometry.yaml"))
                    continue
                d = abs(float(val.value) - float(expected))
                ok = d <= 1e-9
                rows.append(DiffRow(comp, f"{pid} (effective, {val.locator})", unit, float(val.value), float(expected), round(d, 9), None,
                                    val.source, val.file, NO_CHANGE if ok else "re-sync from geometry.yaml (sync-check)",
                                    "none" if ok else "major", not ok,
                                    ("calibrated effective value (precedence over nominal)" if calibrated else "effective = nominal (no calibration)")
                                    + ("" if ok else "; ROS parameter file out of sync with the operational geometry")))
    # Collision primitives (operational vs CAD-derived)
    op_prims = ((geom.get("collision_geometry") or {}).get("primitives")) or {}
    cad_prims = {p.name: p for p in (ex.collision.primitives if ex.collision else [])}
    for name in sorted(set(op_prims) | set(cad_prims)):
        o, c = op_prims.get(name), cad_prims.get(name)
        if o is None or c is None:
            rows.append(DiffRow("Collision model", name, "mm", "absent" if o is None else o.get("type"), "absent" if c is None else c.type,
                                None, None, OG, GEOMETRY_TARGET, UPDATE, "major", True, "primitive present on only one side"))
            continue
        dims_o = o.get("size") or [o.get("radius"), o.get("length")]
        dims_c = list(c.size) if c.type == "box" else [c.radius, c.length]
        dims_o = [v for v in dims_o if v is not None]
        dims_c = [v for v in dims_c if v is not None]
        if o.get("type") != c.type or len(dims_o) != len(dims_c):
            rows.append(DiffRow("Collision model", name, "", o.get("type"), c.type, None, None, OG, GEOMETRY_TARGET, UPDATE, "major", True,
                                "primitive type changed"))
            continue
        d_dim = max(abs(float(a) - float(b)) for a, b in zip(dims_o, dims_c)) * 1000
        d_org = float(np.linalg.norm(np.asarray(o["xyz"], float) - c.xyz)) * 1000
        d_rot = math.degrees(rotation_angle_between(rpy_to_matrix(*o["rpy"]), rpy_to_matrix(*c.rpy)))
        sev = max((_severity(d_dim, th_l), _severity(d_org, th_t), _severity(d_rot, th_r)), key=_SEV_ORDER.index)
        rows.append(DiffRow("Collision model", f"{name} ({o.get('type')}: dims / origin / rotation)", "mm, deg",
                            f"{_fmt(np.asarray(dims_o, float) * 1000, 2)} @ {_fmt(np.asarray(o['xyz'], float) * 1000, 2)}",
                            f"{_fmt(np.asarray(dims_c, float) * 1000, 2)} @ {_fmt(c.xyz * 1000, 2)}",
                            round(max(d_dim, d_org), 4), None, OG, GEOMETRY_TARGET, _action(sev), sev, sev in ("minor", "major"),
                            f"max dimension change {d_dim:.4f} mm, origin {d_org:.4f} mm, rotation {d_rot:.4f} deg"))
    # Rigid-body inertials
    op_links = ((geom.get("inertial_model") or {}).get("links")) or {}
    cad_links = ex.mass.links if ex.mass else {}
    for link in sorted(set(op_links) | set(cad_links)):
        o, c = op_links.get(link), cad_links.get(link)
        if o is None or c is None:
            rows.append(DiffRow("Inertial model", f"{link} inertial", "kg", "absent" if o is None else o.get("mass"),
                                "absent" if c is None else round(c.body.mass, 6), None, None, OG, GEOMETRY_TARGET, UPDATE, "major", True,
                                "rigid body present on only one side"))
            continue
        from .inertial import tensor_from_dict
        dm = abs(float(o["mass"]) - c.body.mass)
        dcom = float(np.linalg.norm(np.asarray(o["com"], float) - c.body.com)) * 1000
        I_o = tensor_from_dict(o["inertia"])
        di = float(np.linalg.norm(I_o - c.body.inertia)) / max(float(np.linalg.norm(c.body.inertia)), 1e-30)
        sev_i = "none" if di < 1e-9 else "info" if di < 1e-3 else "minor" if di < 0.05 else "major"   # stored to ~1e-11 relative
        sev = max((_severity(dm, th_m), _severity(dcom, th_t), sev_i), key=_SEV_ORDER.index)
        rows.append(DiffRow("Inertial model", f"{link} inertial (mass / COM / tensor)", "kg, mm", f"{float(o['mass']):.6f}",
                            f"{c.body.mass:.6f}", round(dm, 9), _round(_rel(dm, float(o["mass"]))), OG, GEOMETRY_TARGET, _action(sev), sev,
                            sev in ("minor", "major"), f"COM change {dcom:.4f} mm, inertia tensor relative change {di:.2e}"))
    sensor_links = [lk for lk in ("laser_frame", "oakd_link", "thermal_link", "mic_link", "imu_link") if lk not in op_links and lk not in cad_links]
    if sensor_links:
        rows.append(DiffRow("Inertial model", "fixed sensor links", "", "allocated to chassis", "allocated to chassis", None, None, OG,
                            GEOMETRY_TARGET, NO_CHANGE, "none", False,
                            f"{', '.join(sensor_links)} carry no separate inertial; their mass is in the chassis rigid body (D-5)"))
    # Nav2 footprints and padding
    poly = None if mob is None or mob.footprint is None else np.round(np.asarray(mob.footprint.polygon, float), 4)
    for val in ex.existing_params.get("footprint") or []:
        cm = val.locator.split(".")[0]
        try:
            if val.unresolved:
                raise ValueError(val.unresolved)
            arr = parse_polygon(val.value)
        except (ValueError, TypeError) as exc:
            rows.append(DiffRow("Nav2 costmaps", f"footprint ({cm})", "m", str(val.value)[:60], "", None, None, val.source, val.file,
                                UNRESOLVED, "unresolved", True, f"cannot parse footprint: {exc}"))
            continue
        dist = None if poly is None else polygon_distance(arr, poly)
        if dist is None:
            rows.append(DiffRow("Nav2 costmaps", f"footprint ({cm})", "m", f"{len(arr)} vertices", "" if poly is None else f"{len(poly)} vertices",
                                None, None, val.source, val.file, UPDATE if poly is not None else RETAIN, "major" if poly is not None else "n/a",
                                True, "vertex count differs: polygon geometry changed"))
            continue
        sev = "none" if dist <= 5e-5 else _severity(dist * 1000, th_t)
        rows.append(DiffRow("Nav2 costmaps", f"footprint ({cm})", "m", f"{len(arr)} vertices", f"{len(poly)} vertices", round(dist, 6), None,
                            val.source, val.file, _action(sev), sev, sev in ("minor", "major"),
                            "largest vertex displacement under the best cyclic alignment (4-decimal Nav2 representation)"))
    want_pad = float((ex.config.validation.get("navigation") or {}).get("footprint_padding_m", 0.01))
    for val in ex.existing_params.get("footprint_padding") or []:
        cm = val.locator.split(".")[0]
        if val.unresolved or val.value is None:
            rows.append(DiffRow("Nav2 costmaps", f"footprint_padding ({cm})", "m", "", want_pad, None, None, val.source, val.file,
                                UNRESOLVED, "unresolved", True, val.unresolved or "not set"))
            continue
        d = abs(float(val.value) - want_pad)
        rows.append(DiffRow("Nav2 costmaps", f"footprint_padding ({cm})", "m", float(val.value), want_pad, round(d, 6), None, val.source,
                            val.file, NO_CHANGE if d < 1e-12 else UPDATE, "none" if d < 1e-12 else "major", d >= 1e-12, ""))
    for val in ex.existing_params.get("robot_radius") or []:
        rows.append(DiffRow("Nav2 costmaps", f"robot_radius ({val.locator.split('.')[0]})", "m", val.value, "(retired)", None, None, val.source,
                            val.file, "retire: the footprint polygon supersedes it (D-4)", "major", True, "robot_radius still set"))
    # Hardware profile
    op_hw = ((geom.get("hardware_profile") or {}).get("components")) or {}
    for key, comp in sorted(ex.config.hardware_components().items()):
        cur = (op_hw.get(key) or {}).get("status")
        want = comp.get("status")
        ok = cur == want
        rows.append(DiffRow("Hardware profile", key, "", cur or "(absent)", want, None, None, OG, GEOMETRY_TARGET,
                            NO_CHANGE if ok else UPDATE, "none" if ok else "major", not ok, comp.get("label", "")))
    return rows


_SEV_ORDER = ["none", "n/a", "info", "minor", "major", "unresolved", "blocking"]
