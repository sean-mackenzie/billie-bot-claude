"""Component geometry, wheel/caster geometry, robot envelope, footprint and mobility derivation.

Intrinsic vs assembly-aligned dimensions
----------------------------------------
* ``dims_part_frame`` are bounding-box extents along the part's OWN Part Studio axes (Onshape
  per-part bounding box with includeHidden=true). They are the intrinsic length/width/height only
  when the part was modelled axis-aligned in its Part Studio - the catalog states this caveat.
* ``extent_base`` are extents along base_link axes of the transformed part box. For parts
  installed at an angle this over-estimates the physical size; it is used only as a conservative
  envelope, never reported as intrinsic size.
* The Onshape *assembly* bounding-box endpoint boxes transformed part boxes, so a wheel spun by
  an arbitrary CAD angle inflates it (observed: 47.3 mm for a 34 mm wheel). It is not used for
  dimensions.

Wheel radius (method ``coaxial_cylinder``)
------------------------------------------
radius = largest cylindrical face whose axis is collinear with the spin axis (exact B-rep
surface from Onshape body details); validated against the part-frame bounding box half-extents
perpendicular to the axis; width = bounding-box extent along the axis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .assembly import AssemblyModel, Occurrence
from .config import Config, first_rule
from .fetch import RawData
from .transforms import angle_between_lines

CIRCLE_SAMPLES = 72


# --------------------------------------------------------------------------------------------
# Data records
# --------------------------------------------------------------------------------------------


@dataclass
class CylinderGeometry:
    radius_m: float
    width_m: float | None
    axis_local: np.ndarray
    center_local: np.ndarray | None
    axial_range_local: tuple[float, float] | None
    bbox_half_extents_m: tuple[float, float] | None
    radius_bbox_error_m: float | None
    method: str = "coaxial_cylinder"
    notes: list[str] = field(default_factory=list)


@dataclass
class ComponentRecord:
    occurrence: Occurrence
    label: str
    category: str
    link: str
    part_name: str | None = None                # exact Onshape part name (metadata 'Name')
    bbox_low: np.ndarray | None = None
    bbox_high: np.ndarray | None = None
    cylinder: CylinderGeometry | None = None
    T_base: np.ndarray | None = None            # T_B_occ
    extent_base_min: np.ndarray | None = None
    extent_base_max: np.ndarray | None = None
    # mass properties (filled by mass.py)
    mass_kg: float | None = None
    mass_plain_kg: float | None = None
    volume_m3: float | None = None
    centroid_local: np.ndarray | None = None
    inertia_local: np.ndarray | None = None
    has_mass: bool | None = None
    mass_source: str = "missing"
    com_inertia_basis: str = ""
    material: str | None = None
    density_kg_m3: float | None = None
    density_source: str = ""
    confidence: str = "none"
    geometry_source: str = ""
    status: str = "ok"
    notes: list[str] = field(default_factory=list)

    @property
    def dims_part_frame_m(self) -> np.ndarray | None:
        if self.bbox_low is None or self.bbox_high is None:
            return None
        return self.bbox_high - self.bbox_low

    @property
    def extent_base_m(self) -> np.ndarray | None:
        if self.extent_base_min is None or self.extent_base_max is None:
            return None
        return self.extent_base_max - self.extent_base_min


# --------------------------------------------------------------------------------------------
# Raw-response helpers
# --------------------------------------------------------------------------------------------


def parse_bbox(resp: Any) -> tuple[np.ndarray, np.ndarray] | None:
    if not isinstance(resp, dict):
        return None
    try:
        low = np.array([resp["lowX"], resp["lowY"], resp["lowZ"]], dtype=float)
        high = np.array([resp["highX"], resp["highY"], resp["highZ"]], dtype=float)
    except (KeyError, TypeError, ValueError):
        return None
    if not (np.all(np.isfinite(low)) and np.all(np.isfinite(high))):
        return None
    if np.allclose(low, 0.0) and np.allclose(high, 0.0):
        return None  # Onshape returns all zeros for hidden bodies when includeHidden is false
    if np.any(high < low):
        return None
    return low, high


def _vec(d: Any) -> np.ndarray:
    if isinstance(d, dict):
        return np.array([d.get("x", 0.0), d.get("y", 0.0), d.get("z", 0.0)], dtype=float)
    return np.asarray(d, dtype=float)


def cylinder_surfaces(body_details: Any) -> list[tuple[float, np.ndarray, np.ndarray]]:
    out = []
    if not isinstance(body_details, dict):
        return out
    for body in body_details.get("bodies") or []:
        for face in body.get("faces") or []:
            surface = face.get("surface") or {}
            if str(surface.get("type", "")).upper() != "CYLINDER":
                continue
            try:
                radius = float(surface["radius"])
                axis = _vec(surface["axis"])
                origin = _vec(surface["origin"])
            except (KeyError, TypeError, ValueError):
                continue
            if radius > 0 and np.linalg.norm(axis) > 0:
                out.append((radius, axis / np.linalg.norm(axis), origin))
    return out


def _point_line_distance(p: np.ndarray, p0: np.ndarray, a: np.ndarray) -> float:
    d = p - p0
    return float(np.linalg.norm(d - np.dot(d, a) * a))


def coaxial_cylinder(body_details: Any, bbox: tuple[np.ndarray, np.ndarray] | None, radius_tol_m: float) -> CylinderGeometry | None:
    cyls = cylinder_surfaces(body_details)
    if not cyls:
        return None
    r_max, a, p0 = max(cyls, key=lambda c: c[0])
    coax = [c for c in cyls if angle_between_lines(c[1], a) < 1e-6 and _point_line_distance(c[2], p0, a) < 1e-7]
    radius = max(c[0] for c in coax)
    geom = CylinderGeometry(radius_m=radius, width_m=None, axis_local=a, center_local=None, axial_range_local=None,
                            bbox_half_extents_m=None, radius_bbox_error_m=None)
    idx = int(np.argmax(np.abs(a)))
    aligned = abs(a[idx]) > math.cos(math.radians(1e-4))
    if bbox is None:
        geom.notes.append("part bounding box unavailable; width and centre not derived")
        return geom
    low, high = bbox
    if not aligned:
        geom.notes.append("spin axis is not aligned with a Part Studio axis; bounding-box cross-check and width not derived")
        return geom
    others = [i for i in range(3) if i != idx]
    halves = tuple(float((high[i] - low[i]) / 2.0) for i in others)
    geom.bbox_half_extents_m = halves  # type: ignore[assignment]
    geom.radius_bbox_error_m = max(abs(h - radius) for h in halves)
    geom.width_m = float(high[idx] - low[idx])
    geom.axial_range_local = (float(low[idx]), float(high[idx]))
    mid = (low[idx] + high[idx]) / 2.0
    t = (mid - p0[idx]) / a[idx]
    geom.center_local = p0 + t * a
    if geom.radius_bbox_error_m > radius_tol_m:
        geom.notes.append(
            f"cylinder radius {radius * 1000:.3f} mm disagrees with bounding-box half extents "
            f"{[round(h * 1000, 3) for h in halves]} mm (tolerance {radius_tol_m * 1000:.3f} mm)"
        )
    return geom


# --------------------------------------------------------------------------------------------
# Component catalog
# --------------------------------------------------------------------------------------------


def build_components(model: AssemblyModel, raw: RawData, config: Config, T_B_G: np.ndarray) -> list[ComponentRecord]:
    comp_cfg = config.components
    rules_link = (comp_cfg.get("links") or {}).get("rules") or []
    default_link = (comp_cfg.get("links") or {}).get("default", "chassis")
    radius_tol = config.tol("mechanical", "wheel_radius_agreement_mm") / 1000.0
    parts_by_key = {(p.get("documentId"), p.get("elementId"), p.get("partId"), p.get("configuration", "") or ""): p
                    for p in (raw.assembly or {}).get("parts") or []}
    records: list[ComponentRecord] = []
    for occ in model.part_occurrences():
        name_path = occ.name_path
        label = first_rule(comp_cfg.get("labels") or [], name_path, "label") or occ.instance.base_name
        category = first_rule(comp_cfg.get("categories") or [], name_path, "category") or "unclassified"
        link = first_rule(rules_link, name_path, "link") or default_link
        rec = ComponentRecord(occurrence=occ, label=label, category=category, link=link)
        if occ.T is None:
            rec.status = "invalid_transform"
            rec.notes.append(occ.error or "invalid occurrence transform")
            records.append(rec)
            continue
        rec.T_base = T_B_G @ occ.T
        if occ.instance.is_standard_content:
            rec.notes.append("standard content part: geometry/mass endpoints may not apply")
        key = occ.part_key
        bbox = parse_bbox(raw.bbox.get(key))
        if bbox is None:
            rec.notes.append("part bounding box unavailable")
            rec.geometry_source = "unavailable"
        else:
            rec.bbox_low, rec.bbox_high = bbox
            rec.geometry_source = "onshape_part_bbox(includeHidden=true)"
            corners = box_corners(*bbox)
            pts = (rec.T_base[:3, :3] @ corners.T).T + rec.T_base[:3, 3]
            rec.extent_base_min, rec.extent_base_max = pts.min(axis=0), pts.max(axis=0)
        method = first_rule(comp_cfg.get("geometry_methods") or [], name_path, "method")
        if method == "coaxial_cylinder":
            cyl = coaxial_cylinder(raw.body_details.get(key), bbox, radius_tol)
            if cyl is None:
                rec.notes.append("coaxial_cylinder: no cylindrical faces available (body details missing)")
                rec.status = "geometry_incomplete"
            else:
                rec.cylinder = cyl
                rec.geometry_source = "onshape_body_details(cylinder faces) + part_bbox"
                rec.notes.extend(cyl.notes)
                if cyl.center_local is not None:
                    pts = cylinder_points(cyl, rec.T_base)
                    rec.extent_base_min, rec.extent_base_max = pts.min(axis=0), pts.max(axis=0)
        part = parts_by_key.get((occ.instance.document_id, occ.instance.element_id, occ.instance.part_id, occ.instance.configuration or ""))
        if part is None:
            rec.notes.append("part not listed in assembly 'parts' section")
        records.append(rec)
    return records


def box_corners(low: np.ndarray, high: np.ndarray) -> np.ndarray:
    return np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])], dtype=float)


def cylinder_points(cyl: CylinderGeometry, T_base: np.ndarray, samples: int = CIRCLE_SAMPLES) -> np.ndarray:
    """Points on the two rim circles of a cylinder (exact silhouette for projections), in base_link."""
    a = cyl.axis_local
    helper = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(a, helper)
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    assert cyl.axial_range_local is not None and cyl.center_local is not None
    idx = int(np.argmax(np.abs(a)))
    pts = []
    for bound in cyl.axial_range_local:
        t = (bound - cyl.center_local[idx]) / a[idx]
        c = cyl.center_local + t * a
        for k in range(samples):
            ang = 2.0 * math.pi * k / samples
            pts.append(c + cyl.radius_m * (math.cos(ang) * u + math.sin(ang) * v))
    pts_arr = np.array(pts)
    return (T_base[:3, :3] @ pts_arr.T).T + T_base[:3, 3]


def envelope_points(components: list[ComponentRecord], exclude: list[str]) -> tuple[np.ndarray, list[str]]:
    pts: list[np.ndarray] = []
    missing: list[str] = []
    for rec in components:
        if any(_glob(rec.occurrence.name_path, pat) for pat in exclude):
            continue
        if rec.T_base is None:
            missing.append(rec.occurrence.name_path)
            continue
        if rec.cylinder is not None and rec.cylinder.center_local is not None:
            pts.append(cylinder_points(rec.cylinder, rec.T_base))
        elif rec.bbox_low is not None and rec.bbox_high is not None:
            corners = box_corners(rec.bbox_low, rec.bbox_high)
            pts.append((rec.T_base[:3, :3] @ corners.T).T + rec.T_base[:3, 3])
        else:
            missing.append(rec.occurrence.name_path)
    return (np.vstack(pts) if pts else np.zeros((0, 3))), missing


def _glob(name: str, pattern: str) -> bool:
    import fnmatch

    return fnmatch.fnmatchcase(name, pattern)


# --------------------------------------------------------------------------------------------
# Footprint
# --------------------------------------------------------------------------------------------


def cross2(a, b) -> float:
    """z-component of the cross product of two 2-D vectors (np.cross no longer accepts 2-D input)."""
    return float(a[0] * b[1] - a[1] * b[0])


def convex_hull_2d(points: np.ndarray) -> np.ndarray:
    """Andrew's monotone chain; counter-clockwise, no duplicate closing vertex, collinear removed."""
    pts = sorted({(round(float(x), 12), round(float(y), 12)) for x, y in points})
    if len(pts) <= 2:
        return np.array(pts, dtype=float)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 1e-15:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 1e-15:
            upper.pop()
        upper.append(p)
    return np.array(lower[:-1] + upper[:-1], dtype=float)


