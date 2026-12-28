"""E1: what one dog observation does after an interruption (INC4-F03; SW §22.6, §23.4 C13; OD-INC4-03; V2-MSN-010, V2-SAF-016).

Distances are from the footprint, a square of half-width 0.1 m: a dog on the x axis at distance d stands at x = d + 0.1.
"""

import pytest

from billiebot_base.authorization import ENV_MANUAL, ENV_NEAR_DOG, ENV_NORMAL, ENV_ZERO
from billiebot_safety import supervisor_core as core
from world import ENVELOPES, GW, MAN, MM, NAV, World

RELATIVE, MAP = 0, 1
GAP = 1.4


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def at(d, age=0.05, view=RELATIVE):
    return (d + 0.1, 0.0, age, view)


def one(w, *positions, **fields):
    """Exactly one dog message, now."""
    w.t = round(w.t + 0.001, 6)
    w.positions = list(positions)
    w.over["dog"] = fields
    w.dog()
    w.over["dog"] = {}
    w.silent.add("dog")


def interrupted(w, source=MAN, seen=(), gap=GAP):
    """Authorized; the dog state has been published with `seen` and then not at all for `gap` seconds."""
    w.positions = list(seen)
    w.moving(source)
    w.silent.add("dog")
    w.run(gap)
    return w


def envelope(w):
    return w.s.lease().envelope


def confirm(w):
    return w.s.confirm_area_clear(GW, w.sid, "click", w.t)


# --------------------------------------------------------------------------------- the first observation
@pytest.mark.parametrize("d", [0.0, 0.4, 0.6])
def test_one_returning_observation_inside_the_radius_stops_manual_motion(w, d):
    """INC4-F03, as reviewed: 1.4 s without dog state, then one position 0.4 m from the footprint."""
    interrupted(w)
    before = w.s.interruption
    assert w.s.mode == core.MANUAL and envelope(w) == ENVELOPES[ENV_MANUAL]
    one(w, at(d))
    assert w.s.hold.active and envelope(w).envelope_id == ENV_ZERO and w.s.interruption == before + 1
    w.run(5.0)
    assert w.s.hold.active and envelope(w).envelope_id == ENV_ZERO                 # nothing relaxes it with time


@pytest.mark.parametrize("d, near", [(0.61, True), (1.4, True), (2.0, True), (2.01, False)])
def test_one_returning_observation_applies_the_near_dog_limits(w, d, near):
    interrupted(w)
    one(w, at(d))
    e, m, n = envelope(w), ENVELOPES[ENV_MANUAL], ENVELOPES[ENV_NEAR_DOG]
    assert not w.s.hold.active and e.envelope_id == (ENV_NEAR_DOG if near else ENV_MANUAL)
    if near:
        assert (e.linear, e.angular, e.wheel) == (min(m.linear, n.linear), min(m.angular, n.angular), min(m.wheel, n.wheel))


def test_the_first_observation_ever_counts_too(w):
    w.silent.add("dog")
    w.moving(MAN)
    one(w, at(0.4))
    assert w.s.hold.active and envelope(w).envelope_id == ENV_ZERO


@pytest.mark.parametrize("d", [0.4, 1.4])
def test_navigation_withdrawn_by_the_gap_does_not_hide_the_observation(w, d):
    """Losing dog state ends navigation (C12). The returning observation still sets the hold, or the limits of what follows."""
    interrupted(w, NAV)
    assert w.s.mode == core.MONITORING
    one(w, at(d))
    assert w.s.hold.active == (d == 0.4)
    ok, why = w.request(NAV)
    assert not ok and ("proximity hold active" in why) == (d == 0.4)
    ok, why = w.request(MAN)                                                       # needs no dog awareness
    assert ok and envelope(w).envelope_id == (ENV_ZERO if d == 0.4 else ENV_NEAR_DOG)


# ------------------------------------------------------------------------------------ operator clearance
def test_an_area_clear_is_refused_while_the_returning_observation_contradicts_it(w):
    """INC4-F03, as reviewed: established hold, interruption, one position at 0.4 m, and the request before the second."""
    interrupted(w, seen=[at(0.5)])
    assert w.s.hold.active
    n = w.s.interruption
    one(w, at(0.4))
    why = confirm(w)
    assert why and "0.40 m" in why[0] and w.s.hold.active and w.s.interruption == n
    w.run(0.9)
    assert confirm(w)                                                              # still current
    w.run(0.2)
    assert confirm(w) == [] and not w.s.hold.active and w.s.interruption == n + 1  # over a second old: nothing contradicts


@pytest.mark.parametrize("seen, allowed", [([], True), ([at(0.7)], True), ([at(0.4, age=1.2)], True), ([at(0.4, age=0.9)], False),
                                           ([at(1.5), at(0.4, view=MAP)], False), ([at(0.4), at(1.5, view=MAP)], False)])
def test_only_current_valid_evidence_inside_the_radius_contradicts_the_operator(w, seen, allowed):
    interrupted(w, seen=[at(0.5)])
    one(w, *seen)
    assert (confirm(w) == []) == allowed == (not w.s.hold.active)


def test_an_invalid_message_does_not_remove_the_position_seen_just_before(w):
    """The dog was measured at 0.4 m a moment ago; that the next message has no valid position is not clearance."""
    interrupted(w, seen=[at(0.5)])
    one(w, at(0.4))
    one(w)
    assert confirm(w) and w.s.hold.active


