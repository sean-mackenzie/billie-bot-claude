"""E1: battery conversion, validity and policy (#44; SVO-PWR-003 to -008, -012; OD-INC5-01 to -03). Every threshold is a test number."""

import math
from dataclasses import replace

import pytest

from billiebot_safety import battery_core as bc
from billiebot_safety.battery_core import (ACCEPTED, CRITICAL, INVALID, NO_DATA, NOMINAL, NORMAL, OVERRIDE, SHUTDOWN, STALE, UNAVAILABLE, UNKNOWN, VALID,
                                           WARNING, Battery, History, Record, Settings)

# ratio x reference = 10.24 V: one count is 10 mV, so that thresholds and counts are exact
SET = Settings(ratio=2.048, reference=5.0, basis=ACCEPTED, uncertainty=0.15, minimum=7.5, maximum=10.2, freshness=1.0, link_age=3.0, window=5.0, records=25,
               warning_time=10.0, critical_time=5.0, deep_time=1.0, warning=9.5, critical=9.0, shutdown=8.5, hold=60.0, margin=0.3, policy_problem="")
GOOD = 1000.0                                        # count: 10.0 V


class Bench:
    def __init__(self, settings=SET, history=None, t=100.0):
        self.t, self.b = t, Battery(settings, history or History("boundary-1"), t)
        self.seq, self.link_seq, self.instance, self.generation, self.state = 0, 0, "driver-1", 1, bc.LINK_STREAMING
        self.wall = 1.8e9
        self.link()

    def link(self, state=None):
        self.state = self.state if state is None else state
        self.link_seq += 1
        self.b.on_link(self.instance, self.link_seq, self.state, self.generation, self.t)

    def record(self, count=GOOD, age=0.1, **kw):
        self.seq += 1
        r = Record(count, kw.pop("instance", self.instance), kw.pop("generation", self.generation), kw.pop("sequence", self.seq),
                   kw.pop("stamp_ns", None) or round((self.wall + self.t - age) * 1e9), **kw)
        self.last = r
        return self.b.on_record(r, self.t, age)

    def feed(self, seconds, count=GOOD, period=0.2, link=True):
        """Records at 5 Hz for a time; count may be a function of the time since the start."""
        n = round(seconds / period)
        for k in range(n):
            self.t = round(self.t + period, 6)
            if link and k % 5 == 0:
                self.link()
            self.record(count(k * period) if callable(count) else count)
        return self.s

    def wait(self, seconds, link=True):
        end = self.t + seconds
        while self.t < end - 1e-9:
            self.t = round(self.t + 0.05, 6)
            if link:
                self.link()
            self.b.tick(self.t)
        return self.s

    @property
    def s(self):
        return self.b.status(self.t)

    def normal(self):
        assert self.feed(16.0).policy == NORMAL
        return self


# ---------------------------------------------------------------------------------- conversion (AN-06)
@pytest.mark.parametrize("count, reference, ratio, volts", [(436.0, 4.573, 5.7012, 11.10), (436.0, 5.0, 6.0, 12.77), (0.0, 5.0, 6.0, 0.0), (1024.0, 5.0, 6.0, 30.0)])
def test_an06_numbers(count, reference, ratio, volts):
    assert bc.convert(count, reference, ratio) == pytest.approx(volts, abs=0.005)


@pytest.mark.parametrize("count", [1, 200.5, 436, 700.25, 1022])
def test_conversion_is_within_one_count_of_the_independent_equation(count):
    assert abs(bc.convert(count, 5.0, 6.0) - count * 30.0 / 1024) < 30.0 / 1024 * 1e-6


# --------------------------------------------------------------------------------------------- validity
def test_nothing_is_claimed_before_the_first_valid_record():
    s = Bench().s
    assert (s.validity, s.policy, s.record) == (UNKNOWN, NO_DATA, None) and all(map(math.isnan, (s.voltage, s.filtered, s.age)))


def test_a_valid_record_is_dated_to_its_stamp_and_ages_on_the_monotonic_clock():
    b = Bench()
    b.record()
    assert (b.s.validity, b.s.voltage, b.s.age) == (VALID, pytest.approx(10.0), pytest.approx(0.1))
    b.t += 0.9
    assert b.s.validity == VALID and b.s.age == pytest.approx(1.0)                # exactly at the limit
    b.t += 0.001
    s = b.s
    assert s.validity == STALE and math.isnan(s.voltage) and math.isnan(s.filtered) and s.losses == 1


