"""Differential-drive arithmetic: the one runtime implementation (SW §13.5-13.7, AN-01, AN-02, AN-03).

Pure functions, standard library only, no ROS. Used by motor_nano_driver; the offline utility
tools/kinematics/diff_drive.py is a thin adapter over this module.

Conventions (REP-103): v [m/s] forward along +x, w [rad/s] positive counter-clockwise, wheel pairs in
(left, right) order, b wheel separation [m], r wheel radius [m], n encoder counts per wheel revolution,
tf firmware PID frame period [s] (RevB: 0.033 s, from the integer division 1000 / 30). There is no
default geometry here: every caller supplies r, b, n and tf from the resolved configuration.

Quantization (AN-02). The firmware target is an integer count per PID frame. `round_half_away` rounds
to the nearest integer with ties away from zero, so that round(-x) == -round(x): the two directions of
travel are treated alike (Python's round() ties to even; the difference exists only at exact ties).
`quantize` then clamps the magnitude to `max_counts`, the largest integer whose realized speed does not
exceed the wheel-speed limit: rounding never turns a request within the limit into a target above it.

Hard limits on the integer target (OD-INC4-02). Rounding both wheels up can realize a body speed above its cap
although each wheel is within its own: with r 0.034 m, n 2000 and tf 0.033 s, 0.20 m/s is 61.79 counts and
rounds to 62, which is 0.200681 m/s. `realize` therefore checks the linear speed, the angular velocity and both
wheel speeds of the INTEGER pair. The nearest pair is kept whenever it satisfies every cap. Otherwise the pair is
chosen among those that round neither wheel away from zero any further than the nearest one does, by the smallest
    along^2 + 4 across^2
where along and across are the components, in counts, of (integer pair - continuous pair) parallel and
perpendicular to the continuous pair. The parallel part is a loss of speed on the same path, the perpendicular
part a change of path. Four is the smallest integer weight for which a straight line stays straight and an
in-place turn stays in place (the break-even weight is 3). Equal costs go to the smaller |left| + |right|, then
to the smaller |left|. The choice depends on magnitudes only, so it is the same in both directions of travel.
At most two counts per wheel are given up: truncating both wheels towards zero can exceed only the cap on the
quantity in which the wheels partly cancel, by less than one count, and one count less on one wheel repairs that.

Per-cycle bound (P-MOB-15). The smoother may change (v, w) by a_v*T and a_w*T in one cycle of T
seconds, which moves the faster-changing wheel by at most (a_v + a_w*b/2)*T. The driver bounds the
change of either wheel target at twice that. Both wheels take the same fraction of their change, so the
intermediate target lies on the straight line between two permitted wheel pairs. The bound applies to
the continuous target before quantization, so successive integer targets can differ by up to one count
more than the bound. It is never applied to a stop: a zero request is applied at once.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

INT32_SPAN = 1 << 32
STANDSTILL_M_S = 1e-9  # a wheel request below this is zero (floating-point residue of v - w*b/2)


def _positive(**values: float) -> None:
    for name, val in values.items():
        if not (math.isfinite(val) and val > 0):
            raise ValueError(f"{name} must be finite and > 0")


# ------------------------------------------------------------------------------ AN-01 kinematics
def wheel_speeds(v: float, w: float, b: float) -> tuple[float, float]:
    """Inverse kinematics: (left, right) wheel rim speeds [m/s]."""
    return v - 0.5 * b * w, v + 0.5 * b * w


def body_twist(v_left: float, v_right: float, b: float) -> tuple[float, float]:
    """Forward kinematics: (v, w)."""
    return 0.5 * (v_left + v_right), (v_right - v_left) / b


def max_wheel_speed(v: float, w: float, b: float) -> float:
    """Rim speed of the faster wheel: |v| + |w| b/2."""
    return abs(v) + 0.5 * b * abs(w)


# ---------------------------------------------------------------------- AN-03 curvature-preserving scale
def limit_scale(v: float, w: float, b: float, wheel_max: float, v_max: float, w_max: float) -> float:
    """The one factor s in [0, 1] applied to both v and w so that |v| <= v_max, |w| <= w_max and both
    wheels <= wheel_max. Limits are magnitudes >= 0. A zero limit on a quantity that is requested gives
    s = 0 (a stop), never a different path."""
    _positive(b=b)
    s = 1.0
    for request, limit, name in ((abs(v), v_max, "v_max"), (abs(w), w_max, "w_max"),
                                 (max_wheel_speed(v, w, b), wheel_max, "wheel_max")):
        if not math.isfinite(request):
            raise ValueError("v and w must be finite")
        if not (math.isfinite(limit) and limit >= 0):
            raise ValueError(f"{name} must be finite and >= 0")
        if request > limit:
            s = min(s, limit / request)
    return s


def scale_to_limits(v: float, w: float, b: float, wheel_max: float, v_max: float, w_max: float) -> tuple[float, float, float]:
    """(v*s, w*s, s) with s from `limit_scale`."""
    s = limit_scale(v, w, b, wheel_max, v_max, w_max)
    return v * s, w * s, s


def max_pure_rotation_rate(b: float, wheel_max: float) -> float:
    """Largest |w| of an in-place turn with both wheels <= wheel_max."""
    return 2.0 * wheel_max / b


# ------------------------------------------------------------------------------- P-MOB-15 change bound
def wheel_step_bound(a_linear: float, a_angular: float, b: float, cycle_s: float, factor: float = 2.0) -> float:
    """Largest permitted change of one wheel's target in one driver cycle [m/s] (derivation above)."""
    _positive(b=b, cycle_s=cycle_s, factor=factor)
    if not (math.isfinite(a_linear) and math.isfinite(a_angular) and a_linear >= 0 and a_angular >= 0):
        raise ValueError("accelerations must be finite and >= 0")
    return factor * (a_linear + 0.5 * b * a_angular) * cycle_s


