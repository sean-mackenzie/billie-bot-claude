"""Deterministic SVG figures of the candidate geometry (no plotting dependency).

top_view.svg   XY: Nav2 footprint polygon (labelled vertices), raw CAD hull, both chassis plate boxes,
               wheel cylinders, caster sphere and every CAD part (projected oriented box).
side_view.svg  XZ: ground plane, plates and the open volume between them, wheels, caster, CAD parts,
               sensor boresights with vertical fields of view and the LiDAR scan plane.
iso_view.svg   isometric view of the five collision primitives over faint CAD part boxes.
"""

from __future__ import annotations

import math
from html import escape
from pathlib import Path

import numpy as np

from .collision import PLATE_OK
from .extraction import Extraction
from .geometry import box_corners, convex_hull_2d, cylinder_points

INK = "#1f2933"
MUTED = "#9aa5b1"
GRID = "#e4e7eb"
FOOT = "#2563eb"
PLATE_B = "#d97706"
PLATE_T = "#059669"
WHEEL = "#7c3aed"
CASTER = "#db2777"
SENSOR = "#dc2626"


class Svg:
    def __init__(self, width: int, height: int, title: str):
        self.w, self.h = width, height
        self.items = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
                      f'<text x="16" y="26" font-size="16" font-weight="600" fill="{INK}">{escape(title)}</text>']

    def poly(self, pts, stroke=INK, fill="none", width=1.0, opacity=1.0, dash=None):
        d = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<polygon points="{d}" stroke="{stroke}" fill="{fill}" stroke-width="{width}" fill-opacity="{opacity}"{da}/>')

    def line(self, a, b, stroke=INK, width=1.0, dash=None):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.items.append(f'<line x1="{a[0]:.2f}" y1="{a[1]:.2f}" x2="{b[0]:.2f}" y2="{b[1]:.2f}" stroke="{stroke}" stroke-width="{width}"{da}/>')

    def circle(self, c, r, stroke=INK, fill="none", width=1.0, opacity=1.0):
        self.items.append(f'<circle cx="{c[0]:.2f}" cy="{c[1]:.2f}" r="{r:.2f}" stroke="{stroke}" fill="{fill}" stroke-width="{width}" fill-opacity="{opacity}"/>')

    def text(self, p, s, size=11, fill=INK, anchor="start"):
        self.items.append(f'<text x="{p[0]:.2f}" y="{p[1]:.2f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{escape(s)}</text>')

    def legend(self, entries, x, y):
        for i, (color, label) in enumerate(entries):
            yy = y + 18 * i
            self.items.append(f'<rect x="{x}" y="{yy - 9}" width="12" height="12" fill="{color}" fill-opacity="0.35" stroke="{color}"/>')
            self.text((x + 18, yy + 1), label, 11)

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        body = "\n".join(self.items)
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
                        f'font-family="Helvetica, Arial, sans-serif">\n{body}\n</svg>\n', encoding="utf-8")


def _part_points(rec) -> np.ndarray | None:
    if rec.T_base is None:
        return None
    if rec.cylinder is not None and rec.cylinder.center_local is not None:
        return cylinder_points(rec.cylinder, rec.T_base, 48)
    if rec.bbox_low is None:
        return None
    return (rec.T_base[:3, :3] @ box_corners(rec.bbox_low, rec.bbox_high).T).T + rec.T_base[:3, 3]


SIGNIFICANT = ("RPLidar A1", "LiPo battery", "Jetson Orin Nano (case)", "Raspberry Pi 5", "Drive motor JGA25-371")


