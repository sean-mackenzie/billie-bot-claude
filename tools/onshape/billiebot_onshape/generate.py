"""Candidate operational geometry (geometry.yaml, schema v1) and the approval-gated apply step.

Configuration precedence
------------------------
    nominal CAD geometry  (hardware/geometry/candidate/geometry.yaml, regenerated per CAD version)
            |  explicit approval: `apply --approve-sha256 <hash of the reviewed candidate>`
            v
    approved operational geometry  (billiebot_description/config/geometry.yaml)
            |  entries with a non-null `calibration` block
            v
    as-built calibration corrections  (recorded in the same file, never overwritten by apply)

The active value of every entry (``xyz``/``rpy``/``value``) is the calibrated value when a
calibration exists, else the CAD nominal. Re-applying a newer CAD candidate updates only the
``cad`` (nominal) record of calibrated entries and reports the nominal-vs-calibrated delta.
``base_driver.yaml`` and ``nav2_params.yaml`` cannot include YAML from another package, so apply
writes the effective values into them and ``sync-check`` (CI) verifies they stay consistent.
"""

from __future__ import annotations

import copy
import datetime as _dt
import difflib
import hashlib
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from . import EXTRACTOR_NAME, GEOMETRY_SCHEMA_VERSION, __version__
from .errors import ApplyRefused, ConfigError
from .extraction import Extraction
from .frames import DERIVED, REQUIRED_MISSING
from .transforms import matrix_to_quaternion_xyzw, rpy_to_matrix

GEOMETRY_FILENAME = "geometry.yaml"
# Frames the candidate robot description reads from geometry.yaml (current hardware profile).
CONSUMED_REQUIRED = ("base_link", "base_footprint", "chassis", "left_wheel", "right_wheel", "caster_wheel",
                     "laser_frame", "oakd_link", "thermal_link", "imu_link", "mic_link")
PRIMITIVE_NAMES = ("chassis_bottom_plate_collision", "chassis_top_plate_collision", "left_wheel_collision",
                   "right_wheel_collision", "caster_wheel_collision")
INERTIAL_LINKS = ("chassis", "left_wheel", "right_wheel", "caster_wheel")
SENSOR_BODY_LINKS = ("laser_frame", "oakd_link", "thermal_link", "mic_link", "imu_link")


def _r(v: float, nd: int = 9) -> float:
    out = round(float(v), nd)
    return 0.0 if out == 0 else out  # normalise -0.0


def _vec(v, nd: int = 9) -> list[float]:
    return [_r(x, nd) for x in v]


def _hardware_section(ex: Extraction) -> dict[str, Any]:
    out: dict[str, Any] = {"profile": ex.config.hardware.get("profile"), "components": {}}
    for key, comp in (ex.config.hardware.get("components") or {}).items():
        entry: dict[str, Any] = {"label": comp.get("label"), "status": comp.get("status"), "frames": list(comp.get("frames") or []),
                                 "description_arg": comp.get("description_arg")}
        if comp.get("status") == "excluded":
            entry.update({"decision": comp.get("decision"), "reason": comp.get("reason"),
                          "frames_status": "not_applicable (not written to this file)",
                          "legacy_opt_in": (comp.get("legacy") or {}).get("description_opt_in")})
        out["components"][key] = entry
    return out


def _frames_section(ex: Extraction) -> tuple[dict[str, Any], dict[str, Any]]:
    frames_out: dict[str, Any] = {}
    reference_out: dict[str, Any] = {}
    for spec in ex.config.frames:
        if not spec.ros_frame or spec.excluded:
            continue  # excluded hardware (D-2): never written to the operational geometry
        res = ex.frames.get(spec.key)
        entry: dict[str, Any] = {"parent": spec.parent, "joint": spec.joint, "urdf": spec.urdf}
        if res is not None and res.pose is not None:
            entry.update({
                "xyz": _vec(res.pose.xyz_m), "rpy": _vec(res.pose.rpy_rad), "quaternion_xyzw": _vec(res.pose.quaternion_xyzw),
                "source": "onshape_cad" if res.status != DERIVED else "derived_convention",
                "status": "nominal_cad" if res.status != DERIVED else "derived",
            })
            if res.connector is not None:
                entry["cad"] = {"connector": res.connector.name, "feature_id": res.connector.feature_id,
                                "owner": res.connector.owner_label, "orientation_policy": spec.orientation_policy}
        else:
            entry.update({"xyz": None, "rpy": None, "quaternion_xyzw": None, "source": None,
                          "status": res.status if res else "unresolved"})
        if spec.parent is None:
            entry.pop("joint", None)
        entry["calibration"] = None
        if spec.urdf in ("consumed", "new", "derived") or spec.parent is None:
            frames_out[spec.ros_frame] = entry
        else:
            entry.pop("calibration")
            reference_out[spec.ros_frame] = entry
    return frames_out, reference_out


