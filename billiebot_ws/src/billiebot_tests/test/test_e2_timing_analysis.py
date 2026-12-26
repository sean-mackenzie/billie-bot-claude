"""E1: the analysis that separates the instants of a stop (INC4-F07; OD-INC4-04, OD-INC4-05). Hand-written traces."""

from __future__ import annotations

import pytest

from billiebot_tests.e2_harness.timing import Criteria, auto_stop, intervals, stationary, sustained


def e(t, left, right=None):
    return t, t + 0.003, "e", f"{left} {left if right is None else right}"


def test_intervals_use_only_encoder_replies_and_their_real_length():
    got = intervals([e(0.0, 0), (0.01, 0.012, "m 5 5", "OK"), e(0.033, 10, 0), (0.05, 0.05, "e", "garbage"), e(0.099, 30, -20)])
    assert [r[:2] for r in got] == [(0.0, 0.033), (0.033, 0.099)]
    assert got[0][2:] == pytest.approx((10.0, 0.0)) and got[1][2:] == pytest.approx((10.0, -10.0))


def test_one_stationary_sample_is_not_two():
    rows = intervals([e(0.0, 0), e(0.1, 50), e(0.2, 50), e(0.3, 90), e(0.4, 90), e(0.5, 90), e(0.6, 90)])
    assert stationary(rows, 0.0) == (0.2, 0.5)
    assert stationary(rows, 0.0, before=0.45) == (0.2, None)
    assert stationary(rows, 0.45) == (0.5, 0.6)
    assert stationary(intervals([e(0.0, 0), e(0.1, 50)]), 0.0) == (None, None)
    assert stationary(intervals([e(0.0, 0), e(0.1, 0, 50), e(0.2, 0, 100)]), 0.0) == (None, None)       # both wheels


def test_one_count_in_a_frame_is_stationary_whatever_the_rounding_of_its_length():
    for ms in (32, 33, 34):
        assert stationary(intervals([e(0.0, 0), e(ms / 1000, 1)]), 0.0)[0] == ms / 1000
        assert stationary(intervals([e(0.0, 0), e(ms / 1000, 2)]), 0.0)[0] is None


def test_sustained_evidence_needs_adjoining_intervals():
    rows = [(0.1 * k, 0.1 * (k + 1), x, x) for k, x in enumerate((20, 0, 0, 20, 0, 0, 0, 0))]
    got = sustained(rows, 0.0, lambda a, b: abs(a) < 1, 0.3)
    assert got == pytest.approx({"first_interval_begin": 0.4, "first_interval_end": 0.5, "evidence_complete": 0.7})
    assert sustained(rows, 0.0, lambda a, b: abs(a) < 1, 0.5) is None
    assert sustained(rows, 0.0, lambda a, b: abs(a) < 1, 0.4)["evidence_complete"] == pytest.approx(0.8)
    assert sustained(rows, 0.0, lambda a, b: abs(a) < 1, 0.302)["evidence_complete"] == pytest.approx(0.7)     # 1 ms steps
    assert sustained(rows, 0.0, lambda a, b: abs(a) < 1, 0.304)["evidence_complete"] == pytest.approx(0.8)


def test_the_auto_stop_counts_from_the_last_motor_command_of_any_value():
    trace = [(1.0, "m", (5, 5)), (1.2, "m", (0, 0)), (1.25, "e", None)]
    stop, since = auto_stop(trace, [0.4, 1.701, 5.0], 1.1)
    assert stop == 1.701 and since == pytest.approx(0.501)
    assert auto_stop(trace, [0.4], 1.1) == (None, None)


def test_a_literal_miss_stays_a_miss_whatever_the_allowance():
    c = Criteria()
    for v, ref in ((0.29, "a"), (0.301, "b"), (0.3, "c")):
        c.add("SVO-X", "stage", 0.30, v, allowance=0.05, ref=ref)
    c.add("SVO-X", "stage", 0.25, 0.2)
    c.add("SVO-Y", "stage", 0.30, None)
    x, y, z = c.report()
    assert (x["literal"], x["met_trials"], x["trials"], x["maximum"], x["maximum_ref"]) == ("NOT MET", 2, 3, 0.301, "b")
    assert x["within_diagnostic_bound"] and y["literal"] == "MET" and z["literal"] == "NOT MET" and not z["within_diagnostic_bound"]
    p = c.properties()
    assert p["criterion SVO-X: stage <= 0.300"].startswith("NOT MET 2/3 max 0.301") and "diagnostic only" in p["criterion SVO-X: stage <= 0.300"]