def top_view(ex: Extraction, geom: dict, path: Path) -> None:
    s = 1800.0  # px per m
    ox, oy, W, H = 140.0, 420.0, 900, 1010
    to = lambda p: (ox + (p[0] + 0.06) * s, oy + 0 - p[1] * s)  # noqa: E731 - x right, y up
    svg = Svg(W, H, "BillieBot top view (base_link XY): Nav2 footprint, chassis plates and five collision primitives")
    for g in np.arange(-0.05, 0.35, 0.05):
        svg.line(to((g, -0.2)), to((g, 0.2)), GRID)
        svg.text((to((g, -0.2))[0], to((g, -0.2))[1] + 14), f"{g:+.2f}", 9, MUTED, "middle")
    for g in np.arange(-0.2, 0.21, 0.05):
        svg.line(to((-0.06, g)), to((0.34, g)), GRID)
        svg.text((to((-0.06, g))[0] - 4, to((-0.06, g))[1] + 3), f"{g:+.2f}", 9, MUTED, "end")
    labelled = set()
    for rec in ex.components:
        pts = _part_points(rec)
        if pts is None:
            continue
        hull = convex_hull_2d(pts[:, :2])
        svg.poly([to(p) for p in hull], MUTED, "#cbd2d9", 0.6, 0.25)
        if rec.label in SIGNIFICANT and rec.label not in labelled and rec.link == "chassis":
            labelled.add(rec.label)
            c = hull.mean(axis=0)
            svg.text(to(c), rec.label, 9, "#52606d", "middle")
    model = ex.collision
    for p in (model.plates if model else []):
        if p.status != PLATE_OK:
            continue
        color = PLATE_B if p.role == "bottom_plate" else PLATE_T
        lo, hi = p.extents_min, p.extents_max
        svg.poly([to((lo[0], lo[1])), to((hi[0], lo[1])), to((hi[0], hi[1])), to((lo[0], hi[1]))], color, color, 1.6, 0.12,
                 None if p.role == "bottom_plate" else "6,3")
    for prim in (model.primitives if model else []):
        pts = prim.surface_points(48)
        if prim.type == "cylinder":
            svg.poly([to(q) for q in convex_hull_2d(pts[:, :2])], WHEEL, WHEEL, 1.6, 0.3)
        elif prim.type == "sphere":
            c = to(prim.T_base[:3, 3])
            svg.circle(c, prim.radius * s, CASTER, CASTER, 1.6, 0.35)
    nav = geom.get("navigation_geometry") or {}
    raw = nav.get("footprint_raw_hull") or []
    if raw:
        svg.poly([to(p) for p in raw], INK, "none", 0.8, 1.0, "2,2")
    fp = nav.get("footprint") or []
    if fp:
        svg.poly([to(p) for p in fp], FOOT, FOOT, 2.4, 0.06)
        for i, p in enumerate(fp):
            q = to(p)
            svg.circle(q, 3.5, FOOT, FOOT)
            dx = 8 if p[0] > 0.12 else -8
            svg.text((q[0] + dx, q[1] - 6 if p[1] > 0 else q[1] + 14), f"P{i} ({p[0]:.3f}, {p[1]:.3f})", 10, FOOT, "start" if dx > 0 else "end")
    o = to((0, 0))
    svg.line(o, to((0.05, 0)), SENSOR, 2)
    svg.line(o, to((0, 0.05)), "#16a34a", 2)
    svg.text((o[0] + 4, o[1] + 14), "base_link", 10)
    svg.legend([(FOOT, "Nav2 footprint polygon (raw CAD hull, margin 0; Nav2 adds footprint_padding)"),
                (PLATE_B, "chassis_bottom_plate_collision (BillieBot - Chassis Base 3D Print)"),
                (PLATE_T, "chassis_top_plate_collision (BillieBot - Chassis Top - Center Piece), dashed"),
                (WHEEL, "left/right_wheel_collision cylinders r 34 mm, 26 mm"), (CASTER, "caster_wheel_collision sphere r 12 mm"),
                (MUTED, "CAD parts (projected); not collision primitives")], 30, H - 125)
    svg.write(path)


