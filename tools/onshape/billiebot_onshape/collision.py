"""Simplified collision and visual geometry derived from CAD (decision D-7).

Five-primitive collision model
------------------------------
    chassis_bottom_plate_collision  box       on `chassis`   from exactly one named CAD plate
    chassis_top_plate_collision     box       on `chassis`   from exactly one named CAD plate
    left_wheel_collision            cylinder  on left_wheel  drive_geometry radius / width
    right_wheel_collision           cylinder  on right_wheel drive_geometry radius / width
    caster_wheel_collision                sphere    on caster_wheel caster radius, at the link origin

Plate boxes
-----------
The plate occurrence is selected by its exact Onshape part name (metadata ``Name``), optionally
narrowed by part id or an occurrence glob; zero or several matches are reported, never guessed.
Its Part-Studio bounding box (``includeHidden=true``) is mapped into the chassis frame with the
occurrence transform applied exactly once:

    T_C_occ = inv(T_B_C) @ T_B_occ,    T_B_occ = inv(T_G_B) @ T_G_occ

If R(T_C_occ) is an axis permutation (within ``axis_alignment_tol_deg``) the box is the exact
axis-aligned envelope of the eight transformed corners (rpy = 0). Otherwise an oriented box
(size = part-frame extents, rpy = part orientation) is produced and flagged for review. The
extents are cross-checked against the union of the B-rep face boxes from Onshape body details.

The inertial model never uses these boxes: it comes from the CAD mass properties (mass.py).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .config import Config, glob_match
from .geometry import ComponentRecord, Mobility, box_corners, cylinder_points
from .transforms import invert, make_transform, matrix_to_rpy, rpy_to_matrix

PLATE_OK, PLATE_MISSING, PLATE_AMBIGUOUS, PLATE_NO_GEOMETRY = "ok", "missing", "ambiguous", "geometry_unavailable"


@dataclass
class CrossCheck:
    axis: str
    bbox_low: float
    bbox_high: float
    faces_low: float | None
    faces_high: float | None

    @property
    def max_diff_m(self) -> float | None:
        if self.faces_low is None or self.faces_high is None:
            return None
        return max(abs(self.bbox_low - self.faces_low), abs(self.bbox_high - self.faces_high))


@dataclass
class PlateResult:
    name: str
    role: str
    selector: dict[str, Any]
    status: str
    component: ComponentRecord | None = None
    candidates: list[str] = field(default_factory=list)
    aligned: bool | None = None
    misalignment_deg: float | None = None
    center: np.ndarray | None = None          # chassis frame
    size: np.ndarray | None = None
    rpy: np.ndarray | None = None
    extents_min: np.ndarray | None = None     # chassis-aligned envelope of the (possibly oriented) box
    extents_max: np.ndarray | None = None
    crosscheck: list[CrossCheck] = field(default_factory=list)
    volume_box_m3: float | None = None
    volume_cad_m3: float | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def part_name(self) -> str | None:
        return None if self.component is None else (self.component.part_name or self.component.occurrence.instance.base_name)


@dataclass
class Primitive:
    name: str
    link: str
    type: str                                  # box | cylinder | sphere
    xyz: np.ndarray                            # collision origin in the link frame
    rpy: np.ndarray
    size: np.ndarray | None = None             # box
    radius: float | None = None                # cylinder / sphere
    length: float | None = None                # cylinder (along the collision frame z axis)
    source: dict[str, Any] = field(default_factory=dict)
    T_base: np.ndarray | None = None           # primitive frame in base_link

    def aabb_base(self) -> tuple[np.ndarray, np.ndarray] | None:
        pts = self.surface_points(24)
        if pts is None:
            return None
        return pts.min(axis=0), pts.max(axis=0)

    def surface_points(self, n: int = 24) -> np.ndarray | None:
        """Points on the primitive surface in base_link (corners / rims / great circles)."""
        if self.T_base is None:
            return None
        if self.type == "box":
            h = self.size / 2.0
            local = box_corners(-h, h)
        elif self.type == "cylinder":
            ang = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
            ring = np.column_stack([self.radius * np.cos(ang), self.radius * np.sin(ang), np.zeros(n)])
            local = np.vstack([ring + [0, 0, self.length / 2.0], ring - [0, 0, self.length / 2.0]])
        else:
            ang = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
            c, s = np.cos(ang), np.sin(ang)
            r = self.radius
            local = np.vstack([np.column_stack([r * c, r * s, 0 * c]), np.column_stack([r * c, 0 * c, r * s]),
                               np.column_stack([0 * c, r * c, r * s])])
        return (self.T_base[:3, :3] @ local.T).T + self.T_base[:3, 3]

    def contains_base(self, pts: np.ndarray, tol: float = 1e-9) -> np.ndarray:
        """Boolean mask of base_link points inside the primitive."""
        assert self.T_base is not None
        inv = invert(self.T_base)
        loc = (inv[:3, :3] @ pts.T).T + inv[:3, 3]
        if self.type == "box":
            return np.all(np.abs(loc) <= self.size / 2.0 + tol, axis=1)
        if self.type == "cylinder":
            return (np.hypot(loc[:, 0], loc[:, 1]) <= self.radius + tol) & (np.abs(loc[:, 2]) <= self.length / 2.0 + tol)
        return np.linalg.norm(loc, axis=1) <= self.radius + tol


@dataclass
class SensorBody:
    link: str
    shape: str
    center: np.ndarray        # link frame
    size: np.ndarray          # box size; cylinder: [2r, 2r, length]
    rpy: np.ndarray
    component: ComponentRecord
    aligned: bool
    notes: list[str] = field(default_factory=list)

    @property
    def radius(self) -> float:
        return float(max(self.size[0], self.size[1]) / 2.0)


@dataclass
class CollisionModel:
    plates: list[PlateResult]
    primitives: list[Primitive]
    sensor_bodies: dict[str, SensorBody]
    related_structure: list[dict[str, Any]]
    omitted_components: list[dict[str, Any]]
    ground_z: float | None
    problems: list[str] = field(default_factory=list)

    def primitive(self, name: str) -> Primitive | None:
        return next((p for p in self.primitives if p.name == name), None)


# --------------------------------------------------------------------------------------------


def axis_permutation_error_deg(R: np.ndarray) -> float:
    """Largest angle between a rotation's columns and the nearest +-coordinate axis."""
    worst = 0.0
    for col in R.T:
        worst = max(worst, math.degrees(math.acos(max(-1.0, min(1.0, float(np.max(np.abs(col))))))))
    return worst


