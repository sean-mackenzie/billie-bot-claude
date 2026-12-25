"""E1: which request a Motor Nano reply may be credited to (INC3B-F01; SW §12.3, §13.4, §23.5; #71).

SVO-MOB-009, -011; SVO-SAF-005. RevB answers every `m` and `r` with the same `OK`, in order, late or not at all. Each
test compares what the driver reports with the device's own record of which request sent each reply
(`FakeMotorPort.answers`), which the driver cannot see.
"""

import random
from collections import Counter

import pytest

from billiebot_base import encoder as enc
from billiebot_base import motor_driver_core as core
from fakes import Rig

ZERO, TARGET, OK = b"m 0 0", b"m 31 31", b"OK\r\n"


def is_m(line):
    return line.startswith(b"m ")


def moving(rig, cycles=12):
    rig.active(0.1, cycles=cycles)
    assert rig.port.target == (31, 31)
    return rig


def check(rig, report):
    """Every positive statement of a report must be true in the device's record."""
    lines = [line for _, line in rig.port.lines]
    last_m = max((i for i, line in enumerate(lines) if is_m(line)), default=None)
    answered = {i: t for t, reply, i in rig.port.answers if reply.startswith(b"OK")}
    if report.command_acknowledged:
        assert last_m in answered, f"`{lines[last_m]!r}` acknowledged, but its reply never came"
    if report.last_ack is not None:
        sent_before = max(i for i, (t, line) in enumerate(rig.port.lines) if is_m(line) and t < report.last_ack)
        assert answered.get(sent_before) == report.last_ack, "last_ack is the time of another request's reply"
    if report.state in (core.INHIBITED, core.FAULT_COMM) and not report.zero_unconfirmed:
        last_move = max((i for i, line in enumerate(lines) if is_m(line) and line != ZERO), default=-1)
        assert any(i > last_move and lines[i] == ZERO for i in answered), "no zero after the last target was answered"
    if report.sample is not None and report.sample.kind == enc.ACCEPTED:
        last_e = max(i for i, line in enumerate(lines) if line == b"e")
        assert any(i == last_e for _, _, i in rig.port.answers), "an earlier encoder reading taken for the current one"
    return report


def stop(rig, cycles):
    """Authority ends; returns (reports, lines sent since, moment)."""
    n, t = len(rig.port.lines), rig.clock.t
    rig.sup.standby()
    return [check(rig, rig.cycle()) for _ in range(cycles)], rig.port.lines[n:], t


# ------------------------------------------------------------------------------- the reported case
def delayed(drive, delay_ms):
    rig = moving(Rig())
    rig.port.rules = [(lambda line: line == ZERO, "drop"), (lambda line: True, ("delay", delay_ms / 1000))]
    for _ in range(drive):
        check(rig, rig.drive(0.1))
    return rig


def test_the_reviewed_schedule():
    rig = delayed(3, 85)
    n, t = len(rig.port.answers), rig.clock.t
    reports, sent, t = stop(rig, 2)
    assert [(r.command_acknowledged, r.zero_unconfirmed) for r in reports] == [(False, True)] * 2
    stale = [i for _, reply, i in rig.port.answers[n:] if reply == OK]
    assert stale and all(rig.port.lines[i][1] == TARGET for i in stale)     # the stimulus: replies to targets, after the stop
    assert sent[0] == (t, ZERO) and rig.port.target == (0, 0)               # the zero did not wait for them


@pytest.mark.parametrize("drive", range(1, 8))
def test_no_late_reply_to_a_target_confirms_a_zero(drive):
    """Every delay from 1 to 400 ms, replies to zeros lost: never confirmed, always stopped, bounded, and terminal."""
    stale = 0
    for delay_ms in range(1, 401):
        rig = delayed(drive, delay_ms)
        before, n = rig.driver.state, len(rig.port.answers)
        reports, sent, t = stop(rig, 12)
        assert not any(r.command_acknowledged for r in reports) and all(r.zero_unconfirmed for r in reports), delay_ms
        assert reports[-1].state == core.FAULT_COMM and rig.port.target == (0, 0), delay_ms
        zeros = [line for _, line in sent if is_m(line)]
        assert set(zeros) <= {ZERO} and len(zeros) <= 6, delay_ms           # five and the fault's own attempt
        if before == core.ACTIVE:
            assert sent[0] == (t, ZERO), delay_ms
        stale += sum(reply == OK for _, reply, _ in rig.port.answers[n:])
    assert stale > 300


