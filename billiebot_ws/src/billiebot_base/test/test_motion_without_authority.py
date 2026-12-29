"""E1: wheel motion while the driver has withdrawn the motion authority, whatever is known of the controller's target (OD-INC4B6-01 Option B,
OD-INC4B6-02, INC4B6-F01; P-MOB-18, #73).

A stop whose zero was refused, cut or lost leaves the target unknown. The wheels are measured all the same. When the fault is due is
worked out here from the accepted samples alone (`due`), without the driver's view of target, zero or reply. The peer is scripted and
the clock controlled; motion is imposed in whole counts per cycle: 3 are 2.97 counts/frame, below the limit, and 4 are 3.96."""

import random
from collections import Counter

import pytest

from billiebot_base import encoder as enc
from billiebot_base import motor_driver_core as core
from billiebot_base.driver_config import MonitorLimits
from test_reset_stop import ZERO, after, driven, is_e, is_target, is_zero, retained, reveal, shut_down

CYCLE, HOLD, LIMIT, KNOWN = 1 / 30, 0.3, 3.0, 2.5 / 30
UNCMD, NOMOTION, TRACK = core.FLT_UNCOMMANDED, core.FLT_NO_MOTION, core.FLT_TRACK
N = 9                                                                        # whole cycles that make 0.3 s

STOPS = {                                                                    # what becomes of the one zero of a terminal fault
    "whole": (), "reply lost": ((is_zero, "drop"),), "lost on the way": ((is_zero, ("lose", 0)),), "refused": ((is_zero, ("short", 0)),),
    "letter": ((is_zero, ("short", 1)),), **{f"{k} bytes": ((is_zero, ("short", k)),) for k in range(2, 6)}}
UNKNOWN = [x for x in STOPS if x not in ("whole", "reply lost", "lost on the way")]                # no zero was written in full


def turn(rig, left, right, cycles, act=None):
    """The wheels are turned by so many counts in each cycle, whatever the controller does. The supervisor goes on asking for motion."""
    rig.port.moving, rig.port.counts = False, [round(x) for x in rig.port.counts]
    out = []
    for _ in range(cycles):
        rig.port.counts = [rig.port.counts[0] + left, rig.port.counts[1] + right]
        out.append((act or (lambda: rig.drive(0.2)))())
    return out


def comm_fault(rig, *rules):
    """FAULT_COMM without a reset: no target is answered any more, the encoders are. `rules` for the zero of the fault."""
    rig.port.rules = [(is_target, "drop"), *rules]
    for _ in range(12):
        report = rig.drive(0.2)
        if report.state == core.FAULT_COMM:
            break
    assert report.state == core.FAULT_COMM and not report.resets_detected and report.measured_cpf
    rig.port.rules = []
    return report


def reset_fault(rig, *rules):
    return reveal(rig, *rules)[0]


def terminal(fault, stop):
    """(rig, report of the cycle that entered the fault), under a lease and a command that both stay valid."""
    rig = driven() if fault == "comm" else retained()
    return rig, (comm_fault if fault == "comm" else reset_fault)(rig, *STOPS[stop])


def due(reports, wheel, spans_the_withdrawal=1):
    """Independent of the driver: per wheel, the reports in which 0.3 s of adjoining accepted intervals at the limit or above are complete.
    The first `spans_the_withdrawal` accepted intervals began under the authority and do not count. An episode counts once."""
    at, total, on = [], 0.0, False
    for i, r in enumerate(reports):
        s = r.sample
        if s is None or s.kind == enc.AMBIGUOUS:
            continue                                                         # nothing measured; the next interval is as long as the gap
        spans_the_withdrawal -= s.kind == enc.ACCEPTED
        if s.kind != enc.ACCEPTED or s.dt > KNOWN or spans_the_withdrawal >= 0:
            total = 0.0
            continue
        turning = abs(s.delta[wheel] * 0.033 / s.dt) >= LIMIT
        total = total + s.dt if turning else 0.0
        if turning and total >= HOLD - 1e-9 and not on:
            at.append(i)
        on = on and turning or total >= HOLD - 1e-9
    return at


def raised(reports, code=UNCMD):
    """(index of the report, how many wheels) for each report with new events."""
    n = [r.events[code] for r in reports]
    return [(i, b - a) for i, (a, b) in enumerate(zip([0, *n], n)) if b != a]