def _collision_section(ex: Extraction) -> dict[str, Any]:
    model = ex.collision
    if model is None:
        return {}
    ref = ex.config.ref
    ground = model.ground_z
    prims: dict[str, Any] = {}
    for prim in model.primitives:
        entry: dict[str, Any] = {"link": prim.link, "type": prim.type, "xyz": _vec(prim.xyz), "rpy": _vec(prim.rpy)}
        if prim.type == "box":
            entry["size"] = _vec(prim.size)
        else:
            entry["radius"] = _r(prim.radius)
            if prim.type == "cylinder":
                entry["length"] = _r(prim.length)
        aabb = prim.aabb_base()
        if aabb is not None:
            entry["extents_min_base_link"] = _vec(aabb[0])
            entry["extents_max_base_link"] = _vec(aabb[1])
            if ground is not None:
                entry["clearance_above_ground"] = _r(float(aabb[0][2]) - ground)
        source = dict(prim.source)
        if "part_name" in source:
            source["onshape_version_id"] = ref.wvm_id
        entry["source"] = source
        prims[prim.name] = entry
    return {"model": "five_primitive", "decision": "D-7", "frame_note": "xyz/rpy are the <collision><origin> in the parent link frame",
            "primitives": prims}


def _visual_section(ex: Extraction) -> dict[str, Any]:
    model = ex.collision
    if model is None:
        return {}
    bodies = {}
    for link, body in sorted(model.sensor_bodies.items()):
        bodies[link] = {"shape": body.shape, "xyz": _vec(body.center), "rpy": _vec(body.rpy), "size": _vec(body.size),
                        "source": {"part": body.component.occurrence.name_path, "method": "CAD part bounding box in the link frame"}}
    return {"chassis": {"note": "visual = the two chassis plate boxes (same as their collision boxes); no all-enclosing box",
                        "boxes": [n for n in ("chassis_bottom_plate_collision", "chassis_top_plate_collision")
                                  if model.primitive(n) is not None]},
            "sensor_bodies": bodies}


def _inertial_section(ex: Extraction) -> dict[str, Any]:
    from .inertial import principal_moments, sig, tensor_to_dict

    ms = ex.mass
    if ms is None:
        return {}
    def quant_inertia(I) -> dict[str, float]:
        # Quantum = 1e-11 x the body's largest moment: keeps ~11 significant digits of every physically
        # meaningful entry while removing last-digit floating-point noise of near-zero entries, which
        # Onshape responses vary between requests and which would otherwise change the approved bytes.
        q = max(float(np.max(np.abs(np.diag(I)))), 1e-30) * 1e-11
        out = {}
        for k, (i, j) in {"ixx": (0, 0), "ixy": (0, 1), "ixz": (0, 2), "iyy": (1, 1), "iyz": (1, 2), "izz": (2, 2)}.items():
            v = round(float(I[i, j]) / q) * q
            out[k] = sig(v, 11) if v != 0 else 0.0
        return out

    links = {}
    for name, lm in sorted(ms.links.items()):
        links[name] = {
            "mass": sig(lm.body.mass, 11), "com": _vec(lm.body.com, 9), "rpy": [0.0, 0.0, 0.0],   # COM to 1 nm, like frame origins
            "inertia": quant_inertia(lm.body.inertia),
            "principal_moments": [sig(v, 9) for v in principal_moments(lm.body.inertia)],
            "parts": lm.parts,
        }
    total = ms.total_cad
    out = {
        "status": "approved_nominal_cad",
        "decision": "D-5",
        "basis": "Onshape per-part mass properties (useMassPropertyOverrides=true): mass, COM and inertia tensor about the "
                 "part COM; rotated into each link frame and combined with the parallel-axis theorem",
        "frame_convention": "<inertial><origin> xyz = link COM [m], rpy = 0; inertia [kg m^2] about the COM along the link axes",
        "links": links,
        "total": {"mass": sig(total.mass, 11), "com_base_link": _vec(total.com, 9), "inertia_about_com_base_link_axes": quant_inertia(total.inertia)},
        "accepted_omissions": [str(i.get("name")) for i in ms.supplemental_accepted],
        "validation_status": "nominal CAD model; physical validation (CAL-MASS-01) outstanding",
    }
    if ms.onshape_assembly is not None:
        a = ms.onshape_assembly
        out["onshape_assembly"] = {"mass": sig(a.mass, 11), "com_base_link": _vec(a.com, 9), "inertia_about_com_base_link_axes": quant_inertia(a.inertia)}
    return out