@pytest.mark.parametrize("count, valid", [(0.0, False), (0.01, False), (749.9, False), (750.0, True), (1020.0, True), (1020.1, False), (1022.9, False),
                                          (1023.0, False), (1023.5, False), (-1.0, False), (math.nan, False), (math.inf, False)])
def test_range_ends_and_the_plausible_range(count, valid):
    b = Bench()
    assert b.record(count) is valid and b.s.validity == (VALID if valid else INVALID)
    assert valid or (b.s.record is None and math.isnan(b.s.voltage))


@pytest.mark.parametrize("count", [0.0, 1023.0])
def test_the_ends_of_the_converter_are_invalid_whatever_the_plausible_range(count):
    b = Bench(replace(SET, minimum=1e-9, maximum=99.0))
    b.record()
    b.t += 0.2
    assert not b.record(count) and b.s.validity == INVALID and "end of the range" in b.s.reasons[0]


@pytest.mark.parametrize("link", [bc.LINK_LOST, bc.LINK_FAULT, bc.LINK_FAULT_ROLE])
def test_a_lost_or_faulted_link_is_unavailable_at_once(link):
    b = Bench().normal()
    b.link(link)
    assert (b.s.validity, b.s.policy) == (UNAVAILABLE, NO_DATA)
    b.t += 0.1
    assert not b.record() and b.s.validity == UNAVAILABLE                         # a record still on its way


def test_a_silent_driver_is_unavailable_and_a_silent_battery_is_stale():
    b = Bench().normal()
    assert b.wait(1.2, link=False).validity == STALE
    assert b.wait(2.0, link=False).validity == UNAVAILABLE
    b = Bench().normal()
    assert b.wait(4.0).validity == STALE


# ----------------------------------------------------------------- identity of measurements (OD-INC5-01, -02)
def test_a_repeated_or_reordered_record_refreshes_nothing():
    b = Bench()
    b.record()
    first = b.last
    b.t += 0.8
    for r in (first, replace(first, stamp_ns=first.stamp_ns + 10**9), replace(first, sequence=0, stamp_ns=first.stamp_ns + 10**9),
              replace(first, sequence=99)):
        assert not b.b.on_record(r, b.t, 0.1)
    assert b.b.counters.repeated == 4 and b.s.age == pytest.approx(0.9)
    b.t += 0.11
    assert b.s.validity == STALE


@pytest.mark.parametrize("age, accepted", [(1.0, True), (1.01, False), (-0.001, True), (-0.01, False), (math.nan, False), (3600.0, False), (-3600.0, False)])
def test_old_and_future_stamps_give_no_date(age, accepted):
    b = Bench()
    assert b.record(age=age, stamp_ns=10**18) is accepted and (b.s.validity == VALID) is accepted


def test_time_waited_in_this_process_counts_once():
    b = Bench()
    b.seq = 1
    r = Record(GOOD, "driver-1", 1, 1, 10**18)
    assert b.b.on_record(r, b.t, 0.6, held=0.5) and b.s.age == pytest.approx(0.6)       # the stamp's age includes the wait
    r = replace(r, sequence=2, stamp_ns=r.stamp_ns + 1)
    assert b.b.on_record(r, b.t + 0.1, 0.1, held=0.5) and b.b.status(b.t + 0.1).age == pytest.approx(0.5)


def test_a_new_stream_or_driver_ends_what_came_before_and_the_old_one_never_returns():
    for change in (dict(generation=2), dict(instance="driver-2")):
        b = Bench().normal()
        old = replace(b.last, sequence=10**6, stamp_ns=b.last.stamp_ns + 10**9)
        for k, v in change.items():
            setattr(b, k, v)
        b.seq, b.link_seq = 0, 0 if "instance" in change else b.link_seq
        b.link(bc.LINK_SETTLING)
        assert (b.s.validity, b.s.policy, b.s.losses) == (UNKNOWN, NO_DATA, 1)
        assert not b.b.on_record(old, b.t, 0.1) and b.s.validity == UNKNOWN
        b.t += 3.5
        b.link(bc.LINK_STREAMING)
        assert b.record() and b.s.validity == VALID and math.isnan(b.s.filtered)