def agrees(reports, wheels=(0, 1), spans_the_withdrawal=1):
    """The events are those the samples ask for, no more and no fewer. Returns where the episodes were found, and checks for the first that it
    took no longer than 0.3 s of motion and one cycle: shorter than a cycle are only intervals that a CR or a late reply cut by some ms."""
    want = Counter(i for w in (0, 1) for i in due(reports, w, spans_the_withdrawal))
    assert dict(raised(reports)) == dict(want), (raised(reports), want)
    for w in (0, 1):
        assert bool(due(reports, w, spans_the_withdrawal)) == (w in wheels)
    at = sorted(want)
    if at:
        begin = reports[at[0]].sample.t
        for x in [x.sample for x in reports[spans_the_withdrawal:at[0] + 1] if x.sample][::-1]:
            if x.kind != enc.ACCEPTED or x.dt > KNOWN or max(map(abs, x.delta)) * 0.033 / x.dt < LIMIT:
                break
            begin = x.t - x.dt
        assert reports[at[0]].t - begin <= HOLD + CYCLE + 0.005, (reports[at[0]].t - begin, at)
    return at


def only_uncommanded(reports, state=None):
    assert not reports[-1].events[NOMOTION] and not reports[-1].events[TRACK], reports[-1].events
    assert not any(any(r.no_motion + r.tracking_fault) for r in reports) and (state is None or {r.state for r in reports} == {state})


STATE = {"comm": core.FAULT_COMM, "reset": core.FAULT_RESET}


# ------------------------------------------------------------------------------------- both terminal faults
@pytest.mark.parametrize("stop", STOPS)
@pytest.mark.parametrize("fault", STATE)
def test_motion_from_the_first_moment_is_found_after_0_3_s_whatever_became_of_the_zero(fault, stop):
    """No wait for the auto-stop, for a proof of the zero or for the supervisor, whose lease and command stay valid throughout. The interval in
    which the authority ended belongs to both sides; the next is the first that counts."""
    rig, report = terminal(fault, stop)
    n = len(rig.port.written)
    reports = turn(rig, 10, 10, 60)
    n_found, = agrees(reports)
    assert N <= n_found <= N + 1 and reports[n_found].t - report.t < HOLD + 2 * CYCLE
    assert reports[-1].uncommanded == (True, True) and all(r.decision.lease_valid for r in reports[:n_found])
    only_uncommanded(reports, STATE[fault])
    writes = [data for _, data in rig.port.written[n:]]
    assert set(writes) <= {b"\r", b"e\r"} and writes.count(b"\r") == (stop.endswith("bytes")) and not shut_down(rig)
    assert not any(r.command_sent for r in reports)


@pytest.mark.parametrize("wheels", [(10, 0), (0, 10), (-10, 0), (0, -10), (-10, -10), (10, -10), (4, 4), (-4, 0)])
@pytest.mark.parametrize("stop", ["whole", "refused", "4 bytes"])
@pytest.mark.parametrize("fault", STATE)
def test_each_wheel_is_judged_by_itself_in_both_directions(fault, stop, wheels):
    rig, _ = terminal(fault, stop)
    reports = turn(rig, *wheels, 30)
    turning = tuple(x != 0 for x in wheels)
    n, = agrees(reports, [i for i in (0, 1) if turning[i]])
    assert N <= n <= N + 1 and reports[n].uncommanded == turning
    only_uncommanded(reports)


@pytest.mark.parametrize("wheels", [(3, 3), (-3, 3), (2, 0), (0, 0)])
@pytest.mark.parametrize("stop", ["whole", "refused", "4 bytes"])
@pytest.mark.parametrize("fault", STATE)
def test_slower_wheels_are_no_fault(fault, stop, wheels):
    rig, _ = terminal(fault, stop)
    reports = turn(rig, *wheels, 90)
    assert 0 <= max(abs(x) for x in reports[-1].measured_cpf) < LIMIT and raised(reports) == [] and reports[-1].uncommanded == (False, False)
    only_uncommanded(reports)


