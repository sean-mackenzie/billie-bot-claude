"""INC-5B2 regressions of INC5-F06 (#44; V2-PWR-007, -008; OD-INC5-01, OD-INC5B-03, OD-INC5B2-02): every interval of the filter's window counts, not only its ends.

`h1_*` failed on the unmodified code of 6dab631. Thresholds are test numbers; one record is due every 0.2 s."""

import math

import pytest

from billiebot_safety import battery_core as bc
from billiebot_safety.battery_core import CRITICAL, NO_DATA, NORMAL, VALID, WARNING
from test_battery_core import GOOD, Bench
from world import MAN, NAV, World

HOST, DEVICE = "host", "device"
LOW, VERY_LOW = 940.0, 890.0


def feed(b, times, device=None, count=GOOD, start=100.0):
    """Records at these times; device: the same on the sensor's clock, or None without one. Yields (time, status) after each."""
    for k, x in enumerate(times):
        b.t = start + x
        b.link()
        b.record(count(x) if callable(count) else count, device_time_us=None if device is None else round(device[k] * 1e6) % 2**32)
        yield x, b.s


def last(b, *a, **kw):
    return list(feed(b, *a, **kw))[-1][1]


def clocks(times, clock):
    return dict(times=times, device=times if clock == DEVICE else None)


BOTH = pytest.mark.parametrize("clock", [HOST, DEVICE])


@BOTH
def test_h1_a_missing_record_is_found_when_the_clock_runs_fast(clock):
    """Records k = 0 … 99 at k x 0.196 s without k = 96. The complete 24 intervals are 4.704 s; the next 25 records span 4.900 s with 392 ms in them, both within the
    limits of the span. H1 reported 10.0 V and NORMAL at k = 97."""
    b = Bench()
    seen = dict(feed(b, **clocks([0.196 * k for k in range(100) if k != 96], clock)))
    assert seen[0.196 * 95].policy == NORMAL and seen[0.196 * 95].filtered == pytest.approx(10.0)
    s = seen[0.196 * 97]
    assert math.isnan(s.filtered) and s.policy == NO_DATA, (s.filtered, s.policy)
    assert s.validity == VALID and s.losses == 0 and s.voltage == pytest.approx(10.0), "the reading itself is good"


@BOTH
def test_h1_a_late_record_and_an_early_one_do_not_make_up_for_each_other(clock):
    """Every 24th record comes 190 ms late: 390 ms and 10 ms, and any 24 intervals span 4.8 s. H1 reached NORMAL."""
    times = [0.2 * k + (0.190 if k % 24 == 12 else 0.0) for k in range(200)]
    assert all(times[k + 24] - times[k] == pytest.approx(4.8) for k in range(170)), "the ends show nothing"
    seen = [s for _, s in feed(Bench(), **clocks(times, clock))]
    assert all(s.policy == NO_DATA for s in seen) and all(math.isnan(s.filtered) for s in seen)
    assert all(s.validity == VALID and s.losses == 0 for s in seen)


@BOTH
@pytest.mark.parametrize("gap, whole", [(0.1, True), (0.0999, False), (0.2, True), (0.3, True), (0.3001, False), (0.39, False), (0.4, False)])
@pytest.mark.parametrize("at", [1, 12, 24], ids=["first interval", "middle", "last"])
def test_h1_each_interval_has_the_limits_of_half_an_interval(clock, gap, whole, at):
    """0.1 s and 0.3 s, both included, wherever in the window. The interval after it makes up for the difference, so that the span is 4.8 s in every case."""
    times = [0.2 * k for k in range(26)]
    times[at] = times[at - 1] + gap
    window = times[:25] if at < 24 else times[1:26]          # the changed interval lies inside
    if at == 24:
        window = [*times[:24], times[24]]
        window[0] += (times[24] - times[23]) - 0.2           # the first record takes the difference
    assert window[-1] - window[0] == pytest.approx(4.8)
    s = last(Bench(), **clocks([x - window[0] for x in window], clock))
    other = [b - a for a, b in zip(window, window[1:])]
    want = all(0.1 - 1e-9 <= x <= 0.3 + 1e-9 for x in other)
    assert want is whole and math.isnan(s.filtered) is not whole, (other, s.filtered)


@BOTH
def test_h1_after_a_lost_record_everything_is_qualified_again(clock):
    """OD-INC5B2-02. NORMAL, then one record is lost on a clock that runs 2 % fast: 25 new records without a gap, the first after it included, then the full 10 s."""
    step = 0.196
    times = [step * k for k in range(200) if k != 96]
    seen = [(x, s) for x, s in feed(Bench(), **clocks(times, clock)) if x > step * 96]
    first = seen[0][0]
    filtered = next(x for x, s in seen if not math.isnan(s.filtered))
    normal = next(x for x, s in seen if s.policy == NORMAL)
    assert filtered - first == pytest.approx(24 * step) and [math.isnan(s.filtered) for _, s in seen].index(False) == 24
    assert 10.0 - 1e-6 <= normal - filtered <= 10.0 + step and seen[-1][1].losses == 0


