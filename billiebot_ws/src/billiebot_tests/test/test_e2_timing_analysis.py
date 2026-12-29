"""E1: the analysis that separates the instants of a stop (INC4-F07, INC4B-F04; OD-INC4-04, OD-INC4-05). Hand-written traces.

Times are like the recorded ones, whole milliseconds on top of a system time, where a float no longer holds them exactly."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from billiebot_tests.e2_harness.timing import Criteria, auto_stop, intervals, stationary, sustained


WALL = 1798288186.815824                               # as in a recorded run


def e(t, left, right=None):
    return t, t + 0.003, "e", f"{left} {left if right is None else right}"


def test_intervals_use_only_encoder_replies_and_their_real_length():
    got = intervals([e(0.0, 0), (0.01, 0.012, "m 5 5", "OK"), e(0.033, 10, 0), (0.05, 0.05, "e", "garbage"), e(0.099, 30, -20)])
    assert [r[:2] for r in got] == [(0.0, 0.033), (0.033, 0.099)]
    assert tuple(got[0][2:4]) == pytest.approx((10, 0)) and tuple(got[1][2:4]) == pytest.approx((10, -10))


def test_one_stationary_sample_is_not_two():
    rows = intervals([e(0.0, 0), e(0.1, 50), e(0.2, 50), e(0.3, 90), e(0.4, 90), e(0.5, 90), e(0.6, 90)])
    assert stationary(rows, 0.0) == (0.2, 0.5)
    assert stationary(rows, 0.0, before=0.45) == (0.2, None)
    assert stationary(rows, 0.45) == (0.5, 0.6)
    assert stationary(intervals([e(0.0, 0), e(0.1, 50)]), 0.0) == (None, None)
    assert stationary(intervals([e(0.0, 0), e(0.1, 0, 50), e(0.2, 0, 100)]), 0.0) == (None, None)       # both wheels


@pytest.mark.parametrize("start", [0.0, WALL, WALL + 0.1234567, WALL + 47.001])
@pytest.mark.parametrize("ms, counts, still", [(32, 1, False), (33, 1, False), (34, 1, True), (33, 0, True), (66, 1, True), (66, 2, False),
                                               (67, 2, True), (34, 2, False), (33, -1, False), (34, -1, True)])
def test_one_count_per_frame_is_not_stationary(start, ms, counts, still):
    """INC4B-F04. The limit is exact: 1 count in 33 ms is 1 count/frame. No length is taken for longer than recorded."""
    for x in ((counts, 0), (0, counts), (counts, counts)):
        rows = intervals([e(start, 5, 5), e(start + ms / 1000, 5 + x[0], 5 + x[1])])
        assert (stationary(rows, start)[0] is not None) == still


def test_the_archived_trial_that_was_reported_too_early():
    """INC4B-F04: the first supervisor-loss trial of run 51944969737 around the end of motion, as recorded. 33 ms with one count each
    was reported as 0.5229 s; the first interval below one count/frame ends 34 ms later."""
    t0 = 0.0009
    lengths = [(33, 2), (33, 1), (34, 1), (33, 1), (35, 1), (32, 0), (33, 0)]
    t, n, trace = WALL + 0.456, 0, []
    trace.append(e(t, n))
    for ms, d in lengths:
        t, n = t + ms / 1000, n + d
        trace.append(e(t, n))
    first, second = stationary(intervals(trace), WALL)
    assert first - WALL - t0 == pytest.approx(0.5551, abs=1e-5) and second - WALL - t0 == pytest.approx(0.6551, abs=1e-5)


def run(*parts, start=WALL):
    """Intervals of (ms, counts)."""
    t, n, trace = start, 0, [e(start, 0)]
    for ms, d in parts:
        t, n = t + ms / 1000, n + d
        trace.append(e(t, n))
    return intervals(trace)


def still(a, b):
    return abs(a) < 1


def test_sustained_evidence_needs_adjoining_intervals():
    rows = run(*((100, x) for x in (60, 0, 0, 60, 0, 0, 0, 0)))
    got = sustained(rows, WALL, still, 0.3)
    assert (got["first_interval_begin"], got["first_interval_end"], got["evidence_complete"]) == (rows[4][0], rows[4][1], rows[6][1])
    assert sustained(rows, WALL, still, 0.4)["evidence_complete"] == rows[7][1]
    assert sustained(rows, WALL, still, 0.401) is None


@pytest.mark.parametrize("last, complete", [(31, False), (32, False), (33, True), (34, True)])
def test_a_duration_is_complete_at_its_full_length_only(last, complete):
    """INC4B-F04: 298 and 299 ms are not 300 ms; 300 ms are."""
    rows = run((133, 0), (134, 0), (last, 0))
    got = sustained(rows, WALL - 1, still, 0.3)
    assert (got is not None) == complete
    rows = run((133, 0), (134, 0), (last, 0), (33, 0))
    assert sustained(rows, WALL - 1, still, 0.3)["evidence_complete"] == rows[2 if complete else 3][1]


def test_a_gap_starts_the_evidence_again():
    rows = run(*((100, 0) for _ in range(6)))
    del rows[2]
    got = sustained(rows, WALL - 1, still, 0.3)
    assert got["first_interval_begin"] == rows[2][0] and got["evidence_complete"] == rows[4][1]


def test_an_interval_longer_than_the_driver_measures_is_no_evidence():
    assert len(intervals([e(WALL, 0), e(WALL + 0.250, 0)])) == 1 and intervals([e(WALL, 0), e(WALL + 0.251, 0)]) == []


def test_the_auto_stop_counts_from_the_last_motor_command_of_any_value():
    trace = [(1.0, "m", (5, 5)), (1.2, "m", (0, 0)), (1.25, "e", None)]
    stop, since = auto_stop(trace, [0.4, 1.701, 5.0], 1.1)
    assert stop == 1.701 and since == pytest.approx(0.501)
    assert auto_stop(trace, [0.4], 1.1) == (None, None)


@pytest.mark.parametrize("value, met", [(0.3, True), (0.1 + 0.2, True), (0.29999999, True), (0.30000001, False), (0.300049, False), (0.30001, False)])
def test_values_are_compared_as_they_are_and_not_as_displayed(value, met):
    """INC4B-F04: all of these read 0.3000 with four decimals."""
    assert round(value, 4) == 0.3
    for bound in (0.3, 0.1 + 0.2):
        c = Criteria()
        c.add("SVO-X", "stage", bound, value)
        r, = c.report()
        assert (r["literal"] == "MET") == met and r["values"] == [value] and next(iter(c.properties().values())).startswith(r["literal"])


def test_a_bound_within_the_uncertainty_is_inconclusive_apart_from_the_literal_result():
    c = Criteria()
    for v in (0.2989, 0.2995, 0.3005, 0.3011):
        c.add("SVO-X", "stage", 0.30, v, uncertainty=0.001)
    r, = c.report()
    assert (r["literal"], r["met_trials"], r["inconclusive_trials"]) == ("NOT MET", 2, [1, 2])
    text, = c.properties().values()
    assert text.startswith("NOT MET 2/4") and "INCONCLUSIVE within +-1.0 ms: trials [1, 2]" in text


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


# ------------------------------------------------------------------ one request at a time
@pytest.mark.parametrize("early_us, reported", [(0, False), (1, True), (1000, True)])
def test_a_request_in_the_very_step_of_the_reply_is_sequential_and_one_before_it_is_not(early_us, reported):
    """Found in a full E2 run of INC-4B7, the first time below: as a sum of seconds the reply was 0.24 us behind the request."""
    from billiebot_tests.e2_harness.drivers import overlapping
    for t in range(16_936_000, 17_136_000, 1000):
        rows = [("COMMAND", t, {}), ("REPLY", t, {"delay_us": 12_000}), ("COMMAND", t + 12_000 - early_us, {})]
        events = [{"kind": kind, "t_us": at, "detail": detail} for kind, at, detail in rows]
        sim = SimpleNamespace(summary=lambda: {"wall_start_epoch_s": 1798517955.509832}, events=lambda: events)                            # noqa: B023
        assert bool(overlapping(sim, 0.020)) == reported, t