def build_candidate(ex: Extraction, ready: bool, blocking: list[str]) -> dict[str, Any]:
    ref = ex.config.ref
    version = ex.raw.version_info or {}
    frames_out, reference_out = _frames_section(ex)
    mob = ex.mobility
    drive: dict[str, Any] = {}
    nav: dict[str, Any] = {}
    if mob is not None:
        def q(value, method, status="nominal_cad", unit="m"):
            return {"value": None if value is None else _r(value), "unit": unit, "source": "onshape_cad" if value is not None else None,
                    "method": method, "status": status if value is not None else "unresolved"}
        drive = {
            "left_wheel_radius": q(mob.left.radius_m, "largest coaxial cylindrical face (body details), bbox cross-checked"),
            "right_wheel_radius": q(mob.right.radius_m, "largest coaxial cylindrical face (body details), bbox cross-checked"),
            "wheel_radius": q(mob.wheel_radius_m, "mean of left and right nominal radii"),
            "wheel_separation": q(mob.wheel_separation_m, "distance between wheel mid-planes along the axle axis"),
            "wheel_width": q(mob.left.width_m, "part bounding-box extent along the spin axis"),
            "axle_height": q(mob.axle_height_m, "wheel centre height above the wheel contact plane"),
            "caster_radius": q(mob.caster.radius_m, "largest coaxial cylindrical face (body details)"),
            "caster_width": q(mob.caster.width_m, "part bounding-box extent along the caster axle"),
            "decision": "D-3 (nominal CAD drive geometry approved); D-6 (caster)",
            "calibration": {"wheel_radius": None, "wheel_separation": None,
                            "notes": "Effective (as-built) values from floor calibration go here; they take precedence over nominal values."},
        }
        if mob.footprint is not None:
            fp = mob.footprint
            pad = float((ex.config.validation.get("navigation") or {}).get("footprint_padding_m", 0.01))
            nav = {
                "footprint": [_vec(p, 4) for p in fp.polygon],
                "footprint_padding": pad,
                "footprint_raw_hull": [_vec(p, 6) for p in fp.hull_raw],
                "margin_m": fp.margin_m,
                "simplify_tolerance_m": fp.simplify_tol_m,
                "circumscribed_radius": _r(fp.circumscribed_radius_m, 6),
                "inscribed_radius": None if fp.inscribed_radius_m is None else _r(fp.inscribed_radius_m, 6),
                "extents": {k: _r(v, 6) for k, v in mob.extents.items()},
                "source": "onshape_cad", "status": "nominal_cad", "decision": "D-4",
                "method": "convex hull of the XY projection of all parts (exact wheel/caster cylinders, part boxes otherwise); "
                          "raw physical footprint (margin 0) - safety padding is Nav2 footprint_padding",
            }
    ms = ex.mass
    mass_summary: dict[str, Any] = {}
    if ms is not None:
        mass_summary = {"complete": ms.complete, "missing_parts": ms.missing_parts,
                        "supplemental_undefined": [str(i.get("name")) for i in ms.supplemental_undefined],
                        "accepted_omissions": [str(i.get("name")) for i in ms.supplemental_accepted]}
    return {
        "schema_version": GEOMETRY_SCHEMA_VERSION,
        "status": "candidate",
        "integration_ready": ready,
        "blocking_issues": blocking,
        "generated_by": {"tool": EXTRACTOR_NAME, "version": __version__},
        "source": {"onshape": {"base_url": ref.base_url, "document_id": ref.document_id, "reference_type": ref.wvm,
                               "reference_id": ref.wvm_id, "element_id": ref.element_id, "url": ref.url,
                               "version_name": version.get("name")}},
        "reference_frame": "base_link",
        "conventions": {"translation_unit": "m", "rotation": "URDF fixed-axis roll-pitch-yaw, rad (R = Rz(yaw) Ry(pitch) Rx(roll))",
                        "quaternion_order": "xyzw", "mass_unit": "kg", "inertia_unit": "kg m^2 about the link COM, link axes",
                        "frames": "REP-103: x forward, y left, z up; camera optical frames x right, y down, z forward"},
        "precedence": ["cad_nominal", "approved_operational", "calibration"],
        "provenance_classes": {
            "nominal_cad": "extracted from the immutable Onshape version",
            "owner_confirmed_as_built": "nominal CAD value confirmed by the system owner to match the robot (D-6, D-8, D-9); not a calibration",
            "calibration": "experimentally measured on the robot (calibration blocks; none yet)",
        },
        "hardware_profile": _hardware_section(ex),
        "frames": frames_out,
        "reference_frames": reference_out,
        "drive_geometry": drive,
        "collision_geometry": _collision_section(ex),
        "visual_geometry": _visual_section(ex),
        "inertial_model": _inertial_section(ex),
        "navigation_geometry": nav,
        "mass_summary": mass_summary,
    }