@pytest.mark.parametrize("lost", range(0, 4))
@pytest.mark.parametrize("late_ms", [25, 60, 85, 130, 237])
def test_a_zero_is_confirmed_once_its_own_reply_is_certain(lost, late_ms):
    """One late target reply and `lost` lost replies to zeros, then a timely link: confirmed before the failure limit."""
    rig = moving(Rig())
    rig.port.rules = [(lambda line, k=[0]: line == TARGET and (k.__setitem__(0, k[0] + 1) or k[0] == 1), ("delay", late_ms / 1000)),
                      (lambda line, k=[0]: line == ZERO and (k.__setitem__(0, k[0] + 1) or k[0] <= lost), "drop")]
    check(rig, rig.drive(0.1))
    reports, _, _ = stop(rig, 12)
    if lost + late_ms / 50 < 3:                                             # else five failures may come first, which is allowed
        assert reports[-1].state == core.INHIBITED
    assert reports[-1].zero_unconfirmed is (reports[-1].state == core.FAULT_COMM and not any(
        reply == OK and rig.port.lines[i][1] == ZERO for _, reply, i in rig.port.answers))


@pytest.mark.parametrize("delay_ms", range(21, 200, 6))
def test_the_reply_to_the_encoder_reset_confirms_no_zero(delay_ms):
    rig = Rig()
    rig.port.rules = [(lambda line: line == b"r", ("delay", delay_ms / 1000)), (lambda line: line == ZERO, "drop")]
    rig.until(core.INHIBITED)
    for _ in range(12):
        report = check(rig, rig.cycle())
        assert not report.command_acknowledged and report.zero_unconfirmed
    assert report.state == core.FAULT_COMM and any(rig.port.lines[i][1] == b"r" for _, _, i in rig.port.answers)


# -------------------------------------------------------------------- what a reply does establish
def test_control_a_clean_link_acknowledges_every_command_at_once():
    rig = Rig()
    rig.ready()
    rig.sup.standby()
    for _ in range(40):
        report = check(rig, rig.drive(0.1))
        assert report.command_acknowledged and report.last_ack == rig.port.answers[-1][0]
    reports, sent, t = stop(rig, 5)
    assert reports[0].command_acknowledged and not any(r.zero_unconfirmed for r in reports)
    assert [line for _, line in sent] == [ZERO] + [b"e"] * 5 and sent[0][0] == t
    assert report.counters == core.Counters() and rig.drive(0.1).state == core.ACTIVE


def test_an_executed_zero_is_known_before_a_certain_acknowledgement():
    """Two zeros, one reply, and a poll that was lost with it: some zero was executed, which one answered is open."""
    rig = moving(Rig())
    rig.port.rules = [(lambda line, k=[0]: k.__setitem__(0, k[0] + 1) or k[0] <= 2, "drop")]    # the zero and the poll after it
    reports, sent, _ = stop(rig, 2)
    assert [line for _, line in sent[:3]] == [ZERO, b"e", ZERO]
    assert (reports[0].command_acknowledged, reports[0].zero_unconfirmed) == (False, True)
    assert (reports[1].command_acknowledged, reports[1].zero_unconfirmed) == (False, False)
    assert reports[1].last_ack < rig.port.answers[-1][0]                    # nor is it the age of an acknowledgement


def test_a_late_reply_to_the_only_zero_confirms_it():
    rig = moving(Rig())
    rig.port.rules = [(lambda line: line == ZERO, ("delay", 0.022))]
    reports, sent, _ = stop(rig, 3)
    assert not reports[0].command_acknowledged and not reports[-1].zero_unconfirmed and reports[-1].state == core.INHIBITED


