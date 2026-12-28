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
    """Control: the write of the zero is refused. The independent auto-stop ends the target, and standing wheels are no fault."""
    r = Run([reset("e")], refuse=0)
    assert [x for _, x in r.motor] == [(31, 31)] and r.shown.zero_command == core.ZERO_NOT_ISSUED and r.shown.zero_unconfirmed
    (t, moving), *_ = [a for a in r.auto_stops if a[1]]
    assert 500 < t - r.motor[0][0] <= 503 and r.counts_after(200) > 20
    assert r.codes == set() and r.reports[-1].zero_unconfirmed and r.reports[-1].measured_cpf == (0.0, 0.0)


@pytest.mark.parametrize("k", range(1, 6))
def test_a_partly_written_zero_reaches_the_controller_once_at_most(k):
    r = Run([reset("e")], refuse=k)
    zeros = [x for _, x in r.motor[1:]]
    assert zeros == ([(0, 0)] if k > 1 else []) and r.reports[-1].zero_unconfirmed and r.codes == set()
    assert bool([a for a in r.auto_stops if a[1]]) == (k == 1)                          # a lone letter is no zero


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