def dump_yaml(data: dict[str, Any]) -> str:
    header = ("# BillieBot geometry (schema v%d). GENERATED by tools/onshape - do not hand-edit values other than\n"
              "# `calibration` blocks. See docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md.\n" % GEOMETRY_SCHEMA_VERSION)
    return header + yaml.safe_dump(data, sort_keys=False, default_flow_style=None, width=120, allow_unicode=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------------------------
# Schema validation
# --------------------------------------------------------------------------------------------


def validate_geometry_schema(data: Any) -> list[str]:
    """Structural validation of geometry.yaml (schema v1). Returns a list of problems."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["top level must be a mapping"]
    if data.get("schema_version") != GEOMETRY_SCHEMA_VERSION:
        errors.append(f"schema_version must be {GEOMETRY_SCHEMA_VERSION}")
    if data.get("status") not in ("candidate", "approved"):
        errors.append("status must be 'candidate' or 'approved'")
    if data.get("reference_frame") != "base_link":
        errors.append("reference_frame must be base_link")
    if not isinstance(data.get("integration_ready"), bool):
        errors.append("integration_ready must be a boolean")
    frames = data.get("frames")
    if not isinstance(frames, dict) or not frames:
        return errors + ["frames must be a non-empty mapping"]
    roots = [k for k, v in frames.items() if isinstance(v, dict) and v.get("parent") is None]
    if roots != ["base_link"]:
        errors.append(f"exactly one root frame 'base_link' expected, got {roots}")
    for name in CONSUMED_REQUIRED:
        if name not in frames:
            errors.append(f"frames.{name} is required")
    for name, entry in frames.items():
        if not isinstance(entry, dict):
            errors.append(f"frames.{name} must be a mapping")
            continue
        parent = entry.get("parent")
        if parent is not None and parent not in frames:
            errors.append(f"frames.{name}.parent {parent!r} is not a defined frame")
        for key, n in (("xyz", 3), ("rpy", 3), ("quaternion_xyzw", 4)):
            val = entry.get(key)
            if entry.get("urdf") in ("consumed", "new") and val is None:
                errors.append(f"frames.{name}.{key} is required for frames consumed by the robot description")
            if val is not None and not (isinstance(val, list) and len(val) == n and all(isinstance(x, (int, float)) and np.isfinite(x) for x in val)):
                errors.append(f"frames.{name}.{key} must be a list of {n} finite numbers or null")
        q = entry.get("quaternion_xyzw")
        if isinstance(q, list) and len(q) == 4 and abs(float(np.linalg.norm(q)) - 1.0) > 1e-6:
            errors.append(f"frames.{name}.quaternion_xyzw is not unit length")
        if isinstance(entry.get("rpy"), list) and isinstance(q, list) and len(q) == 4:
            from .transforms import quaternion_xyzw_to_matrix, rotation_angle_between
            if rotation_angle_between(rpy_to_matrix(*entry["rpy"]), quaternion_xyzw_to_matrix(q)) > 1e-6:
                errors.append(f"frames.{name}: rpy and quaternion disagree")
        cal = entry.get("calibration")
        if cal is not None and not (isinstance(cal, dict) and "xyz" in cal and "rpy" in cal and cal.get("method")):
            errors.append(f"frames.{name}.calibration must be null or {{xyz, rpy, method, ...}}")
    # Cycle check
    for name in frames:
        seen, cur = set(), name
        while cur is not None:
            if cur in seen:
                errors.append(f"frame cycle through {name}")
                break
            seen.add(cur)
            cur = (frames.get(cur) or {}).get("parent")
    drive = data.get("drive_geometry") or {}
    for key in ("wheel_radius", "wheel_separation"):
        val = (drive.get(key) or {}).get("value")
        if val is not None and not (isinstance(val, (int, float)) and val > 0):
            errors.append(f"drive_geometry.{key}.value must be positive")
    fp = (data.get("navigation_geometry") or {}).get("footprint")
    if fp is not None and not (isinstance(fp, list) and len(fp) >= 3 and all(isinstance(p, list) and len(p) == 2 for p in fp)):
        errors.append("navigation_geometry.footprint must be a list of >= 3 [x, y] points")
    # ---- schema v2 sections --------------------------------------------------------------------
    hw = (data.get("hardware_profile") or {}).get("components") or {}
    for key, comp in hw.items():
        if comp.get("status") == "excluded":
            for frame in comp.get("frames") or []:
                if frame in frames:
                    errors.append(f"frames.{frame} belongs to excluded hardware {key!r} and must not be in the operational geometry")
    prims = ((data.get("collision_geometry") or {}).get("primitives")) or {}
    if sorted(prims) != sorted(PRIMITIVE_NAMES):
        errors.append(f"collision_geometry.primitives must be exactly {list(PRIMITIVE_NAMES)}, got {sorted(prims)}")
    for name, prim in prims.items():
        kind = (prim or {}).get("type")
        if prim.get("link") not in frames:
            errors.append(f"collision_geometry.primitives.{name}.link {prim.get('link')!r} is not a frame")
        if not (_finite_list(prim.get("xyz"), 3) and _finite_list(prim.get("rpy"), 3)):
            errors.append(f"collision_geometry.primitives.{name}: xyz/rpy must be 3 finite numbers")
        if kind == "box" and not (_finite_list(prim.get("size"), 3) and all(v > 0 for v in prim["size"])):
            errors.append(f"collision_geometry.primitives.{name}.size must be 3 positive numbers")
        elif kind in ("cylinder", "sphere") and not (isinstance(prim.get("radius"), (int, float)) and prim["radius"] > 0):
            errors.append(f"collision_geometry.primitives.{name}.radius must be positive")
        elif kind == "cylinder" and not (isinstance(prim.get("length"), (int, float)) and prim["length"] > 0):
            errors.append(f"collision_geometry.primitives.{name}.length must be positive")
        elif kind not in ("box", "cylinder", "sphere"):
            errors.append(f"collision_geometry.primitives.{name}.type must be box|cylinder|sphere")
    inertial = ((data.get("inertial_model") or {}).get("links")) or {}
    if sorted(inertial) != sorted(INERTIAL_LINKS):
        errors.append(f"inertial_model.links must be exactly {list(INERTIAL_LINKS)}, got {sorted(inertial)}")
    for name, il in inertial.items():
        if name not in frames:
            errors.append(f"inertial_model.links.{name} is not a frame")
        if not (isinstance(il.get("mass"), (int, float)) and il["mass"] > 0):
            errors.append(f"inertial_model.links.{name}.mass must be positive")
        if not _finite_list(il.get("com"), 3):
            errors.append(f"inertial_model.links.{name}.com must be 3 finite numbers")
        if set((il.get("inertia") or {}).keys()) != {"ixx", "ixy", "ixz", "iyy", "iyz", "izz"}:
            errors.append(f"inertial_model.links.{name}.inertia must have ixx ixy ixz iyy iyz izz")
    bodies = ((data.get("visual_geometry") or {}).get("sensor_bodies")) or {}
    for link in SENSOR_BODY_LINKS:
        b = bodies.get(link)
        if not b or not (_finite_list(b.get("xyz"), 3) and _finite_list(b.get("size"), 3)):
            errors.append(f"visual_geometry.sensor_bodies.{link} must define xyz and size")
    return errors


def _finite_list(value: Any, n: int) -> bool:
    return isinstance(value, list) and len(value) == n and all(isinstance(x, (int, float)) and np.isfinite(x) for x in value)


# --------------------------------------------------------------------------------------------
# Effective values and apply
# --------------------------------------------------------------------------------------------


def effective_drive(geom: dict[str, Any]) -> dict[str, float | None]:
    drive = geom.get("drive_geometry") or {}
    cal = drive.get("calibration") or {}
    out = {}
    for key in ("wheel_radius", "wheel_separation"):
        out[key] = cal.get(key) if cal.get(key) is not None else (drive.get(key) or {}).get("value")
    return out


def merge_with_operational(candidate: dict[str, Any], operational: dict[str, Any] | None, approved_sha: str) -> tuple[dict[str, Any], list[str]]:
    """Candidate -> approved operational geometry, preserving existing calibrations."""
    merged = copy.deepcopy(candidate)
    merged["status"] = "approved"
    # Deterministic: the result bytes are part of the approval manifest. The approval time and the
    # manifest hash are recorded by `apply` in hardware/geometry/approved/approval_record.yaml.
    merged["approval"] = {"candidate_sha256": approved_sha}
    notes: list[str] = []
    if not operational:
        return merged, notes
    for name, old in (operational.get("frames") or {}).items():
        cal = (old or {}).get("calibration")
        if not cal or name not in merged["frames"]:
            continue
        new = merged["frames"][name]
        new["calibration"] = cal
        nominal = {"xyz": new.get("xyz"), "rpy": new.get("rpy")}
        new["cad_nominal"] = nominal
        new["xyz"], new["rpy"] = cal["xyz"], cal["rpy"]
        new["quaternion_xyzw"] = _vec(matrix_to_quaternion_xyzw(rpy_to_matrix(*cal["rpy"])))
        new["source"], new["status"] = "calibration", "calibrated"
        delta = np.linalg.norm(np.asarray(cal["xyz"], float) - np.asarray(nominal["xyz"] or cal["xyz"], float)) * 1000
        notes.append(f"frames.{name}: kept calibrated pose (new CAD nominal differs by {delta:.2f} mm)")
    old_cal = ((operational.get("drive_geometry") or {}).get("calibration") or {})
    if any(v is not None for k, v in old_cal.items() if k != "notes"):
        merged.setdefault("drive_geometry", {})["calibration"] = old_cal
        notes.append(f"drive_geometry.calibration kept: { {k: v for k, v in old_cal.items() if k != 'notes'} }")
    return merged, notes


def _replace_yaml_scalar(text: str, block_path: list[str], key: str, value: str, insert_after: str | None = None) -> str:
    """Set `key: value` as a direct child of the YAML mapping at block_path, preserving comments
    and layout. Replaces an existing scalar; otherwise inserts after `insert_after` (or at the
    end of the block's direct children). Only spaces/tabs count as indentation."""
    pos, indent = 0, -1
    for part in block_path:
        m = re.compile(rf"^([ \t]*){re.escape(part)}[ \t]*:[ \t]*(#.*)?$", re.M).search(text, pos)
        if not m or len(m.group(1)) <= indent:
            raise ConfigError(f"YAML block {'.'.join(block_path)} not found")
        pos, indent = m.end(), len(m.group(1))
    block_end = re.compile(rf"^[ \t]{{0,{indent}}}\S", re.M).search(text, pos + 1)
    end = block_end.start() if block_end else len(text)
    seg = text[pos:end]
    child = re.search(r"^([ \t]+)\S", seg, re.M)
    child_indent = child.group(1) if child else " " * (indent + 2)
    pat = re.compile(rf"^({child_indent}{re.escape(key)}[ \t]*:[ \t]*)([^#\n]*?)([ \t]*(#.*)?)$", re.M)
    if pat.search(seg):
        seg = pat.sub(lambda m: f"{m.group(1)}{value}{m.group(3)}", seg, count=1)
        return text[:pos] + seg + text[end:]
    line = f"{child_indent}{key}: {value}\n"
    anchor = re.compile(rf"^{child_indent}{re.escape(insert_after)}[ \t]*:.*\n", re.M).search(seg) if insert_after else None
    if anchor:
        seg = seg[: anchor.end()] + line + seg[anchor.end():]
    else:
        body = seg.rstrip("\n")
        seg = body + "\n" + line + seg[len(body) + 1:]
    return text[:pos] + seg + text[end:]


@dataclass
class FileChange:
    path: Path
    old: str | None
    new: str

    def diff(self, repo_root: Path) -> str:
        from .config import rel_path
        rel = rel_path(self.path, repo_root)
        return "".join(difflib.unified_diff((self.old or "").splitlines(True), self.new.splitlines(True),
                                            fromfile=f"a/{rel}", tofile=f"b/{rel}"))


def _comment_out_key(text: str, block_path: list[str], key: str, note: str) -> str:
    """Turn `key: value` (direct child of block_path) into a comment that explains why."""
    pos, indent = 0, -1
    for part in block_path:
        m = re.compile(rf"^([ \t]*){re.escape(part)}[ \t]*:[ \t]*(#.*)?$", re.M).search(text, pos)
        if not m or len(m.group(1)) <= indent:
            raise ConfigError(f"YAML block {'.'.join(block_path)} not found")
        pos, indent = m.end(), len(m.group(1))
    block_end = re.compile(rf"^[ \t]{{0,{indent}}}\S", re.M).search(text, pos + 1)
    end = block_end.start() if block_end else len(text)
    seg = text[pos:end]
    pat = re.compile(rf"^([ \t]+){re.escape(key)}([ \t]*:[^\n]*)$", re.M)
    m = pat.search(seg)
    if not m:
        return text
    seg = seg[:m.start()] + f"{m.group(1)}# {key}{m.group(2)}  # {note}" + seg[m.end():]
    return text[:pos] + seg + text[end:]


def overlay_targets(overlay_dir: Path, workspace_src: Path) -> list[tuple[Path, Path]]:
    """(overlay file, target file): ros_overlay/<package>/<path> -> billiebot_ws/src/<package>/<path>."""
    pairs = []
    for src in sorted((p for p in overlay_dir.rglob("*") if p.is_file()), key=lambda p: p.as_posix()):
        rel = src.relative_to(overlay_dir)
        if rel.parts[0].startswith(".") or src.name.endswith((".pyc", ".orig")):
            continue
        if not (workspace_src / rel.parts[0]).is_dir():
            raise ConfigError(f"overlay package {rel.parts[0]!r} does not exist in {workspace_src}")
        pairs.append((src, workspace_src / rel))
    return pairs


NAV2_FILE = "billiebot_ws/src/billiebot_navigation/config/nav2_params.yaml"
BASE_DRIVER_FILE = "billiebot_ws/src/billiebot_base/config/base_driver.yaml"


DWB_FOOTPRINT_NOTE = ("D-11: collision-check the full CAD footprint polygon (non-circular robot, base_link 0.24 m behind the front); "
                      "replaces BaseObstacle - not both, so obstacle cost is not double counted; same weight as the tuned BaseObstacle.scale")


def footprint_aware_controller(text: str) -> str:
    """D-11: DWB FollowPath uses dwb_critics::ObstacleFootprintCritic instead of BaseObstacleCritic.

    Idempotent line edit that keeps comments: the critic is renamed in the `critics` list and its
    `<critic>.scale` key is renamed, keeping the existing value. Raises if neither form is found."""
    if re.search(r"critics:\s*\[[^\]]*\"ObstacleFootprint\"", text) and re.search(r"^\s*ObstacleFootprint\.scale:", text, re.M):
        return text
    crit = re.compile(r"^(\s*critics:\s*\[)([^\]]*)(\].*)$", re.M)
    m = crit.search(text)
    if not m or '"BaseObstacle"' not in m.group(2):
        raise ConfigError("nav2_params.yaml: DWB critics list with \"BaseObstacle\" not found")
    text = text[:m.start()] + m.group(1) + m.group(2).replace('"BaseObstacle"', '"ObstacleFootprint"') + m.group(3) + text[m.end():]
    scale = re.compile(r"^(\s*)BaseObstacle\.scale:(\s*)([^\s#]+).*$", re.M)
    s = scale.search(text)
    if not s:
        raise ConfigError("nav2_params.yaml: BaseObstacle.scale not found")
    text = text[:s.start()] + f"{s.group(1)}ObstacleFootprint.scale:{s.group(2)}{s.group(3)}  # {DWB_FOOTPRINT_NOTE}" + text[s.end():]
    return text


def plan_apply(repo_root: Path, candidate_text: str, overlay_dir: Path, description_pkg: Path, approved_sha: str,
               workspace_src: Path | None = None) -> tuple[list[FileChange], list[str]]:
    candidate = yaml.safe_load(candidate_text)
    problems = validate_geometry_schema(candidate)
    if problems:
        raise ApplyRefused("candidate geometry.yaml fails schema validation: " + "; ".join(problems))
    workspace_src = workspace_src or description_pkg.parent
    op_path = description_pkg / "config" / GEOMETRY_FILENAME
    operational = yaml.safe_load(op_path.read_text(encoding="utf-8")) if op_path.is_file() else None
    merged, notes = merge_with_operational(candidate, operational, approved_sha)
    changes: list[FileChange] = []
    op_old = op_path.read_text(encoding="utf-8") if op_path.is_file() else None
    op_new = dump_yaml(merged)
    if op_old != op_new:   # an identical operational geometry (same CAD, already applied) is not a change
        changes.append(FileChange(op_path, op_old, op_new))
    # Static, reviewed overlay files (robot description, hardware-profile launch defaults). Copied
    # only where different; every target's current bytes are bound into the approval manifest.
    for src, dst in overlay_targets(overlay_dir, workspace_src):
        new = src.read_text(encoding="utf-8")
        old = dst.read_text(encoding="utf-8") if dst.is_file() else None
        if old != new:
            changes.append(FileChange(dst, old, new))
    eff = effective_drive(merged)
    base_driver = repo_root / BASE_DRIVER_FILE
    text = base_driver.read_text(encoding="utf-8")
    new_text = text
    for key in ("wheel_radius", "wheel_separation"):
        if eff[key] is not None:
            new_text = _replace_yaml_scalar(new_text, ["base_bridge", "ros__parameters"], key, f"{eff[key]:.6g}")
    if new_text != text:
        changes.append(FileChange(base_driver, text, new_text))
    navg = merged.get("navigation_geometry") or {}
    fp = navg.get("footprint")
    if fp:
        nav = repo_root / NAV2_FILE
        text = nav.read_text(encoding="utf-8")
        value = '"' + "[" + ", ".join(f"[{p[0]:.4f}, {p[1]:.4f}]" for p in fp) + "]" + '"'
        pad = f"{float(navg.get('footprint_padding', 0.01)):.4g}"
        new_text = text
        for costmap in ("local_costmap", "global_costmap"):
            block = [costmap, costmap, "ros__parameters"]
            new_text = _replace_yaml_scalar(new_text, block, "footprint", value, insert_after="robot_radius")
            new_text = _replace_yaml_scalar(new_text, block, "footprint_padding", pad, insert_after="footprint")
            new_text = _comment_out_key(new_text, block, "robot_radius",
                                        "superseded by the CAD footprint polygon (D-4); Nav2 ignores robot_radius when footprint is set")
        new_text = footprint_aware_controller(new_text)
        if new_text != text:
            changes.append(FileChange(nav, text, new_text))
    return changes, notes


def write_changes(changes: list[FileChange], backup_dir: Path | None = None, repo_root: Path | None = None) -> None:
    """Write the planned files. Existing files are first copied to backup_dir under their
    repository-relative path (so files with the same name in different packages never collide)."""
    for change in changes:
        if backup_dir is not None and change.old is not None:
            rel = change.path.resolve().relative_to(repo_root.resolve()) if repo_root else Path(change.path.name)
            backup = backup_dir / rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(change.path, backup)
    for change in changes:
        change.path.parent.mkdir(parents=True, exist_ok=True)
        change.path.write_text(change.new, encoding="utf-8")
