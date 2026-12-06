#!/usr/bin/env python3
"""Generate the SVG figures of the BillieBot V2 System and Software Design.

Editable source of:
  sw11_command_timing.svg   Figure SW-11  (section 23.8, AN-08)
  sw22_sensor_coverage.svg  Figure SW-22  (section 17.7, AN-11)
  sw24_acoustic_windows.svg Figure SW-24  (section 20.4, AN-15)
  sw38_observation_pose.svg Figure SW-38  (section 22.8, AN-12)

Usage:  python3 make_figures.py            (writes the four files beside this directory)

Standard library only. The output is deterministic. All dimensions come from the approved CAD
baseline (geometry.yaml) or from the provisional parameters of the design document; they are
repeated here as constants so that the drawing can be checked against the text. The figures
illustrate a proposed design and analysis. They are not measurements.
"""
import math
import os

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

INK = "#1b1f24"
GRAY = "#6e7781"
LIGHT = "#d0d7de"
PALE = "#f6f8fa"
BLUE = "#0969da"
ORANGE = "#bc4c00"
GREEN = "#1a7f37"
PURPLE = "#8250df"
RED = "#cf222e"
FONT = "Helvetica, Arial, sans-serif"


class Svg:
    def __init__(self, w, h, title, desc):
        self.w, self.h = w, h
        self.items = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'role="img" font-family="{FONT}">',
            f"<title>{title}</title>",
            f"<desc>{desc}</desc>",
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        ]

    def add(self, s):
        self.items.append(s)

    def line(self, x1, y1, x2, y2, stroke=INK, w=1.2, dash=None, opacity=1.0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
                 f'stroke-width="{w}"{d} opacity="{opacity}"/>')

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=1.2, opacity=1.0, rx=0, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{sw}" fill-opacity="{opacity}"{d}/>')

    def circle(self, cx, cy, r, fill="none", stroke=INK, sw=1.2, opacity=1.0, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}" fill-opacity="{opacity}"{d}/>')

    def poly(self, pts, fill="none", stroke=INK, sw=1.2, opacity=1.0, dash=None):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                 f'fill-opacity="{opacity}"{d}/>')

    def path(self, d, fill="none", stroke=INK, sw=1.2, opacity=1.0, dash=None):
        ds = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                 f'fill-opacity="{opacity}"{ds}/>')

    def text(self, x, y, s, size=12, fill=INK, anchor="start", weight="normal", style="normal", halo=False):
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        h = ' stroke="#ffffff" stroke-width="3.5" stroke-linejoin="round" paint-order="stroke"' if halo else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                 f'font-weight="{weight}" font-style="{style}"{h}>{s}</text>')

    def clip_begin(self, name, x, y, w, h):
        self.add(f'<clipPath id="{name}"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"/></clipPath>')
        self.add(f'<g clip-path="url(#{name})">')

    def clip_end(self):
        self.add("</g>")

    def save(self, name):
        path = os.path.join(OUT, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.items) + "\n</svg>\n")
        return path


