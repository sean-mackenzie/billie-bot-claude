"""E1: a status that contradicts itself, or that cannot be explained, ends the pair of measurements that confirms a stop (INC4B2-F03;
SW §13.9, §23.5; V2-SAF-011, -012; #73, #88).

Every status is received, consecutive and from one driver process. Before it a stationary measurement 50 ms after the revocation,
after it one at 116 ms; what it says itself is the case. Only a missed poll, which the driver reports in one definite way, hides nothing."""

import math

import pytest

from billiebot_safety import supervisor_core as core
from test_stop_confirmation import STILL, TURNING, Both, status, stopped
from world import World

NAN = math.nan


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def sample(w, t0, at, **kw):
    return status(w, t0 + at, t0 + at + 0.005, **kw)


def raw(w, t0, taken, received, valid, cpf, **kw):
    """`status` replaces the wheel values of an invalid message by NaN; here they are what the case says."""
    offer = w.s.on_base_status

    def on_base_status(m, t, held=0.0):
        m.measured_valid, m.measured_cpf = valid, [float(x) for x in cpf]
        return offer(m, t, held)
    w.s.on_base_status = on_base_status
    try:
        return status(w, t0 + taken, t0 + received, **kw)
    finally:
        del w.s.on_base_status


# name -> (time of the sample its stamp names, valid, wheel values, further fields)
CONTRADICTIONS = {
    "not a number, left": (0.083, True, (NAN, 0.0), {}),
    "not a number, right": (0.083, True, (0.0, NAN), {}),
    "not a number, both": (0.083, True, (NAN, NAN), {}),
    "infinite": (0.083, True, (math.inf, 0.0), {}),
    "minus infinite": (0.083, True, (0.0, -math.inf), {}),
    "not a number under a repeated stamp": (0.050, True, (NAN, NAN), {}),
    "motion under a repeated stamp": (0.050, True, TURNING, {}),
    "motion of one wheel under a repeated stamp": (0.050, True, (0.0, -20.0), {}),
    "motion under an older stamp": (0.030, True, TURNING, {}),
    "motion under a stamp of zero": (None, True, TURNING, {}),
    "standing under a repeated stamp": (0.050, True, STILL, {}),
    "standing under an older stamp": (0.030, True, STILL, {}),
    "invalid with a new stamp": (0.083, False, (NAN, NAN), {}),
    "invalid with an older stamp": (0.030, False, (NAN, NAN), {}),
    "invalid with standing wheels": (0.050, False, STILL, {}),
    "invalid with turning wheels": (0.050, False, TURNING, {}),
    "invalid with one wheel": (0.050, False, (NAN, 0.0), {}),
    "invalid with a rejected sample": (0.050, False, (NAN, NAN), dict(rejected_samples=1)),
    "invalid with a reset": (0.050, False, (NAN, NAN), dict(resets_detected=1)),
    "invalid, the age is not a number": (0.050, False, (NAN, NAN), dict(age=NAN)),
    "invalid, the age is negative": (0.050, False, (NAN, NAN), dict(age=-0.01)),
    "invalid, the age has not grown": (0.050, False, (NAN, NAN), dict(age=0.005)),
    "invalid, the age is smaller": (0.050, False, (NAN, NAN), dict(age=0.001)),
    "invalid, older than its stamp": (0.050, False, (NAN, NAN), dict(age=0.120)),
    "invalid, older than its stamp and than the limit": (0.050, False, (NAN, NAN), dict(age=0.600)),
    "invalid, the age is infinite": (0.050, False, (NAN, NAN), dict(age=math.inf)),
    "valid, the age is not a number": (0.083, True, STILL, dict(age=NAN)),
    "valid, much older than its stamp": (0.083, True, STILL, dict(age=0.120)),
}