def select_occurrences(components: list[ComponentRecord], selector: dict[str, Any]) -> list[ComponentRecord]:
    """Exact part-name selection (metadata Name, falling back to the instance name without <n>)."""
    name = selector.get("part_name")
    pid = selector.get("part_id")
    occ_glob = selector.get("occurrence")
    out = []
    for rec in components:
        inst = rec.occurrence.instance
        if name is not None and name not in {rec.part_name, inst.base_name}:
            continue
        if pid is not None and inst.part_id != pid:
            continue
        if occ_glob is not None and not glob_match(rec.occurrence.name_path, occ_glob):
            continue
        if name is None and pid is None and occ_glob is None:
            continue
        out.append(rec)
    return out


def face_box_union(body_details: Any) -> tuple[np.ndarray, np.ndarray] | None:
    """Union of the B-rep face bounding boxes (part frame) from an Onshape body-details response."""
    if not isinstance(body_details, dict):
        return None
    lows, highs = [], []
    for body in body_details.get("bodies") or []:
        for face in body.get("faces") or []:
            box = face.get("box") or {}
            try:
                lo = [float(box["minCorner"][k]) for k in "xyz"]
                hi = [float(box["maxCorner"][k]) for k in "xyz"]
            except (KeyError, TypeError, ValueError):
                continue
            lows.append(lo)
            highs.append(hi)
    if not lows:
        return None
    return np.min(np.asarray(lows), axis=0), np.max(np.asarray(highs), axis=0)