# --------------------------------------------------------------------------------------------
# Figure SW-11: layered command time-outs (AN-08). All host-side values are provisional.
# --------------------------------------------------------------------------------------------
def sw11():
    T_FRESH, T_LEASE, T_FW, T_HB = 0.25, 0.30, 0.50, 2.0     # s
    V_NORMAL = 0.20                                            # m/s, provisional envelope
    rows = [  # label, acting layer, time-out part, processing part, colour
        ("Software stop requested", "supervisor, arbiter, driver", 0.0, 0.174, BLUE),
        ("Arbiter process stops", "driver: command freshness", T_FRESH, 0.041, ORANGE),
        ("Navigation stops publishing", "arbiter: command freshness", T_FRESH, 0.074, GREEN),
        ("Supervisor process stops", "arbiter and driver: lease expiry", T_LEASE, 0.041, GREEN),
        ("Driver stops or serial link lost", "firmware: auto-stop", T_FW, 0.0, PURPLE),
        ("Lidar data stops", "supervisor: condition C11", 0.5, 0.17, BLUE),
        ("Dog state stale", "supervisor: condition C12", 1.0, 0.17, BLUE),
        ("Operator link lost", "supervisor: condition C1", T_HB, 0.17, BLUE),
    ]
    W, H = 980, 560
    s = Svg(W, H, "Figure SW-11: layered command time-outs and estimated response",
            "Bar chart of the estimated time from each failure to a zero motor command (conditional "
            "analytical estimates, not worst-case bounds or stopping times), with the "
            "ordering of command freshness 0.25 s, lease validity 0.30 s and firmware auto-stop 0.50 s.")
    x0, x1, y0 = 300, 860, 96
    tmax = 2.4
    sx = (x1 - x0) / tmax
    rh = 40
    s.text(20, 28, "Figure SW-11 — Layered command time-outs and estimated response", 15, weight="bold")
    s.text(20, 48, "Conditional analytical estimates of the time from the event to a zero command at the firmware "
                   "(sums of nominal periods). Not worst-case bounds; not stopping times.", 12, GRAY)
    ybot = y0 + rh * len(rows)
    for t in [0, 0.5, 1.0, 1.5, 2.0]:
        s.line(x0 + t * sx, y0 - 6, x0 + t * sx, ybot + 4, LIGHT, 1)
        s.text(x0 + t * sx, ybot + 20, f"{t:.1f} s", 11, GRAY, "middle")
    for t, lab, col, dy in [(T_FRESH, "command freshness 0.25 s", ORANGE, 0),
                            (T_LEASE, "lease validity 0.30 s", GREEN, 14),
                            (T_FW, "firmware auto-stop 0.50 s", PURPLE, 28),
                            (T_HB, "heartbeat time-out 2.0 s", BLUE, 0)]:
        s.line(x0 + t * sx, y0 - 8, x0 + t * sx, ybot + 4, col, 1.4, "5 3")
    s.text(x0 + T_FRESH * sx - 4, y0 - 14, "0.25", 11, ORANGE, "end")
    s.text(x0 + T_LEASE * sx + 1, y0 - 26, "0.30", 11, GREEN, "middle")
    s.text(x0 + T_FW * sx + 4, y0 - 14, "0.50 s", 11, PURPLE, "start")
    s.text(x0 + T_HB * sx, y0 - 14, "2.0 s", 11, BLUE, "middle")
    s.text(x1 + 16, y0 - 14, "distance at", 11, GRAY)
    s.text(x1 + 16, y0 - 2, f"{V_NORMAL:.2f} m/s", 11, GRAY)
    for i, (lab, layer, tau, proc, col) in enumerate(rows):
        y = y0 + i * rh
        if i % 2 == 0:
            s.rect(12, y, W - 24, rh, PALE, "none", 0)
        s.text(20, y + 17, lab, 12.5, weight="bold")
        s.text(20, y + 32, layer, 11, GRAY)
        total = tau + proc
        if tau > 0:
            s.rect(x0, y + 10, tau * sx, 20, col, col, 1, 0.30)
        s.rect(x0 + tau * sx, y + 10, max(proc * sx, 2.5), 20, col, col, 1, 0.95)
        s.text(x0 + total * sx + 8, y + 25, f"{total:.2f} s", 12, INK, weight="bold", halo=True)
        s.text(x1 + 16, y + 25, f"{total * V_NORMAL:.2f} m", 12, INK)
    s.line(x0, y0 - 6, x0, ybot + 4, INK, 1.2)
    yl = ybot + 46
    s.rect(x0, yl - 11, 26, 13, GRAY, GRAY, 1, 0.30)
    s.text(x0 + 32, yl, "waiting for the time-out", 11.5, GRAY)
    s.rect(x0 + 190, yl - 11, 26, 13, GRAY, GRAY, 1, 0.95)
    s.text(x0 + 222, yl, "processing cycles and serial transaction", 11.5, GRAY)
    yn = yl + 26
    s.text(20, yn, "Ordering constraint checked by the configuration resolver:  command freshness 0.25 s  <  "
                   "lease validity 0.30 s  <  firmware auto-stop 0.50 s.", 12)
    s.text(20, yn + 18, "Not bounded by software: loss of Jetson power or a Motor Nano reset (firmware not "
                        "running, bridge inputs undriven, HF-06).", 12, RED)
    s.text(20, yn + 36, "Braking distance after the zero command is not included and is not known. Network and "
                        "browser latency before the request reaches the Jetson is not included.", 12, GRAY)
    s.text(20, yn + 54, "Distances are travelled before the zero command only. Serial blocking, scheduling jitter "
                        "and message delay can lengthen every bar (section 23.8).", 12, GRAY)
    return s.save("sw11_command_timing.svg")


