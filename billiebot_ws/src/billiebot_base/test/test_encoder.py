"""E1: encoder plausibility and wheel odometry (SW §13.9, AN-05; SVO-MOB-012, -013; #72)."""

import math

import pytest

from billiebot_base import encoder as enc

R, B, N = 0.034, 0.310, 2000.0
COUNT = 2 * math.pi * R / N
DT = 1 / 30


def tracker(signs=(1, 1), wheel=0.25):
    return enc.EncoderTracker(R, N, wheel, signs)


def feed(t, samples, start=10.0, dt=DT):
    return [t.update(raw, start + i * dt) for i, raw in enumerate(samples)]


def test_first_sample_is_a_baseline_and_moves_nothing():
    s = tracker().update((123456, -7), 1.0)
    assert s.kind == enc.BASELINE and s.delta == (0, 0)


def test_accepted_deltas_carry_the_encoder_signs_once():
    a, c = feed(tracker(signs=(1, -1)), [(0, 0), (60, -60)])
    assert c.kind == enc.ACCEPTED and c.delta == (60, 60) and c.dt == pytest.approx(DT)


@pytest.mark.parametrize("old, new, d", [(2**31 - 20, -2**31 + 20, 40), (-2**31 + 20, 2**31 - 20, -40)])
def test_wrap_in_both_directions(old, new, d):
    _, s = feed(tracker(), [(old, old), (new, new)])
    assert s.kind == enc.ACCEPTED and s.delta == (d, d)


def test_the_bound_uses_the_actual_interval():
    # 3 * 0.25 * 2000 / (2 pi 0.034) = 7021.6 counts/s: 234.05 in one cycle, 468.1 in two
    for counts, dt, ok in ((234, DT, True), (235, DT, False), (468, 2 * DT, True), (469, 2 * DT, False)):
        for sign in (1, -1):
            t = tracker()
            t.update((1000, 1000), 0.0)
            assert (t.update((1000 + sign * counts, 1000), dt).kind == enc.ACCEPTED) is ok, (counts, dt)


def test_nothing_is_integrated_across_a_rejected_sample():
    """Torn read: rejected; the next good sample is only the new reference; integration resumes after it."""
    t = tracker()
    got = feed(t, [(1000, 1000), (1000 + 256 * 40, 1030), (1060, 1060), (1090, 1090)])
    assert [s.kind for s in got] == [enc.BASELINE, enc.REJECTED, enc.BASELINE, enc.ACCEPTED]
    assert got[2].delta == (0, 0) and got[3].delta == (30, 30) and got[3].dt == pytest.approx(DT)
    assert t.rejected == 1 and t.consecutive_rejected == 0 and t.discontinuity_latched


def test_a_torn_first_sample_does_not_become_motion():
    """511 read for 255 -> 256: the correction (-255) would pass the bound of the longer interval."""
    got = feed(tracker(), [(511, 0), (256, 0), (256, 0), (286, 30)])
    assert [s.kind for s in got] == [enc.BASELINE, enc.REJECTED, enc.BASELINE, enc.ACCEPTED]
    assert got[3].delta == (30, 30)


def test_known_limit_of_the_plausibility_bound():
    """SW §13.9 with k = 3 and 0.25 m/s: 7021.6 counts/s. A single-byte tear (255 or 256 counts) is beyond the bound at
    the nominal cycle, and inside it once the interval exceeds 36.5 ms. This records the limit of the rule."""
    for dt, kind in ((0.0333, enc.REJECTED), (0.0360, enc.REJECTED), (0.0370, enc.ACCEPTED)):
        t = tracker()
        t.update((511, 0), 0.0)
        assert t.update((256, 0), dt).kind == kind


def test_a_restart_with_small_counts_does_not_become_motion():
    """300 -> 0 is below the reset rule's threshold and beyond the one-cycle bound."""
    got = feed(tracker(), [(300, 300), (0, 0), (0, 0), (30, 30)])
    assert [s.kind for s in got] == [enc.BASELINE, enc.REJECTED, enc.BASELINE, enc.ACCEPTED]


def test_alternating_rejections_still_add_up():
    t = tracker()
    kinds = [s.kind for s in feed(t, [(0, 0)] + [(10**6, 0), (10, 0)] * 5)]
    assert enc.ACCEPTED not in kinds and t.consecutive_rejected == 5


def test_invalid_time_is_rejected():
    for bad in (5.0, 4.9, math.nan, math.inf):
        t = tracker()
        t.update((0, 0), 5.0)
        assert t.update((1, 1), bad).kind == enc.REJECTED


def test_repeated_rejection_counts_up_and_a_long_gap_rebaselines():
    t = tracker()
    t.update((0, 0), 0.0)
    for i in range(1, 6):
        assert t.update((i * 10**6, 0), i * DT).kind == enc.REJECTED
    assert t.consecutive_rejected == 5
    t = tracker()
    t.update((0, 0), 0.0)
    s = t.update((30, 30), 0.30)
    assert s.kind == enc.BASELINE and t.discontinuity_latched
    assert t.update((60, 60), 0.30 + DT).delta == (30, 30)


@pytest.mark.parametrize("before, after, gap, kind", [
    ((5000, 5000), (0, 0), False, enc.RESET), ((5000, -5000), (3, -2), False, enc.RESET),
    ((60, 60), (0, 0), True, enc.RESET), ((60, 60), (0, 0), False, enc.ACCEPTED),
    ((5000, 5000), (0, 5000), False, enc.REJECTED), ((20, 20), (0, 0), True, enc.ACCEPTED)])