def resolve_plate(components: list[ComponentRecord], plate_cfg: dict[str, Any], T_B_C: np.ndarray,
                  body_details: dict, align_tol_deg: float) -> PlateResult:
    sel = dict(plate_cfg.get("select") or {})
    res = PlateResult(name=str(plate_cfg["name"]), role=str(plate_cfg.get("role", "")), selector=sel, status=PLATE_MISSING)
    matches = select_occurrences(components, sel)
    res.candidates = [m.occurrence.name_path for m in matches]
    if not matches:
        res.notes.append(f"no CAD occurrence matches {sel}; the collision box is not generated")
        return res
    if len(matches) > 1:
        res.status = PLATE_AMBIGUOUS
        res.notes.append(f"{len(matches)} occurrences match {sel}: {', '.join(res.candidates)}; narrow the selector "
                         "(part_id or occurrence) - no occurrence is chosen arbitrarily")
        return res
    rec = matches[0]
    res.component = rec
    if rec.T_base is None or rec.bbox_low is None or rec.bbox_high is None:
        res.status = PLATE_NO_GEOMETRY
        res.notes.append("occurrence transform or part bounding box unavailable")
        return res
    res.status = PLATE_OK
    T_C_occ = invert(T_B_C) @ rec.T_base
    R, t = T_C_occ[:3, :3], T_C_occ[:3, 3]
    res.misalignment_deg = axis_permutation_error_deg(R)
    res.aligned = res.misalignment_deg <= align_tol_deg
    corners = (R @ box_corners(rec.bbox_low, rec.bbox_high).T).T + t
    res.extents_min, res.extents_max = corners.min(axis=0), corners.max(axis=0)
    if res.aligned:
        res.center = (res.extents_min + res.extents_max) / 2.0
        res.size = res.extents_max - res.extents_min
        res.rpy = np.zeros(3)
    else:
        res.center = R @ ((rec.bbox_low + rec.bbox_high) / 2.0) + t
        res.size = rec.bbox_high - rec.bbox_low
        res.rpy = np.asarray(matrix_to_rpy(R)[:3])
        res.notes.append(f"plate is rotated {res.misalignment_deg:.3f} deg from the chassis axes: ORIENTED box generated "
                         "(size = part-frame extents, rpy = part orientation); flagged for engineering review")
    res.volume_box_m3 = float(np.prod(res.size))
    res.volume_cad_m3 = rec.volume_m3
    faces = face_box_union(body_details.get(rec.occurrence.part_key))
    if faces is None:
        res.notes.append("body details unavailable: B-rep cross-check not performed")
    else:
        for i, axis in enumerate("xyz"):
            res.crosscheck.append(CrossCheck(axis, float(rec.bbox_low[i]), float(rec.bbox_high[i]), float(faces[0][i]), float(faces[1][i])))
    return res


def sensor_body(components: list[ComponentRecord], link: str, cfg: dict[str, Any], frames: dict, align_tol_deg: float) -> SensorBody | None:
    matches = [c for c in components if glob_match(c.occurrence.name_path, str(cfg.get("match", "")))]
    frame = frames.get(link)
    if len(matches) != 1 or frame is None or frame.pose_base is None:
        return None
    rec = matches[0]
    if rec.T_base is None or rec.bbox_low is None:
        return None
    T_L_occ = invert(frame.pose_base.T) @ rec.T_base
    R, t = T_L_occ[:3, :3], T_L_occ[:3, 3]
    mis = axis_permutation_error_deg(R)
    aligned = mis <= align_tol_deg
    corners = (R @ box_corners(rec.bbox_low, rec.bbox_high).T).T + t
    if aligned:
        lo, hi = corners.min(axis=0), corners.max(axis=0)
        center, size, rpy = (lo + hi) / 2.0, hi - lo, np.zeros(3)
    else:
        center = R @ ((rec.bbox_low + rec.bbox_high) / 2.0) + t
        size, rpy = rec.bbox_high - rec.bbox_low, np.asarray(matrix_to_rpy(R)[:3])
    body = SensorBody(link=link, shape=str(cfg.get("shape", "box")), center=center, size=size, rpy=rpy, component=rec, aligned=aligned)
    if body.shape == "cylinder" and aligned:
        if abs(size[0] - size[1]) > 1e-6:
            body.notes.append(f"cylinder fitted to a {size[0] * 1000:.2f} x {size[1] * 1000:.2f} mm footprint (radius = half the larger side)")
    elif body.shape == "cylinder":
        body.shape = "box"
        body.notes.append("part not aligned with the link axes; box used instead of a cylinder")
    return body