# --------------------------------------------------------------------------------------------
# Figure SW-22: sensor coverage and blind regions (AN-11). Geometry from the CAD baseline.
# --------------------------------------------------------------------------------------------
def sw22():
    R_WHEEL = 0.034
    X_REAR, X_FRONT, Y_HALF = -0.040, 0.281, 0.168
    H_TOP = 0.2605
    CLEAR = 0.054
    LIDAR_X, LIDAR_Z = 0.134, 0.218 + R_WHEEL          # scan plane 0.252 m above the floor
    LIDAR_RMIN = 0.15
    CAM_X, CAM_Z, PITCH = 0.264, 0.154, 5.0
    VFOV_DEPTH, HFOV_DEPTH = 49.6, 73.0                 # derived / description comment
    FOV_DET = 38.9                                      # derived (section 18.6)
    Z_MIN = 0.34                                        # derived minimum depth from the camera
    R_CIRC = 0.311
    BILLIE_STAND, BILLIE_LIE, BILLIE_BODY = 0.254, 0.127, 0.406   # approximate owner measurements
    W, H = 980, 810
    s = Svg(W, H, "Figure SW-22: sensor coverage and blind regions",
            "Side view and plan view, to scale, of the lidar scan plane 0.252 m above the floor, the stereo "
            "depth field and the detector field, with the regions in which a low object is not sensed.")
    s.text(20, 28, "Figure SW-22 — Sensor coverage and blind regions for an object lower than the lidar plane",
           15, weight="bold")
    s.text(20, 48, "To scale. Geometry: approved CAD baseline. Fields of view: nominal or derived, not measured.",
           12, GRAY)

    # ---------------- side view ----------------
    k = 430.0                       # px per metre
    ox, oy = 250.0, 320.0           # pixel position of (x = 0, floor)
    X = lambda x: ox + x * k
    Z = lambda z: oy - z * k
    left, right, ztop = 40.0, W - 30.0, 0.50
    s.text(20, 82, "Side view", 13, weight="bold")
    s.clip_begin("side", left, Z(ztop), right - left, ztop * k)
    s.rect(left, Z(LIDAR_Z), right - left, LIDAR_Z * k, "#fff8c5", "none", 0, 0.55)
    lo = math.radians(PITCH + VFOV_DEPTH / 2)
    hi = math.radians(VFOV_DEPTH / 2 - PITCH)
    xf = CAM_X + CAM_Z / math.tan(lo)
    far = 1.75
    s.poly([(X(CAM_X), Z(CAM_Z)), (X(xf), Z(0)), (X(far), Z(0)),
            (X(far), Z(CAM_Z + (far - CAM_X) * math.tan(hi)))], BLUE, BLUE, 1, 0.10)
    dlo = math.radians(PITCH + FOV_DET / 2)
    dhi = math.radians(FOV_DET / 2 - PITCH)
    xdf = CAM_X + CAM_Z / math.tan(dlo)
    s.poly([(X(CAM_X), Z(CAM_Z)), (X(xdf), Z(0)), (X(far), Z(0)),
            (X(far), Z(CAM_Z + (far - CAM_X) * math.tan(dhi)))], GREEN, GREEN, 1, 0.12)
    s.rect(X(X_FRONT), Z(LIDAR_Z), (CAM_X + Z_MIN - X_FRONT) * k, LIDAR_Z * k, RED, RED, 1, 0.16)
    s.clip_end()
    s.line(X(CAM_X + Z_MIN), Z(0), X(CAM_X + Z_MIN), Z(0.40), BLUE, 1.2, "4 3")
    s.text(X(CAM_X + Z_MIN) + 5, Z(0.455), "minimum depth", 11, BLUE, halo=True)
    s.text(X(CAM_X + Z_MIN) + 5, Z(0.455) + 13, "0.34 m from the camera", 11, BLUE, halo=True)
    s.text(X(X_FRONT) + (CAM_X + Z_MIN - X_FRONT) * k / 2, Z(0.215), "B: blind", 12, RED, "middle", "bold", halo=True)
    s.text(X(X_FRONT) + (CAM_X + Z_MIN - X_FRONT) * k / 2, Z(0.215) + 14, "0 to 0.32 m", 11, RED, "middle", halo=True)
    s.text(X(X_FRONT) + (CAM_X + Z_MIN - X_FRONT) * k / 2, Z(0.215) + 27, "ahead of the bumper", 11, RED, "middle", halo=True)
    # robot
    s.rect(X(X_REAR), Z(H_TOP - 0.035), (X_FRONT - X_REAR) * k, (H_TOP - 0.035 - CLEAR) * k, "#eaeef2", INK, 1.4, 1.0, 4)
    s.circle(X(0), Z(R_WHEEL), R_WHEEL * k, "#ffffff", INK, 1.4, 1.0)
    s.rect(X(LIDAR_X) - 16, Z(H_TOP), 32, 0.035 * k, "#ffffff", INK, 1.4, 1.0, 2)
    s.text(X(LIDAR_X), Z(H_TOP) - 6, "lidar", 11, INK, "middle")
    s.rect(X(CAM_X) - 6, Z(CAM_Z) - 7, 12, 14, "#ffffff", INK, 1.4, 1.0, 2)
    s.text(X(0.10), Z(0.125), "robot", 12, INK, "middle")
    s.text(X(CAM_X) - 12, Z(CAM_Z) + 4, "camera", 10.5, GRAY, "end")
    # scan plane and floor
    s.line(left, Z(LIDAR_Z), right, Z(LIDAR_Z), ORANGE, 1.8)
    s.text(right - 4, Z(LIDAR_Z) - 7, "lidar scan plane, 0.252 m above the floor", 12, ORANGE, "end", "bold", halo=True)
    s.line(left, oy, right, oy, INK, 1.6)
    s.text(46, Z(LIDAR_Z) + 17, "below the plane:", 11, GRAY)
    s.text(46, Z(LIDAR_Z) + 30, "not seen by the lidar,", 11, GRAY)
    s.text(46, Z(LIDAR_Z) + 43, "all around the robot", 11, GRAY)
    s.text(X(1.36), Z(0.455), "stereo depth field (conditional source)", 11, BLUE, "middle", halo=True)
    # Billie, approximate owner measurements, side-on
    s.rect(X(0.70), Z(BILLIE_STAND), BILLIE_BODY * k, BILLIE_STAND * k, "none", PURPLE, 1.4, 1.0, 6, "5 3")
    s.text(X(0.70 + BILLIE_BODY / 2), Z(0.17), "Billie standing", 11, PURPLE, "middle", "bold", halo=True)
    s.text(X(0.70 + BILLIE_BODY / 2), Z(0.17) + 13, "back ≈ 0.254 m (approx.)", 10.5, PURPLE, "middle", halo=True)
    s.text(X(0.70 + BILLIE_BODY / 2), Z(0.17) + 26, "at the plane: not assured", 10.5, PURPLE, "middle", halo=True)
    s.rect(X(1.18), Z(BILLIE_LIE), BILLIE_BODY * k, BILLIE_LIE * k, "none", PURPLE, 1.4, 1.0, 6, "5 3")
    s.text(X(1.18 + BILLIE_BODY / 2), Z(0.075), "Billie lying ≈ 0.127 m", 10.5, PURPLE, "middle", "bold", halo=True)
    s.text(X(1.18 + BILLIE_BODY / 2), Z(0.075) + 13, "below the plane", 10.5, PURPLE, "middle", halo=True)
    s.text(X(1.40), Z(0.20), "detector field: class dog only", 11, GREEN, "middle", halo=True)
    for xv in [0.0, 0.5, 1.0, 1.5]:
        s.line(X(xv), oy, X(xv), oy + 6, INK, 1)
        s.text(X(xv), oy + 20, f"{xv:.1f} m", 11, GRAY, "middle")
    s.text(X(0.0), oy + 34, "wheel axis", 10.5, GRAY, "middle")

    # ---------------- plan view ----------------
    k2 = 250.0
    px0, py0 = 330.0, 580.0
    PX = lambda x: px0 + x * k2
    PY = lambda y: py0 - y * k2
    bx, by, bw, bh = 40.0, 410.0, W - 70.0, 340.0
    s.text(20, 398, "Plan view", 13, weight="bold")
    s.rect(bx, by, bw, bh, PALE, LIGHT, 1, 1.0)
    s.clip_begin("plan", bx, by, bw, bh)
    reach = 2.6
    a = math.radians(HFOV_DEPTH / 2)
    n = 2
    near = [(PX(CAM_X + Z_MIN), PY(Z_MIN * math.tan(-a + 2 * a * i / n))) for i in range(n + 1)]
    farp = [(PX(CAM_X + reach), PY(reach * math.tan(a - 2 * a * i / n))) for i in range(n + 1)]
    s.poly(near + farp, BLUE, BLUE, 1, 0.10)
    d = math.radians(FOV_DET / 2)
    s.poly([(PX(CAM_X), PY(0)), (PX(CAM_X + reach), PY(reach * math.tan(d))),
            (PX(CAM_X + reach), PY(-reach * math.tan(d)))], GREEN, GREEN, 1, 0.13)
    s.clip_end()
    s.rect(PX(X_FRONT), PY(Y_HALF), (CAM_X + Z_MIN - X_FRONT) * k2, 2 * Y_HALF * k2, RED, RED, 1, 0.18)
    s.circle(PX(0), PY(0), R_CIRC * k2, "none", GRAY, 1.2, 1.0, "5 4")
    s.rect(PX(X_REAR), PY(Y_HALF), (X_FRONT - X_REAR) * k2, 2 * Y_HALF * k2, "#eaeef2", INK, 1.5, 1.0, 3)
    s.circle(PX(LIDAR_X), PY(0), LIDAR_RMIN * k2, "none", ORANGE, 1.2, 1.0, "3 3")
    s.circle(PX(LIDAR_X), PY(0), 5, ORANGE, ORANGE, 1, 1.0)
    s.rect(PX(CAM_X) - 4, PY(0.045), 8, 0.09 * k2, "#ffffff", INK, 1.2, 1.0, 1)
    s.line(PX(-0.02), PY(0), PX(0.02), PY(0), INK, 1)
    s.line(PX(0), PY(-0.02), PX(0), PY(0.02), INK, 1)
    s.text(PX(0.105), PY(0.0) - 24, "footprint", 11, INK, "middle")
    # region labels
    s.text(PX(1.50), PY(0.52), "A: stereo depth could cover (conditional source)", 11.5, BLUE, "middle", halo=True)
    s.text(PX(1.50), PY(0.52) + 14, "beyond 0.32 m from the bumper, within ±36.5°", 11, BLUE, "middle", halo=True)
    s.text(PX(1.50), PY(0.0) + 4, "detector field ±19.5° (class dog only)", 11.5, GREEN, "middle", halo=True)
    s.text(PX(0.445), PY(0.0) + 5, "B", 13, RED, "middle", "bold")
    s.text(PX(0.12), PY(0.50), "C: sides — blind", 12, RED, "middle", "bold")
    s.text(PX(0.12), PY(-0.50) + 8, "C: sides — blind", 12, RED, "middle", "bold")
    s.text(PX(-0.72), PY(0.0) + 4, "D: behind — blind", 12, RED, "middle", "bold")
    # legend
    lx, ly = bx + 16, by + 24
    s.line(lx, ly - 4, lx + 28, ly - 4, GRAY, 1.2, "5 4")
    s.text(lx + 36, ly, "circumscribed radius 0.311 m, swept in a rotation in place", 11, GRAY)
    s.line(lx, ly + 14, lx + 28, ly + 14, ORANGE, 1.2, "3 3")
    s.text(lx + 36, ly + 18, "lidar minimum range 0.15 m", 11, GRAY)
    s.rect(lx + 4, ly + 27, 20, 11, "#eaeef2", INK, 1.2, 1.0, 2)
    s.text(lx + 36, ly + 37, "footprint 0.321 × 0.336 m", 11, GRAY)
    # scale bar
    yb = by + bh - 18
    s.line(PX(-1.05), yb, PX(-0.55), yb, INK, 1.6)
    s.line(PX(-1.05), yb - 5, PX(-1.05), yb + 5, INK, 1.6)
    s.line(PX(-0.55), yb - 5, PX(-0.55), yb + 5, INK, 1.6)
    s.text(PX(-0.80), yb - 8, "0.5 m", 11, INK, "middle")
    s.text(20, by + bh + 22, "Regions B, C and D are blind for any object lower than 0.252 m. Objects that reach "
                             "the scan plane are seen by the lidar in every direction.", 12)
    s.text(20, by + bh + 40, "Billie (approximate owner measurements): standing back ≈ 0.254 m, within posture and "
                             "mounting variation of the plane, so intersection is not assumed; lying ≈ 0.127 m.", 12)
    return s.save("sw22_sensor_coverage.svg")