@pytest.mark.parametrize("first", range(1, 5))
@pytest.mark.parametrize("lost", range(1, 9))
@pytest.mark.parametrize("state", ["active", "inhibited"])
def test_a_burst_of_lost_replies_is_survived(state, first, lost):
    """`lost` consecutive replies from the `first` one on. The replies to later requests close the lost ones: after up to
    three, motion or polling continues. More may leave five unusable replies of one type in a row, which is the fault of
    SW §13.4. No reading or acknowledgement is credited to the wrong request in either case."""
    rig = moving(Rig()) if state == "active" else Rig()
    if state == "inhibited":
        rig.ready()
        rig.sup.standby()
    n = len(rig.port.lines)
    rig.port.rules = [(lambda line: n + first <= len(rig.port.lines) < n + first + lost, "drop")]
    seen = [check(rig, rig.drive(0.1) if state == "active" else rig.cycle()) for _ in range(15)]
    if lost > 3 and seen[-1].state == core.FAULT_COMM:
        assert "5 consecutive" in seen[-1].reasons[0] and rig.port.target == (0, 0)
        return
    assert {r.state for r in seen} == {core.ACTIVE if state == "active" else core.INHIBITED}
    assert seen[-1].sample.kind == enc.ACCEPTED and rig.driver._fail == {"COUNTS": 0, "OK": rig.driver._fail["OK"]}
    if state == "active":
        assert seen[-1].command_acknowledged and rig.port.target == (31, 31)


def test_a_lost_poll_in_inhibited_is_closed_by_one_zero():
    """SW §13.4 sends one `m 0 0` on entry, then none. A second is sent after a lost `e` reply only: no other allowed
    request can show that the reply will not come any more."""
    rig = Rig()
    rig.ready()
    n = len(rig.port.lines)
    rig.port.rules = [(lambda line, k=[0]: line == b"e" and (k.__setitem__(0, k[0] + 1) or k[0] == 1), "drop")]
    for _ in range(20):
        report = check(rig, rig.cycle())
        assert not report.zero_unconfirmed and report.state == core.INHIBITED
    assert [line for _, line in rig.port.lines[n:]] == [b"e", ZERO] + [b"e"] * 19


def test_no_poll_is_sent_while_an_earlier_one_may_be_answered():
    rig = moving(Rig())
    n = len(rig.port.lines)
    rig.port.rules = [(lambda line: len(rig.port.lines) <= n + 2, "drop")]  # `e` and `m`
    seen = [check(rig, rig.drive(0.1)) for _ in range(4)]
    assert [line for _, line in rig.port.lines[n:]] == [b"e", TARGET, TARGET, b"e", TARGET, b"e", TARGET]
    assert [r.sample.kind if r.sample else None for r in seen] == [None, None, enc.ACCEPTED, enc.ACCEPTED]
    assert [r.command_acknowledged for r in seen] == [False, False, True, True]


# ---------------------------------------------------------------------- replies that nothing asked for
@pytest.mark.parametrize("extra", [OK, OK * 3, b"1 2\r\n", b"Invalid Command\r\n", b"57600\r\n", b"OK"])
def test_an_unexpected_reply_confirms_no_zero(extra):
    """In the same burst as the reply to a target; the zero's own reply is lost."""
    rig = moving(Rig())
    rig.port.rules = [(lambda line: line == TARGET, ("extra", extra)), (lambda line: line == ZERO, "drop")]
    check(rig, rig.drive(0.1))
    for report in stop(rig, 12)[0]:
        assert not report.command_acknowledged and report.zero_unconfirmed
    assert report.state == core.FAULT_COMM


def test_a_second_answer_to_one_line_is_not_detectable():
    """LIMIT, not a wanted behaviour: RevB answers a line once. A device that answered twice, the second time only when a
    zero is already out, could not be told from one that acknowledges the zero."""
    rig = moving(Rig())
    rig.port.rules = [(lambda line: line == ZERO, "drop")]
    write = rig.port.write

    def write_then_duplicate(data, timeout):
        n = write(data, timeout)
        if data == ZERO + b"\r":
            rig.port.unsolicited = OK
        return n
    rig.port.write = write_then_duplicate
    rig.sup.standby()
    assert rig.cycle().command_acknowledged


