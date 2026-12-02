#!/usr/bin/env python3
"""Differential-drive kinematics and counts-per-loop arithmetic (EBR corrective action T09).

Isolated analysis utilities only (EBR-00 Finding #10, Option C, groundwork):
  * not imported by any ROS node or the firmware;
  * no motion limit is applied anywhere by this module;
  * it changes no operational limit.
They reproduce the existing host conversion (base_bridge.py) and firmware timing
(ROSArduinoBridge.ino), so limits that depend on parameters can be checked against the
approved geometry (b = 0.310 m) instead of the superseded 0.298 m.

Conventions: v [m/s] forward, w [rad/s] counter-clockwise, b = wheel separation [m],
r = wheel radius [m], cpr = encoder counts per wheel revolution, cpl = encoder counts per
firmware PID frame (the unit of the `m <left> <right>` command).

    python tools/kinematics/diff_drive.py            # print the reconciliation table
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass


# ---------------------------------------------------------------------------- kinematics
def wheel_speeds(v: float, w: float, b: float) -> tuple[float, float]:
    """Inverse kinematics -> (left, right) wheel rim speeds [m/s] (as base_bridge.cmd_callback)."""
    return v - 0.5 * b * w, v + 0.5 * b * w


def body_twist(v_left: float, v_right: float, b: float) -> tuple[float, float]:
    """Forward kinematics -> (v, w)."""
    return 0.5 * (v_left + v_right), (v_right - v_left) / b


def max_wheel_speed(v: float, w: float, b: float) -> float:
    """Worst-wheel rim speed |v| + |w| b/2."""
    return abs(v) + 0.5 * b * abs(w)


def scale_to_limits(v: float, w: float, b: float, wheel_max: float, v_max: float, w_max: float) -> tuple[float, float, float]:
    """Proposed Rev2 Q-30 rule (NOT implemented operationally): clamp |v| <= v_max and |w| <= w_max,
    then, if the worst wheel exceeds wheel_max, scale v and w together (preserving curvature).
    Returns (v, w, scale) where scale is the factor applied to the original command (1.0 = unchanged)."""
    for name, val in (("b", b), ("wheel_max", wheel_max), ("v_max", v_max), ("w_max", w_max)):
        if not val > 0:
            raise ValueError(f"{name} must be > 0")
    s = 1.0
    if abs(v) > v_max:
        s = min(s, v_max / abs(v))
    if abs(w) > w_max:
        s = min(s, w_max / abs(w))
    worst = max_wheel_speed(v * s, w * s, b)
    if worst > wheel_max:
        s *= wheel_max / worst
    return v * s, w * s, s


def max_pure_rotation_rate(b: float, wheel_max: float) -> float:
    """Largest |w| for an in-place turn with both wheels <= wheel_max."""
    return 2.0 * wheel_max / b


# ------------------------------------------------------------------------ timing / counts
def firmware_frame_period_ms(pid_rate_hz: int) -> int:
    """ROSArduinoBridge: `const int PID_INTERVAL = 1000 / PID_RATE;` (integer division), and
    `nextPID += PID_INTERVAL`. So the mean PID frame period is exactly PID_INTERVAL ms."""
    return 1000 // pid_rate_hz


def firmware_frame_rate_hz(pid_rate_hz: int) -> float:
    return 1000.0 / firmware_frame_period_ms(pid_rate_hz)


def counts_per_loop_exact(v_wheel: float, r: float, cpr: float, frame_rate_hz: float) -> float:
    """Real-valued counts per PID frame for a wheel rim speed."""
    return v_wheel / (2.0 * math.pi * r) * cpr / frame_rate_hz


def host_counts_per_loop(v_wheel: float, r: float, cpr: float, host_rate_hz: float, sign: float = 1.0) -> int:
    """Exactly what base_bridge.rad_s_to_counts_per_loop sends: int(round(...)) with the host's
    pid_rate_hz parameter. Python round() is round-half-to-even."""
    rad_s = v_wheel / r
    ticks_per_loop = (rad_s / (2.0 * math.pi)) * cpr / host_rate_hz
    return int(round(sign * ticks_per_loop))


def realized_wheel_speed(cpl: float, r: float, cpr: float, frame_rate_hz: float) -> float:
    """Rim speed the firmware PID targets for a cpl setpoint (perfect tracking assumed)."""
    return cpl * frame_rate_hz / cpr * 2.0 * math.pi * r


def mm_s_per_count_per_loop(r: float, cpr: float, frame_rate_hz: float) -> float:
    return 1000.0 * realized_wheel_speed(1, r, cpr, frame_rate_hz)


# ------------------------------------------------------------------------------- report
@dataclass(frozen=True)
class Geometry:
    label: str
    b: float
    r: float = 0.034
    cpr: float = 2000.0
    pid_rate: int = 30          # firmware #define PID_RATE
    host_rate: float = 30.0     # base_driver.yaml pid_rate_hz


def report(geoms: list[Geometry]) -> str:
    rows: list[tuple[str, ...]] = []

    def add(name: str, fn) -> None:
        rows.append((name, *(fn(g) for g in geoms)))

    fr = lambda g: firmware_frame_rate_hz(g.pid_rate)  # noqa: E731
    add("wheel separation b [m]", lambda g: f"{g.b:.3f}")
    add("firmware frame period / rate", lambda g: f"{firmware_frame_period_ms(g.pid_rate)} ms / {fr(g):.3f} Hz")
    add("host pid_rate_hz (base_driver.yaml)", lambda g: f"{g.host_rate:.1f} Hz")
    add("host speed bias (fw rate / host rate)", lambda g: f"{(fr(g) / g.host_rate - 1) * 100:+.2f} %")
    add("1 cpl = rim speed", lambda g: f"{mm_s_per_count_per_loop(g.r, g.cpr, fr(g)):.3f} mm/s")
    add("cpl per m/s (exact, fw rate)", lambda g: f"{counts_per_loop_exact(1, g.r, g.cpr, fr(g)):.2f}")
    add("pure rotation 1.0 rad/s: wheel speed", lambda g: f"{max_wheel_speed(0, 1.0, g.b):.4f} m/s")
    add("max in-place yaw rate at 0.15 m/s/wheel", lambda g: f"{max_pure_rotation_rate(g.b, 0.15):.4f} rad/s")
    add("Q-30 scaling of (0, 1.0) at 0.15 m/s/wheel", lambda g: "x{:.4f}".format(scale_to_limits(0, 1.0, g.b, 0.15, 0.15, 1.0)[2]))
    add("wheel 0.15 m/s: exact cpl / host sends", lambda g: f"{counts_per_loop_exact(0.15, g.r, g.cpr, fr(g)):.2f} / {host_counts_per_loop(0.15, g.r, g.cpr, g.host_rate)}")
    add("  -> realized rim speed of host cpl", lambda g: f"{realized_wheel_speed(host_counts_per_loop(0.15, g.r, g.cpr, g.host_rate), g.r, g.cpr, fr(g)):.4f} m/s")
    add("Nav2 0.3 m/s + 1.0 rad/s: worst wheel", lambda g: f"{max_wheel_speed(0.3, 1.0, g.b):.4f} m/s")
    add("  -> exact cpl / host sends", lambda g: f"{counts_per_loop_exact(max_wheel_speed(0.3, 1.0, g.b), g.r, g.cpr, fr(g)):.2f} / {host_counts_per_loop(max_wheel_speed(0.3, 1.0, g.b), g.r, g.cpr, g.host_rate)}")
    add("motor no-load 126 rpm rim speed", lambda g: f"{126 / 60 * 2 * math.pi * g.r:.4f} m/s")
    add("MAX_CPL 50 / 150 rim speed", lambda g: f"{realized_wheel_speed(50, g.r, g.cpr, fr(g)):.4f} / {realized_wheel_speed(150, g.r, g.cpr, fr(g)):.4f} m/s")
    add("harness 15 / 46 cpl rim speed", lambda g: f"{realized_wheel_speed(15, g.r, g.cpr, fr(g)):.4f} / {realized_wheel_speed(46, g.r, g.cpr, fr(g)):.4f} m/s")
    widths = [max(len(row[i]) for row in rows + [("quantity", *(g.label for g in geoms))]) for i in range(len(geoms) + 1)]
    header = ("quantity", *(g.label for g in geoms))
    line = lambda cells: "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"  # noqa: E731
    return "\n".join([line(header), "|" + "|".join("-" * (w + 2) for w in widths) + "|", *map(line, rows)])


def main() -> int:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    print(report([Geometry("Rev2 §8.13 (b=0.298)", 0.298), Geometry("approved CAD (b=0.310)", 0.310)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