def build_collision_model(components: list[ComponentRecord], frames: dict, mobility: Mobility | None, raw_body_details: dict,
                          config: Config) -> CollisionModel:
    ccfg = config.components.get("collision") or {}
    align_tol = float(ccfg.get("axis_alignment_tol_deg", 0.01))
    chassis_link = str(ccfg.get("chassis_link", "chassis"))
    problems: list[str] = []
    chassis = frames.get(chassis_link)
    T_B_C = None if chassis is None or chassis.pose_base is None else chassis.pose_base.T
    plates: list[PlateResult] = []
    primitives: list[Primitive] = []
    if T_B_C is None:
        problems.append(f"{chassis_link} frame unresolved: plate boxes cannot be expressed in the chassis frame")
    for plate_cfg in ccfg.get("plates") or []:
        if T_B_C is None:
            plates.append(PlateResult(str(plate_cfg["name"]), str(plate_cfg.get("role", "")), dict(plate_cfg.get("select") or {}),
                                      PLATE_NO_GEOMETRY, notes=["chassis frame unresolved"]))
            continue
        plate = resolve_plate(components, plate_cfg, T_B_C, raw_body_details, align_tol)
        plates.append(plate)
        if plate.status == PLATE_OK:
            rec = plate.component
            assert rec is not None
            primitives.append(Primitive(
                name=plate.name, link=chassis_link, type="box", xyz=plate.center, rpy=plate.rpy, size=plate.size,
                source={"part_name": plate.part_name, "part_id": rec.occurrence.instance.part_id,
                        "occurrence_path": list(rec.occurrence.path), "occurrence_name": rec.occurrence.name_path,
                        "method": "part bounding box (includeHidden) transformed into chassis; " +
                                  ("axis-aligned envelope" if plate.aligned else "oriented box")},
                T_base=T_B_C @ make_transform(rpy_to_matrix(*plate.rpy), plate.center),
            ))
        else:
            problems.append(f"{plate.name}: {plate.status} ({'; '.join(plate.notes)})")

    wheel_cfg = ccfg.get("wheels") or {}
    if mobility is not None:
        for name, wc in wheel_cfg.items():
            wheel = getattr(mobility, str(wc.get("side")))
            link = str(wc.get("link"))
            fr = frames.get(link)
            if wheel.radius_m is None or wheel.width_m is None or fr is None or fr.pose_base is None:
                problems.append(f"{name}: wheel geometry or {link} frame unresolved")
                continue
            primitives.append(Primitive(name=name, link=link, type="cylinder", xyz=np.zeros(3), rpy=np.zeros(3),
                                        radius=float(mobility.wheel_radius_m or wheel.radius_m), length=float(wheel.width_m),
                                        source={"method": "drive_geometry wheel_radius / wheel_width; axis = link z (joint axis line)"},
                                        T_base=fr.pose_base.T.copy()))
        cc = ccfg.get("caster_wheel_collision") or {}
        link = str(cc.get("link", "caster_wheel"))
        fr = frames.get(link)
        if mobility.caster.radius_m is None or fr is None or fr.pose_base is None:
            problems.append("caster_wheel_collision: caster radius or caster frame unresolved")
        else:
            primitives.append(Primitive(name="caster_wheel_collision", link=link, type="sphere", xyz=np.zeros(3), rpy=np.zeros(3),
                                        radius=float(mobility.caster.radius_m),
                                        source={"method": "caster wheel radius (largest coaxial cylindrical face); sphere centred on the "
                                                          "caster link origin (= CAD caster wheel centre), translation applied once"},
                                        T_base=fr.pose_base.T.copy()))

    bodies = {}
    for link, cfg in (config.components.get("sensor_bodies") or {}).items():
        b = sensor_body(components, link, cfg, frames, align_tol)
        if b is not None:
            bodies[link] = b

    # Structure related to the plates (e.g. other 'Chassis' parts) and how far it extends beyond them.
    related = []
    plate_ids = {id(p.component) for p in plates if p.component is not None}
    plate_boxes = [p for p in plates if p.status == PLATE_OK]
    for rec in components:
        if id(rec) in plate_ids or rec.extent_base_min is None:
            continue
        name = rec.part_name or rec.occurrence.instance.base_name
        if not any(glob_match(name, pat) for pat in ccfg.get("related_structure") or []):
            continue
        lo_c, hi_c = _extent_in(T_B_C, rec)
        beyond = {}
        if plate_boxes:
            lo_p = np.min([p.extents_min for p in plate_boxes], axis=0)
            hi_p = np.max([p.extents_max for p in plate_boxes], axis=0)
            for i, ax in enumerate("xyz"):
                if lo_c[i] < lo_p[i] - 1e-9:
                    beyond[f"-{ax}"] = float(lo_p[i] - lo_c[i])
                if hi_c[i] > hi_p[i] + 1e-9:
                    beyond[f"+{ax}"] = float(hi_c[i] - hi_p[i])
        related.append({"part_name": name, "label": rec.label, "extents_min": lo_c, "extents_max": hi_c, "beyond_plates_m": beyond})

    # Components not enclosed by any collision primitive (they are intentionally omitted, D-7.9).
    omitted = []
    for rec in components:
        if id(rec) in plate_ids or rec.T_base is None or rec.bbox_low is None:
            continue
        if rec.cylinder is not None and rec.cylinder.center_local is not None:
            pts = cylinder_points(rec.cylinder, rec.T_base, 36)        # exact wheel / caster rims
        else:
            pts = (rec.T_base[:3, :3] @ box_corners(rec.bbox_low, rec.bbox_high).T).T + rec.T_base[:3, 3]
        inside = np.zeros(len(pts), dtype=bool)
        for prim in primitives:
            if prim.T_base is not None:
                inside |= prim.contains_base(pts, tol=1e-6)
        if not np.all(inside):
            omitted.append({"component": rec.label, "occurrence": rec.occurrence.name_path, "link": rec.link,
                            "extents_min_base": pts.min(axis=0), "extents_max_base": pts.max(axis=0),
                            "points_outside": int((~inside).sum()), "points": len(pts)})
    ground = None
    if mobility is not None and "base_footprint" in mobility.ground_z:
        ground = mobility.ground_z["base_footprint"]
    return CollisionModel(plates=plates, primitives=primitives, sensor_bodies=bodies, related_structure=related,
                          omitted_components=omitted, ground_z=ground, problems=problems)