# ---------------------------------------------------------------------------- fault and shutdown
def test_a_silent_device_in_the_fault_state_needs_bounded_memory():
    rig = moving(Rig())
    rig.port.rules = [(lambda line: True, "drop")]
    for _ in range(300):
        report = check(rig, rig.cycle())
    assert report.state == core.FAULT_COMM and report.zero_unconfirmed and len(rig.driver._unanswered) <= core.MAX_OPEN
    rig.port.rules = []
    for _ in range(100):                                                    # it answers again: nothing is claimed
        report = check(rig, rig.cycle())
        assert report.zero_unconfirmed and report.sample.kind in (enc.AMBIGUOUS, enc.RESET)
    assert rig.port.sent()[-100:] == [b"e"] * 100


@pytest.mark.parametrize("burst", [60, 61])
def test_more_open_polls_than_are_remembered_leave_the_doubt(burst):
    """100 polls without a reply; then the first 60 or 61 replies come at once and the others one by one, all of them
    old. The list holds fewer lines than that, and must not run empty and call them current."""
    rig = moving(Rig())
    rig.port.rules = [(lambda line: True, ("delay", 1000.0))]
    for _ in range(100):
        rig.cycle()
    now = rig.clock.t
    rig.port.pending = [(now if k < burst else now + 0.04 * (k - burst + 1), reply, i) for k, (_, reply, i) in enumerate(rig.port.pending)]
    n = len(rig.port.answers)
    for _ in range(60):
        report = check(rig, rig.cycle())
        assert report.zero_unconfirmed and (report.sample is None or report.sample.kind in (enc.AMBIGUOUS, enc.RESET))
    assert len(rig.port.answers) - n > 80 and len(rig.driver._unanswered) <= core.MAX_OPEN


@pytest.mark.parametrize("delay_ms", [0, 40, 85, 237])
def test_shutdown_in_doubt_still_ends_with_a_zero(delay_ms):
    rig = delayed(2, delay_ms)
    assert rig.driver.state == core.ACTIVE
    rig.driver.close()
    assert rig.port.sent()[-1] == ZERO and rig.port.target == (0, 0) and rig.port.closed


# --------------------------------------------------------------------------- arbitrary schedules
def test_random_reply_schedules_never_yield_a_false_statement():
    """Lost and late replies in any order over motion, stops and new authorizations. The counts at the end show that the
    schedules contained what they are meant to: stale replies behind a zero, confirmed and unconfirmed stops, faults."""
    seen = Counter()
    for seed in range(1500):
        rng = random.Random(seed)
        rig = moving(Rig(), cycles=8)
        loss, late, scale = rng.choice([0.0, 0.1, 0.4]), rng.choice([0.05, 0.3, 0.9]), rng.choice([0.03, 0.09, 0.3])
        draws = {}

        def draw(kind, rng=rng, draws=draws, rig=rig):
            i = len(rig.port.lines)
            if i not in draws:
                u = rng.random()
                draws[i] = "drop" if u < loss else "late" if u < loss + late else "timely"
            return draws[i] == kind
        rig.port.rules = [(lambda line: draw("drop"), "drop")] + [
            (lambda line, k=k: draw("late") and len(rig.port.lines) % 5 == k, ("delay", rng.uniform(0.0, scale))) for k in range(5)]
        for _ in range(rng.randint(2, 4)):
            for _ in range(rng.randint(1, 6)):
                seen["acknowledged targets"] += check(rig, rig.drive(0.1)).command_acknowledged
            n, a = len(rig.port.lines), len(rig.port.answers)
            was = rig.driver.state
            reports, sent, t = stop(rig, rng.randint(1, 8))
            assert all(line in (ZERO, b"e") for _, line in sent) and (was != core.ACTIVE or sent[0] == (t, ZERO)), seed
            seen["stale replies after a stop"] += sum(reply == OK and i < n for _, reply, i in rig.port.answers[a:])
            seen["confirmed" if not reports[-1].zero_unconfirmed else "unconfirmed"] += 1
        seen[core.STATE_NAMES[rig.driver.state]] += 1
    assert min(seen[k] for k in ("acknowledged targets", "stale replies after a stop", "confirmed", "unconfirmed",
                                 "INHIBITED", "FAULT_COMM")) > 100, seen