def simplify_hull(hull: np.ndarray, tol_m: float) -> np.ndarray:
    """Remove vertices whose removal moves the boundary inward by less than tol_m.

    Only removes vertices; the result is the hull of a subset of vertices, which is contained in
    the original hull. To guarantee the simplified polygon never under-estimates the robot, the
    caller offsets it outward by at least ``tol_m`` (see :func:`offset_convex`).
    """
    pts = [tuple(p) for p in hull]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        for i in range(len(pts)):
            a, b, c = np.array(pts[i - 1]), np.array(pts[i]), np.array(pts[(i + 1) % len(pts)])
            ac = c - a
            if np.linalg.norm(ac) < 1e-12:
                continue
            dist = abs(cross2(ac, b - a)) / float(np.linalg.norm(ac))
            if dist < tol_m:
                del pts[i]
                changed = True
                break
    return np.array(pts, dtype=float)


def offset_convex(poly: np.ndarray, margin: float) -> np.ndarray:
    """Outward offset of a CCW convex polygon by `margin` (mitred corners; contains the original)."""
    if margin <= 0 or len(poly) < 3:
        return poly.copy()
    n = len(poly)
    lines = []
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        d = (q - p) / np.linalg.norm(q - p)
        normal = np.array([d[1], -d[0]])  # outward for CCW
        lines.append((p + margin * normal, d))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        denom = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(denom) < 1e-12:
            out.append(p2)
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / denom
        out.append(p1 + t * d1)
    return np.array(out)