def test_the_record_of_a_new_stream_may_arrive_before_its_status():
    b = Bench().normal()
    b.link(bc.LINK_LOST)
    b.generation, b.seq = 2, 0
    b.t += 2.9
    assert b.record() and b.s.validity == VALID


def test_a_short_loss_is_counted_although_validity_has_returned():
    b = Bench().normal()
    b.t += 0.1
    b.record(0.0)
    b.t += 0.01
    b.record()
    assert b.s.validity == VALID and b.s.losses == 1 and b.s.policy == NO_DATA


# --------------------------------------------------------------------- steps and frozen values (synthetic limits)
def test_equal_counts_on_distinct_records_are_measurements():
    b = Bench().normal()
    b.feed(600.0)
    assert (b.s.validity, b.s.policy, b.b.frozen) == (VALID, NORMAL, False), "no limit is characterized, nothing is suspected"
    b = Bench(replace(SET, frozen_time=30.0))
    b.feed(30.0)
    assert not b.b.frozen
    s = b.feed(0.4)
    assert (s.validity, s.policy) == (VALID, NORMAL) and any("suspected, not shown" in r for r in s.reasons)
    assert not any("frozen" in r for r in b.feed(0.2, GOOD - 0.01).reasons)


def test_a_single_odd_step_is_no_evidence_and_a_persisting_one_is_invalid():
    b = Bench(replace(SET, step=0.5, step_time=0.6)).normal()
    age = b.s.age
    b.t += 0.2
    assert not b.record(GOOD - 100) and b.s.validity == VALID and b.s.age == pytest.approx(age + 0.2), "it refreshes nothing"
    assert b.feed(0.2).validity == VALID
    assert b.feed(0.6, GOOD - 100).validity == VALID
    assert b.feed(0.2, GOOD - 100).validity == INVALID
    assert b.feed(1.0, GOOD - 100).validity == INVALID
    assert b.feed(0.2).validity == VALID
    assert Bench().normal().feed(0.2, GOOD - 200).validity == VALID, "off while not characterized"


# ----------------------------------------------------------------------------------------- filter and policy
def test_the_filter_is_the_median_of_five_seconds():
    b = Bench()
    assert math.isnan(b.feed(4.8).filtered) and b.feed(0.2).filtered == pytest.approx(10.0) and len(b.b._window) == 25
    b.feed(2.4, 960.0)
    assert b.s.filtered == pytest.approx(10.0)
    assert b.feed(0.2, 960.0).filtered == pytest.approx(9.6)                       # 13 of 25


@pytest.mark.parametrize("count, state", [(950.01, NORMAL), (950.0, WARNING), (949.99, WARNING)])
def test_warning_boundary_and_persistence(count, state):
    """V = 9.5 V is a warning (<=, OD-INC5-02). Filter 4.8 s, then 10 s; the time runs from the first filtered value."""
    b = Bench()
    assert b.feed(5.0 + 9.8, count).policy == NO_DATA
    assert b.feed(0.2, count).policy == state


@pytest.mark.parametrize("count, state", [(900.01, NO_DATA), (900.0, CRITICAL), (899.99, CRITICAL)])
def test_critical_boundary_and_persistence(count, state):
    b = Bench()
    assert b.feed(5.0 + 4.8, count).policy == NO_DATA
    assert b.feed(0.2, count).policy == state


@pytest.mark.parametrize("count, state", [(870.01, NO_DATA), (870.0, CRITICAL), (869.99, CRITICAL)])
def test_deep_excursion_boundary_acts_before_the_filter_is_filled(count, state):
    b = Bench()
    assert b.feed(1.0, count).policy == NO_DATA                                    # six records span one second
    assert b.feed(0.2, count).policy == state


@pytest.mark.parametrize("count, state", [(850.01, CRITICAL), (850.0, SHUTDOWN), (849.99, SHUTDOWN)])
def test_shutdown_boundary(count, state):
    assert Bench().feed(5.0, count).policy == state


@pytest.mark.parametrize("volts, warns", [(10.4999, True), (10.5000, True), (10.5001, False)])
def test_ut_bat_02b_regression(volts, warns):
    """The V1 comparison missed exactly 10.5000 V. The historical numbers are stimuli here, not thresholds of anything."""
    s = replace(SET, ratio=1.0, reference=1024.0 / 50, maximum=13.2, warning=10.5, critical=9.9, shutdown=9.5)
    b = Bench(s)
    assert b.feed(16.0, volts * 50).policy == (WARNING if warns else NORMAL)