def test_reset_recognition(before, after, gap, kind):
    t = tracker()
    t.update(before, 0.0)
    s = t.update(after, DT, after_gap=gap)
    assert s.kind == kind and (t.resets == 1) is (kind == enc.RESET)
    if kind == enc.RESET:                          # a new baseline: motion after it is measured from there
        assert t.discontinuity_latched
        assert t.update((after[0] + 10, after[1] + 10), 2 * DT).delta == (10, 10)


def test_ambiguous_and_unlimited_samples_are_not_integrated():
    t = tracker()
    assert t.update((0, 0), 0.0, ambiguous=True).kind == enc.AMBIGUOUS
    t.update((0, 0), 0.1)
    assert t.update((30, 30), 0.13, ambiguous=True).kind == enc.AMBIGUOUS
    assert t.update((60, 60), 0.16).delta == (60, 60)
    t = tracker(wheel=None)
    t.update((0, 0), 0.0)
    assert t.update((30, 30), DT).kind == enc.UNAVAILABLE


def accepted(left, right, dt=DT, t=1.0):
    return enc.Sample(enc.ACCEPTED, t, (0, 0), (left, right), dt)


def test_only_accepted_samples_integrate():
    o = enc.Odometry(R, N, B)
    for kind in (enc.BASELINE, enc.REJECTED, enc.AMBIGUOUS, enc.UNAVAILABLE, enc.RESET):
        with pytest.raises(ValueError):
            o.integrate(enc.Sample(kind, 1.0, (0, 0)))


def test_straight_line_against_the_formula():
    o = enc.Odometry(R, N, B)
    for _ in range(300):
        s = o.integrate(accepted(62, 62))
    assert s.x == pytest.approx(300 * 62 * COUNT) and s.y == 0.0 and s.theta == 0.0
    assert s.v == pytest.approx(62 * COUNT / DT) and s.w == 0.0
    assert s.joint_position == pytest.approx((300 * 62 * 2 * math.pi / N,) * 2)
    assert s.joint_velocity[0] == pytest.approx(s.v / R)


@pytest.mark.parametrize("left, right", [(18, 77), (77, 18), (-40, 40), (-18, -77)])
def test_arc_against_the_closed_form(left, right):
    """Constant wheel speeds describe a circle; the midpoint rule is compared with the exact arc."""
    o, k = enc.Odometry(R, N, B), 200
    for _ in range(k):
        s = o.integrate(accepted(left, right))
    theta = k * (right - left) * COUNT / B
    travel = k * (right + left) / 2 * COUNT
    assert math.remainder(s.theta - theta, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)
    x, y = travel / theta * math.sin(theta), travel / theta * (1 - math.cos(theta))
    assert math.hypot(s.x - x, s.y - y) < 1e-3
    assert s.w == pytest.approx((right - left) * COUNT / B / DT)


def test_velocity_covariance_against_an_05():
    """Written out from AN-05 with the module's documented provisional coefficients."""
    left, right = 18, 77
    s = enc.Odometry(R, N, B).integrate(accepted(left, right))
    var = lambda n: 0.05 ** 2 * abs(n * COUNT) + COUNT ** 2 / 6                      # noqa: E731
    st = 0.020 / math.sqrt(12)
    v, w = (left + right) / 2 * COUNT / DT, (right - left) * COUNT / B / DT
    assert s.var_v == pytest.approx((var(left) + var(right)) / (4 * DT ** 2) + (v * st / DT) ** 2)
    assert s.var_w == pytest.approx((var(left) + var(right)) / (B * DT) ** 2 + (w * st / DT) ** 2)


def test_quantization_floor_at_standstill_and_growth():
    o = enc.Odometry(R, N, B)
    s = o.integrate(accepted(0, 0))
    assert all(s.pose_covariance[i][i] > 0 for i in range(3))
    assert s.v == s.w == 0.0 and s.var_v == pytest.approx(COUNT ** 2 / 12 / DT ** 2) and s.var_v > 0
    last = 0.0
    for _ in range(50):
        s = o.integrate(accepted(40, 60))
        p = s.pose_covariance
        assert p[0][0] + p[1][1] > last and p[2][2] > 0
        assert all(p[i][j] == pytest.approx(p[j][i]) for i in range(3) for j in range(3))
        assert p[0][0] * p[1][1] - p[0][1] ** 2 > 0                                   # positive definite in x, y
        last = p[0][0] + p[1][1]


def test_pose_covariance_against_numerical_propagation():
    """One step from a known pose: Jacobians by central differences of the midpoint update itself."""
    def step(x, y, th, dl, dr):
        ds, dth = (dl + dr) / 2, (dr - dl) / B
        return x + ds * math.cos(th + dth / 2), y + ds * math.sin(th + dth / 2), th + dth
    o = enc.Odometry(R, N, B)
    for _ in range(20):
        o.integrate(accepted(30, 70))
    p0, pose, ds = [list(r) for r in o.p], (o.x, o.y, o.theta), (30 * COUNT, 70 * COUNT)
    args, h = [*pose, *ds], 1e-6
    jac = []
    for k in range(5):
        hi, lo = list(args), list(args)
        hi[k] += h
        lo[k] -= h
        jac.append([(a - c) / (2 * h) for a, c in zip(step(*hi), step(*lo))])
    q = [[0.0] * 5 for _ in range(5)]
    for i in range(3):
        for j in range(3):
            q[i][j] = p0[i][j]
    q[3][3], q[4][4] = o.wheel_variance(ds[0]), o.wheel_variance(ds[1])
    want = [[sum(jac[a][i] * q[a][c] * jac[c][j] for a in range(5) for c in range(5)) for j in range(3)] for i in range(3)]
    got = o.integrate(accepted(30, 70)).pose_covariance
    for i in range(3):
        assert got[i] == pytest.approx(want[i], rel=1e-5, abs=1e-15)