def _extent_in(T_B_C: np.ndarray | None, rec: ComponentRecord) -> tuple[np.ndarray, np.ndarray]:
    pts = (rec.T_base[:3, :3] @ box_corners(rec.bbox_low, rec.bbox_high).T).T + rec.T_base[:3, 3]
    if T_B_C is not None:
        inv = invert(T_B_C)
        pts = (inv[:3, :3] @ pts.T).T + inv[:3, 3]
    return pts.min(axis=0), pts.max(axis=0)


# --------------------------------------------------------------------------------------------
# Geometric relations used by validation
# --------------------------------------------------------------------------------------------


def primitives_overlap(a: Primitive, b: Primitive, samples: int = 4000) -> bool:
    """Conservative overlap test by dense surface/volume sampling of `a` against `b` (and vice versa)."""
    rng = np.random.default_rng(0)

    def volume_samples(p: Primitive) -> np.ndarray:
        assert p.T_base is not None
        u = rng.uniform(-1.0, 1.0, size=(samples, 3))
        if p.type == "box":
            loc = u * (p.size / 2.0)
        elif p.type == "cylinder":
            r = p.radius * np.sqrt(np.abs(u[:, 0]))
            th = math.pi * u[:, 1]
            loc = np.column_stack([r * np.cos(th), r * np.sin(th), u[:, 2] * p.length / 2.0])
        else:
            v = rng.normal(size=(samples, 3))
            v /= np.linalg.norm(v, axis=1)[:, None]
            loc = v * (p.radius * np.cbrt(np.abs(u[:, 0])))[:, None]
        return (p.T_base[:3, :3] @ loc.T).T + p.T_base[:3, 3]

    return bool(np.any(b.contains_base(volume_samples(a))) or np.any(a.contains_base(volume_samples(b))))


def plate_gap(model: CollisionModel) -> dict[str, Any] | None:
    """Open volume between the bottom and top plate boxes (chassis-aligned)."""
    bottom = next((p for p in model.plates if p.role == "bottom_plate" and p.status == PLATE_OK), None)
    top = next((p for p in model.plates if p.role == "top_plate" and p.status == PLATE_OK), None)
    if bottom is None or top is None:
        return None
    z0, z1 = float(bottom.extents_max[2]), float(top.extents_min[2])
    lo_xy = np.maximum(bottom.extents_min[:2], top.extents_min[:2])
    hi_xy = np.minimum(bottom.extents_max[:2], top.extents_max[:2])
    return {"bottom_top_z": z0, "top_bottom_z": z1, "separation_m": z1 - z0, "overlap_xy_min": lo_xy, "overlap_xy_max": hi_xy}