def step_toward(previous: tuple[float, float], request: tuple[float, float], bound: float) -> tuple[float, float]:
    """The next (left, right) wheel target: the same fraction of both changes, the larger one <= bound.
    A zero request is returned as it is: a stop is never delayed."""
    if request[0] == 0.0 and request[1] == 0.0:
        return 0.0, 0.0
    dl, dr = request[0] - previous[0], request[1] - previous[1]
    largest = max(abs(dl), abs(dr))
    if largest <= bound:
        return request
    f = bound / largest
    return previous[0] + f * dl, previous[1] + f * dr


# --------------------------------------------------------------------------- AN-02 counts per PID frame
def firmware_frame_period_ms(pid_rate_hz: int) -> int:
    """RevB: `const int PID_INTERVAL = 1000 / PID_RATE;` (integer division), `nextPID += PID_INTERVAL`."""
    return 1000 // pid_rate_hz


def counts_per_frame(v_wheel: float, r: float, n: float, tf: float) -> float:
    """Real-valued counts per PID frame of a rim speed: v n tf / (2 pi r)."""
    return v_wheel * n * tf / (2.0 * math.pi * r)


def frame_speed(counts: float, r: float, n: float, tf: float) -> float:
    """Rim speed [m/s] of a target or measurement in counts per PID frame."""
    return counts * 2.0 * math.pi * r / (n * tf)


def count_size(r: float, n: float) -> float:
    """Wheel travel of one encoder count [m]."""
    return 2.0 * math.pi * r / n


def round_half_away(x: float) -> int:
    """Nearest integer, ties away from zero (sign-symmetric)."""
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def max_counts(wheel_max: float, r: float, n: float, tf: float) -> int:
    """Largest integer target whose realized speed does not exceed wheel_max (floor, not round)."""
    return math.floor(counts_per_frame(wheel_max, r, n, tf) + 1e-9)


@dataclass(frozen=True)
class WheelTarget:
    """Integer firmware targets in the robot's wheel frame (before the sign record is applied)."""
    counts: tuple[int, int]
    speed: tuple[float, float]            # realized rim speed of `counts` [m/s], not the request
    below_min_effective: bool             # a non-zero request realized as fewer counts than the PID acts on
    saturated: bool                       # a count was reduced to satisfy a limit