def test_a_dip_shorter_than_the_persistence_changes_nothing():
    b = Bench().normal()
    assert b.feed(9.8, 940.0).policy == NORMAL and b.feed(5.0).policy == NORMAL
    b = Bench().normal()
    assert b.feed(0.8, 860.0).policy == NORMAL and b.feed(5.0).policy == NORMAL
    assert not b.b.history.warning and not b.b.history.critical


def test_a_deep_excursion_from_normal_is_critical_after_one_second():
    b = Bench().normal()
    t0 = b.t
    while b.s.policy != CRITICAL:
        b.feed(0.2, 860.0)
    assert b.t - t0 == pytest.approx(1.2), "the first record below, and one second of them"


def test_warning_escalates_and_neither_clears_on_rebound():
    b = Bench().normal()
    assert b.feed(13.0, 940.0).policy == WARNING
    assert b.feed(60.0).policy == WARNING
    assert b.feed(8.0, 890.0).policy == CRITICAL and b.b.history == History("boundary-1", True, True)
    assert b.feed(50.0).policy == CRITICAL


def test_gaps_are_not_continuous_evidence():
    b = Bench()
    b.feed(5.0 + 9.0, 940.0)
    b.wait(1.2)
    assert b.feed(5.0 + 9.8, 940.0).policy == NO_DATA and b.feed(0.2, 940.0).policy == WARNING
    b = Bench()
    for _ in range(20):                                  # deep values, never one second without a gap
        b.feed(0.8, 860.0)
        b.wait(1.2)
    assert b.s.policy == NO_DATA


@pytest.mark.parametrize("steps, state", [((0.15, 0.25), WARNING), ((0.19, 0.21, 0.2), WARNING), ((0.1, 0.3, 0.2), WARNING), ((0.1, 0.4, 0.2, 0.3), NO_DATA)])
def test_jitter_leaves_the_records_of_five_seconds_complete_and_a_lower_rate_does_not(steps, state):
    """The last case has 20 records in 5 s: until INC-5B it filled the filter (OD-INC5B-03: 25)."""
    b = Bench()
    k = 0
    while b.t < 100.0 + 16.0:
        b.t = round(b.t + steps[k % len(steps)], 6)
        k += 1
        b.link()
        b.record(940.0)
    assert b.s.policy == state and math.isnan(b.s.filtered) is (state == NO_DATA)


def test_too_few_records_do_not_fill_the_filter():
    b = Bench()
    s = b.feed(20.0, 940.0, period=0.9, link=True)
    assert s.validity == VALID and math.isnan(s.filtered) and s.policy == NO_DATA


@pytest.mark.parametrize("state, count", [(WARNING, 940.0), (CRITICAL, 890.0)])
def test_latched_states_survive_the_loss_of_validity_and_normal_does_not(state, count):
    b = Bench().normal()
    assert b.feed(13.0, count).policy == state
    assert b.wait(1.2).validity == STALE and b.s.policy == state and math.isnan(b.s.filtered)
    b.link(bc.LINK_LOST)
    assert (b.s.validity, b.s.policy) == (UNAVAILABLE, state)
    b = Bench().normal()
    assert b.wait(1.2).policy == NO_DATA


def test_the_hold_time_in_critical_requests_the_shutdown_also_after_a_rebound():
    b = Bench().normal()
    b.feed(1.2, 860.0)
    since = b.b.history.critical_since
    while b.t < since + 59.8:
        b.feed(0.2)
    assert b.s.policy == CRITICAL
    b.t = since + 60.0
    assert b.s.policy == SHUTDOWN


# ------------------------------------------------------------------------------------ history (OD-INC5-03)
@pytest.mark.parametrize("history, state", [(History("b", warning=True), WARNING), (History("b", True, True, critical_since=95.0), CRITICAL),
                                            (History("", True, True, critical_since=95.0), CRITICAL), (History("b", True, True), SHUTDOWN),
                                            (History("b", True, True, "", True, 95.0), SHUTDOWN)])
