"""E1: a reset of the simulated RevB controller in motion, with the production driver core in front of it (OD-INC4B4-01, INC4B4-F01; #71, #73).

The reset destroys the reply to an `e`; the target of that cycle reaches the restarted controller. How long the controller then runs it
is what is measured here, from the controller's own record. The wheels are a model, not a motor."""

import pytest

from billiebot_base import motor_driver_core as core
from revb_rig import ModelRig

ZERO = b"m 0 0\r"


def reset(request, boot_ms=5, at=30):
    return {"fault": "reset", "trigger": {"at_moving_frame": at}, "params": {"boot_silent_ms": boot_ms, "request": request}}


class Run:
    """Drives through the reset and 3 s on. All times are the simulator's, in ms after the reset."""

    def __init__(self, faults, phase=0, refuse=None, then=90, speed=0.1):
        self.rig = rig = ModelRig(faults)
        rig.ready()
        rig.clock.t += phase * 1e-3
        rig.sup.standby()
        self.writes = []
        write = rig.port.write

        def recorded(data, timeout):
            sent = refuse if refuse is not None and data == ZERO and rig.driver.state == core.FAULT_RESET else len(data)
            self.writes.append((rig.driver.state, data[:sent]))
            return write(data[:sent], timeout) if sent else 0
        rig.port.write = recorded
        self.reports = []
        while rig.port.device.resets < 2 or not self.reports[-1].resets_detected:
            self.reports.append(rig.drive(speed))
            assert len(self.reports) < 150, self.reports[-1]
        self.shown = self.reports[-1]
        self.reports += [rig.drive(speed) for _ in range(then)]
        log = rig.port.device.log
        self.t0 = log.of_kind("RESET")[-1].t_us
        ms = lambda e: (e.t_us - self.t0) / 1e3                                                    # noqa: E731
        sent = [(ms(e), e.detail["cmd"], (e.detail["arg1"], e.detail["arg2"])) for e in log.of_kind("COMMAND") if e.t_us > self.t0]
        self.motor = [(t, x) for t, c, x in sent if c == "m"]
        self.polls = [t for t, c, _ in sent if c == "e"]
        self.auto_stops = [(ms(e), e.detail["moving_before"]) for e in log.of_kind("AUTO_STOP") if e.t_us > self.t0]
        self.codes = {c for r in self.reports for c, n in r.events.items() if n}

    def counts_after(self, ms):
        """The largest count per PID frame later than this."""
        f = [x for x in self.rig.port.device.fw.frame_trace if x["t_us"] >= self.t0 + ms * 1e3]
        return max(abs(b["enc"][i] - a["enc"][i]) for a, b in zip(f, f[1:]) for i in (0, 1))


@pytest.mark.parametrize("phase", range(0, 33, 8))
def test_a_retained_target_ends_within_one_poll_and_not_with_the_auto_stop(phase):
    r = Run([reset("e")], phase)
    (t_target, target), *rest = r.motor
    assert target == (31, 31) and t_target < r.polls[0]                                 # the stimulus: it ran before the detection
    assert [x for _, x in rest] == [(0, 0)], r.motor                                    # exactly one zero, no other target
    assert 0 < rest[0][0] - r.polls[0] < 5 and rest[0][0] - t_target < 15
    assert r.shown.state == core.FAULT_RESET and r.shown.zero_command == core.ZERO_ACKNOWLEDGED
    assert [t for t, moving in r.auto_stops if moving] == [] and r.counts_after(600) == 0
    assert r.codes == set() and r.reports[-1].state == core.FAULT_RESET
    assert {data for state, data in r.writes if state == core.FAULT_RESET} == {ZERO, b"e\r"}


