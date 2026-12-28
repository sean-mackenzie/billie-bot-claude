"""E1: the expectation for the odometry covariance, at intervals chosen exactly (INC4B2-F05; SW §16.5 AN-05; V2-MOB-013; #71).

The production tracker and odometry integrate scripted samples; e2_harness/odometry.py gets only what the driver would publish."""

import math

import pytest

from billiebot_base.encoder import ACCEPTED, REJECTED, EncoderTracker, Odometry
from billiebot_tests.e2_harness.odometry import CLOCK, Pose, Status, intervals, variances, within

T0 = 1_798_480_000_000_000_000                         # [ns] system time, where a float no longer resolves a sample


class Drive:
    """Samples at chosen times. As the driver does, a pose is published for an accepted sample only, a status for every poll."""

    def __init__(self):
        self.tracker, self.odometry = EncoderTracker(0.034, 2000, 0.25, (1, 1)), Odometry(0.034, 2000, 0.31)
        self.ns, self.last, self.raw, self.n, self.missing = 0, 0, [0, 0], 0, False
        self.poses, self.statuses, self.out = [], [], []
        self.poll(0)

    def poll(self, ms, counts=(0, 0), reply=True, jump=0):
        self.ns += round(ms * 1e6)
        self.raw = [a + b for a, b in zip(self.raw, counts)]
        self.n += 1
        kind = None
        if reply:
            s = self.tracker.update((self.raw[0], self.raw[1] + jump), self.ns * 1e-9, after_gap=self.missing)
            kind = s.kind
            if kind == ACCEPTED:
                self.last = self.ns
                o = self.odometry.integrate(s)
                self.out.append(o)
                self.poses.append(Pose(T0 + self.ns, o.joint_position))
        self.missing = not reply
        self.statuses.append(Status(T0 + self.last, self.n, kind == ACCEPTED, self.tracker.rejected, self.tracker.resets, "a"))
        return kind

    def check(self):
        used, left = intervals(self.poses, self.statuses)
        for i in used:
            assert within(self.out[i.index].var_v, i.counts, i.dt) and within(self.out[i.index].var_w, i.counts, i.dt, 1)
        return used, left


@pytest.mark.parametrize("ms, counts", [(22, (20, 21)), (23, (22, 23)), (33, (31, 31)), (100 / 3, (15, 46)), (44, (41, 40)), (33, (0, 0)), (33, (-31, 31))],
                         ids=["short", "as recorded", "nominal", "nominal, arc", "long", "standing", "pivot"])
def test_the_expected_variance_follows_the_interval(ms, counts):
    d = Drive()
    d.poll(33, counts)
    d.poll(ms, counts)
    (i,), left = d.check()
    assert not left and i.counts == counts and i.missed == 0 and i.dt == pytest.approx(ms * 1e-3, abs=1e-9)
    assert variances(i.counts, i.dt) == pytest.approx((d.out[-1].var_v, d.out[-1].var_w), rel=1e-6)


@pytest.mark.parametrize("ms, counts, right", [(22, (22, 23), False), (33, (31, 31), True), (50, (48, 48), False)])
def test_the_nominal_cycle_is_no_expectation_for_another_interval(ms, counts, right):
    """The earlier check: 1/30 s whatever the interval was, with a tolerance of 35 %. It refused correct values."""
    d = Drive()
    d.poll(33, (31, 31))
    d.poll(ms, counts)
    nominal = [x / ms * 1000 / 30 for x in counts]                               # the same speed over 1/30 s
    assert (variances(nominal, 1 / 30)[0] == pytest.approx(d.out[-1].var_v, rel=0.35)) == right
    assert d.check()[0]


def test_a_wrong_variance_is_found():
    """The tolerance is that of the clock: a variance computed for the nominal cycle does not pass at 23 or 44 ms, nor one 15 % off."""
    for ms in (23, 44):
        assert not within(variances((22, 22), 1 / 30)[0], (22, 22), ms * 1e-3)
    exact = variances((31, 31), 0.033)[0]
    assert within(exact, (31, 31), 0.033) and not within(1.15 * exact, (31, 31), 0.033) and not within(0.85 * exact, (31, 31), 0.033)
    assert within(variances((31, 31), 0.033 + 0.9 * CLOCK)[0], (31, 31), 0.033)


@pytest.mark.parametrize("missed", [1, 3])
def test_a_missed_poll_belongs_to_the_interval(missed):
    d = Drive()
    d.poll(33, (31, 31))
    for _ in range(missed):
        d.poll(33, (31, 31), reply=False)
    d.poll(33, (31, 31))
    (i,), left = d.check()
    assert not left and i.missed == missed and i.counts == (31 * (missed + 1),) * 2 and i.dt == pytest.approx(0.033 * (missed + 1))


def test_an_interval_with_a_rejected_sample_is_named_and_not_used():
    d = Drive()
    d.poll(33, (31, 31))
    assert d.poll(33, (31, 31), jump=400) == REJECTED
    d.poll(33, (31, 31))                                     # the new reference
    d.poll(33, (31, 31))
    d.poll(33, (31, 31))
    used, left = d.check()
    assert [i.index for i in used] == [2] and [(n, "rejected" in why) for n, why in left] == [(1, True)]


def test_an_interval_with_a_reset_or_a_gap_is_named_and_not_used():
    d = Drive()
    for _ in range(20):
        d.poll(33, (31, 31))
    d.raw = [0, 0]
    d.poll(33)
    d.poll(33, (10, 10))
    d.poll(33, (31, 31))
    d.poll(300, (100, 100))
    d.poll(33, (31, 31))
    used, left = d.check()
    assert len(used) == 20 and len(left) == 2 and "reset" in left[0][1] and "in one piece" in left[1][1]


@pytest.mark.parametrize("change, why", [("lost", "missing"), ("other process", "missing"), ("no status", "no status")])
def test_without_a_complete_record_nothing_is_concluded(change, why):
    d = Drive()
    d.poll(33, (31, 31))
    d.poll(33, (31, 31), reply=False)
    d.poll(33, (31, 31))
    if change == "lost":
        del d.statuses[-2]
    elif change == "other process":
        d.statuses[-1] = d.statuses[-1]._replace(instance="b")
    else:
        del d.statuses[-1]
    used, left = d.check()
    assert not used and why in left[0][1]