# ------------------------------------------------------------------------------ nearest of several views
def test_the_nearest_view_decides_also_when_the_views_alternate(w):
    """One message carries only the relative position, the next only the map position: a change of source is not clearance."""
    w.moving(MAN)
    one(w, at(1.4))
    one(w, at(5.0, view=MAP))
    assert envelope(w).envelope_id == ENV_NEAR_DOG
    one(w, at(0.5))
    one(w, at(5.0, view=MAP))
    assert w.s.hold.active and confirm(w)


def test_the_near_dog_limits_outlast_a_message_without_a_position_and_end_with_the_age_limit(w):
    w.moving(MAN)
    one(w, at(1.4, age=0.0))
    one(w)
    assert envelope(w).envelope_id == ENV_NEAR_DOG
    w.run(0.8)
    assert envelope(w).envelope_id == ENV_NEAR_DOG
    w.run(0.4)
    assert envelope(w).envelope_id == ENV_MANUAL


def test_a_newer_position_of_the_same_view_replaces_the_older_one(w):
    w.moving(MAN)
    one(w, at(1.4))
    w.run(0.2)
    one(w, at(2.5))
    assert envelope(w).envelope_id == ENV_MANUAL


# -------------------------------------------------------------------- a reference relaxes nothing, clears nothing
def test_a_returning_observation_far_away_releases_nothing(w):
    interrupted(w, seen=[at(0.5)])
    for _ in range(5):                                                             # one per interruption: never continuous
        one(w, at(5.0))
        w.run(GAP)
        assert w.s.hold.active


def test_clearance_is_three_seconds_of_uninterrupted_observation_after_the_gap(w):
    interrupted(w, seen=[at(0.5)])
    w.positions = [at(1.5)]
    w.silent.discard("dog")
    w.due["dog"], t0 = w.t, w.t
    while w.s.hold.active and w.t < t0 + 6.0:
        w.run(0.01)
    assert 3.1 <= w.t - t0 <= 3.6                                                  # the first is no part of it


def test_a_gap_in_the_middle_starts_the_clearance_again(w):
    interrupted(w, seen=[at(0.5)])
    w.positions = [at(1.5)]
    w.silent.discard("dog")
    w.run(2.8)
    w.silent.add("dog")
    w.run(GAP)
    w.silent.discard("dog")
    w.run(2.8)
    assert w.s.hold.active
    w.run(0.9)
    assert not w.s.hold.active


def test_a_returning_observation_restores_no_navigation_condition(w):
    """Availability (C12) still needs a second sample: one message may have been waiting."""
    interrupted(w, NAV)
    one(w, at(5.0))
    assert "C12" in w.failed(NAV)
    w.t = round(w.t + 0.1, 6)
    one(w, at(5.0))
    assert "C12" not in w.failed(NAV)


@pytest.mark.parametrize("position", [at(0.4, age=1.01), at(0.4, age=float("nan")), at(float("nan")), at(0.4, age=-0.1)])
def test_a_position_without_current_valid_evidence_protects_and_releases_nothing(w, position):
    interrupted(w)
    one(w, position)
    assert not w.s.hold.active and envelope(w).envelope_id == ENV_MANUAL


def test_a_frozen_message_does_not_stay_current(w):
    """The same message again and again, always claiming an age of 0.05 s."""
    interrupted(w)
    one(w, at(1.4))
    ns = round((w.wall0 + w.t) * 1e9)
    for _ in range(15):
        w.run(0.1)
        one(w, at(1.4), header__stamp__sec=ns // 10**9, header__stamp__nanosec=ns % 10**9)
    assert envelope(w).envelope_id == ENV_MANUAL


# -------------------------------------------------------------------------------- takeover and termination
@pytest.mark.parametrize("d, expected", [(0.4, ENV_ZERO), (1.4, ENV_NEAR_DOG)])
def test_manual_takeover_after_a_mission_inherits_the_protection(w, d, expected):
    w.moving(NAV)
    w.silent.add("dog")
    w.run(GAP)
    one(w, at(d))
    w.run(0.4)
    ok, why = w.request(MAN)
    assert ok, why
    assert envelope(w).envelope_id == expected


def test_a_hold_set_by_one_returning_observation_survives_the_end_of_its_authorization(w):
    interrupted(w)
    one(w, at(0.4))
    assert w.s.release_motion(MAN, w.sid, "", "done", w.t)[0]
    w.run(2.0)
    assert w.s.hold.active and envelope(w).envelope_id == 0
    w.silent.discard("dog")
    w.positions = []
    w.run(1.5)
    ok, why = w.s.request_motion(MM, NAV, w.sid, "mission-1", *w.now())
    assert not ok and why == ["proximity hold active"]


def test_release_makes_what_was_sent_before_worthless(w):
    interrupted(w)
    one(w, at(0.4))
    held = w.s.lease().interruption
    w.run(1.2)
    assert confirm(w) == []
    lease = w.s.lease()
    assert lease.interruption == held + 1 and lease.envelope.envelope_id == ENV_MANUAL


def test_normal_navigation_is_unaffected_by_a_distant_dog(w):
    w.positions = [at(4.0), at(4.1, view=MAP)]
    w.moving(NAV).run(3.0)
    assert envelope(w).envelope_id == ENV_NORMAL