def test_the_limit_itself_counts_with_a_target_that_is_not_known():
    judge, x = core.MotorDriver._inconsistent, MonitorLimits()
    for target in (None, (0, 0), (31, 31)):
        assert judge(UNCMD, target, False, 0, 3.0, x, True) is judge(UNCMD, target, False, 0, -3.0, x, True) is True
        assert judge(UNCMD, target, False, 0, 2.999, x, True) is False
    # Under an authorization the target decides, and one that is not known is no evidence either way.
    assert [judge(UNCMD, target, True, 0, 5.0, x, False) for target in (None, (0, 0), (31, 31))] == [None, True, False]
    for code in (NOMOTION, TRACK):
        assert judge(code, None, False, 0, 0.0, x, True) is judge(code, None, False, 0, 50.0, x, True) is None


@pytest.mark.parametrize("cycles, seen", [(N - 1, False), (N, True), (12, True)])
@pytest.mark.parametrize("stop", ["whole", "refused", "letter", "4 bytes"])
@pytest.mark.parametrize("fault", STATE)
def test_a_finite_movement_250_ms_after_the_fault(fault, stop, cycles, seen):
    """0.267, 0.300 and 0.400 s, all of them over before a target from before the fault must have ended. Without the 0.3 s: nothing."""
    rig, report = terminal(fault, stop)
    quiet = turn(rig, 0, 0, 7)
    assert quiet[-1].measured_cpf == (0.0, 0.0) and quiet[-1].t - report.t < 0.25
    reports = turn(rig, 10, 10, cycles) + turn(rig, 0, 0, 60)
    assert raised(reports) == ([(N - 1, 2)] if seen else []) and bool(due(quiet + reports, 0)) == seen
    assert reports[cycles - 1].t - report.t < 0.25 + 0.42 and reports[-1].uncommanded == (False, False)
    only_uncommanded(quiet + reports)


@pytest.mark.parametrize("stop", STOPS)
@pytest.mark.parametrize("fault", STATE)
def test_a_late_movement_is_found_each_time_and_counted_once(fault, stop):
    """After four seconds of measured standstill, and again: one event per wheel and episode, however long it lasts."""
    rig, _ = terminal(fault, stop)
    quiet = turn(rig, 0, 0, 120)
    first = turn(rig, 10, 10, 12)
    between = turn(rig, 0, 0, 30)
    second = turn(rig, -10, 0, 150)
    reports = quiet + first + between + second
    a, b = len(quiet), len(quiet + first + between)
    assert raised(reports) == [(a + N - 1, 2), (b + N - 1, 1)] and due(reports, 0) == [a + N - 1, b + N - 1] and due(reports, 1) == [a + N - 1]
    assert between[-1].uncommanded == (False, False) and second[-1].uncommanded == (True, False)
    only_uncommanded(reports, STATE[fault])


@pytest.mark.parametrize("stop", UNKNOWN + ["lost on the way"])
@pytest.mark.parametrize("fault", STATE)
def test_a_target_that_really_runs_on_is_reported_and_its_end_is_measured(fault, stop):
    """The wheels follow the controller. If it did not get the zero it runs the last target until its auto-stop: motion without authority, reported
    as such; the text claims no cause. With a part that the CR completes it stops at once and there is nothing to report."""
    rig, _ = terminal(fault, stop)
    t_target = rig.port.t_last_m
    reports, _ = after(rig, 90)
    ran_on = not stop.endswith("bytes")
    assert (rig.port.target != (0, 0)) == ran_on
    assert len(agrees(reports, (0, 1) if ran_on else ())) == ran_on
    moving = [r.sample.t for r in reports if max(r.measured_cpf) > 1]
    assert not ran_on or 0.45 < moving[-1] - t_target < 0.5 + 2 * CYCLE
    assert reports[-1].measured_cpf == (0.0, 0.0) and reports[-1].uncommanded == (False, False)
    only_uncommanded(reports)


@pytest.mark.parametrize("stop", ["whole", "refused", "4 bytes"])
@pytest.mark.parametrize("fault", STATE)
def test_a_short_coast_is_no_fault(fault, stop):
    """Eight cycles above the limit and then slower."""
    rig, _ = terminal(fault, stop)
    reports = [r for v in (50, 40, 32, 25, 20, 14, 9, 5, 4, 2, 1) for r in turn(rig, v, v, 1)] + turn(rig, 0, 0, 30)
    assert raised(reports) == [] and due(reports, 0) == []
    only_uncommanded(reports)