def test_a_restarted_monitor_keeps_the_latched_state(history, state):
    b = Bench(history=history)
    assert b.s.policy == state and b.feed(30.0).policy == state


@pytest.mark.parametrize("history", [History(), History("b", problem="unreadable")])
def test_an_unknown_history_is_never_normal_but_still_latches(history):
    b = Bench(history=history)
    s = b.feed(30.0)
    assert (s.validity, s.policy) == (VALID, NO_DATA) and s.filtered == pytest.approx(10.0)
    s = b.feed(1.2, 860.0)
    assert s.critical and s.policy == SHUTDOWN, "since when is not known: no new hold time (OD-INC5B2-03; CRITICAL until INC-5B2)"


# --------------------------------------------------------------- calibration basis and an unresolved policy
@pytest.mark.parametrize("change", [dict(basis=NOMINAL), dict(basis=OVERRIDE), dict(policy_problem="unresolved", warning=None, critical=None, shutdown=None,
                                                                                   hold=None, margin=None)])
def test_a_diagnostic_conversion_neither_protects_nor_leaves_history(change):
    b = Bench(replace(SET, **change))
    s = b.feed(30.0, 860.0)
    assert (s.validity, s.policy, s.voltage) == (VALID, NO_DATA, pytest.approx(8.6)) and b.b.history == History("boundary-1")
    assert s.filtered == pytest.approx(8.6) and s.reasons


# --------------------------------------------------------------------------------- settings from a snapshot
def _snapshot(layers=("nominal", "nominal"), override=(), policy=("NOT_ESTABLISHED", "unresolved (AN-07)"), **values):
    v = {"power.battery_divider_ratio": 6.0, "power.adc_reference_voltage": 5.0, "power.plausible.minimum": 7.5, "power.plausible.maximum": 13.2,
         "power.uncertainty.characterized": 0.15, "power.uncertainty.uncharacterized": 0.5, "power.policy.filter_window": 5.0,
         "power.policy.filter_records": 25, "power.policy.warning_persistence": 10.0, "power.policy.critical_persistence": 5.0,
         "power.policy.deep_excursion_time": 1.0, "safety.freshness.power_measurement": 1.0, "safety.freshness.sensor_status": 3.0,
         **{k.replace("__", "."): x for k, x in values.items()}}
    layer = dict(zip(("power.battery_divider_ratio", "power.adc_reference_voltage"), layers))
    return {"shared": {"values": {k: {"status": "NOT_ESTABLISHED" if x is None else "ESTABLISHED", "layer": layer.get(k, "nominal")} for k, x in v.items()},
                       "effective_values": v}, "host": {"override": {"active": {p: {} for p in override}}},
            "status": {"battery_policy": {"state": policy[0], "reason": policy[1]}}}


@pytest.mark.parametrize("layers, override, basis, bound", [
    (("nominal", "nominal"), (), NOMINAL, 0.5), (("accepted_calibration", "nominal"), (), NOMINAL, 0.5),
    (("accepted_calibration", "accepted_calibration"), (), ACCEPTED, 0.15),
    (("accepted_calibration", "accepted_calibration"), ("power.adc_reference_voltage",), OVERRIDE, 0.5),
    (("nominal", "nominal"), ("power.adc_reference_voltage",), NOMINAL, 0.5),
    (("nominal", "nominal"), ("power.adc_reference_voltage", "power.battery_divider_ratio"), OVERRIDE, 0.5)])
def test_basis_and_uncertainty_follow_the_layers(layers, override, basis, bound):
    s = bc.settings(_snapshot(layers, override))
    assert (s.basis, s.uncertainty) == (basis, bound) and s.policy_problem and s.warning is None


def test_settings_reject_what_is_missing_and_accept_a_resolved_policy():
    for pid in ("power__battery_divider_ratio", "power__plausible__minimum", "safety__freshness__power_measurement"):
        with pytest.raises(ValueError, match="not established"):
            bc.settings(_snapshot(**{pid: None}))
    for x in (math.nan, 0.0, -1.0, True, "6"):
        with pytest.raises(ValueError):
            bc.settings(_snapshot(power__battery_divider_ratio=x))
    assert bc.settings(_snapshot(policy=("SATISFIED", ""))).policy_problem == ""
    snap = _snapshot()
    del snap["status"]["battery_policy"]
    assert bc.settings(snap).policy_problem