def side_view(ex: Extraction, geom: dict, path: Path) -> None:
    s = 1900.0
    W, H = 1080, 830
    xmin, zmax, left, top = -0.07, 0.265, 50.0, 60.0
    to = lambda p: (left + (p[0] - xmin) * s, top + (zmax - p[2]) * s)  # noqa: E731
    svg = Svg(W, H, "BillieBot side view (base_link XZ): plates, open volume, wheels, caster, sensor fields of view")
    svg.line(to((xmin, 0, -0.034)), to((0.35, 0, -0.034)), INK, 1.5)
    svg.text((to((0.35, 0, -0.034))[0], to((0.35, 0, -0.034))[1] + 16), "ground plane z = -0.034 m (base_footprint)", 10, INK, "end")
    for rec in ex.components:
        pts = _part_points(rec)
        if pts is None:
            continue
        hull = convex_hull_2d(pts[:, [0, 2]])
        svg.poly([to((p[0], 0, p[1])) for p in hull], MUTED, "#cbd2d9", 0.6, 0.25)
    model = ex.collision
    from .collision import plate_gap
    gap = plate_gap(model) if model else None
    if gap:
        lo, hi = gap["overlap_xy_min"], gap["overlap_xy_max"]
        svg.poly([to((lo[0], 0, gap["bottom_top_z"])), to((hi[0], 0, gap["bottom_top_z"])), to((hi[0], 0, gap["top_bottom_z"])),
                  to((lo[0], 0, gap["top_bottom_z"]))], "#0ea5e9", "#0ea5e9", 1.0, 0.06, "4,3")
        svg.text(to(((lo[0] + hi[0]) / 2, 0, (gap["bottom_top_z"] + gap["top_bottom_z"]) / 2)),
                 f"open volume between plates ({gap['separation_m'] * 1000:.1f} mm): no collision geometry", 10, "#0369a1", "middle")
    for p in (model.plates if model else []):
        if p.status != PLATE_OK:
            continue
        color = PLATE_B if p.role == "bottom_plate" else PLATE_T
        lo, hi = p.extents_min, p.extents_max
        svg.poly([to((lo[0], 0, lo[2])), to((hi[0], 0, lo[2])), to((hi[0], 0, hi[2])), to((lo[0], 0, hi[2]))], color, color, 1.6, 0.5)
        svg.text((to((lo[0], 0, hi[2]))[0] + 4, to((lo[0], 0, hi[2]))[1] - 5), f"{p.name} z {lo[2] * 1000:.1f}..{hi[2] * 1000:.1f} mm", 10, color)
    for prim in (model.primitives if model else []):
        c = prim.T_base[:3, 3]
        if prim.type in ("cylinder", "sphere"):
            col = WHEEL if prim.type == "cylinder" else CASTER
            svg.circle(to(c), prim.radius * s, col, col, 1.4, 0.3)
    frames = ex.frames
    fov = ex.config.validation.get("sensor_fov") or {}
    for key, spec in fov.items():
        f = frames.get(spec.get("link"))
        if f is None or f.pose_base is None:
            continue
        o = f.pose_base.xyz_m
        R = f.pose_base.R
        if key == "lidar":
            svg.line(to((xmin, 0, o[2])), to((0.35, 0, o[2])), SENSOR, 1.2, "6,3")
            svg.text((to((0.35, 0, o[2]))[0], to((0.35, 0, o[2]))[1] - 6), f"LiDAR scan plane z {o[2] * 1000:.1f} mm (no robot geometry in the plane)", 10, SENSOR, "end")
            continue
        if key == "oakd_stereo":
            continue
        L = 0.07
        for a in (-spec["vfov_deg"] / 2, spec["vfov_deg"] / 2):
            d = R @ np.array([math.cos(math.radians(a)), 0, math.sin(math.radians(a))])
            svg.line(to(o), to(o + L * d), SENSOR, 0.8, "3,2")
        b = R @ np.array([1.0, 0, 0])
        svg.line(to(o), to(o + L * b), SENSOR, 1.6)
        svg.text((to(o + L * b)[0] + 4, to(o + L * b)[1] + (12 if spec['link'] == 'oakd_link' else -4)),
                 f"{spec['link']} ({spec['vfov_deg']:.0f} deg vertical, 5 deg down)", 10, SENSOR)
    svg.legend([(PLATE_B, "bottom plate box"), (PLATE_T, "top plate box"), (WHEEL, "wheel cylinder (end view)"),
                (CASTER, "caster sphere"), ("#0ea5e9", "open volume (kept empty)"), (MUTED, "CAD parts (not collision geometry)")], 30, H - 115)
    svg.write(path)