# ------------------------------------------------------------------------------------ what is said about it
@pytest.mark.parametrize("fault, stop, target", [
    ("comm", "refused", "target of the controller not known"), ("comm", "4 bytes", "target of the controller not known"),
    ("comm", "whole", "target [0, 0], not confirmed"), ("comm", "reply lost", "target [0, 0], not confirmed"), ("comm", "lost on the way", "target [0, 0], not confirmed"),
    ("reset", "refused", "target of the controller not known"), ("reset", "4 bytes", "target [0, 0]"), ("reset", "whole", "target [0, 0]")])
def test_the_reason_states_the_evidence_and_no_cause(fault, stop, target):
    """The first fault stays the first reason. The report of the zero does not change because wheels turn."""
    rig, report = terminal(fault, stop)
    reports = turn(rig, 10, 0, 12)
    said = [x for x in reports[-1].reasons if x.startswith(UNCMD)]
    assert len(said) == 1 and said[0].endswith(f"(left wheel at [9.9] counts/frame, motion authority withdrawn, {target})")
    assert all(x in said[0] for x in ("an earlier target that still runs, coasting and an outside force look alike", "cannot remove motor power",
                                      "physical intervention by the operator is required"))
    assert {r.reasons[0] for r in reports} == {report.reasons[0]} and not any(UNCMD in x for r in reports[:N] for x in r.reasons)
    # In FAULT_COMM earlier targets are still open, so that the `OK` of the zero is not certainly its own.
    want = core.ZERO_NOT_ISSUED if stop in UNKNOWN else core.ZERO_ACKNOWLEDGED if (fault, stop) == ("reset", "whole") else core.ZERO_ISSUED
    assert {r.zero_command for r in reports} == {want} == {report.zero_command}
    assert {r.zero_unconfirmed for r in reports} == {want != core.ZERO_ACKNOWLEDGED}
    assert reports[-1].target is None and not reports[-1].command_sent                             # no default to be taken for the target
    stand = turn(rig, 0, 0, 3)[-1]
    assert not any(UNCMD in x for x in stand.reasons) and stand.events[UNCMD] == 1                 # the count keeps the event


# ------------------------------------------------------------------------------------- ordinary inhibition
def refuse_zeros(rig, n):
    left = [n]

    def hit(line):
        left[0] -= is_zero(line) and left[0] >= 0
        return is_zero(line) and left[0] >= 0
    rig.port.rules = [(hit, ("short", 0)) for _ in range(n)]


@pytest.mark.parametrize("how", ["revoked", "expired"])
def test_motion_under_the_authority_is_not_charged_to_the_stop(how):
    """Two seconds at the commanded speed, then the end of the authority. The interval that contains it counts for neither."""
    rig = driven()
    act = (lambda: rig.cycle()) if how == "expired" else (lambda: (rig.sup.standby(), rig.cycle())[1])
    before = turn(rig, 61, 61, 60)
    assert raised(before) == [] and before[-1].state == core.ACTIVE
    reports = turn(rig, 61, 61, 30, act)
    out = next(i for i, r in enumerate(reports) if r.state == core.INHIBITED)
    n, = agrees(reports, spans_the_withdrawal=out + 1)
    assert out + N <= n <= out + N + 1
    assert rig.port.sent(b"m")[-2:] == [ZERO, ZERO]                          # the stop and its one repetition, as before
    only_uncommanded(before + reports)


@pytest.mark.parametrize("refused", [0, 1, 3, 4])
def test_what_becomes_known_of_the_target_does_not_break_the_evidence(refused):
    """The host refuses the first zeros of a revocation: unknown target, then an acknowledged zero, in the middle of the movement."""
    rig = driven()
    refuse_zeros(rig, refused)
    reports = turn(rig, 10, 10, 20, lambda: (rig.sup.standby(), rig.cycle())[1])
    assert reports[0].state == core.INHIBITED and {r.state for r in reports} == {core.INHIBITED}
    assert reports[-1].zero_command == core.ZERO_ACKNOWLEDGED and reports[refused].command_acknowledged
    assert agrees(reports)[0] in (N, N + 1)


def test_evidence_goes_on_from_inhibited_into_a_communication_fault():
    """Five refused zeros in a row are FAULT_COMM; its own is refused as well. The authority was gone before and stays gone."""
    rig = driven()
    refuse_zeros(rig, 6)
    reports = turn(rig, 10, 10, 30, lambda: (rig.sup.standby(), rig.cycle())[1])
    n = next(i for i, r in enumerate(reports) if r.state == core.FAULT_COMM)
    assert 3 <= n <= 5 and reports[-1].zero_command == core.ZERO_NOT_ISSUED and rig.port.target != (0, 0)
    assert agrees(reports)[0] in (N, N + 1)


