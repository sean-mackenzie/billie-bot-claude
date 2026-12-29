"""E1: a finite movement soon after a terminal fault whose zero did not arrive, with the simulated RevB controller behind the production driver core
(OD-INC4B6-01 Option B, OD-INC4B6-02, INC4B6-F01; P-MOB-18, #73).

What turns the wheels is taken from the simulator: the targets it executed, its auto-stop and the push from outside, each with its time. What the
driver can know is taken from its own accepted samples. The wheels are a model, not a motor."""

import pytest

from billiebot_base import encoder as enc
from billiebot_base import motor_driver_core as core
from revb_rig import ModelRig

ZERO = b"m 0 0\r"
UNCMD = core.FLT_UNCOMMANDED
SMALL = 0.006                                                                # a target of 2 counts/frame, too small to move the wheels of the model


class Run:
    """Drives into the fault and `then` cycles on; the supervisor goes on asking for the same motion. Times in ms after the driver's fault."""

    def __init__(self, state, faults, accepted, speed, push=None, then=90):
        faults = list(faults)
        if push is not None:
            at, duration = push
            t0 = Run(state, faults, accepted, speed).t0                      # everything is repeatable up to the push
            faults.append({"fault": "external_motion", "trigger": {"at_us": t0 + 1000 * at}, "clear": {"duration_us": 1000 * duration},
                           "params": {"wheel": "both", "counts_per_s": 400}})
        self.rig = rig = ModelRig(faults)
        rig.ready()
        rig.sup.standby()
        write, self.writes = rig.port.write, []

        def recorded(data, timeout):
            sent = accepted if accepted is not None and data == ZERO and rig.driver.state in core.FAULTS else len(data)
            self.writes.append(data[:sent])
            return write(data[:sent], timeout) if sent else 0
        rig.port.write = recorded
        report = None
        for _ in range(200):
            report = rig.drive(speed)
            if report.state in core.FAULTS:
                break
        assert report.state == state, report
        n = len(self.writes)
        self.t0 = rig.port.us(next(t for t, what in report.log if what == core.STATE_NAMES[state]))
        self.reports = [report] + [rig.drive(speed) for _ in range(then)]
        self.later = self.writes[n:]
        log = rig.port.device.log
        ms = lambda e: (e.t_us - self.t0) / 1e3                                                    # noqa: E731
        self.targets = [(ms(e), (e.detail["arg1"], e.detail["arg2"])) for e in log.of_kind("COMMAND") if e.detail["cmd"] == "m"]
        self.auto_stop = next((ms(e) for e in log.of_kind("AUTO_STOP") if e.detail["moving_before"] and ms(e) > 0), None)
        self.push = [ms(e) for k in ("FAULT_ACTIVATED", "FAULT_CLEARED") for e in log.of_kind(k) if e.detail["fault"] == "external_motion"]
        self.found = [(rig.port.us(t) - self.t0) / 1e3 for r in self.reports for t, what in r.log if what == f"detected {UNCMD}"]
        self.codes = {c for c, k in self.reports[-1].events.items() if k}

    def qualifying(self, begin=0.0, end=float("inf")):
        """(begin, end) of the first 0.3 s of adjoining accepted intervals, all of them within the given time, with a wheel at 3 counts/frame."""
        total, since = 0.0, None
        for r in self.reports[1:]:
            s = r.sample
            t = None if s is None else (self.rig.port.us(s.t) - self.t0) / 1e3
            if s is None or s.kind != enc.ACCEPTED or s.dt > 0.08 or t - 1e3 * s.dt < begin or t > end or max(map(abs, r.measured_cpf)) < 3:
                total, since = 0.0, None
                continue
            since = t - 1e3 * s.dt if since is None else since
            total += s.dt
            if total >= 0.3 - 1e-9:
                return since, t
        return None


def lost_replies(target, at=30):
    return {"fault": "no_reply", "trigger": {"at_moving_frame": at}, "params": {"request": f"m {target} {target}"}}


def lost_target(at=30):
    """The controller resets when it has executed the target of the cycle: what the driver takes for running does not run."""
    return {"fault": "reset", "trigger": {"at_moving_frame": at}, "params": {"boot_silent_ms": 5, "request": "m 31 31"}}


