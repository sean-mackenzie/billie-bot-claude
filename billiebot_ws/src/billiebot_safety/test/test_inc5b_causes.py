"""INC-5B regressions of the supervisor: the acceptance date at the time of use (INC5-F07) and coincident causes (INC5-F05; OD-INC5-04; #90, #91).

`h0_*` failed on the unmodified code of 0c25dfe. Every threshold, record and clock is the test's."""

from dataclasses import replace

import pytest

from billiebot_safety import eligibility
from billiebot_safety import supervisor_core as core
from world import MAN, NAV, World


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


# --------------------------------------------------------------------------------- F07
def accepted_at(w, at):
    w.s.cfg = replace(w.s.cfg, eligibility=replace(w.s.cfg.eligibility, accepted=at))


@pytest.mark.parametrize("source", [NAV, MAN])
@pytest.mark.parametrize("ahead, ok", [(0.0, True), (0.001, False), (3600.0, False)])
def test_a_clock_before_the_acceptance_permits_no_mode(w, source, ahead, ok):
    w.ready()
    accepted_at(w, w.wall0 + w.t + ahead)
    granted, why = w.request(source)
    assert granted is ok and (ok or any("before the acceptance" in x for x in why)), why


def test_a_clock_set_back_under_authority_withdraws_it_without_a_latch(w):
    w.moving(NAV)
    accepted_at(w, w.wall0 + w.t + 100.0)
    w.run(0.11)
    assert not w.s.authorized and not w.s.state.latches and "CND-CFG-MISSING" in w.s.stop.codes


def test_the_acceptance_comes_from_the_snapshot():
    q = {"manual_authorized": True, "mission_authorized": True, "record_status": "RECORD_VALID", "modes": {}, "qualified_envelope":
         {"linear": 0.1, "angular": 0.1, "linear_acceleration": 0.1, "angular_acceleration": 0.1}, "accepted_utc": "2027-01-10T12:00:00+00:00"}
    e = eligibility.evaluate({"status": {"qualification": q}}, "PHYSICAL")
    assert e.accepted == 1799582400.0 and not e.problems(NAV, e.accepted) and e.problems(NAV, e.accepted - 1e-3)