@pytest.mark.parametrize("case", CONTRADICTIONS)
def test_a_contradictory_status_between_two_stationary_samples_ends_the_pair(w, case):
    taken, valid, cpf, more = CONTRADICTIONS[case]
    t0 = stopped(w)
    n = w.statuses
    assert sample(w, t0, 0.050) == core.CESS_PENDING
    if taken is None:
        more, taken = {**more, "stamp": -w.wall0}, 0.050
    assert raw(w, t0, taken, 0.088, valid, cpf, **more) != core.CESS_CONFIRMED
    assert sample(w, t0, 0.116) != core.CESS_CONFIRMED and w.s.wheels_stand(w.t) is not True
    assert w.statuses == n + 3
    counts = {k: v for k, v in more.items() if k in ("rejected_samples", "resets_detected")}
    if counts:                                               # they stay counted: the sample above began a pair, or this one does
        sample(w, t0, 0.149, **counts)
        assert sample(w, t0, 0.182, **counts) == core.CESS_CONFIRMED
    else:
        assert sample(w, t0, 0.149) == core.CESS_CONFIRMED and w.s.stop.delay == pytest.approx(0.149, abs=1e-3)


@pytest.mark.parametrize("polls", [1, 2, 5])
def test_a_missed_poll_is_the_exception(w, polls):
    """The control: not valid, nothing measured, the last accepted stamp, its age grown. The next measurement spans all of it."""
    t0 = stopped(w)
    sample(w, t0, 0.050)
    for k in range(1, polls + 1):
        assert raw(w, t0, 0.050, 0.055 + k / 30, False, (NAN, NAN)) != core.CESS_CONFIRMED
        assert w.s.wheels_stand(w.t) is None
    assert sample(w, t0, 0.050 + (polls + 1) / 30) == core.CESS_CONFIRMED


@pytest.mark.parametrize("age, joins", [(0.006, True), (0.030, True), (0.038, True), (0.0475, True), (0.0485, False), (0.060, False)])
def test_the_age_of_a_missed_poll_fits_its_stamp(w, age, joins):
    """INC4B3-F02. The stamp is 38 ms old at the receipt. The driver may state less, because the message was under way, and at most the
    sampling error of 10 ms more."""
    t0 = stopped(w)
    sample(w, t0, 0.050)
    raw(w, t0, 0.050, 0.088, False, (NAN, NAN), age=age)
    assert (sample(w, t0, 0.116) == core.CESS_CONFIRMED) == joins
    assert sample(w, t0, 0.149) == core.CESS_CONFIRMED


@pytest.mark.parametrize("ages, joins", [((0.038, 0.071), True), ((0.120, 0.121), False), ((0.038, 0.120), False)])
def test_every_missed_poll_has_to_fit(w, ages, joins):
    """The second age of the middle case is contradictory as well; in the last case only the second one is."""
    t0 = stopped(w)
    sample(w, t0, 0.050)
    for received, age in zip((0.088, 0.121), ages):
        raw(w, t0, 0.050, received, False, (NAN, NAN), age=age)
    assert (sample(w, t0, 0.149) == core.CESS_CONFIRMED) == joins
    assert sample(w, t0, 0.182) == core.CESS_CONFIRMED


def test_missed_polls_over_more_than_the_driver_measures_across_end_the_pair(w):
    t0 = stopped(w)
    sample(w, t0, 0.050)
    for k in range(1, 9):
        raw(w, t0, 0.050, 0.055 + k / 30, False, (NAN, NAN))
    assert sample(w, t0, 0.350) != core.CESS_CONFIRMED
    assert sample(w, t0, 0.383) == core.CESS_CONFIRMED


@pytest.mark.parametrize("order", [("missed", "bad"), ("bad", "missed")])
def test_a_missed_poll_beside_a_contradiction_excuses_nothing(w, order):
    t0 = stopped(w)
    sample(w, t0, 0.050)
    for k, what in enumerate(order, 1):
        raw(w, t0, 0.050, 0.055 + k / 30, *((False, (NAN, NAN)) if what == "missed" else (True, TURNING)))
    assert sample(w, t0, 0.150) != core.CESS_CONFIRMED
    assert sample(w, t0, 0.183) == core.CESS_CONFIRMED