def polygon_contains(poly: np.ndarray, pts: np.ndarray, tol: float = 1e-9) -> bool:
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        edge = q - p
        rel = pts[:, :2] - p
        crossv = edge[0] * rel[:, 1] - edge[1] * rel[:, 0]
        if np.any(crossv < -tol * np.linalg.norm(edge)):
            return False
    return True


@dataclass
class Footprint:
    hull_raw: np.ndarray
    polygon: np.ndarray
    margin_m: float
    simplify_tol_m: float
    circumscribed_radius_m: float
    inscribed_radius_m: float | None
    contains_all_points: bool


def build_footprint(points: np.ndarray, margin_m: float, simplify_tol_m: float) -> Footprint | None:
    if len(points) < 3:
        return None
    hull = convex_hull_2d(points[:, :2])
    simplified = simplify_hull(hull, simplify_tol_m)
    polygon = offset_convex(simplified, margin_m + (simplify_tol_m if len(simplified) < len(hull) else 0.0))
    contains = polygon_contains(polygon, points)
    circ = float(max(np.linalg.norm(p) for p in polygon))
    inscribed = None
    if polygon_contains(polygon, np.zeros((1, 3))):
        dists = []
        for i in range(len(polygon)):
            p, q = polygon[i], polygon[(i + 1) % len(polygon)]
            dists.append(abs(cross2(q - p, -p)) / float(np.linalg.norm(q - p)))
        inscribed = min(dists)
    return Footprint(hull_raw=hull, polygon=polygon, margin_m=margin_m, simplify_tol_m=simplify_tol_m,
                     circumscribed_radius_m=circ, inscribed_radius_m=inscribed, contains_all_points=contains)


