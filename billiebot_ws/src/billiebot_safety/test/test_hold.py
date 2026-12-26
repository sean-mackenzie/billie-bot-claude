"""E1: proximity hold and evidence watchdogs (SW §22.6, V2-SAF-015, -016; SVO-MSN-010 part, SVO-SAF-015, -016)."""

import math
import random

import pytest

from billiebot_safety.evidence import ReceiptClock, Watch
from billiebot_safety.hold import ProximityHold, distance_to_polygon

SQUARE = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))


def hold():
    return ProximityHold(0.6, 0.9, 3.0, 1.0)


# ------------------------------------------------------------------------------------ distance
@pytest.mark.parametrize("p, d", [((0.5, 0.5), 0.0), ((1.0, 0.5), 0.0), ((1.6, 0.5), 0.6), ((0.5, -0.9), 0.9), ((1.3, 1.4), 0.5), ((-3.0, -4.0), 5.0)])
def test_distance(p, d):
    assert distance_to_polygon(p, SQUARE) == pytest.approx(d, abs=1e-12)


def test_distance_against_dense_sampling_of_a_concave_free_footprint():
    """The CAD footprint; the oracle samples its edges every 0.1 mm."""
    foot = [(-0.04, -0.135), (-0.034, -0.168), (0.034, -0.168), (0.28, -0.135), (0.281, -0.113), (0.281, 0.009), (0.28, 0.135), (0.034, 0.168),
            (-0.034, 0.168), (-0.04, 0.135)]
    edge = []
    for a, b in zip(foot, foot[1:] + foot[:1]):
        n = max(2, int(math.dist(a, b) / 1e-3))
        edge += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    rng = random.Random(4)
    for _ in range(200):
        angle, r = rng.uniform(-math.pi, math.pi), rng.uniform(0.35, 3.0)
        p = (0.12 + r * math.cos(angle), r * math.sin(angle))
        assert distance_to_polygon(p, foot) == pytest.approx(min(math.dist(p, e) for e in edge), abs=1e-3)


# ---------------------------------------------------------------------------------------- hold
@pytest.mark.parametrize("d, active", [(0.599, True), (0.6, True), (0.6001, False)])
def test_enter_boundary(d, active):
    h = hold()
    assert h.observe(0.0, [d]) == active == h.active


def feed(h, t, d, seconds, step=0.2):
    """Observations at `d` for a time; returns the time of release or None."""
    for k in range(int(round(seconds / step)) + 1):
        if h.observe(t + k * step, d):
            return t + k * step
    return None


def test_release_needs_three_seconds_of_valid_clearance():
    h = hold()
    h.observe(0.0, [0.5])
    assert feed(h, 1.0, [0.95], 10.0) == pytest.approx(4.0)


@pytest.mark.parametrize("d", [[0.9], [0.7], []])
def test_the_release_distance_itself_and_missing_positions_release_nothing(d):
    h = hold()
    h.observe(0.0, [0.5])
    assert feed(h, 1.0, d, 600.0) is None and h.active


@pytest.mark.parametrize("breaker, released", [([], 7.2), ([0.89], 7.2), ([0.5], 7.2), ([2.0, 0.7], 8.2)])
def test_interrupted_clearance_starts_again(breaker, released):
    """[2.0, 0.7]: two views that disagree; the nearer one counts, and for as long as it is current (1.0 s, INC4-F03)."""
    h = hold()
    h.observe(0.0, [0.5])
    assert feed(h, 1.0, [1.5], 2.8) is None
    h.observe(4.0, breaker)
    assert feed(h, 4.2, [1.5], 10.0) == pytest.approx(released)


def test_a_reference_protects_and_never_clears():
    h = hold()
    assert h.observe(0.0, [0.5], reference=True) and h.active
    assert not any(h.observe(1.0 + 0.2 * k, [5.0], reference=True) for k in range(100)) and h.active
    h = hold()
    h.observe(0.0, [0.7])
    h.observe(0.1, [5.0], reference=True)
    assert h.nearest(0.2, 1.0) == 0.7                                 # it replaces no nearer current position


def test_a_gap_longer_than_the_freshness_limit_interrupts_clearance():
    h = hold()
    h.observe(0.0, [0.5])
    feed(h, 1.0, [1.5], 2.0)
    assert feed(h, 4.01, [1.5], 10.0) == pytest.approx(7.01)
    h.observe(20.0, [0.5])
    assert not h.observe(21.0, [1.5]) and not h.observe(25.0, [1.5]) and h.active       # two samples 4 s apart


def test_repeated_evidence_adds_no_time():
    h = hold()
    h.observe(0.0, [0.5])
    assert not any(h.observe(1.0, [2.0]) for _ in range(1000)) and h.active


@pytest.mark.parametrize("d, t, refused", [(0.5, 1.0, True), (0.6, 1.0, True), (0.7, 1.0, False), (0.5, 1.01, False)])
def test_confirmation(d, t, refused):
    h = hold()
    h.observe(0.0, [0.5])
    h.observe(0.0, [d])
    assert bool(h.confirm_clear(t, 1.0)) == refused == h.active


# ------------------------------------------------------------------------------------- watchdog
def test_only_progress_refreshes():
    w = Watch(1.0)
    assert w.age(0.0) == math.inf and not w.fresh(0.0) and w.offer("a", 5, 0.0)
    assert not w.offer("b", 5, 0.9) and not w.offer("c", 4, 0.9) and w.value == "a"
    assert w.fresh(1.0) and not w.fresh(1.001)


def test_after_an_expiry_one_sample_is_a_reference_only():
    w = Watch(1.0)
    w.offer("a", 5, 0.0)
    assert not w.offer("old", 5, 9.0) and not w.offer("late", 6, 10.0) and not w.fresh(10.0)
    assert w.offer("next", 7, 10.1) and w.fresh(10.1)
    w = Watch(1.0)
    w.offer("a", 1000, 0.0)
    assert not w.offer("set back", 5, 2.0) and w.offer("set back", 6, 2.1)               # the producer's clock was set back


def test_a_retained_sample_is_a_reference_only():
    w = Watch(3.0, retained=True)
    assert not w.offer("latched", 1, 0.0) and w.value is None and not w.fresh(0.0)
    assert not w.offer("latched", 1, 0.5) and w.offer("live", 2, 1.0)


def test_known_latency_counts():
    w = Watch(1.0)
    assert w.offer("a", 1, 0.0, latency=0.4) and w.fresh(0.6) and not w.fresh(0.61)
    assert not any(w.offer("b", 2, 0.1, latency=x) for x in (-0.1, math.nan, math.inf))


def test_a_backlog_is_dated_to_the_beginning_of_the_gap():
    c = ReceiptClock(0.0, 0.05)
    assert not c.tick(0.05) and c.receipt(0.06) == 0.06
    assert c.receipt(5.0) == 0.05                                   # the callback runs before the timer
    assert c.tick(5.0) and c.receipt(5.01) == 0.05 and not c.tick(5.05) and c.receipt(5.06) == 5.06