@pytest.mark.parametrize("accepted", range(6))
def test_a_push_of_400_ms_soon_after_a_reset_whose_target_was_lost(accepted):
    """Nothing but the push turns the wheels once they have run out. The driver does not know that: with a zero that is not proven its target could
    run until 533 ms. The push lies between 250 and 650 ms and leaves no 0.3 s after that."""
    r = Run(core.FAULT_RESET, [lost_target()], accepted, 0.1, push=(250, 400))
    assert [x for t, x in r.targets if t > 0] == ([(0, 0)] if accepted > 1 else []) and r.auto_stop is None                     # no drive
    begin, end = r.push
    assert r.qualifying(end=begin) is None and r.qualifying(begin - 34, end + 34) is not None                                   # the push alone
    assert len(r.found) == 2 and 300 - 34 <= r.found[0] - begin <= 300 + 1000 / 30 + 5 and r.found[0] < end and r.codes == {UNCMD}
    assert set(r.later) <= {b"\r", b"e\r"}


@pytest.mark.parametrize("accepted", [None, *range(6)])
def test_a_push_of_400_ms_soon_after_a_communication_fault(accepted):
    """The replies to the targets are lost and the controller runs the last one until its auto-stop or the zero. It is too small to move the wheels:
    the push alone does."""
    r = Run(core.FAULT_COMM, [lost_replies(2)], accepted, SMALL, push=(250, 400))
    ran_on = accepted in (0, 1)
    assert [x for t, x in r.targets if t > 0] == ([] if ran_on else [(0, 0)]) and (r.auto_stop is not None) == ran_on
    assert not ran_on or r.push[0] < r.auto_stop < r.push[1]                 # the retained target ends within the push
    begin, end = r.push
    assert r.qualifying(end=begin) is None and r.qualifying(begin - 34, end + 34) is not None
    assert len(r.found) == 2 and 300 - 34 <= r.found[0] - begin <= 300 + 1000 / 30 + 5 and r.found[0] < end and r.codes == {UNCMD}
    assert set(r.later) <= {b"\r", b"e\r"} and r.reports[-1].state == core.FAULT_COMM and not r.reports[-1].resets_detected


@pytest.mark.parametrize("accepted", [0, 1])
def test_a_retained_target_and_a_later_push_are_two_events(accepted):
    """At 31 counts/frame the retained target is itself motion without authority. The wheels then stand, and the push is a movement of its own."""
    r = Run(core.FAULT_COMM, [lost_replies(31)], accepted, 0.1, push=(1200, 400))
    begin, end = r.push
    assert 300 < r.found[0] < r.auto_stop < 503 and len(r.found) == 4        # per wheel: one while the controller ran, one within the push
    assert r.qualifying(end=r.auto_stop + 5) is not None and r.qualifying(begin - 34, end + 34) is not None
    assert begin + 300 - 34 <= r.found[2] <= begin + 300 + 1000 / 30 + 5 and r.codes == {UNCMD}
    stand = [x for x in r.reports if (r.rig.port.us(x.t) - r.t0) / 1e3 < begin][-1]
    assert stand.measured_cpf == (0.0, 0.0) and stand.uncommanded == (False, False)


@pytest.mark.parametrize("accepted, faults, state", [(None, [lost_replies(31)], core.FAULT_COMM), (4, [lost_replies(31)], core.FAULT_COMM),
                                                     (None, [lost_target()], core.FAULT_RESET), (0, [lost_target()], core.FAULT_RESET)])
def test_wheels_that_run_out_are_no_fault(accepted, faults, state):
    """The coast of the model is above the limit for some 0.2 s, also when the driver does not know that nothing drives it."""
    r = Run(state, faults, accepted, 0.1)
    fast = sum(x.sample.dt for x in r.reports[1:] if x.measured_cpf and max(x.measured_cpf) >= 3)
    assert 0.05 < fast < 0.3 and r.qualifying() is None and r.found == [] and r.codes == set() and r.reports[-1].measured_cpf == (0.0, 0.0)