# --------------------------------------------------------------------------------------------
# Mobility
# --------------------------------------------------------------------------------------------


@dataclass
class WheelResult:
    side: str
    component: ComponentRecord | None
    center_base: np.ndarray | None       # wheel mid-plane on the axis, from geometry
    axis_base: np.ndarray | None
    radius_m: float | None
    width_m: float | None
    frame_origin_base: np.ndarray | None  # from the frame_*_wheel connector
    notes: list[str] = field(default_factory=list)


@dataclass
class Mobility:
    left: WheelResult
    right: WheelResult
    caster: WheelResult
    wheel_separation_m: float | None = None
    wheel_radius_m: float | None = None
    axle_midpoint_base: np.ndarray | None = None
    axle_height_m: float | None = None
    ground_z: dict[str, float] = field(default_factory=dict)
    extents: dict[str, float] = field(default_factory=dict)
    envelope_missing: list[str] = field(default_factory=list)
    footprint: Footprint | None = None
    chassis_box_center: np.ndarray | None = None
    chassis_box_size: np.ndarray | None = None


def _find_component(components: list[ComponentRecord], pattern: str) -> ComponentRecord | None:
    matches = [c for c in components if _glob(c.occurrence.name_path, pattern)]
    return matches[0] if len(matches) == 1 else None