def quantize(wheels: tuple[float, float], r: float, n: float, tf: float, limit: int, min_effective: float) -> WheelTarget:
    _positive(r=r, n=n, tf=tf)
    counts, below, saturated = [], False, False
    for v in wheels:
        if not math.isfinite(v):
            raise ValueError("wheel speed must be finite")
        c = 0 if abs(v) < STANDSTILL_M_S else round_half_away(counts_per_frame(v, r, n, tf))
        if abs(c) > limit:
            c, saturated = int(math.copysign(limit, c)), True
        if abs(v) >= STANDSTILL_M_S and abs(c) < min_effective:
            below = True
        counts.append(c)
    return WheelTarget((counts[0], counts[1]), (frame_speed(counts[0], r, n, tf), frame_speed(counts[1], r, n, tf)),
                       below, saturated)


@dataclass(frozen=True)
class RealizedTarget(WheelTarget):
    """The integer target of `realize`, with the body twist its counts stand for: calculated, never measured."""
    twist: tuple[float, float] = (0.0, 0.0)          # (v, w) of `counts` [m/s, rad/s]


PATH_WEIGHT = 4.0                         # of the squared path error against the squared speed error (module docstring)


def realize(wheels: tuple[float, float], r: float, b: float, n: float, tf: float, wheel_max: float, v_max: float,
            w_max: float, min_effective: float, count_max: int = 32767) -> RealizedTarget:
    """The integer target for a continuous wheel pair that satisfies the same limits (module docstring)."""
    _positive(b=b)
    if not all(math.isfinite(x) and x >= 0.0 for x in (wheel_max, v_max, w_max)):
        raise ValueError("limits must be finite and >= 0")
    wheel_cap = min(max_counts(wheel_max, r, n, tf), count_max)
    near = quantize(wheels, r, n, tf, 1 << 62, min_effective)      # nearest integers, no limit applied
    one = frame_speed(1.0, r, n, tf)
    sum_cap, diff_cap = math.floor(2.0 * v_max / one + 1e-9), math.floor(w_max * b / one + 1e-9)

    def feasible(c: tuple[int, int]) -> bool:
        return abs(c[0] + c[1]) <= sum_cap and abs(c[1] - c[0]) <= diff_cap and max(abs(c[0]), abs(c[1])) <= wheel_cap

    best = near.counts
    if not feasible(best):
        x = tuple(counts_per_frame(v, r, n, tf) for v in wheels)
        size = math.hypot(*x)

        def cost(c: tuple[int, int]) -> tuple[float, int, int]:
            d = (c[0] - x[0], c[1] - x[1])
            along, across = (d[0] * x[0] + d[1] * x[1]) / size, (d[0] * x[1] - d[1] * x[0]) / size
            return round(along * along + PATH_WEIGHT * across * across, 9), abs(c[0]) + abs(c[1]), abs(c[0])

        steps = [[int(math.copysign(m, c)) for m in range(abs(c), max(abs(c) - 3, -1), -1)] for c in best]
        best = min((c for c in ((i, j) for i in steps[0] for j in steps[1]) if feasible(c)), key=cost, default=(0, 0))
    speed = (frame_speed(best[0], r, n, tf), frame_speed(best[1], r, n, tf))
    below = any(abs(v) >= STANDSTILL_M_S and abs(c) < min_effective for v, c in zip(wheels, best))
    return RealizedTarget(best, speed, below, best != near.counts, body_twist(*speed, b))


# ----------------------------------------------------------------------------------- encoder counts
def delta32(new: int, old: int) -> int:
    """new - old in 32-bit two's complement: correct across a wrap in either direction."""
    d = (new - old) % INT32_SPAN
    return d - INT32_SPAN if d >= INT32_SPAN // 2 else d


def plausible_delta(wheel_max: float, r: float, n: float, dt: float, margin: float = 3.0) -> float:
    """Largest believable |delta| of one wheel over dt (SW §13.9): margin * wheel_max * n * dt / (2 pi r)."""
    _positive(r=r, n=n, dt=dt, wheel_max=wheel_max, margin=margin)
    return margin * wheel_max * n * dt / (2.0 * math.pi * r)