def test_without_the_zero_the_controller_runs_the_target_until_its_auto_stop():
    """Control: the write of the zero is refused. The independent auto-stop ends the target. That the wheels turned for half a second without any
    authority is reported (OD-INC4B6-01, Option B); that they stand afterwards is no fault."""
    r = Run([reset("e")], refuse=0)
    assert [x for _, x in r.motor] == [(31, 31)] and r.shown.zero_command == core.ZERO_NOT_ISSUED and r.shown.zero_unconfirmed
    (t, moving), *_ = [a for a in r.auto_stops if a[1]]
    assert 500 < t - r.motor[0][0] <= 503 and r.counts_after(200) > 20
    assert r.codes == {core.FLT_UNCOMMANDED} and detected(r) < t and r.reports[-1].uncommanded == (False, False)
    assert r.reports[-1].zero_unconfirmed and r.reports[-1].measured_cpf == (0.0, 0.0)


@pytest.mark.parametrize("k", range(1, 6))
def test_a_partly_written_zero_reaches_the_controller_once_at_most(k):
    r = Run([reset("e")], refuse=k)
    zeros = [x for _, x in r.motor[1:]]
    assert zeros == ([(0, 0)] if k > 1 else []) and r.reports[-1].zero_unconfirmed
    assert r.codes == (set() if k > 1 else {core.FLT_UNCOMMANDED})                      # after a letter the target runs on
    assert bool([a for a in r.auto_stops if a[1]]) == (k == 1)                          # a lone letter is no zero


def push(run, after_ms, duration_ms, counts_per_s=400):
    """By hand, from this long after the reset of a run with the same beginning."""
    return {"fault": "external_motion", "trigger": {"at_us": run.t0 + 1000 * after_ms}, "clear": {"duration_us": 1000 * duration_ms},
            "params": {"wheel": "both", "counts_per_s": counts_per_s}}


def detected(run):
    """ms after the reset at which FLT-BASE-UNCMD was first raised."""
    return next(((run.rig.port.us(t) - run.t0) / 1e3 for r in run.reports for t, what in r.log if what == f"detected {core.FLT_UNCOMMANDED}"), None)


@pytest.mark.parametrize("phase", range(0, 33, 8))
@pytest.mark.parametrize("k", range(2, 6))
def test_a_push_after_a_completed_part_is_detected_when_it_is_after_a_whole_zero(k, phase):
    """INC4B5-F01, with the poll at any phase of the PID frames: at most one cycle later, long before the push ends."""
    begin = Run([reset("e")], phase, refuse=k)
    parts = Run([reset("e"), push(begin, 250, 400)], phase, refuse=k)
    whole = Run([reset("e"), push(Run([reset("e")], phase), 250, 400)], phase)
    assert parts.codes == whole.codes == {core.FLT_UNCOMMANDED} and parts.motor == begin.motor
    assert abs(detected(parts) - detected(whole)) < 1000 / 30 + 5 and 500 < detected(parts) < 650


@pytest.mark.parametrize("k", range(2, 6))
def test_the_coast_after_a_completed_part_is_not_uncommanded_motion(k):
    """The wheels of the model run out for some 0.2 s after the zero, faster than 3 counts/frame at first: less than the 0.3 s of a fault."""
    r = Run([reset("e")], refuse=k)
    after = [x for x in r.reports[r.reports.index(r.shown) + 1:] if x.measured_cpf]
    fast = [x.sample.dt for x in after if max(map(abs, x.measured_cpf)) >= 3.0]
    assert 0.1 < sum(fast) < 0.3 and after[-1].measured_cpf == (0.0, 0.0) and r.codes == set()


