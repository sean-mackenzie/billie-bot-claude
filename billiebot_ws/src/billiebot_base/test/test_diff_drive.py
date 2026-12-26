"""E1: kinematics, limits and integer targets (AN-01 to AN-03; SVO-MOB-002, -003, -004, -017; #72).

Expected values are computed here from the formulas of the design with exact rational arithmetic
(fractions; pi bounded by two rationals), or are the design's own worked numbers. They are not read back from
the implementation.
"""

import math
from fractions import Fraction as F

import pytest

from billiebot_base import diff_drive as dd

r, b, N, Tf = F(34, 1000), F(310, 1000), F(2000), F(33, 1000)
PI = F(355, 113)                                   # 8.5e-8 relative: far below half a count at any speed used
R, B, NN, TF = float(r), float(b), float(N), float(Tf)
SPEEDS = [F(k, 200) for k in range(-50, 51)]       # -0.25 .. 0.25 m/s in 5 mm/s steps


def exact_counts(v: F) -> F:
    return v * N * Tf / (2 * PI * r)


def exact_round(x: F) -> int:
    n = (2 * abs(x) + 1) // 2                      # floor(|x| + 1/2): ties away from zero
    return int(n) if x >= 0 else -int(n)


# ------------------------------------------------------------------------------------------ AN-01
@pytest.mark.parametrize("v", SPEEDS[::10])
@pytest.mark.parametrize("w", [F(k, 10) for k in range(-10, 11, 4)])
def test_wheel_speeds_against_exact_arithmetic(v, w):
    left, right = v - w * b / 2, v + w * b / 2
    assert dd.wheel_speeds(float(v), float(w), B) == pytest.approx((float(left), float(right)), abs=1e-15)
    assert dd.body_twist(float(left), float(right), B) == pytest.approx((float(v), float(w)), abs=1e-14)


def test_signs_follow_rep_103():
    left, right = dd.wheel_speeds(0.0, 0.5, B)     # counter-clockwise: left back, right forward
    assert left < 0 < right
    left, right = dd.wheel_speeds(0.2, 0.3, B)     # forward, turning left: right wheel faster
    assert (left, right) == pytest.approx((0.1535, 0.2465))


def test_there_is_no_default_geometry():
    with pytest.raises(TypeError):
        dd.wheel_speeds(0.1, 0.1)
    assert "0.298" not in open(dd.__file__).read()


# ------------------------------------------------------------------------------------------ AN-02
def test_frame_period_is_the_integer_division():
    assert dd.firmware_frame_period_ms(30) == 33


@pytest.mark.parametrize("v", SPEEDS)
def test_counts_and_rounding_over_the_speed_range(v):
    x = exact_counts(v)
    assert dd.counts_per_frame(float(v), R, NN, TF) == pytest.approx(float(x), rel=2e-7)
    t = dd.quantize((float(v), float(-v)), R, NN, TF, 1000, 3.0)
    assert t.counts == (exact_round(x), -exact_round(x))                  # sign-symmetric
    # integer realization: at most half a count from the request, bounded separately from the scale
    assert abs(t.speed[0] - float(v)) <= 0.5 * float(2 * PI * r / (N * Tf)) + 1e-9


@pytest.mark.parametrize("v, counts", [(0.20, 62), (0.455, 141), (0.15, 46)])
def test_design_reference_counts(v, counts):
    assert dd.quantize((v, v), R, NN, TF, 1000, 3.0).counts == (counts, counts)


@pytest.mark.parametrize("x, n", [(0.5, 1), (-0.5, -1), (1.5, 2), (2.5, 3), (-2.5, -3), (0.49999, 0), (-0.49999, 0), (0.0, 0)])
def test_ties_round_away_from_zero(x, n):
    assert dd.round_half_away(x) == n


def test_limit_counts_never_realize_an_overspeed():
    for mm in range(1, 500):
        limit = F(mm, 1000)
        n = dd.max_counts(float(limit), R, NN, TF)
        assert exact_counts(limit) - 1 < n <= exact_counts(limit) + F(1, 10**6)
        t = dd.quantize((float(limit), -float(limit)), R, NN, TF, n, 3.0)
        assert t.counts == (n, -n) and max(t.speed) <= float(limit) * (1 + 1e-7)
    # 0.25 m/s is 77.24 counts: 77. 0.2517 m/s is 77.76, which rounds to 78 = 0.2525 m/s and is held at 77.
    t = dd.quantize((0.2517, 0.0), R, NN, TF, dd.max_counts(0.2517, R, NN, TF), 3.0)
    assert t.counts[0] == 77 and t.saturated


@pytest.mark.parametrize("counts, below", [(0.4, True), (1.0, True), (2.4, True), (3.0, False), (10.0, False)])
def test_small_non_zero_requests_are_reported(counts, below):
    v = dd.frame_speed(counts, R, NN, TF)
    for sign in (1, -1):
        t = dd.quantize((sign * v, sign * v), R, NN, TF, 100, 3.0)
        assert t.below_min_effective is below and abs(t.counts[0]) == round(counts)
    # one wheel standing still by request is not a small target
    assert not dd.quantize((0.1, 0.0), R, NN, TF, 100, 3.0).below_min_effective
    v, w = 0.1, 0.1 / (0.5 * B)                    # left wheel exactly zero, up to floating point
    assert not dd.quantize(dd.wheel_speeds(v, w, B), R, NN, TF, 100, 3.0).below_min_effective


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_non_finite_requests_are_refused(bad):
    with pytest.raises(ValueError):
        dd.quantize((bad, 0.0), R, NN, TF, 100, 3.0)
    with pytest.raises(ValueError):
        dd.limit_scale(bad, 0.0, B, 0.25, 0.2, 0.8)
    with pytest.raises(ValueError):
        dd.limit_scale(0.1, 0.0, B, bad, 0.2, 0.8)