# --------------------------------------------------------------------------------------------
# Figure SW-24: analysis windows, positive windows and episode consolidation (AN-15).
# --------------------------------------------------------------------------------------------
def sw24():
    FS = 16000
    W_S, H_S = 15600 / FS, 7800 / FS            # 0.975 s window, 0.4875 s hop
    GAP = 2.0                                    # s, provisional episode gap
    barks = [(1.00, 1.30), (1.85, 2.15), (2.70, 3.00), (6.75, 7.05)]   # illustrative sound
    MIN_OVERLAP = 0.15                           # illustrative positivity rule for the drawing
    t_end = 10.0
    wins = []
    kidx = 0
    while kidx * H_S + W_S <= t_end:
        a = kidx * H_S
        b = a + W_S
        ov = max((min(b, e) - max(a, st)) for st, e in barks)
        wins.append((a, b, ov >= MIN_OVERLAP))
        kidx += 1
    pos = [(a, b) for a, b, p in wins if p]
    episodes = []
    for a, b in pos:
        if episodes and a - episodes[-1][1] <= GAP:
            episodes[-1][1] = b
            episodes[-1][2] += 1
        else:
            episodes.append([a, b, 1])
    Wd, Hd = 980, 500
    s = Svg(Wd, Hd, "Figure SW-24: analysis windows, positive windows and episode consolidation",
            "Timeline of four bark sounds, overlapping analysis windows of 0.975 s with a hop of 0.4875 s, "
            "the per-window events of the existing software and the consolidated episodes of the design.")
    x0, x1 = 150, 940
    sx = (x1 - x0) / t_end
    Xt = lambda t: x0 + t * sx
    s.text(20, 28, "Figure SW-24 — Analysis windows, positive windows and episode consolidation", 15, weight="bold")
    s.text(20, 48, "Illustrative sound sequence. Window 15 600 samples (0.975 s), hop 7 800 samples (0.4875 s), "
                   "episode gap 2.0 s (provisional).", 12, GRAY)
    for t in range(0, int(t_end) + 1):
        s.line(Xt(t), 70, Xt(t), 420, LIGHT, 1)
        s.text(Xt(t), 438, f"{t} s", 11, GRAY, "middle")
    # row 1: sound
    y = 86
    s.text(20, y + 16, "Sound", 12.5, weight="bold")
    s.text(20, y + 31, "(four barks)", 11, GRAY)
    s.line(x0, y + 22, x1, y + 22, GRAY, 1)
    for st, e in barks:
        s.rect(Xt(st), y + 6, (e - st) * sx, 32, INK, INK, 1, 0.85, 2)
    # row 2: windows in two lanes
    y = 150
    s.text(20, y + 16, "Analysis windows", 12.5, weight="bold")
    s.text(20, y + 31, "50 % overlap", 11, GRAY)
    for i, (a, b, p) in enumerate(wins):
        yy = y + (i % 2) * 22
        if p:
            s.rect(Xt(a), yy, (b - a) * sx, 17, ORANGE, ORANGE, 1, 0.75, 2)
        else:
            s.rect(Xt(a), yy, (b - a) * sx, 17, "#ffffff", GRAY, 1, 1.0, 2)
    s.rect(x0, y + 52, 22, 12, ORANGE, ORANGE, 1, 0.75, 2)
    s.text(x0 + 28, y + 62, "positive window (class-set score above threshold)", 11, GRAY)
    # row 3: existing behaviour
    y = 240
    s.text(20, y + 16, "As implemented", 12.5, weight="bold")
    s.text(20, y + 31, "one event per window", 11, GRAY)
    for a, b in pos:
        s.line(Xt(b), y + 2, Xt(b), y + 34, RED, 2.2)
        s.circle(Xt(b), y + 2, 3.5, RED, RED, 1, 1.0)
    s.text(Xt(5.0), y + 14, f"{len(pos)} window events", 12, RED, "middle", "bold", halo=True)
    s.text(Xt(5.0), y + 29, "for four barks", 11, RED, "middle", halo=True)
    # row 4: designed episodes
    y = 320
    s.text(20, y + 16, "As designed", 12.5, weight="bold")
    s.text(20, y + 31, "episodes", 11, GRAY)
    for i, (a, b, n) in enumerate(episodes):
        s.rect(Xt(a), y + 4, (b - a) * sx, 30, GREEN, GREEN, 1.4, 0.30, 3)
        s.text(Xt((a + b) / 2), y + 24, f"episode {i + 1}", 12, INK, "middle", "bold")
        s.text(Xt((a + b) / 2), y + 52, f"{a:.2f} to {b:.2f} s; {n} positive windows", 11, GRAY, "middle")
    if len(episodes) >= 2:
        ga, gb = episodes[0][1], episodes[1][0]
        s.line(Xt(ga), y + 19, Xt(gb), y + 19, GRAY, 1, "4 3")
        s.text(Xt((ga + gb) / 2), y + 13, f"no positive window for {gb - ga:.2f} s > gap 2.0 s", 11, GRAY, "middle")
    s.text(20, 466, f"The design reports {len(episodes)} barking episodes with start, end and duration. It never "
                    "reports a number of barks: onset and offset are known only to within one window.", 12)
    s.text(20, 484, "Episode start = start of the first positive window; end = end of the last positive window; "
                    "the episode closes after the gap time without a positive window.", 12, GRAY)
    return s.save("sw24_acoustic_windows.svg")