def iso_view(ex: Extraction, path: Path) -> None:
    W, H = 900, 720
    az, el = math.radians(-35), math.radians(30)
    Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(el), -math.sin(el)], [0, math.sin(el), math.cos(el)]])
    M = Rx @ Rz
    s = 1700.0

    def proj(p):
        q = M @ (np.asarray(p) - np.array([0.12, 0.0, 0.08]))
        return (W / 2 + q[0] * s, H / 2 - q[2] * s), q[1]

    svg = Svg(W, H, "BillieBot isometric view: the five collision primitives (CAD part boxes faint)")
    faces = []

    def add_box(T, size, color, opacity, stroke_w):
        h = np.asarray(size) / 2.0
        c = box_corners(-h, h)
        world = (T[:3, :3] @ c.T).T + T[:3, 3]
        idx = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
        for f in idx:
            pts = [proj(world[i]) for i in f]
            faces.append((np.mean([p[1] for p in pts]), [p[0] for p in pts], color, opacity, stroke_w))

    for rec in ex.components:
        if rec.T_base is None or rec.bbox_low is None or rec.cylinder is not None:
            continue
        from .transforms import make_transform
        T = rec.T_base @ make_transform(np.eye(3), (rec.bbox_low + rec.bbox_high) / 2.0)
        add_box(T, rec.bbox_high - rec.bbox_low, MUTED, 0.06, 0.3)
    model = ex.collision
    for prim in (model.primitives if model else []):
        from .transforms import make_transform, rpy_to_matrix
        if prim.type == "box":
            color = PLATE_B if "bottom" in prim.name else PLATE_T
            add_box(prim.T_base, prim.size, color, 0.45, 1.2)
        elif prim.type == "cylinder":
            n = 32
            ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
            ring = np.column_stack([prim.radius * np.cos(ang), prim.radius * np.sin(ang), np.zeros(n)])
            top = (prim.T_base[:3, :3] @ (ring + [0, 0, prim.length / 2]).T).T + prim.T_base[:3, 3]
            bot = (prim.T_base[:3, :3] @ (ring - [0, 0, prim.length / 2]).T).T + prim.T_base[:3, 3]
            for i in range(n):
                quad = [top[i], top[(i + 1) % n], bot[(i + 1) % n], bot[i]]
                pts = [proj(q) for q in quad]
                faces.append((np.mean([p[1] for p in pts]), [p[0] for p in pts], WHEEL, 0.35, 0.4))
            for cap in (top, bot):
                pts = [proj(q) for q in cap]
                faces.append((np.mean([p[1] for p in pts]), [p[0] for p in pts], WHEEL, 0.35, 0.8))
        else:
            c, d = proj(prim.T_base[:3, 3])
            faces.append((d, None, CASTER, 0.5, prim.radius * s))
    for depth, pts, color, opacity, sw in sorted(faces, key=lambda f: -f[0]):
        if pts is None:
            continue
        svg.poly(pts, color, color, sw, opacity)
    for prim in (model.primitives if model else []):
        if prim.type == "sphere":
            c, _ = proj(prim.T_base[:3, 3])
            svg.circle(c, prim.radius * s, CASTER, CASTER, 1.2, 0.5)
    for prim in (model.primitives if model else []):
        c, _ = proj(prim.T_base[:3, 3])
        svg.text((c[0] + 8, c[1] - 8), prim.name, 10, INK)
    svg.legend([(PLATE_B, "chassis_bottom_plate_collision"), (PLATE_T, "chassis_top_plate_collision"), (WHEEL, "wheel cylinders"),
                (CASTER, "caster sphere"), (MUTED, "CAD part boxes (not collision geometry)")], 30, H - 100)
    svg.write(path)


def write_figures(ex: Extraction, geom: dict, out_dir: Path) -> dict[str, Path]:
    files = {"top_view": out_dir / "top_view.svg", "side_view": out_dir / "side_view.svg", "iso_view": out_dir / "iso_view.svg"}
    top_view(ex, geom, files["top_view"])
    side_view(ex, geom, files["side_view"])
    iso_view(ex, files["iso_view"])
    return files
