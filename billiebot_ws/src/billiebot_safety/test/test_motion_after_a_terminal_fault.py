"""E1: what the supervisor makes of wheel motion that the driver reports after a terminal fault (OD-INC4B6-01 Option B, OD-INC4B6-02, INC4B6-F01;
P-MOB-18, P-SAF-06; #73, #88). The driver detects after 0.3 s; the supervisor's own 3 s after a stop stays independent of that."""

import pytest

from billiebot_safety import supervisor_core as core
from world import GW, MAN, NAV, World

UNCMD = core.FLT_UNCOMMANDED
NOT_ISSUED = 0
WHY = ("FLT-BASE-UNCMD: measured wheel motion while none is authorized (it moves) (left wheel at [9.9, 0.0] counts/frame, motion authority withdrawn, "
       "target of the controller not known)")


@pytest.fixture
def w(tmp_path):
    return World(tmp_path)


def latched(w):
    return set(w.s.state.latches)


def terminal(w, state, cpf=(0.0, 0.0)):
    """The driver has withdrawn itself; what became of its zero is not known. It goes on measuring."""
    w.moving(NAV)
    w.over["base"] = dict(driver_state=state, command_accepted=False, command_sent=False, zero_command=NOT_ISSUED, measured_cpf=list(cpf))
    w.due["base"] = w.t
    w.run(0.01)
    return core.FLT_COMM if state == core.B_COMM else core.FLT_RESTART


def reported(w, events=1, moving=True):
    w.over["base"].update(uncommanded_events=events, uncommanded_motion=[moving, False], measured_cpf=[9.9 if moving else 0.0, 0.0],
                          reasons=["FLT-BASE-COMM: 5 consecutive motor replies missing or unusable"] + [WHY] * moving)


@pytest.mark.parametrize("state", [core.B_COMM, core.B_RESET])
def test_motion_after_the_confirmed_stop_is_latched_at_once_and_in_true_words(w, state):
    fault = terminal(w, state)
    w.run(1.0)
    assert latched(w) == {fault} and w.s.stop.cessation == core.CESS_CONFIRMED and w.s.stop.zero == NOT_ISSUED
    reported(w)
    t = w.t
    while UNCMD not in latched(w):
        w.run(0.01)
    assert w.t - t < 1 / 30 + 0.02 and latched(w) == {fault, UNCMD}          # with the next status, not after 3 s
    detail = w.s.state.latches[UNCMD].detail
    assert detail == ("measured [9.9, 0.0] counts/frame (left, right), 1 event(s); no motor command in this cycle; driver: left wheel at [9.9, 0.0] "
                      "counts/frame, motion authority withdrawn, target of the controller not known")
    assert w.s.mode == core.FAULT_LATCHED and not w.s.lease().grants_motion() and not w.request(NAV)[0] and not w.request(MAN)[0]


def test_an_event_between_two_statuses_is_latched_without_the_evidence_of_the_driver(w):
    terminal(w, core.B_COMM)
    reported(w, events=2, moving=False)
    w.run(0.05)
    assert UNCMD in latched(w)
    assert w.s.state.latches[UNCMD].detail == "measured [0.0, 0.0] counts/frame (left, right), 2 event(s); no motor command in this cycle"


def test_a_command_that_was_sent_is_stated(w):
    w.moving(NAV)
    w.over["base"].update(command_sent=True, target_cpf=[31, 31], measured_cpf=[60.0, 31.0], tracking_events=1, tracking_fault=[True, False])
    w.run(0.05)
    assert w.s.state.latches[core.FLT_TRACK].detail == "measured [60.0, 31.0] counts/frame (left, right), 1 event(s); sent in this cycle: target [31, 31]"


def test_the_latch_outlasts_the_motion_a_later_reset_and_a_restart_of_the_supervisor(w):
    fault = terminal(w, core.B_COMM)
    reported(w)
    w.run(0.1)
    reported(w, moving=False)
    w.over["base"]["resets_detected"] = 1                                    # seen after the communication fault
    w.run(1.0)
    assert latched(w) == {fault, UNCMD, core.FLT_RESTART}
    w.start()
    w.run(1.0)
    assert latched(w) >= {fault, UNCMD, core.FLT_RESTART}
    assert not w.s.lease().grants_motion()


def test_it_cannot_be_cleared_while_the_wheels_turn(w):
    terminal(w, core.B_COMM)
    reported(w)
    w.run(0.2)
    assert w.s.clear(GW, w.sid, [UNCMD], w.t)[0] == [] and UNCMD in latched(w)


@pytest.mark.parametrize("state", [core.B_COMM, core.B_RESET])
def test_the_three_seconds_after_a_stop_do_not_need_the_driver(w, state):
    """Slower than the driver's 3 counts/frame: only the supervisor sees that these wheels do not come to rest (P-SAF-06)."""
    fault = terminal(w, state, (2.0, 0.0))
    w.run(2.9)
    assert latched(w) == {fault}
    w.run(0.2)
    assert latched(w) == {fault, UNCMD} and w.s.stop.cessation == core.CESS_CONTINUES


@pytest.mark.parametrize("valid", [True, False])
def test_standing_wheels_and_lost_feedback_are_no_motion(w, valid):
    fault = terminal(w, core.B_COMM)
    w.over["base"]["measured_valid"] = valid
    w.run(5.0)
    assert latched(w) == {fault}
    assert w.s.stop.cessation == core.CESS_CONFIRMED if valid else w.s.stop.cessation in (core.CESS_CONFIRMED, core.CESS_UNAVAILABLE)