@pytest.mark.parametrize("count, state, before", [(LOW, WARNING, 4.8 + 9.6), (VERY_LOW, CRITICAL, 4.8 + 4.6)])
def test_h1_the_time_of_a_condition_starts_again_after_a_lost_record(count, state, before):
    """Just before the warning or the critical state would be reached, one record is lost on the fast clock. The filtered time does not run across it."""
    step = 0.196
    lost = round(before / step)
    seen = {k: s for (_, s), k in zip(feed(Bench(), [step * k for k in range(300) if k != lost], [step * k for k in range(300) if k != lost], count),
                                      [k for k in range(300) if k != lost])}
    need = {WARNING: 10.0, CRITICAL: 5.0}[state]
    reached = min(k for k, s in seen.items() if s.policy == state)
    assert (reached - (lost + 1 + 24)) * step >= need - 1e-6, "25 records after the gap, then the whole time"
    assert (reached - (lost + 1 + 24) - 1) * step < need


def test_a_break_keeps_what_is_latched_and_the_deep_path():
    """A lost record weakens nothing: a latched warning stays, and the unfiltered path needs neither the window nor the interval."""
    b = Bench()
    assert b.feed(16.0, LOW).policy == WARNING
    b.wait(0.2)
    assert b.feed(0.2, LOW).policy == WARNING and math.isnan(b.s.filtered) and b.s.warning
    b = Bench().normal()
    t0 = b.t
    b.wait(0.2)
    while b.s.policy != CRITICAL and b.t < t0 + 5.0:
        b.feed(0.2, 860.0)
    assert b.t - t0 == pytest.approx(0.4 + 1.0) and b.s.losses == 0


@pytest.mark.parametrize("name, times, device, whole", [
    ("clock wrap", [0.2 * k for k in range(25)], [4294.0 + 0.2 * k for k in range(25)], True),
    ("clock wrap with a loss", [0.2 * k for k in range(26) if k != 5], [4294.0 + 0.2 * k for k in range(26) if k != 5], False),
    ("late on the way, even on the sensor", [0.2 * k + (0.15 if k == 9 else 0.0) for k in range(25)], [0.2 * k for k in range(25)], True),
    ("two at once after a stall", [0.2 * k + (0.19 if k == 9 else 0.0) for k in range(25)], [0.2 * k for k in range(25)], True),
    ("the sensor's clock goes back", [0.2 * k for k in range(25)], [0.2 * k - (3.0 if k >= 12 else 0.0) for k in range(25)], False),
    ("schedule of the firmware: 200 ms and the loop", [0.203 * k for k in range(25)], [0.203 * k for k in range(25)], True)])
def test_which_clock_decides(name, times, device, whole):
    assert math.isnan(last(Bench(), times, device).filtered) is not whole, name


def test_h1_without_a_device_time_in_one_record_the_host_dates_that_interval():
    for lost, whole in ((None, True), (12, False)):
        b = Bench()
        for k in range(26):
            if k == lost:
                continue
            b.t = 100.0 + 0.196 * k
            b.link()
            b.record(device_time_us=None if k == 13 else round(0.196 * k * 1e6))
        assert math.isnan(b.s.filtered) is not whole


@pytest.mark.parametrize("what", ["duplicate", "reordered", "undated", "status"])
def test_what_is_no_record_breaks_nothing(what):
    b = Bench().normal()
    window = list(b.b._window)
    b.t += 0.05
    if what == "status":
        b.link()
    elif what == "undated":
        assert not b.record(age=-3.0)
    else:
        assert not b.record(sequence=b.seq - (0 if what == "duplicate" else 3))
        b.seq -= 1
    assert list(b.b._window) == window and b.s.policy == NORMAL


@pytest.mark.parametrize("change", ["generation", "process", "link"])
def test_a_new_stream_starts_with_nothing(change):
    b = Bench().normal()
    if change == "generation":
        b.generation += 1
    elif change == "process":
        b.instance, b.seq, b.link_seq = "driver-2", 0, 0
    else:
        b.link(bc.LINK_LOST)
        b.t += 0.2
        b.state = bc.LINK_STREAMING
        b.link()
    assert b.feed(4.8).policy == NO_DATA and math.isnan(b.s.filtered) and b.s.losses == 1
    assert not math.isnan(b.feed(0.2).filtered) and b.feed(9.8).policy == NO_DATA and b.feed(0.2).policy == NORMAL


@pytest.mark.parametrize("source", [NAV, MAN])
def test_a_break_withdraws_authority_and_only_a_new_request_restores_it(tmp_path, source):
    """C5 of the supervisor on what the monitor then says: valid, one measurement after the other, no filtered voltage, no NORMAL."""
    w = World(tmp_path).moving(source)
    w.over["power"].update(filtered_voltage=math.nan, policy_state=NO_DATA)
    w.power()
    assert not w.s.authorized and w.s.stop.codes == ["CND-PWR-INVALID"] and w.s.stop.cls == 2 and not w.s.state.latches
    w.run(1.0)
    granted, why = w.request(source)
    assert not granted and any(x.startswith("C5") and "no filtered voltage" in x for x in why)
    w.over["power"].clear()
    w.run(2.0)
    assert not w.s.authorized, "nothing resumes by itself"
    assert w.request(source) == (True, [])