@pytest.mark.parametrize("how", [(0.083, True, (NAN, 0.0), {}), (0.050, False, (NAN, NAN), {"age": 0.120})], ids=["not a number", "impossible age"])
def test_unknown_motion_is_not_reported_as_standing_or_as_turning(w, how):
    """After the contradiction nothing is known; a valid zero is known. The two are told apart in the status."""
    t0 = stopped(w)
    sample(w, t0, 0.050)
    assert w.s.wheels.moving is False
    taken, valid, cpf, more = how
    raw(w, t0, taken, 0.088, valid, cpf, **more)
    assert w.s.wheels.moving is None and w.s.wheels_stand(w.t) is None and w.s.stop.cessation == core.CESS_UNAVAILABLE
    sample(w, t0, 0.116)
    assert w.s.wheels.moving is False and w.s.stop.cessation == core.CESS_PENDING


def test_contradictions_that_go_on_never_confirm_and_never_hide_motion(w):
    """Standing wheels alternate with a doubtful report of turning ones: no confirmation, and P-SAF-06 still escalates after 3 s."""
    t0 = stopped(w)
    k, latched = 0, None
    while w.t < t0 + 4.0 and latched is None:
        k += 1
        at = 0.033 * k
        got = sample(w, t0, at) if k % 2 else raw(w, t0, at - 0.033, at + 0.005, True, TURNING, age=0.005)
        assert got != core.CESS_CONFIRMED
        latched = w.t - t0 if core.FLT_UNCOMMANDED in w.s.state.latches else None
    assert 3.0 <= latched <= 3.1 and w.s.stop.cessation == core.CESS_CONTINUES


@pytest.mark.parametrize("flag", ["uncommanded_motion", "uncommanded_events"])
def test_the_faster_protection_of_the_driver_is_not_delayed_by_a_contradiction(w, flag):
    t0 = stopped(w)
    sample(w, t0, 0.050)
    raw(w, t0, 0.050, 0.088, True, TURNING, **{flag: [True, False] if flag == "uncommanded_motion" else 1})
    assert core.FLT_UNCOMMANDED in w.s.state.latches and w.t - t0 < 0.1


def test_a_confirmation_that_was_given_stays(w):
    t0 = stopped(w)
    sample(w, t0, 0.050)
    assert sample(w, t0, 0.083) == core.CESS_CONFIRMED
    assert raw(w, t0, 0.083, 0.121, True, TURNING) == core.CESS_CONFIRMED       # about that stop; the wheels now are another matter
    assert w.s.stop.delay == pytest.approx(0.083, abs=1e-3)


# ------------------------------------------------------------------------- the real producer, then the consumer
def standing(w, monkeypatch):
    b = Both(w, monkeypatch).driving()
    b.stop()
    while not (m := b.cycle()).measured_valid or m.measured_cpf[0] >= 1.0:
        pass
    assert w.s.stop.cessation == core.CESS_PENDING
    return b


def test_a_missed_poll_of_the_real_driver_is_recognized_as_one(w, monkeypatch):
    b = standing(w, monkeypatch)
    b.rig.port.rules = [(lambda line: line == b"e", "drop")]
    m = b.cycle()
    b.rig.port.rules = []
    assert not m.measured_valid and all(map(math.isnan, m.measured_cpf)) and w.s.stop.cessation != core.CESS_CONFIRMED
    b.cycle()
    assert w.s.stop.cessation == core.CESS_CONFIRMED


def test_a_sample_the_real_driver_rejected_is_no_missed_poll(w, monkeypatch):
    b = standing(w, monkeypatch)
    b.rig.port.counts[0] += 400
    rejected = b.rig.driver.tracker.rejected
    m = b.cycle()
    assert not m.measured_valid and m.rejected_samples == rejected + 1
    b.cycle()                                                # only a new reference
    assert w.s.stop.cessation != core.CESS_CONFIRMED
    b.cycle()
    assert w.s.stop.cessation != core.CESS_CONFIRMED
    b.cycle()
    assert w.s.stop.cessation == core.CESS_CONFIRMED