# ------------------------------------------------------------------------------------------ AN-03
def exact_scale(v: F, w: F, wheel: F, v_max: F, w_max: F) -> F:
    s = F(1)
    for request, limit in ((abs(v), v_max), (abs(w), w_max), (abs(v) + abs(w) * b / 2, wheel)):
        if request > limit:
            s = min(s, limit / request)
    return s


@pytest.mark.parametrize("wheel, v_max, w_max", [(F(1, 4), F(1, 5), F(4, 5)), (F(1, 4), F(1, 10), F(1, 2)),
                                                 (F(3, 20), F(3, 20), F(1)), (F(1, 20), F(1, 5), F(4, 5))])
def test_one_common_scale_preserves_curvature(wheel, v_max, w_max):
    for vk in range(-8, 9, 2):
        for wk in range(-12, 13, 3):
            v, w = F(vk, 20), F(wk, 10)
            s = exact_scale(v, w, wheel, v_max, w_max)
            vs, ws, got = dd.scale_to_limits(float(v), float(w), B, float(wheel), float(v_max), float(w_max))
            assert got == pytest.approx(float(s), abs=1e-14)
            assert (vs, ws) == pytest.approx((float(v * s), float(w * s)), abs=1e-14)
            if v and w and s:
                assert (ws / vs) == pytest.approx(float(w / v), rel=0.01)   # the 1 % criterion, met exactly
                assert (ws / vs) == pytest.approx(float(w / v), rel=1e-12)
            assert abs(vs) + abs(ws) * B / 2 <= float(wheel) + 1e-12


def test_design_worked_example():
    left, right = dd.wheel_speeds(0.20, 0.80, B)
    assert (left, right) == pytest.approx((0.076, 0.324))
    v, w, s = dd.scale_to_limits(0.20, 0.80, B, 0.25, 0.20, 0.80)
    assert s == pytest.approx(0.25 / 0.324)
    left, right = dd.wheel_speeds(v, w, B)
    assert (left, right) == pytest.approx((0.058642, 0.250), abs=1e-6)
    assert dd.quantize((left, right), R, NN, TF, dd.max_counts(0.25, R, NN, TF), 3.0).counts == (18, 77)


def test_degenerate_envelopes_stop():
    assert dd.scale_to_limits(0.1, 0.2, B, 0.0, 0.2, 0.8) == (0.0, 0.0, 0.0)
    assert dd.scale_to_limits(0.1, 0.2, B, 0.25, 0.0, 0.8)[2] == 0.0      # never turned into a pure rotation
    assert dd.scale_to_limits(0.0, 0.2, B, 0.25, 0.0, 0.8) == (0.0, 0.2, 1.0)
    assert dd.scale_to_limits(0.0, 0.0, B, 0.0, 0.0, 0.0) == (0.0, 0.0, 1.0)
    with pytest.raises(ValueError):
        dd.limit_scale(0.1, 0.0, B, -0.1, 0.2, 0.8)


# --------------------------------------------------------------------------------------- P-MOB-15
def test_step_bound_value():
    # smoother: 0.5 m/s2 and 1.5 rad/s2 over 1/30 s; twice (0.5 + 1.5 * 0.155) / 30
    assert dd.wheel_step_bound(0.5, 1.5, B, 1 / 30) == pytest.approx(0.0488333, abs=1e-7)


@pytest.mark.parametrize("start, goal", [((0.2, 0.2), (-0.2, -0.2)), ((0.0, 0.0), (0.0586, 0.25)),
                                         ((0.1, 0.1), (-0.05, 0.1)), ((0.0, 0.0), (0.0, 0.2))])
def test_steps_are_bounded_collinear_and_finish(start, goal):
    bound, at = 0.0488, start
    for _ in range(20):
        nxt = dd.step_toward(at, goal, bound)
        dl, dr = nxt[0] - at[0], nxt[1] - at[1]
        assert max(abs(dl), abs(dr)) <= bound + 1e-12
        assert dl * (goal[1] - start[1]) == pytest.approx(dr * (goal[0] - start[0]), abs=1e-12)
        at = nxt
    assert at == pytest.approx(goal)


def test_a_stop_is_never_stepped():
    assert dd.step_toward((0.25, -0.25), (0.0, 0.0), 0.001) == (0.0, 0.0)


# ---------------------------------------------------------------------------------------- counts
@pytest.mark.parametrize("old, new, d", [(0, 5, 5), (5, 0, -5), (2**31 - 1, -2**31, 1), (-2**31, 2**31 - 1, -1),
                                         (2**31 - 10, -2**31 + 9, 19), (-2**31 + 9, 2**31 - 10, -19), (-5, 5, 10)])
def test_modular_difference(old, new, d):
    assert dd.delta32(new, old) == d


def test_plausibility_bound():
    # 3 * 0.25 m/s for 33.3 ms: 234.1 counts
    want = 3 * F(1, 4) * N * F(1, 30) / (2 * PI * r)
    assert dd.plausible_delta(0.25, R, NN, 1 / 30) == pytest.approx(float(want), rel=1e-6)
    with pytest.raises(ValueError):
        dd.plausible_delta(0.25, R, NN, 0.0)