def test_a_new_authorization_ends_the_evidence_and_authorized_motion_is_none():
    """Standstill to motion and back, several times: grants, revocations, holds. The wheels follow the controller ideally."""
    rig = driven()
    for k in range(6):
        reports = [(rig.sup.standby(), rig.cycle())[1] for _ in range(4 + k)] + [rig.drive(0.2 if k % 2 else 0.05) for _ in range(40)]
        assert reports[-1].state == core.ACTIVE and not any(reports[-1].events.values()), (k, reports[-1].events)
    reports = [rig.drive(0.0) for _ in range(40)]                            # a hold: target zero under an authorization
    assert reports[-1].state == core.ACTIVE and not any(reports[-1].events.values())
    reports = turn(rig, 5, 5, 30, lambda: rig.drive(0.0))
    n, = [i for i, _ in raised(reports)]
    assert reports[n - 1].state == core.ACTIVE and reports[n].state == core.INHIBITED
    assert "motion authority held, target [0, 0]" in " ".join(reports[n].reasons)


def test_no_motion_is_admitted_while_the_wheels_turn_without_authority():
    """New leases and commands all the time. The driver refuses them until the wheels have been measured to stand and the authority was withdrawn
    once more (`gate.interrupt`)."""
    rig = driven()
    turn(rig, 10, 10, 15, lambda: (rig.sup.standby(), rig.cycle())[1])
    n = len(rig.port.lines)
    reports = turn(rig, 10, 10, 60)
    assert all(r.uncommanded == (True, True) and not r.decision.permitted and r.state == core.INHIBITED for r in reports)
    assert {line for _, line in rig.port.lines[n:]} <= {ZERO, b"e"} and reports[-1].events[UNCMD] == 2
    stand = turn(rig, 0, 0, 10)
    assert stand[-1].uncommanded == (False, False) and {r.state for r in reports} == {core.INHIBITED}


# --------------------------------------------------------------------- gaps, discontinuities, no measurement
@pytest.mark.parametrize("gap, breaks", [(1, False), (2, True)])
@pytest.mark.parametrize("stop", ["whole", "refused"])
@pytest.mark.parametrize("fault", STATE)
def test_one_poll_the_host_refused_is_part_of_the_evidence_and_a_longer_gap_is_not(fault, stop, gap, breaks):
    rig, _ = terminal(fault, stop)
    start = turn(rig, 10, 10, 4)
    rig.port.rules = [(is_e, ("short", 0))] * gap
    reports = start + turn(rig, 10, 10, 30)
    assert [i for i, r in enumerate(reports) if r.sample is None] == list(range(4, 4 + gap))
    n, = agrees(reports)
    assert n in ((4 + gap + N, 5 + gap + N) if breaks else (N, N + 1))
    assert max(r.sample.dt for r in reports if r.sample) > CYCLE * (gap + 0.8)


@pytest.mark.parametrize("stop", ["whole", "refused"])
@pytest.mark.parametrize("fault", STATE)
def test_a_rejected_sample_ends_the_evidence_so_far(fault, stop):
    rig, _ = terminal(fault, stop)
    reports = turn(rig, 10, 10, 6) + turn(rig, 5000, 10, 1)
    assert reports[-1].sample.kind == enc.REJECTED
    reports += turn(rig, 10, 10, 30)
    assert agrees(reports)[0] > 6 + N - 1


@pytest.mark.parametrize("fault", STATE)
def test_later_resets_break_the_evidence_and_erase_no_fault(fault):
    rig, _ = terminal(fault, "refused")
    turn(rig, 10, 10, 60)
    n = rig.driver.tracker.resets
    reports = turn(rig, 10, 10, 2)
    rig.port.restart()
    shown = turn(rig, 10, 10, 1)[-1]
    assert shown.resets_detected == n + 1 and shown.measured_cpf is None and shown.uncommanded == (True, True)
    assert shown.events == reports[-1].events and shown.reasons[0] == reports[-1].reasons[0]
    turn(rig, 0, 0, 40)                                                      # they stood, and a movement is a new one
    rig.port.counts = [900.0, 900.0]
    turn(rig, 0, 0, 5)
    more = turn(rig, 10, 10, 4)
    rig.port.restart()
    again = turn(rig, 10, 10, 30)
    assert more[-1].events == shown.events or more[-1].events[UNCMD] >= shown.events[UNCMD]
    assert again[0].resets_detected == n + 2
    first = next(i for i, r in enumerate(again) if r.events[UNCMD] > more[-1].events[UNCMD])
    assert first == N                                                        # inhibited all along: the first interval after the reset counts