def _wheel(side: str, comp: ComponentRecord | None, frame_origin: np.ndarray | None) -> WheelResult:
    res = WheelResult(side, comp, None, None, None, None, frame_origin)
    if comp is None:
        res.notes.append(f"{side}: wheel component not found (or ambiguous) in components.yaml match")
        return res
    cyl = comp.cylinder
    if cyl is None or comp.T_base is None:
        res.notes.append(f"{side}: cylinder geometry unavailable")
        return res
    res.radius_m = cyl.radius_m
    res.width_m = cyl.width_m
    res.axis_base = comp.T_base[:3, :3] @ cyl.axis_local
    if cyl.center_local is not None:
        res.center_base = comp.T_base[:3, :3] @ cyl.center_local + comp.T_base[:3, 3]
    return res


def derive_mobility(components: list[ComponentRecord], frames: dict, config: Config) -> Mobility:
    comp_cfg = config.components
    dw = comp_cfg.get("drive_wheels") or {}
    caster_cfg = comp_cfg.get("caster") or {}

    def frame_origin(name: str | None) -> np.ndarray | None:
        res = frames.get(name) if name else None
        return None if res is None or res.pose_base is None else res.pose_base.xyz_m

    left = _wheel("left", _find_component(components, dw.get("left", {}).get("match", "")), frame_origin(dw.get("left", {}).get("frame")))
    right = _wheel("right", _find_component(components, dw.get("right", {}).get("match", "")), frame_origin(dw.get("right", {}).get("frame")))
    caster = _wheel("caster", _find_component(components, caster_cfg.get("match", "")), frame_origin(caster_cfg.get("frame")))
    mob = Mobility(left=left, right=right, caster=caster)

    if left.center_base is not None and right.center_base is not None:
        mob.axle_midpoint_base = (left.center_base + right.center_base) / 2.0
        if left.axis_base is not None:
            axis = left.axis_base / np.linalg.norm(left.axis_base)
            mob.wheel_separation_m = abs(float(np.dot(left.center_base - right.center_base, axis)))
    if left.radius_m is not None and right.radius_m is not None:
        mob.wheel_radius_m = (left.radius_m + right.radius_m) / 2.0
    for wheel in (left, right, caster):
        if wheel.center_base is not None and wheel.radius_m is not None:
            mob.ground_z[wheel.side] = float(wheel.center_base[2] - wheel.radius_m)
    fp = frames.get("base_footprint")
    if fp is not None and fp.pose_base is not None:
        mob.ground_z["base_footprint"] = float(fp.pose_base.xyz_m[2])
    if "left" in mob.ground_z and "right" in mob.ground_z:
        mob.axle_height_m = -0.5 * (mob.ground_z["left"] + mob.ground_z["right"])

    exclude = (comp_cfg.get("envelope") or {}).get("exclude") or []
    pts, missing = envelope_points(components, exclude)
    mob.envelope_missing = missing
    if len(pts):
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        mob.extents = {
            "forward_m": float(hi[0]), "rearward_m": float(lo[0]), "left_m": float(hi[1]), "right_m": float(lo[1]),
            "top_m": float(hi[2]), "bottom_m": float(lo[2]),
            "overall_length_m": float(hi[0] - lo[0]), "overall_width_m": float(hi[1] - lo[1]), "overall_height_m": float(hi[2] - lo[2]),
        }
        nav = config.validation.get("footprint") or {}
        mob.footprint = build_footprint(pts, float(nav.get("margin_m", 0.0)), float(nav.get("simplify_tolerance_m", 0.002)))
    chassis_pts, _ = envelope_points([c for c in components if c.link == "chassis"], exclude)
    if len(chassis_pts):
        lo, hi = chassis_pts.min(axis=0), chassis_pts.max(axis=0)
        mob.chassis_box_center, mob.chassis_box_size = (lo + hi) / 2.0, hi - lo
    return mob