@pytest.mark.parametrize("refuse, duration_ms", [(0, 400), (0, 800), (1, 400), (1, 800)])
def test_motion_is_reported_while_the_controller_can_still_run_the_target(refuse, duration_ms):
    """A zero that was refused, or a lone letter, ends nothing: the controller runs the target until its auto-stop 501 ms after it, and the wheels
    are pushed as well. Nobody has to tell these apart for the alarm: they turn without authority. It comes when the accepted samples hold 0.3 s of
    it and says that the target is not known. (The reset itself brakes the wheels of the model: one interval at 2.95 counts/frame, just below the
    limit, about 0.2 s after it, begins the evidence anew.) Before OD-INC4B6-01 (Option B) it came at 833 ms or, for 400 ms, never."""
    begin = Run([reset("e")], refuse=refuse)
    r = Run([reset("e"), push(begin, 250, duration_ms)], refuse=refuse)
    assert [a[0] for a in r.auto_stops if a[1]][0] == r.motor[0][0] + 501 and [x for _, x in r.motor] == [(31, 31)]
    assert r.codes == {core.FLT_UNCOMMANDED}
    total, end = 0.0, None
    for x in r.reports[r.reports.index(r.shown) + 2:]:                       # behind the interval in which the authority ended
        total = total + x.sample.dt if max(x.measured_cpf) >= 3 else 0.0
        end = x.sample.t if end is None and total >= 0.3 - 1e-9 else end
    assert 0 <= detected(r) - (r.rig.port.us(end) - r.t0) / 1e3 < 5 and detected(r) < r.motor[0][0] + 501
    assert next(x for x in r.reports if x.events[core.FLT_UNCOMMANDED]).reasons[1].endswith("target of the controller not known)")


def test_a_second_reset_that_empties_the_line_buffer_leaves_no_zero_to_complete():
    """The host accepted `m 0 `; the controller resets again before the CR and answers the empty line with "Invalid Command"."""
    begin = Run([reset("e")], refuse=4)
    again = {"fault": "reset", "trigger": {"at_us": begin.t0 + 1000 * round(begin.motor[1][0] - 8)}, "params": {"boot_silent_ms": 5}}
    r = Run([reset("e"), again], refuse=4, then=0)
    r.reports += [r.rig.drive(0.1) for _ in range(90)]
    log = r.rig.port.device.log
    assert r.rig.port.device.resets == 3 and [e.detail["text"].strip() for e in log.of_kind("REPLY")].count("Invalid Command") == 1
    assert not any("reset zero completed" in what for x in r.reports for _, what in x.log)
    assert not any(e.detail["cmd"] == "m" for e in log.of_kind("COMMAND") if e.t_us > log.of_kind("RESET")[-1].t_us)
    assert {c for x in r.reports for c, n in x.events.items() if n} == set() and r.reports[-1].state == core.FAULT_RESET


def test_an_executed_zero_without_its_reply_ends_the_target_all_the_same():
    r = Run([reset("e"), {"fault": "no_reply", "trigger": {"at_moving_frame": 30}, "params": {"request": "m 0 0"}}])
    assert [x for _, x in r.motor] == [(31, 31), (0, 0)] and not [a for a in r.auto_stops if a[1]]
    assert r.shown.zero_command == core.ZERO_ISSUED and r.reports[-1].zero_unconfirmed and r.codes == set()


@pytest.mark.parametrize("request_text", ["m 31 31"])
def test_a_reset_after_a_target_was_executed(request_text):
    r = Run([reset(request_text)])
    assert [x for _, x in r.motor] == [(0, 0)] and r.polls[0] < r.motor[0][0]
    assert r.shown.state == core.FAULT_RESET and r.shown.zero_command == core.ZERO_ACKNOWLEDGED and r.codes == set()


def test_a_normal_boot_is_a_communication_fault_first_and_gets_no_reset_zero():
    r = Run([reset("e", boot_ms=1000)])
    assert r.reports[-1].state == core.FAULT_COMM and r.motor == [] and r.reports[-1].resets_detected == 1 and r.codes == set()


def test_wheels_pushed_after_the_reset_are_reported_and_the_reset_stays_the_fault():
    r = Run([reset("e"), {"fault": "external_motion", "trigger": {"at_moving_frame": 31}, "params": {"wheel": "both", "counts_per_s": 300}}])
    assert r.codes == {core.FLT_UNCOMMANDED} and "FLT-BASE-RESTART" in r.reports[-1].reasons[0]