# --------------------------------------------------------------------------------------------
# Figure SW-38: observation-pose geometry (AN-12). Provisional parameters.
# --------------------------------------------------------------------------------------------
def sw38():
    R_KEEP, R_PROX = 0.5, 0.6
    S_MIN, S_NOM, S_MAX, R_METRIC = 1.5, 2.0, 2.5, 3.0
    N_CAND = 16
    FOV_DET = 38.9
    FP = (-0.040, 0.281, 0.168)          # footprint x rear, x front, half width
    Wd, Hd = 980, 816
    k = 108.0
    cx, cy = 400.0, 400.0
    P = lambda x, y: (cx + x * k, cy - y * k)
    s = Svg(Wd, Hd, "Figure SW-38: observation-pose geometry",
            "Plan view, to scale, of the standoff band from 1.5 to 2.5 m around the estimated dog position, "
            "the ring of 16 candidate poses at 2.0 m, rejected candidates, the selected pose and the detector field.")
    s.text(20, 28, "Figure SW-38 — Observation-pose geometry", 15, weight="bold")
    s.text(20, 48, "Plan view, to scale. Proposed design with provisional parameters. The dog position is the "
                   "estimate at selection time.", 12, GRAY)
    s.circle(cx, cy, S_MAX * k, GREEN, "none", 0, 0.10)
    s.circle(cx, cy, S_MIN * k, "#ffffff", "none", 0, 1.0)
    s.circle(cx, cy, R_METRIC * k, "none", GRAY, 1.1, 1.0, "2 5")
    s.circle(cx, cy, S_MAX * k, "none", GREEN, 1, 1.0, "6 4")
    s.circle(cx, cy, S_MIN * k, "none", GREEN, 1.6, 1.0)
    s.circle(cx, cy, S_NOM * k, "none", GREEN, 1, 1.0, "1 4")
    s.circle(cx, cy, R_PROX * k, RED, RED, 1.2, 0.10)
    s.circle(cx, cy, R_KEEP * k, "none", ORANGE, 1.2, 1.0, "4 3")
    # illustrative environment
    wall = [(-3.4, 1.15), (-0.55, 1.15)]
    s.line(*P(*wall[0]), *P(*wall[1]), INK, 5)
    s.text(P(-3.0, 1.15)[0], P(-3.0, 1.15)[1] - 9, "wall", 11.5, INK, "middle")
    box = (0.95, -2.35, 1.15, 0.75)       # x, y (lower left), w, h
    bx, by = P(box[0], box[1] + box[3])
    s.rect(bx, by, box[2] * k, box[3] * k, "#eaeef2", INK, 1.4, 1.0, 3)
    s.text(bx + box[2] * k / 2, by + box[3] * k / 2 + 4, "furniture", 11.5, INK, "middle")
    start = (3.25, 1.75)

    def blocked_by_wall(px, py):
        if py <= 1.15:
            return False
        xi = px * 1.15 / py
        return wall[0][0] <= xi <= wall[1][0]

    def in_box(px, py, margin=0.31):
        return (box[0] - margin <= px <= box[0] + box[2] + margin and
                box[1] - margin <= py <= box[1] + box[3] + margin)

    best, cands = None, []
    for i in range(N_CAND):
        ang = 2 * math.pi * i / N_CAND
        px, py = S_NOM * math.cos(ang), S_NOM * math.sin(ang)
        why = "sight" if blocked_by_wall(px, py) else ("clearance" if in_box(px, py) else None)
        cands.append((px, py, why))
        if why is None:
            dist = math.hypot(px - start[0], py - start[1])
            if best is None or dist < best[0]:
                best = (dist, px, py)
    _, sxp, syp = best
    hdg = math.atan2(-syp, -sxp)
    half = math.radians(FOV_DET / 2)
    rng = 2.75
    s.poly([P(sxp, syp), P(sxp + rng * math.cos(hdg + half), syp + rng * math.sin(hdg + half)),
            P(sxp + rng * math.cos(hdg - half), syp + rng * math.sin(hdg - half))], BLUE, BLUE, 1, 0.10)
    for px, py, why in cands:
        X, Y = P(px, py)
        if why is None:
            s.circle(X, Y, 5.5, GREEN, GREEN, 1, 1.0)
        else:
            s.circle(X, Y, 5.5, "#ffffff", RED, 1.4, 1.0)
            s.line(X - 4, Y - 4, X + 4, Y + 4, RED, 1.4)
            s.line(X - 4, Y + 4, X + 4, Y - 4, RED, 1.4)

    def body(px, py, th, col, fill, op):
        c, sn = math.cos(th), math.sin(th)
        pts = [(FP[0], -FP[2]), (FP[1], -FP[2]), (FP[1], FP[2]), (FP[0], FP[2])]
        s.poly([P(px + c * a - sn * b, py + sn * a + c * b) for a, b in pts], fill, col, 1.6, op)

    # dog estimate
    s.circle(cx, cy, 7, INK, INK, 1, 1.0)
    s.add(f'<ellipse cx="{cx}" cy="{cy}" rx="{0.305 * k:.1f}" ry="{0.076 * k:.1f}" fill="none" stroke="{PURPLE}" '
          f'stroke-width="1.2" stroke-dasharray="3 2"/>')
    s.text(cx, cy - 20, "dog position estimate", 11.5, INK, "middle", halo=True)
    s.text(cx, cy + 22, "Billie ≈ 0.61 × 0.15 m (approx.)", 10, PURPLE, "middle", halo=True)
    # selected pose, current pose, path
    body(sxp, syp, hdg, BLUE, BLUE, 0.55)
    X, Y = P(sxp, syp)
    s.text(X + 24, Y + 30, "selected pose, facing the dog", 12, BLUE, "start", "bold", halo=True)
    s.text(X + 24, Y + 45, "detector field ≈ 39°", 11, BLUE, halo=True)
    body(start[0], start[1], math.radians(205), INK, "#eaeef2", 1.0)
    X0, Y0 = P(*start)
    s.text(X0 + 2, Y0 - 30, "robot now", 12, INK, "middle", "bold")
    s.path(f"M {X0:.1f} {Y0:.1f} Q {(X0 + X) / 2 + 26:.1f} {(Y0 + Y) / 2 - 4:.1f} {X:.1f} {Y:.1f}", "none", BLUE, 1.6, 1.0, "7 4")
    s.text((X0 + X) / 2 + 30, (Y0 + Y) / 2 + 14, "planned path ≤ 5 m", 11, BLUE, halo=True)
    # ring labels on a ray between candidates
    th = math.radians(236.25)
    for r, lab, col in [(S_MIN, "minimum standoff 1.5 m", GREEN), (S_NOM, "candidate ring 2.0 m", GREEN),
                        (S_MAX, "band limit 2.5 m", GREEN), (R_METRIC, "valid metric range 3.0 m", GRAY)]:
        Xl, Yl = P(r * math.cos(th), r * math.sin(th))
        s.text(Xl, Yl + 4, lab, 11, col, "middle", halo=True)
    s.text(cx, P(0, -R_PROX)[1] + 16, "proximity hold 0.6 m: zero motion", 11, RED, "middle", halo=True)
    s.text(cx, P(0, -R_KEEP)[1] - 6, "keep-out 0.5 m", 10.5, ORANGE, "middle", halo=True)
    # legend
    lx, ly = 770, 520
    s.rect(lx - 14, ly - 22, 208, 172, "#ffffff", LIGHT, 1, 1.0, 4)
    s.text(lx, ly - 4, "Candidates", 12, INK, weight="bold")
    s.circle(lx + 6, ly + 16, 5.5, GREEN, GREEN, 1, 1.0)
    s.text(lx + 20, ly + 20, "passes the filters", 11.5)
    s.circle(lx + 6, ly + 38, 5.5, "#ffffff", RED, 1.4, 1.0)
    s.line(lx + 2, ly + 34, lx + 10, ly + 42, RED, 1.4)
    s.line(lx + 2, ly + 42, lx + 10, ly + 34, RED, 1.4)
    s.text(lx + 20, ly + 42, "rejected: line of sight", 11.5)
    s.text(lx + 20, ly + 56, "or clearance", 11.5)
    s.rect(lx, ly + 70, 13, 13, GREEN, "none", 0, 0.18)
    s.text(lx + 20, ly + 81, "standoff band 1.5–2.5 m", 11.5)
    s.rect(lx, ly + 92, 13, 13, RED, RED, 1, 0.12)
    s.text(lx + 20, ly + 103, "zero motion inside", 11.5)
    s.rect(lx, ly + 114, 13, 13, BLUE, "none", 0, 0.14)
    s.text(lx + 20, ly + 125, "detector field of view", 11.5)
    # scale bar and notes
    yb = 762
    s.line(40, yb, 40 + k, yb, INK, 1.6)
    s.line(40, yb - 5, 40, yb + 5, INK, 1.6)
    s.line(40 + k, yb - 5, 40 + k, yb + 5, INK, 1.6)
    s.text(40 + k / 2, yb - 8, "1 m", 11, INK, "middle")
    s.text(180, yb - 2, "Line of sight and reachability are tested in the lidar plane and on the costmap only; "
                        "they do not guarantee a view or a clear floor.", 11.5, GRAY)
    s.text(180, yb + 14, "The goal is never the dog position and is not updated while the robot moves "
                         "(no pursuit). At most two repositionings per observation.", 11.5, GRAY)
    s.text(180, yb + 30, "Line of sight ends at the keep-out radius: the dog and her keep-out are the target, not an "
                         "obstacle. No feasible candidate means no motion.", 11.5, GRAY)
    return s.save("sw38_observation_pose.svg")


if __name__ == "__main__":
    for fn in (sw11, sw22, sw24, sw38):
        print(fn())
