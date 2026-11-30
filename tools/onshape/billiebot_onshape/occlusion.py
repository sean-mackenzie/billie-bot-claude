"""Geometric self-occlusion analysis of the simulated sensors (D-7.8).

Rays are cast from each sensor origin across its field of view and intersected with
  * the candidate URDF VISUAL geometry  -> what Gazebo's rendering sensors (gpu_lidar, cameras) see,
  * the candidate URDF COLLISION geometry -> what ray/physics queries see,
  * the CAD parts (exact wheel/caster cylinders, oriented part boxes otherwise) -> the physical robot.
A ray blocked by URDF geometry but not (or only farther away) by the physical robot is ARTIFICIAL
occlusion introduced by the simplification; a ray blocked by the CAD geometry is PHYSICAL
self-occlusion and must be preserved. Each sensor's own body is excluded (a sensor does not see its
own housing; for the LiDAR it is also inside the 0.15 m minimum range). Part boxes over-approximate
real shapes, so physical occlusion figures are upper bounds.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .extraction import Extraction
from .geometry import ComponentRecord
from .transforms import invert, make_transform, rpy_to_matrix


@dataclass
class Solid:
    name: str
    owner: str               # URDF link or CAD occurrence
    kind: str                # box | cylinder | sphere
    T: np.ndarray            # solid frame in base_link (box centre / cylinder centre with z = axis)
    size: np.ndarray | None = None
    radius: float = 0.0
    length: float = 0.0

    def contains(self, p: np.ndarray) -> bool:
        inv = invert(self.T)
        q = inv[:3, :3] @ p + inv[:3, 3]
        if self.kind == "box":
            return bool(np.all(np.abs(q) <= self.size / 2.0 + 1e-12))
        if self.kind == "sphere":
            return float(np.linalg.norm(q)) <= self.radius
        return q[0] ** 2 + q[1] ** 2 <= self.radius ** 2 and abs(q[2]) <= self.length / 2.0

    def ray(self, o: np.ndarray, d: np.ndarray) -> float | None:
        """Smallest t >= 0 at which o + t d enters (or is inside) the solid; None if missed."""
        inv = invert(self.T)
        lo = inv[:3, :3] @ o + inv[:3, 3]
        ld = inv[:3, :3] @ d
        if self.kind == "box":
            h = self.size / 2.0
            tmin, tmax = -math.inf, math.inf
            for i in range(3):
                if abs(ld[i]) < 1e-15:
                    if abs(lo[i]) > h[i]:
                        return None
                    continue
                t1, t2 = (-h[i] - lo[i]) / ld[i], (h[i] - lo[i]) / ld[i]
                tmin, tmax = max(tmin, min(t1, t2)), min(tmax, max(t1, t2))
            if tmax < max(tmin, 0.0):
                return None
            return max(tmin, 0.0)
        if self.kind == "sphere":
            b = float(lo @ ld)
            c = float(lo @ lo) - self.radius ** 2
            a = float(ld @ ld)
            disc = b * b - a * c
            if disc < 0:
                return None
            t0, t1 = (-b - math.sqrt(disc)) / a, (-b + math.sqrt(disc)) / a
            return None if t1 < 0 else max(t0, 0.0)
        # cylinder about local z, |z| <= length / 2
        hl = self.length / 2.0
        cands = []
        a = ld[0] ** 2 + ld[1] ** 2
        if a > 1e-15:
            b = lo[0] * ld[0] + lo[1] * ld[1]
            c = lo[0] ** 2 + lo[1] ** 2 - self.radius ** 2
            disc = b * b - a * c
            if disc >= 0:
                for t in ((-b - math.sqrt(disc)) / a, (-b + math.sqrt(disc)) / a):
                    if abs(lo[2] + t * ld[2]) <= hl:
                        cands.append(t)
        if abs(ld[2]) > 1e-15:
            for zc in (-hl, hl):
                t = (zc - lo[2]) / ld[2]
                p = lo + t * ld
                if p[0] ** 2 + p[1] ** 2 <= self.radius ** 2:
                    cands.append(t)
        inside = lo[0] ** 2 + lo[1] ** 2 <= self.radius ** 2 and abs(lo[2]) <= hl
        if inside:
            return 0.0
        cands = [t for t in cands if t >= 0]
        return min(cands) if cands else None


def _first_hit(solids: list[Solid], o: np.ndarray, d: np.ndarray, t_max: float) -> tuple[float, Solid] | None:
    best = None
    for s in solids:
        t = s.ray(o, d)
        if t is not None and t <= t_max and (best is None or t < best[0]):
            best = (t, s)
    return best


# --------------------------------------------------------------------------------------------
# Geometry sources
# --------------------------------------------------------------------------------------------


def urdf_solids(xml_text: str, element: str) -> tuple[list[Solid], dict[str, np.ndarray]]:
    """Visual or collision solids of an expanded URDF (all joints at 0) in the root frame, and link poses."""
    root = ET.fromstring(xml_text)
    parent_of = {}
    for j in root.findall("joint"):
        o = j.find("origin")
        xyz = [float(v) for v in (o.get("xyz", "0 0 0") if o is not None else "0 0 0").split()]
        rpy = [float(v) for v in (o.get("rpy", "0 0 0") if o is not None else "0 0 0").split()]
        parent_of[j.find("child").get("link")] = (j.find("parent").get("link"), make_transform(rpy_to_matrix(*rpy), xyz))

    poses: dict[str, np.ndarray] = {}

    def link_pose(link: str) -> np.ndarray:
        if link in poses:
            return poses[link]
        if link not in parent_of:
            poses[link] = np.eye(4)
        else:
            parent, Tj = parent_of[link]
            poses[link] = link_pose(parent) @ Tj
        return poses[link]

    solids = []
    for link in root.findall("link"):
        name = link.get("name")
        T_L = link_pose(name)
        for i, el in enumerate(link.findall(element)):
            geo = el.find("geometry")
            if geo is None or not len(geo):
                continue
            shape = geo[0]
            o = el.find("origin")
            xyz = [float(v) for v in (o.get("xyz", "0 0 0") if o is not None else "0 0 0").split()]
            rpy = [float(v) for v in (o.get("rpy", "0 0 0") if o is not None else "0 0 0").split()]
            T = T_L @ make_transform(rpy_to_matrix(*rpy), xyz)
            label = el.get("name") or f"{name}_{element}_{i}"
            if shape.tag == "box":
                solids.append(Solid(label, name, "box", T, size=np.array([float(v) for v in shape.get("size").split()])))
            elif shape.tag == "cylinder":
                solids.append(Solid(label, name, "cylinder", T, radius=float(shape.get("radius")), length=float(shape.get("length"))))
            elif shape.tag == "sphere":
                solids.append(Solid(label, name, "sphere", T, radius=float(shape.get("radius"))))
    for link in root.findall("link"):
        link_pose(link.get("name"))
    return solids, poses


def cad_solids(components: list[ComponentRecord]) -> list[Solid]:
    out = []
    for rec in components:
        if rec.T_base is None:
            continue
        cyl = rec.cylinder
        if cyl is not None and cyl.center_local is not None and cyl.width_m:
            z = cyl.axis_local / np.linalg.norm(cyl.axis_local)
            helper = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            x = np.cross(helper, z)
            x /= np.linalg.norm(x)
            R_local = np.column_stack([x, np.cross(z, x), z])
            T = rec.T_base @ make_transform(R_local, cyl.center_local)
            out.append(Solid(rec.label, rec.occurrence.name_path, "cylinder", T, radius=cyl.radius_m, length=cyl.width_m))
        elif rec.bbox_low is not None:
            T = rec.T_base @ make_transform(np.eye(3), (rec.bbox_low + rec.bbox_high) / 2.0)
            out.append(Solid(rec.label, rec.occurrence.name_path, "box", T, size=rec.bbox_high - rec.bbox_low))
    return out


# --------------------------------------------------------------------------------------------
# Analysis
# --------------------------------------------------------------------------------------------


@dataclass
class SensorResult:
    sensor: str
    link: str
    rays: int
    artificial_visual: int = 0
    artificial_collision: int = 0
    physical: int = 0
    visual_blockers: dict[str, int] = field(default_factory=dict)
    collision_blockers: dict[str, int] = field(default_factory=dict)
    physical_blockers: dict[str, int] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    source: str = ""

    def pct(self, n: int) -> float:
        return 100.0 * n / self.rays if self.rays else 0.0


def _directions_camera(hfov: float, vfov: float, nh: int, nv: int) -> list[np.ndarray]:
    out = []
    for i in range(nh):
        yaw = math.radians(-hfov / 2 + hfov * i / (nh - 1))
        for j in range(nv):
            pitch = math.radians(-vfov / 2 + vfov * j / (nv - 1))
            # pinhole grid: tangent-plane sampling across the image
            d = np.array([1.0, math.tan(yaw), math.tan(pitch)])
            out.append(d / np.linalg.norm(d))
    return out


def analyse(ex: Extraction, urdf_text: str) -> list[SensorResult]:
    cfg = ex.config
    occ_cfg = cfg.validation.get("occlusion") or {}
    fovs = cfg.validation.get("sensor_fov") or {}
    visuals, poses = urdf_solids(urdf_text, "visual")
    collisions, _ = urdf_solids(urdf_text, "collision")
    cad = cad_solids(ex.components)
    body_parts = {link: cfg_b.get("match") for link, cfg_b in (cfg.components.get("sensor_bodies") or {}).items()}
    results: list[SensorResult] = []
    import fnmatch

    for key, spec in fovs.items():
        link = spec.get("link")
        if link not in poses:
            continue
        T = poses[link]
        own_part = body_parts.get(link)
        vis = [s for s in visuals if s.owner != link]
        col = [s for s in collisions if s.owner != link]
        o = T[:3, 3]
        phys_all = [s for s in cad if not (own_part and fnmatch.fnmatchcase(s.owner, own_part))]
        # A mount whose (over-approximating) part box encloses the sensor origin cannot be judged by
        # ray casting: the sensor looks out through the mount's opening. Such boxes are excluded and
        # reported; real occlusion by the mount lip needs the CAD mesh or a physical check.
        enclosing = [s for s in phys_all if s.contains(o)]
        phys = [s for s in phys_all if not s.contains(o)]
        if key == "lidar":
            n = int(occ_cfg.get("lidar_rays", 1440))
            dirs = [T[:3, :3] @ np.array([math.cos(a), math.sin(a), 0.0]) for a in np.linspace(-math.pi, math.pi, n, endpoint=False)]
            t_max = float(occ_cfg.get("ray_length_m", 1.5))
        else:
            nh, nv = occ_cfg.get("camera_grid", [41, 31])
            dirs = [T[:3, :3] @ d for d in _directions_camera(float(spec["hfov_deg"]), float(spec["vfov_deg"]), int(nh), int(nv))]
            t_max = float(occ_cfg.get("ray_length_m", 1.5))
        res = SensorResult(key, link, len(dirs), source=str(spec.get("source", "")))
        for d in dirs:
            hp = _first_hit(phys, o, d, t_max)
            hv = _first_hit(vis, o, d, t_max)
            hc = _first_hit(col, o, d, t_max)
            if hp is not None:
                res.physical += 1
                res.physical_blockers[hp[1].name] = res.physical_blockers.get(hp[1].name, 0) + 1
            for hit, attr, blockers in ((hv, "artificial_visual", res.visual_blockers), (hc, "artificial_collision", res.collision_blockers)):
                if hit is not None and (hp is None or hit[0] < hp[0] - 0.005):
                    setattr(res, attr, getattr(res, attr) + 1)
                    blockers[hit[1].name] = blockers.get(hit[1].name, 0) + 1
        if enclosing:
            res.notes.append("excluded (part box encloses the sensor origin - mount/bracket, box approximation): "
                             + ", ".join(sorted({s.name for s in enclosing})))
        art_enclosing = sorted({s.name for s in vis + col if s.contains(o)})
        if art_enclosing:
            res.notes.append("URDF geometry ENCLOSES the sensor origin (artificial occlusion): " + ", ".join(art_enclosing))
        if key == "lidar":
            rmin = float(spec.get("range_min_m", 0.15))
            res.notes.append(f"scan plane z = {o[2] * 1000:.1f} mm in base_link; geometry nearer than {rmin} m is below the sensor's minimum range")
        results.append(res)
    return results


def summary_rows(results: list[SensorResult]) -> list[dict[str, Any]]:
    return [{"sensor": r.sensor, "link": r.link, "rays": r.rays,
             "artificial_visual_pct": round(r.pct(r.artificial_visual), 3), "artificial_collision_pct": round(r.pct(r.artificial_collision), 3),
             "physical_pct": round(r.pct(r.physical), 3), "visual_blockers": r.visual_blockers, "collision_blockers": r.collision_blockers,
             "physical_blockers": r.physical_blockers, "notes": r.notes, "fov_source": r.source} for r in results]
