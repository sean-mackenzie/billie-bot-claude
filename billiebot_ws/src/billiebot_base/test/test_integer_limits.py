"""E1: hard limits on the integer wheel target (OD-INC4-02; SVO-MOB-004, -017).

The oracle enumerates EVERY integer pair between zero and the nearest one with exact rational arithmetic; it does
not use the implementation's neighbourhood, limits or cost function. Calculated targets only: no measured speed.
"""

import json
import math
import random
from fractions import Fraction as F

import pytest

from billiebot_base import diff_drive as dd

PI = F(3141592653589793238462643383279, 10**30)
GEOMETRY = (F(34, 1000), F(310, 1000), F(2000), F(33, 1000))
NORMAL, NEAR_DOG, MANUAL = (F(1, 5), F(4, 5)), (F(1, 10), F(1, 2)), (F(3, 20), F(3, 5))
WHEEL = F(1, 4)


def unit(g):
    r, _, n, tf = g
    return 2 * PI * r / (n * tf)                       # rim speed of one count [m/s]


def exact_pair(v, w, g, caps, wheel):
    """Continuous (left, right) after AN-03, exact."""
    b = g[1]
    s = min([F(1)] + [lim / abs(q) for q, lim in ((v, caps[0]), (w, caps[1]), (abs(v) + b / 2 * abs(w), wheel)) if abs(q) > lim])
    return (v - w * b / 2) * s, (v + w * b / 2) * s


def twist(c, g):
    q = unit(g)
    return q * (c[0] + c[1]) / 2, q * (c[1] - c[0]) / g[1]


def within(c, g, caps, wheel, slack=F(1, 10**9)):
    v, w = twist(c, g)
    q = unit(g)
    return abs(v) <= caps[0] + slack and abs(w) <= caps[1] + slack and all(abs(x) * q <= wheel + slack for x in c)