@pytest.mark.parametrize("how", ["fragment", "unknown length"])
def test_after_a_write_that_forbids_every_further_byte_nothing_is_measured_and_nothing_claimed(how):
    """OD-INC3B-01 comes first. The driver cannot poll: no fault is raised, and none is denied."""
    rig = driven()
    if how == "fragment":
        rig.port.rules = [(is_target, ("short", 4))]
        report = rig.drive(0.2)
    else:
        write = rig.port.write
        rig.port.write = lambda data, timeout: -1 if is_target(data.strip(b"\r")) else write(data, timeout)
        report = rig.drive(0.2)
    assert report.state == core.FAULT_COMM and "nothing more is sent" in report.reasons[0]
    n = len(rig.port.written)
    reports = turn(rig, 40, 40, 120)
    assert len(rig.port.written) == n and not shut_down(rig)
    assert all(r.measured_cpf is None and r.sample is None and not any(r.events.values()) and r.zero_unconfirmed for r in reports)
    assert reports[-1].t - reports[-1].last_accepted_sample > 3.9            # the age of the measurement says that there is none


@pytest.mark.parametrize("active", [False, True])
@pytest.mark.parametrize("fault", STATE)
def test_lost_encoder_feedback_is_neither_motion_nor_standstill(fault, active):
    rig, _ = terminal(fault, "refused")
    turn(rig, 10, 10, 20 if active else 5)
    rig.port.rules = [(is_e, "drop")]
    reports = turn(rig, 10, 10, 60)
    assert all(r.measured_cpf is None for r in reports) and reports[-1].uncommanded == (active, active)
    assert reports[-1].events[UNCMD] == 2 * active
    rig.port.rules = []                                                      # after a lost reply its order stays in doubt (INC3B-F01)
    assert all(r.measured_cpf is None and r.uncommanded == (active, active) for r in turn(rig, 0, 0, 30))


# --------------------------------------------------------------------------------- arbitrary movements
def test_arbitrary_movements_after_arbitrary_stops_agree_with_the_encoder_record():
    """Speeds, durations, refused polls and further resets at random: the events are those of the accepted samples, no more and no fewer."""
    seen = Counter()
    for seed in range(600):
        rng = random.Random(seed)
        fault, stop = rng.choice(list(STATE)), rng.choice(list(STOPS))
        rig, _ = terminal(fault, stop)
        n = len(rig.port.written)
        reports = []
        while len(reports) < (90 if seed % 2 else 25):
            v = [rng.choice((0, 0, 2, 3, 4, 10, 40, -3, -4, -10)) for _ in (0, 1)]
            rig.port.rules = [(is_e, ("short", 0))] * rng.choice((0, 0, 0, 1, 2))
            reports += turn(rig, *v, rng.randint(1, 16))
        want = Counter(due(reports, 0) + due(reports, 1))
        assert dict(raised(reports)) == dict(want), (seed, fault, stop, raised(reports), want)
        only_uncommanded(reports, STATE[fault])
        assert {data for _, data in rig.port.written[n:]} <= {b"\r", b"e\r"} and not shut_down(rig), seed
        seen["events"] += bool(want)
        seen["none"] += not want
        seen[fault, stop in UNKNOWN] += bool(want)
    assert min(seen.values()) >= 50, seen


def test_the_wire_does_not_depend_on_the_movement():
    """What is detected changes no byte: no further zero, poll or delimiter."""
    for fault in STATE:
        for stop in STOPS:
            wire = []
            for v in (0, 10):
                rig, _ = terminal(fault, stop)
                n = len(rig.port.written)
                turn(rig, v, v, 60)
                shut_down(rig)
                wire.append([data for _, data in rig.port.written[n:]])
            assert wire[0] == wire[1], (fault, stop)

