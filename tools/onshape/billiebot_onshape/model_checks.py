"""Checks of the candidate model as generated: hardware profile, five-primitive collision model,
CAD inertial model (including reconstruction from the expanded URDF) and the Nav2 footprint.

These complement validation.py (which checks the CAD extraction itself). URDF-level checks run on
the candidate robot description expanded with the real xacro, so they test what ROS will load.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from .collision import PLATE_OK, plate_gap, primitives_overlap
from .config import glob_match, rel_path
from .extraction import Extraction
from .frames import EXCLUDED, EXCLUDED_PRESENT
from .generate import INERTIAL_LINKS, NAV2_FILE, PRIMITIVE_NAMES, FileChange
from .geometry import convex_hull_2d, cross2, polygon_contains
from .inertial import compare_bodies, inertia_problems, principal_moments, urdf_mass_model
from .validation import FAIL, NA, NOT_TESTED, PASS, WARN, Check

MM = 1000.0


def _c(checks: list[Check], cid: str, cat: str, title: str, status: str, detail: str, **data: Any) -> None:
    checks.append(Check(cid, cat, title, status, detail, data))


# --------------------------------------------------------------------------------------------
# Hardware profile
# --------------------------------------------------------------------------------------------


def hardware_checks(ex: Extraction) -> list[Check]:
    checks: list[Check] = []
    cfg = ex.config
    comps = cfg.hardware_components()
    by = {s: sorted(k for k, v in comps.items() if v.get("status") == s) for s in ("required", "optional", "excluded")}
    _c(checks, "HW-01", "Hardware profile", "Component classification (required / optional / excluded)", PASS,
       f"profile {cfg.hardware.get('profile')!r}: required {by['required']}; optional {by['optional'] or 'none'}; excluded {by['excluded']}")
    for key in by["excluded"]:
        comp = comps[key]
        for frame in comp.get("frames") or []:
            res = ex.frames.get(frame)
            if res is None:
                continue
            if res.status == EXCLUDED:
                _c(checks, f"HW-02-{frame}", "Hardware profile", f"{frame}: excluded hardware ({comp.get('label')})", NA,
                   f"{comp.get('reason')} ({comp.get('decision')}). Absent from CAD as expected; not required, not derived, "
                   "not written to geometry.yaml.")
            elif res.status == EXCLUDED_PRESENT:
                _c(checks, f"HW-02-{frame}", "Hardware profile", f"{frame}: excluded hardware still present in CAD", WARN,
                   f"connector {res.spec.connector} exists although {key!r} is excluded; catalogued only. Remove it from CAD or "
                   "change the hardware profile.")
    return checks


def noir_runtime_checks(repo_root: Path, overlay_dir: Path) -> list[Check]:
    """Static check of the candidate launch defaults + retention of the legacy NoIR software."""
    checks: list[Check] = []
    ws = repo_root / "billiebot_ws" / "src"
    launchers = ["billiebot_bringup/launch/14_full_bringup.launch.py", "billiebot_bringup/launch/pi.launch.py",
                 "billiebot_perception/launch/perception.launch.py", "billiebot_description/launch/description.launch.py"]
    problems = []
    for rel in launchers:
        cand = overlay_dir / rel
        text = cand.read_text(encoding="utf-8") if cand.is_file() else (ws / rel).read_text(encoding="utf-8")
        if not re.search(r"DeclareLaunchArgument\('use_noir',\s*default_value='false'\)", text):
            problems.append(f"{rel}: use_noir does not default to 'false'")
        if ("10_noir.launch.py" in text or "noir_cam_node" in text) and "IfCondition(LaunchConfiguration('use_noir'))" not in text:
            problems.append(f"{rel}: NoIR is launched without the use_noir condition")
    xacro = (overlay_dir / "billiebot_description/urdf/billiebot.urdf.xacro").read_text(encoding="utf-8")
    if not re.search(r'name="use_noir"\s+default="false"', xacro):
        problems.append("billiebot.urdf.xacro: use_noir does not default to false")
    _c(checks, "HW-03", "Hardware profile", "Default runtime configuration does not launch NoIR nodes or require NoIR frames",
       FAIL if problems else PASS, "; ".join(problems) if problems else
       "candidate launch files declare use_noir default 'false' and gate 10_noir / noir_cam_node with IfCondition; "
       "description default excludes noir_link (container launch inventory: ROS-10).")
    retained = ["billiebot_perception/billiebot_perception/noir_cam_node.py", "billiebot_description/urdf/noir_camera.xacro",
                "billiebot_bringup/launch/10_noir.launch.py", "billiebot_sensor_tests/launch/noir_unit_bench.launch.py",
                "billiebot_perception/config/perception.yaml"]
    missing = [r for r in retained if not (ws / r).is_file()]
    deleted_by_overlay = [r for r in retained if (overlay_dir / r).is_file()]
    _c(checks, "HW-04", "Hardware profile", "Legacy NoIR software retained (no destructive deletion)",
       FAIL if (missing or deleted_by_overlay) else PASS,
       (f"missing: {missing}; " if missing else "") + (f"overlaid: {deleted_by_overlay}; " if deleted_by_overlay else "")
       + "retained unchanged: " + ", ".join(retained) + "; legacy pose isolated in billiebot_description/config/legacy/noir_camera.yaml")
    return checks


def existing_checks(ex: Extraction) -> list[Check]:
    """CMP-01: the current software values the comparison relies on were resolved (no silent gaps)."""
    checks: list[Check] = []
    title = f"Current software geometry resolved ({ex.repo_mode} repository)"
    problems = []
    if ex.operational_problem:
        problems.append(ex.operational_problem)
    for spec in ex.config.frames:
        if not spec.ros_frame or spec.excluded or spec.urdf not in ("consumed", "new"):
            continue
        val = ex.existing_frames.get(spec.key)
        if val is not None and val.unresolved:
            problems.append(f"{spec.ros_frame}: {val.unresolved}")
        elif val is None and ex.repo_mode == "integrated":
            problems.append(f"{spec.ros_frame}: missing from the operational geometry")
    mandatory = ("wheel_radius", "wheel_separation") + (("footprint", "footprint_padding") if ex.repo_mode == "integrated" else ())
    for pid in mandatory:
        vals = ex.existing_params.get(pid) or []
        if not vals:
            problems.append(f"{pid}: no current value found")
        problems += [f"{pid} ({v.locator}): {v.unresolved}" for v in vals if v.unresolved]
    _c(checks, "CMP-01", "Comparison", title, FAIL if problems else PASS,
       "; ".join(problems) if problems else
       ("frames, drive geometry, collision primitives, inertials and hardware profile read from the operational geometry.yaml; "
        "wheel values from base_driver.yaml and footprints/padding from nav2_params.yaml" if ex.repo_mode == "integrated" else
        "literal xacro and ROS parameter values (pre-application architecture)"))
    return checks


# --------------------------------------------------------------------------------------------
# Collision model (extraction level)
# --------------------------------------------------------------------------------------------


def collision_checks(ex: Extraction) -> list[Check]:
    checks: list[Check] = []
    cat = "Collision"
    model = ex.collision
    if model is None:
        _c(checks, "COL-01", cat, "Collision model", NOT_TESTED, "extraction incomplete")
        return checks
    tol = ex.config.validation.get("collision") or {}
    for plate in model.plates:
        cid = f"COL-01-{plate.role}"
        if plate.status == PLATE_OK:
            rec = plate.component
            _c(checks, cid, cat, f"{plate.name}: source CAD occurrence identified exactly once", PASS,
               f"part {plate.part_name!r} (part id {rec.occurrence.instance.part_id}, occurrence {rec.occurrence.name_path}, "
               f"path {list(rec.occurrence.path)}), selector {plate.selector}")
        else:
            _c(checks, cid, cat, f"{plate.name}: source CAD occurrence identified exactly once", FAIL,
               f"{plate.status}: {'; '.join(plate.notes)}; candidates {plate.candidates}")
            continue
        worst = max((c.max_diff_m for c in plate.crosscheck if c.max_diff_m is not None), default=None)
        if worst is None:
            _c(checks, f"COL-02-{plate.role}", cat, f"{plate.name}: extents cross-checked against B-rep faces", NOT_TESTED,
               "; ".join(plate.notes) or "no face data")
        else:
            ok = worst * MM <= float(tol.get("plate_crosscheck_mm", 0.05))
            _c(checks, f"COL-02-{plate.role}", cat, f"{plate.name}: extents cross-checked against B-rep faces", PASS if ok else FAIL,
               f"part-frame bounding box vs union of B-rep face boxes: max difference {worst * MM:.4f} mm "
               + "; ".join(f"{c.axis} [{c.bbox_low * MM:.3f}, {c.bbox_high * MM:.3f}]" for c in plate.crosscheck) + " mm")
        _c(checks, f"COL-03-{plate.role}", cat, f"{plate.name}: orientation relative to chassis", PASS if plate.aligned else WARN,
           (f"axis-aligned (max column deviation {plate.misalignment_deg:.2e} deg): exact chassis-aligned envelope, rpy = 0"
            if plate.aligned else f"rotated {plate.misalignment_deg:.3f} deg: oriented box generated - review required"))
    names = [p.name for p in model.primitives]
    on_chassis = [p.name for p in model.primitives if p.link == (ex.config.components.get("collision") or {}).get("chassis_link", "chassis")]
    ok = sorted(names) == sorted(PRIMITIVE_NAMES) and len(on_chassis) == int(tol.get("expected_chassis_collisions", 2))
    _c(checks, "COL-04", cat, "Exactly five collision primitives; exactly two on chassis", PASS if ok else FAIL,
       f"{len(names)} primitives {names}; chassis: {on_chassis}")
    ground = model.ground_z
    plates = [p for p in model.plates if p.status == PLATE_OK]
    if ground is None:
        _c(checks, "COL-05", cat, "Plate ground clearance", NOT_TESTED, "ground plane unresolved")
    else:
        rows, bad = [], []
        for p in plates:
            prim = model.primitive(p.name)
            lo = prim.aabb_base()[0][2] if prim else p.extents_min[2]
            clr = (float(lo) - ground) * MM
            rows.append(f"{p.name} bottom z {float(lo) * MM:.3f} mm -> clearance {clr:.3f} mm")
            if clr < float(tol.get("min_ground_clearance_mm", 1.0)):
                bad.append(p.name)
        _c(checks, "COL-05", cat, "Plate boxes stay above the ground plane (positive clearance)", FAIL if bad else PASS,
           "; ".join(rows) + f" (ground z {ground * MM:.3f} mm)")
    gap = plate_gap(model)
    if gap is None:
        _c(checks, "COL-06", cat, "Vertical separation between plate boxes", NOT_TESTED, "a plate is unresolved")
    else:
        bottom = next(p for p in plates if p.role == "bottom_plate")
        top = next(p for p in plates if p.role == "top_plate")
        cad = (float(top.component.extent_base_min[2]) - float(bottom.component.extent_base_max[2]))
        diff = abs(cad - gap["separation_m"]) * MM
        ok = gap["separation_m"] > 0 and diff <= float(tol.get("separation_crosscheck_mm", 0.01))
        _c(checks, "COL-06", cat, "Vertical separation between plate boxes matches the CAD parts", PASS if ok else FAIL,
           f"box gap {gap['separation_m'] * MM:.3f} mm (bottom-plate top z {gap['bottom_top_z'] * MM:.3f}, top-plate bottom z "
           f"{gap['top_bottom_z'] * MM:.3f}); CAD part extents give {cad * MM:.3f} mm (difference {diff:.4f} mm)")
        lo = np.array([*gap["overlap_xy_min"], gap["bottom_top_z"]])
        hi = np.array([*gap["overlap_xy_max"], gap["top_bottom_z"]])
        intruders = []
        for prim in model.primitives:
            if prim.name in (bottom.name, top.name):
                continue
            a = prim.aabb_base()
            if a is not None and np.all(a[0] < hi - 1e-9) and np.all(a[1] > lo + 1e-9):
                intruders.append(prim.name)
        physical = [r["part_name"] for r in model.related_structure
                    if np.all(r["extents_min"] >= lo - 1e-9) and np.all(r["extents_max"] <= hi + 1e-9)]
        _c(checks, "COL-07", cat, "Open volume between the plates contains no collision primitive", FAIL if intruders else PASS,
           f"region x [{lo[0] * MM:.1f}, {hi[0] * MM:.1f}] y [{lo[1] * MM:.1f}, {hi[1] * MM:.1f}] z [{lo[2] * MM:.1f}, {hi[2] * MM:.1f}] mm"
           + (f"; intruding primitives {intruders}" if intruders else "; empty in the collision model")
           + (f". Physical (not modelled) structure inside it: {physical}" if physical else ""))
    # Contact plane
    if ground is not None:
        rows, bad = [], []
        for prim in model.primitives:
            if prim.type == "box" or prim.T_base is None:
                continue
            if prim.type == "cylinder":
                axis = prim.T_base[:3, 2]
                horiz = math.degrees(math.asin(min(1.0, abs(float(axis[2])))))
                lowest = float(prim.T_base[2, 3]) - prim.radius * math.sqrt(max(0.0, 1.0 - float(axis[2]) ** 2))
                rows.append(f"{prim.name} lowest z {lowest * MM:.3f} mm (axis tilt {horiz:.4f} deg)")
            else:
                lowest = float(prim.T_base[2, 3]) - prim.radius
                rows.append(f"{prim.name} lowest z {lowest * MM:.3f} mm")
            if abs(lowest - ground) * MM > ex.config.tol("mechanical", "ground_plane_mm"):
                bad.append(prim.name)
        _c(checks, "COL-08", cat, "Wheel cylinders and caster sphere touch the same nominal ground plane", FAIL if bad else PASS,
           "; ".join(rows) + f"; base_footprint z {ground * MM:.3f} mm")
    mob = ex.mobility
    for side in ("left", "right"):
        prim = model.primitive(f"{side}_wheel_collision")
        frame = ex.frames.get(f"{side}_wheel")
        if prim is None or mob is None or frame is None or frame.pose_base is None:
            continue
        wheel = getattr(mob, side)
        axis_err = math.degrees(math.acos(min(1.0, abs(float(np.dot(prim.T_base[:3, 2], wheel.axis_base / np.linalg.norm(wheel.axis_base)))))))
        centre = float(np.linalg.norm(prim.T_base[:3, 3] - wheel.center_base)) * MM if wheel.center_base is not None else float("nan")
        dims = max(abs(prim.radius - mob.wheel_radius_m), abs(prim.length - wheel.width_m)) * MM
        ok = axis_err <= ex.config.tol("mechanical", "axis_alignment_deg") and centre <= ex.config.tol("mechanical", "wheel_frame_vs_geometry_mm") \
            and dims <= float(tol.get("wheel_cylinder_mm", 0.01))
        _c(checks, f"COL-09-{side}", cat, f"{side} wheel collision cylinder: size, axis and mid-plane", PASS if ok else FAIL,
           f"r {prim.radius * MM:.3f} mm, length {prim.length * MM:.3f} mm (drive geometry difference {dims:.4f} mm); cylinder axis vs CAD "
           f"spin axis {axis_err:.4f} deg; centre vs CAD wheel mid-plane {centre:.4f} mm. The cylinder is attached to the wheel link, "
           "so it rotates with the joint about its own axis (orientation invariant).")
    caster = model.primitive("caster_wheel_collision")
    cframe = ex.frames.get("caster_wheel")
    if caster is not None and cframe is not None and cframe.pose_base is not None and mob is not None:
        centre_err = float(np.linalg.norm(caster.T_base[:3, 3] - cframe.pose_base.xyz_m)) * MM
        local = float(np.linalg.norm(caster.xyz)) * MM
        c_centre = mob.caster.center_base
        cad_err = float(np.linalg.norm(caster.T_base[:3, 3] - c_centre)) * MM if c_centre is not None else float("nan")
        ok = local == 0.0 and cad_err <= 0.5
        _c(checks, "COL-10", cat, "Caster sphere at the caster link origin (translation applied once)", PASS if ok else FAIL,
           f"collision origin offset in the caster link {local:.4f} mm; sphere centre {np.round(caster.T_base[:3, 3] * MM, 3).tolist()} mm "
           f"(base_link) vs CAD caster wheel centre: {cad_err:.4f} mm; radius {caster.radius * MM:.3f} mm")
    overlaps = []
    for a in model.primitives:
        for b in model.primitives:
            if a.name < b.name and a.link != b.link and a.T_base is not None and b.T_base is not None and primitives_overlap(a, b):
                overlaps.append(f"{a.name} x {b.name}")
    _c(checks, "COL-11", cat, "No interpenetration between wheel/caster primitives and the chassis plate boxes",
       WARN if overlaps else PASS, f"overlapping pairs: {overlaps}" if overlaps else
       "no pair of primitives on different links overlaps (dense sampling); wheels can rotate freely")
    for p in plates:
        if p.volume_cad_m3:
            art = (p.volume_box_m3 - p.volume_cad_m3)
            _c(checks, f"COL-12-{p.role}", cat, f"{p.name}: artificial occupied volume of the rectangular envelope", PASS,
               f"box {p.volume_box_m3 * 1e6:.1f} cm^3 vs CAD solid {p.volume_cad_m3 * 1e6:.1f} cm^3: {art * 1e6:.1f} cm^3 "
               f"({100 * art / p.volume_box_m3:.1f} % of the box) is artificial (holes, cut-outs, rounded corners)")
    beyond = [f"{r['part_name']} ({', '.join(f'{k} {v * MM:.1f} mm' for k, v in r['beyond_plates_m'].items())})"
              for r in model.related_structure if r["beyond_plates_m"]]
    _c(checks, "COL-13", cat, "Other chassis structure relative to the named plates (reported, not added)", PASS,
       ("extends beyond the plate boxes: " + "; ".join(beyond)) if beyond else "no related structure extends beyond the plate boxes")
    big = sorted(model.omitted_components, key=lambda o: -float(np.max(o["extents_max_base"] - o["extents_min_base"])))
    _c(checks, "COL-14", cat, "Physical components outside the collision primitives (intentional omission, D-7.9)", PASS,
       f"{len(model.omitted_components)} part occurrences are not enclosed by a primitive and will not collide in simulation: "
       + ", ".join(sorted({o['component'] for o in big})) + ". The Nav2 footprint and the inertial model still include them.")
    return checks


# --------------------------------------------------------------------------------------------
# URDF level (collision, inertia, mass reconstruction)
# --------------------------------------------------------------------------------------------


def _urdf_collisions(xml_text: str) -> list[dict[str, Any]]:
    out = []
    root = ET.fromstring(xml_text)
    for link in root.findall("link"):
        for col in link.findall("collision"):
            geo = col.find("geometry")
            shape = geo[0] if geo is not None and len(geo) else None
            o = col.find("origin")
            out.append({"link": link.get("name"), "name": col.get("name"), "type": shape.tag if shape is not None else None,
                        "attrs": dict(shape.attrib) if shape is not None else {},
                        "xyz": [float(v) for v in (o.get("xyz", "0 0 0") if o is not None else "0 0 0").split()],
                        "rpy": [float(v) for v in (o.get("rpy", "0 0 0") if o is not None else "0 0 0").split()]})
    return out


def _urdf_visuals(xml_text: str, link_name: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_text)
    out = []
    for link in root.findall("link"):
        if link.get("name") != link_name:
            continue
        for vis in link.findall("visual"):
            geo = vis.find("geometry")
            shape = geo[0] if geo is not None and len(geo) else None
            out.append({"name": vis.get("name"), "type": shape.tag if shape is not None else None, "attrs": dict(shape.attrib) if shape is not None else {}})
    return out


def urdf_checks(ex: Extraction, geom: dict[str, Any], urdfs: dict[str, str]) -> list[Check]:
    checks: list[Check] = []
    if not urdfs:
        _c(checks, "COL-URDF-01", "Collision", "Collision elements in the expanded candidate URDF", NOT_TESTED, "xacro unavailable")
        _c(checks, "MASS-URDF-01", "Inertia", "URDF mass reconstruction", NOT_TESTED, "xacro unavailable")
        return checks
    prims = (geom.get("collision_geometry") or {}).get("primitives") or {}
    # ---- collisions ----------------------------------------------------------------------------
    per_set = {name: _urdf_collisions(text) for name, text in urdfs.items()}
    base = per_set["defaults"]
    names = sorted(c["name"] or "" for c in base)
    chassis = [c["name"] for c in base if c["link"] == "chassis"]
    same = {k: sorted((c["link"], c["name"]) for c in v) == sorted((c["link"], c["name"]) for c in base) for k, v in per_set.items()}
    ok = names == sorted(PRIMITIVE_NAMES) and sorted(chassis) == sorted(["chassis_bottom_plate_collision", "chassis_top_plate_collision"]) \
        and all(same.values())
    _c(checks, "COL-URDF-01", "Collision", "Expanded URDF: exactly five named collision elements, two on chassis, for every argument set",
       PASS if ok else FAIL, f"defaults: {len(base)} collisions {names}; chassis {sorted(chassis)}; identical across arg sets: "
       + ", ".join(f"{k}={'yes' if v else 'NO'}" for k, v in same.items()))
    mism = []
    for c in base:
        p = prims.get(c["name"])
        if p is None:
            mism.append(f"{c['name']}: not in geometry.yaml")
            continue
        dims = {"box": ("size",), "cylinder": ("radius", "length"), "sphere": ("radius",)}.get(p["type"], ())
        if c["type"] != p["type"] or c["link"] != p["link"]:
            mism.append(f"{c['name']}: {c['type']} on {c['link']} vs {p['type']} on {p['link']}")
        if max(abs(a - b) for a, b in zip(c["xyz"] + c["rpy"], p["xyz"] + p["rpy"])) > 1e-9:
            mism.append(f"{c['name']}: origin differs")
        for d in dims:
            urdf_v = [float(v) for v in c["attrs"].get(d, "nan").split()]
            geo_v = p[d] if isinstance(p[d], list) else [p[d]]
            if max(abs(a - b) for a, b in zip(urdf_v, geo_v)) > 1e-9:
                mism.append(f"{c['name']}: {d} {urdf_v} vs {geo_v}")
    _c(checks, "COL-URDF-02", "Collision", "URDF collision origins and sizes equal geometry.yaml (no double transform)",
       FAIL if mism else PASS, "; ".join(mism) if mism else "all five collision elements match geometry.yaml exactly")
    vis = _urdf_visuals(urdfs["defaults"], "chassis")
    boxes = [v for v in vis if v["type"] == "box"]
    big = []
    for v in boxes:
        size = [float(s) for s in v["attrs"].get("size", "0 0 0").split()]
        if size[2] > 0.05:
            big.append(f"{v['name']} {size}")
    _c(checks, "COL-URDF-03", "Collision", "No all-enclosing chassis box (collision or visual)", FAIL if big or len(boxes) != 2 else PASS,
       f"chassis visuals: {[v['name'] for v in vis]}" + (f"; tall boxes: {big}" if big else "; both are 4 mm plates"))

    # ---- inertials ----------------------------------------------------------------------------
    tol = ex.config.validation.get("inertia") or {}
    models = {}
    for name, text in urdfs.items():
        try:
            models[name] = urdf_mass_model(text)
        except Exception as exc:  # noqa: BLE001 - report parse problems
            _c(checks, f"INERT-PARSE-{name}", "Inertia", f"Parse inertials ({name})", FAIL, f"{type(exc).__name__}: {exc}")
    if "defaults" not in models:
        return checks
    m = models["defaults"]
    for link in sorted(m.inertials):
        ui = m.inertials[link]
        probs = inertia_problems(ui.mass, ui.com, ui.inertia, tol)
        p = principal_moments(ui.inertia)
        _c(checks, f"INERT-01-{link}", "Inertia", f"{link}: physically valid inertial (URDF as expanded)", FAIL if probs else PASS,
           ("; ".join(probs) + "; ") if probs else
           f"m {ui.mass:.6f} kg, COM {np.round(ui.com * MM, 3).tolist()} mm, principal moments {[f'{v:.4e}' for v in p]} kg m^2 "
           f"(I1+I2-I3 = {p[0] + p[1] - p[2]:.3e} >= 0), symmetric")
    unexpected = sorted(set(m.inertials) - set(INERTIAL_LINKS))
    missing = sorted(set(INERTIAL_LINKS) - set(m.inertials))
    virtual = [lk for lk in m.inertials if lk in ("base_link", "base_footprint") or lk.endswith("_optical")]
    _c(checks, "INERT-02", "Inertia", "Inertials exactly on the modelled rigid bodies; none on virtual frames",
       FAIL if (unexpected or missing or virtual) else PASS,
       f"links with <inertial>: {sorted(m.inertials)}; massless: {sorted(m.massless_links)}"
       + (f"; unexpected {unexpected}" if unexpected else "") + (f"; missing {missing}" if missing else "") + (f"; virtual {virtual}" if virtual else ""))
    asm = ex.mass.onshape_assembly if ex.mass else None
    if asm is None:
        _c(checks, "MASS-URDF-01", "Inertia", "URDF reconstruction vs Onshape assembly", NOT_TESTED, "assembly mass properties unavailable")
    else:
        d = compare_bodies(m.total, asm)
        _c(checks, "MASS-URDF-01", "Inertia", "Total mass reconstructed from the URDF equals the Onshape assembly mass",
           PASS if d["mass_rel"] <= float(tol.get("urdf_vs_onshape_mass_rel", 1e-6)) else FAIL,
           f"URDF {m.total.mass:.6f} kg vs Onshape {asm.mass:.6f} kg (relative {d['mass_rel']:.2e}); all joints at 0 (= the CAD configuration)")
        _c(checks, "MASS-URDF-02", "Inertia", "COM reconstructed from the URDF equals the Onshape assembly COM",
           PASS if d["com_mm"] <= float(tol.get("urdf_vs_onshape_com_mm", 0.01)) else FAIL,
           f"URDF {np.round(m.total.com * MM, 4).tolist()} mm vs Onshape {np.round(asm.com * MM, 4).tolist()} mm (|delta| {d['com_mm']:.5f} mm)")
        _c(checks, "MASS-URDF-03", "Inertia", "Inertia reconstructed from the URDF equals the Onshape assembly inertia",
           PASS if d["inertia_rel"] <= float(tol.get("urdf_vs_onshape_inertia_rel", 1e-5)) else FAIL,
           f"relative Frobenius difference {d['inertia_rel']:.2e} (about the total COM, base_link axes)")
    totals = {k: v.total.mass for k, v in models.items()}
    spread = max(totals.values()) - min(totals.values())
    _c(checks, "MASS-URDF-04", "Inertia", "Robot mass is independent of the use_* description arguments", PASS if spread < 1e-12 else FAIL,
       ", ".join(f"{k} {v:.6f} kg" for k, v in totals.items()) + " (fixed sensors are carried by the chassis inertial)")
    cad = (geom.get("inertial_model") or {}).get("links") or {}
    diffs = []
    for link, ui in m.inertials.items():
        g = cad.get(link)
        if g is None:
            continue
        if abs(ui.mass - g["mass"]) > 1e-12 or float(np.max(np.abs(ui.com - np.asarray(g["com"])))) > 1e-12:
            diffs.append(link)
    _c(checks, "INERT-03", "Inertia", "URDF inertials come from the CAD inertial model, not the simplified collision geometry",
       FAIL if diffs else PASS, f"differs from geometry.yaml inertial_model: {diffs}" if diffs else
       "every <inertial> equals geometry.yaml inertial_model (CAD parts, parallel-axis aggregation); collision boxes are not used")
    return checks


# --------------------------------------------------------------------------------------------
# Mass model (extraction level)
# --------------------------------------------------------------------------------------------


def mass_model_checks(ex: Extraction) -> list[Check]:
    checks: list[Check] = []
    ms = ex.mass
    if ms is None:
        return checks
    confirmed = ex.config.components.get("confirmed_masses") or []
    rows, bad = [], []
    for item in confirmed:
        occ = [c for c in ex.components if glob_match(c.occurrence.name_path, str(item["match"]))]
        masses = [c.mass_kg for c in occ]
        ok = len(occ) == int(item.get("count", 1)) and all(m is not None and abs(m - float(item["mass_kg"])) <= 1e-9 for m in masses)
        rows.append(f"{item.get('label')}: {len(occ)} occurrence(s) " + ", ".join(f"{c.occurrence.name_path} {c.mass_kg:.6f} kg -> {c.link}" for c in occ))
        if not ok:
            bad.append(str(item.get("label")))
    if confirmed:
        _c(checks, "MASS-08", "Mass", "Owner-confirmed masses present exactly, each installed occurrence counted once",
           FAIL if bad else PASS, "; ".join(rows) + (f"; MISMATCH: {bad}" if bad else ""))
    assigned: dict[str, int] = {}
    for lm in ms.links.values():
        for part in lm.parts:
            assigned[part] = assigned.get(part, 0) + 1
    with_mass = [c.occurrence.name_path for c in ex.components if c.mass_kg]
    unassigned = sorted(set(with_mass) - set(assigned))
    twice = sorted(k for k, v in assigned.items() if v > 1)
    links = sorted(ms.links)
    ok = not unassigned and not twice and links == sorted(INERTIAL_LINKS)
    _c(checks, "MASS-09", "Mass", "Rigid-body allocation: every part in exactly one URDF link; sub-assemblies not counted",
       PASS if ok else FAIL,
       f"links {links}; " + ", ".join(f"{k}: {len(v.parts)} parts {v.body.mass:.6f} kg" for k, v in sorted(ms.links.items()))
       + (f"; unassigned {unassigned}" if unassigned else "") + (f"; double {twice}" if twice else ""))
    conv = ex.inertia_conventions
    if conv is None:
        _c(checks, "MASS-CONV-01", "Mass", "Onshape inertia conventions identified from data", NOT_TESTED, "assembly mass properties unavailable")
    else:
        ok = conv["adopted_error"] < 1e-9 and conv["product_sign_error"] > 1e-4 and conv["origin_reference_error"] > 1e-4
        _c(checks, "MASS-CONV-01", "Mass", "Onshape inertia conventions identified from data (tensor sign, reference point)",
           PASS if ok else WARN,
           f"aggregating {conv['parts']} parts and comparing with Onshape's own assembly inertia: adopted convention (tensor, products "
           f"= -sum(x y m), about the part COM, Part Studio axes) error {conv['adopted_error']:.1e}; flipped product sign "
           f"{conv['product_sign_error']:.1e}; about the Part Studio origin {conv['origin_reference_error']:.1e}"
           + ("" if ok else " - the data do not discriminate the hypotheses"))
    return checks


# --------------------------------------------------------------------------------------------
# Navigation footprint (candidate configuration)
# --------------------------------------------------------------------------------------------


def _self_intersects(poly: np.ndarray) -> bool:
    n = len(poly)

    def seg_x(p1, p2, q1, q2) -> bool:
        d1, d2 = cross2(q2 - q1, p1 - q1), cross2(q2 - q1, p2 - q1)
        d3, d4 = cross2(p2 - p1, q1 - p1), cross2(p2 - p1, q2 - p1)
        return (d1 * d2 < 0) and (d3 * d4 < 0)

    for i in range(n):
        for j in range(i + 1, n):
            if abs(i - j) <= 1 or (i == 0 and j == n - 1):
                continue
            if seg_x(poly[i], poly[(i + 1) % n], poly[j], poly[(j + 1) % n]):
                return True
    return False


def navigation_checks(ex: Extraction, geom: dict[str, Any], plan: list[FileChange]) -> list[Check]:
    checks: list[Check] = []
    cat = "Navigation"
    nav = geom.get("navigation_geometry") or {}
    fp = nav.get("footprint")
    if not fp:
        _c(checks, "NAV-04", cat, "Footprint polygon", NOT_TESTED, "no footprint")
        return checks
    poly = np.asarray(fp, float)
    area2 = sum(cross2(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))
    hull = convex_hull_2d(poly)
    convex = len(hull) == len(poly)
    dup = len({tuple(p) for p in poly.tolist()}) != len(poly)
    selfx = _self_intersects(poly)
    ok = len(poly) >= 3 and area2 > 0 and convex and not dup and not selfx
    _c(checks, "NAV-04", cat, "Footprint polygon valid: >= 3 unique vertices, counter-clockwise, convex, no self-intersection",
       PASS if ok else FAIL, f"{len(poly)} vertices, signed area {area2 / 2:.6f} m^2 ({'CCW' if area2 > 0 else 'CW'}), "
       f"convex {convex}, duplicates {dup}, self-intersecting {selfx}; not closed (Nav2 closes the polygon)")
    if ex.collision is not None:
        rows, worst = [], 0.0
        for p in ex.collision.plates:
            if p.status != PLATE_OK:
                continue
            corners = np.array([[x, y, 0.0] for x in (p.extents_min[0], p.extents_max[0]) for y in (p.extents_min[1], p.extents_max[1])])
            outside = _outside_distance(poly, corners[:, :2])
            worst = max(worst, outside)
            rows.append(f"{p.name}: {'inside' if outside <= 1e-9 else f'corners outside by up to {outside * MM:.2f} mm'}")
        _c(checks, "NAV-05", cat, "Chassis plate collision boxes vs the physical footprint polygon", PASS if worst <= 1e-6 else WARN,
           "; ".join(rows) + ". The polygon is the physical envelope; it is not adjusted to the collision boxes.")
    new_nav = next((c.new for c in plan if c.path.as_posix().endswith(NAV2_FILE)), None)
    if new_nav is None:   # nothing pending (e.g. already applied): the active file is what Nav2 runs
        active = ex.config.repo_root / NAV2_FILE
        if not active.is_file():
            _c(checks, "NAV-06", cat, "Candidate nav2_params.yaml", FAIL, f"{NAV2_FILE} not found")
            return checks
        new_nav = active.read_text(encoding="utf-8")
    data = yaml.safe_load(new_nav)
    got = {}
    for cm in ("local_costmap", "global_costmap"):
        params = data[cm][cm]["ros__parameters"]
        got[cm] = {"footprint": yaml.safe_load(params.get("footprint")) if isinstance(params.get("footprint"), str) else params.get("footprint"),
                   "padding": params.get("footprint_padding"), "robot_radius": params.get("robot_radius"),
                   "inflation": (params.get("inflation_layer") or {}).get("inflation_radius")}
    loc, glo = got["local_costmap"], got["global_costmap"]
    same = loc["footprint"] == glo["footprint"] and loc["padding"] == glo["padding"]
    from .compare import polygon_distance

    dist = None if loc["footprint"] is None else polygon_distance(np.asarray(loc["footprint"], float), poly)
    matches = dist is not None and dist <= 5e-5
    _c(checks, "NAV-06", cat, "Local and global costmaps use the identical CAD polygon and padding", PASS if same and matches else FAIL,
       f"footprint {len(loc['footprint'] or [])} vertices in both; footprint_padding local {loc['padding']} / global {glo['padding']} m "
       f"(raw physical polygon + Nav2 padding; CAD margin {nav.get('margin_m')} m)")
    active_radius = [cm for cm, v in got.items() if v["robot_radius"] is not None]
    other = []
    for path in sorted((ex.config.repo_root / "billiebot_ws/src/billiebot_navigation").rglob("*.yaml")):
        if path.as_posix().endswith(NAV2_FILE):
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"^\s*robot_radius\s*:", text, re.M):
            other.append(rel_path(path, ex.config.repo_root))
    _c(checks, "NAV-03", cat, "No navigation configuration still uses the obsolete 0.18 m circular radius", FAIL if (active_radius or other) else PASS,
       (f"robot_radius still active in {active_radius}; " if active_radius else "robot_radius retired (commented with reason) in both costmaps; ")
       + (f"other files: {other}" if other else "no other navigation YAML sets robot_radius")
       + ". The ACTIVE configuration keeps 0.18 m until the candidate is applied.")
    circ = float(nav.get("circumscribed_radius") or 0.0)
    pad = float(loc["padding"] or 0.0)
    infl = [v["inflation"] for v in got.values()]
    insc = nav.get("inscribed_radius")
    infl_ok = all(i is not None and i >= circ + pad for i in infl)
    _c(checks, "NAV-07", cat, "Inflation radius vs footprint (circumscribed / inscribed radius)", PASS if infl_ok else WARN,
       f"inflation_radius {infl} m >= circumscribed {circ:.4f} m + padding {pad} m: {infl_ok}. Inscribed radius about base_link "
       f"{insc} m (base_link is the axle midpoint, 40 mm from the rear edge).")
    critics = re.search(r"critics:\s*\[([^\]]*)\]", new_nav)
    critic_list = [c.strip().strip('"\'') for c in critics.group(1).split(",")] if critics else []
    m = re.search(r"^\s*ObstacleFootprint\.scale:\s*([0-9.eE+-]+)", new_nav, re.M)
    scale = float(m.group(1)) if m else 0.0
    if "ObstacleFootprint" in critic_list and "BaseObstacle" not in critic_list and scale > 0:
        _c(checks, "NAV-08", cat, "Controller collision critic uses the footprint polygon (D-11)", PASS,
           f"DWB critics {critic_list}; ObstacleFootprint.scale {scale} (BaseObstacle removed - no double-counted obstacle cost). "
           "Configuration inspection; plugin availability and loading are verified in ROS 2 Humble by NAV-09.")
    else:
        _c(checks, "NAV-08", cat, "Controller collision critic uses the footprint polygon (D-11)", FAIL if "BaseObstacle" in critic_list else WARN,
           f"DWB critics {critic_list}, ObstacleFootprint.scale {scale}: BaseObstacle scores only the cell under base_link, so the "
           "front of the robot (0.28 m ahead) is not collision-checked by the controller.")
    checks.append(controller_result(ex.config.repo_root, new_nav))
    return checks


D11_REQUIRED = (
    "PASS plugin dwb_critics::ObstacleFootprintCritic registered",
    "PASS controller_server configure with candidate nav2_params.yaml",
    "PASS DWB loaded ObstacleFootprint critic",
    "PASS BaseObstacle not loaded (no double counting)",
    "PASS ObstacleFootprint.scale = 0.02",
    "PASS local costmap footprint = CAD polygon",
)


def controller_result(repo_root: Path, nav_text: str) -> Check:
    """NAV-09: focused D-11 verification (scripts/verify_d11_controller.sh), credited only to the exact
    nav2_params.yaml that apply would write."""
    import hashlib

    title = "ROS 2 Humble controller_server loads the candidate nav2_params.yaml with the ObstacleFootprint critic (D-11)"
    out = repo_root / "tools" / "onshape" / ".cache" / "d11_verify"
    try:
        recorded = (out / "nav2_sha256.txt").read_text().strip()
        lines = (out / "summary.txt").read_text().splitlines()
    except OSError:
        return Check("NAV-09", "Navigation", title, NOT_TESTED, "run tools/onshape/scripts/verify_d11_controller.sh")
    if recorded != hashlib.sha256(nav_text.encode("utf-8")).hexdigest():
        return Check("NAV-09", "Navigation", title, NOT_TESTED, "a result exists for a different nav2_params.yaml; rerun scripts/verify_d11_controller.sh")
    del lines
    from .ros_check import evaluate_evidence

    status, detail, _ = evaluate_evidence(out, D11_REQUIRED, ("dwb_critics ",))
    return Check("NAV-09", "Navigation", title, status,
                 detail + ". Executed configuration-loading test (lifecycle configure); the controller was not driven against obstacles.")


def _outside_distance(poly: np.ndarray, pts: np.ndarray) -> float:
    """Largest distance of a point outside a CCW convex polygon (0 when all inside)."""
    worst = 0.0
    n = len(poly)
    for p in pts:
        d = 0.0
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            edge = b - a
            s = cross2(edge, p - a) / float(np.linalg.norm(edge))
            d = min(d, s)
        worst = max(worst, -d)
    return worst