def nearest(x):
    return int(math.copysign((2 * abs(x) + 1) // 2, x)) if x else 0


def oracle(pair, g, caps, wheel):
    x = [p / unit(g) for p in pair]
    top = [nearest(k) for k in x]
    if within(top, g, caps, wheel):
        return {tuple(top)}
    size2 = x[0] ** 2 + x[1] ** 2
    best, best_cost = set(), None
    for i in range(abs(top[0]) + 1):
        for j in range(abs(top[1]) + 1):
            c = (int(math.copysign(i, top[0])), int(math.copysign(j, top[1])))
            if not within(c, g, caps, wheel):
                continue
            d = (c[0] - x[0], c[1] - x[1])
            cost = d[0] ** 2 + d[1] ** 2 + 3 * (d[0] * x[1] - d[1] * x[0]) ** 2 / size2      # along^2 + 4 across^2
            if best_cost is None or cost < best_cost - F(1, 10**8):
                best, best_cost = {c}, cost
            elif abs(cost - best_cost) <= F(1, 10**8):
                best.add(c)
    return best


def realized(pair, g, caps, wheel, minimum=3.0):
    r, b, n, tf = map(float, g)
    return dd.realize(tuple(map(float, pair)), r, b, n, tf, float(wheel), float(caps[0]), float(caps[1]), minimum)


CASES = [("normal-straight", F(1, 5), F(0), NORMAL, (62, 62), (61, 61)),
         ("near-dog-straight", F(1, 10), F(0), NEAR_DOG, (31, 31), (30, 30)),
         ("rotation-0.50", F(0), F(1, 2), NEAR_DOG, (-24, 24), (-23, 23)),
         ("rotation-0.60", F(0), F(3, 5), MANUAL, (-29, 29), (-28, 28)),
         ("normal-corner", F(1, 5), F(4, 5), NORMAL, (18, 77), (18, 77)),
         ("near-dog-corner", F(1, 10), F(1, 2), NEAR_DOG, (7, 55), (7, 54)),
         ("manual-corner", F(3, 20), F(3, 5), MANUAL, (18, 75), (17, 74))]


@pytest.mark.parametrize("name, v, w, caps, rounded, expected", CASES, ids=[c[0] for c in CASES])
def test_the_boundary_problem_and_its_correction(name, v, w, caps, rounded, expected):
    """`rounded` is what nearest-integer conversion alone gives: beyond the cap in every case where it is replaced."""
    pair = exact_pair(v, w, GEOMETRY, caps, WHEEL)
    assert tuple(nearest(p / unit(GEOMETRY)) for p in pair) == rounded
    assert within(rounded, GEOMETRY, caps, WHEEL) == (rounded == expected)
    t = realized(pair, GEOMETRY, caps, WHEEL)
    assert t.counts == expected and within(t.counts, GEOMETRY, caps, WHEEL) and t.saturated == (rounded != expected)
    assert oracle(pair, GEOMETRY, caps, WHEEL) == {expected}
    assert t.twist == pytest.approx(tuple(map(float, twist(expected, GEOMETRY))), abs=1e-12)


def test_the_straight_line_example_in_numbers():
    assert float(twist((62, 62), GEOMETRY)[0]) == pytest.approx(0.200681, abs=5e-7)
    assert float(twist((61, 61), GEOMETRY)[0]) == pytest.approx(0.197444, abs=5e-7)


def _samples(seed, n):
    """Envelopes at and below the configured ones, and changed synthetic geometry."""
    rng = random.Random(seed)
    for k in range(n):
        g = GEOMETRY if k % 2 else (F(rng.randint(240, 440), 10000), F(rng.randint(220, 400), 1000), F(rng.randint(500, 8000)),
                                    F(rng.choice((20, 33, 50)), 1000))
        caps = (F(rng.randint(5, 200), 1000), F(rng.randint(20, 800), 1000))
        wheel = F(rng.randint(20, 250), 1000)
        yield g, caps, wheel, F(rng.randint(-300, 300), 1000), F(rng.randint(-1200, 1200), 1000)


@pytest.mark.parametrize("seed", range(6))
def test_against_the_exhaustive_oracle(seed):
    replaced = 0
    for g, caps, wheel, v, w in _samples(seed, 60):
        pair = exact_pair(v, w, g, caps, wheel)
        t = realized(pair, g, caps, wheel)
        assert within(t.counts, g, caps, wheel), (g, caps, wheel, v, w, t.counts)
        assert t.counts in oracle(pair, g, caps, wheel), (g, caps, wheel, v, w, t.counts)
        assert realized((-pair[0], -pair[1]), g, caps, wheel).counts == (-t.counts[0], -t.counts[1])      # both directions
        assert all(c == 0 or (c > 0) == (p > 0) for c, p in zip(t.counts, pair))                          # never reversed
        replaced += t.saturated
    assert replaced >= 5                                # the samples do reach the limits


@pytest.mark.parametrize("k", range(1, 78))
def test_straight_lines_stay_straight_and_turns_stay_in_place(k):
    cap = k * unit(GEOMETRY) * F(999, 1000)             # just below what k counts realize
    v = realized((cap, cap), GEOMETRY, (cap, F(4, 5)), WHEEL).counts
    assert v[0] == v[1] == k - 1
    w = 2 * cap / GEOMETRY[1]
    t = realized((-cap, cap), GEOMETRY, (F(1, 5), w), WHEEL).counts
    assert -t[0] == t[1] == k - 1


def test_curvature_and_integer_error_are_reported_separately(record_property):
    """AN-03 leaves the curvature of the continuous command unchanged; the integer conversion adds its own error, which
    is reported here and never hidden in the first (SVO-MOB-004 is judged on the continuous command)."""
    rows = {}
    for name, v, w, caps, _, counts in CASES:
        if not v or not w:
            continue
        pair = exact_pair(v, w, GEOMETRY, caps, WHEEL)
        kappa = float(w / v)
        cv, cw, _ = dd.scale_to_limits(float(v), float(w), float(GEOMETRY[1]), float(WHEEL), float(caps[0]), float(caps[1]))
        iv, iw = twist(counts, GEOMETRY)
        rows[name] = {"continuous": abs(cw / cv - kappa) / kappa, "integer": abs(float(iw / iv) - kappa) / kappa}
        assert rows[name]["continuous"] < 1e-12 and rows[name]["integer"] < 0.05
        assert (cw * float(GEOMETRY[1]) / 2 + cv) == pytest.approx(float(max(map(abs, pair))), abs=1e-12)
    record_property("relative_curvature_error", json.dumps(rows, sort_keys=True))


def test_tiny_targets_zero_and_invalid_limits():
    t = realized((F(1, 1000), F(1, 1000)), GEOMETRY, NORMAL, WHEEL)
    assert t.counts == (0, 0) and t.below_min_effective
    assert realized((F(0), F(0)), GEOMETRY, NORMAL, WHEEL) == dd.RealizedTarget((0, 0), (0.0, 0.0), False, False, (0.0, 0.0))
    t = realized((F(1, 100), F(1, 100)), GEOMETRY, (F(3, 1000), F(1)), WHEEL)
    assert t.counts == (0, 0) and t.below_min_effective          # a cap below one count: no motion, and reported
    for bad in (math.nan, math.inf, -0.1):
        with pytest.raises(ValueError):
            dd.realize((0.1, 0.1), 0.034, 0.31, 2000, 0.033, 0.25, bad, 0.8, 3.0)
