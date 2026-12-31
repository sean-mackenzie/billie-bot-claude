"""E2: the short interval of INC5-F05 through the installed processes (INC-5B3; #90, #91).

`h2_*` failed with the installed code of 7bafce4. Every session, record, threshold and date is synthetic (e2_harness)."""

from __future__ import annotations

import json
import time

from billiebot_interfaces.msg import SafetyStatus
from billiebot_tests.e2_harness.chain import NAVIGATION, stamp_s
from billiebot_tests.e2_harness.drivers import HostFaults
from test_e2_inc5b2_review import INVALID, ROLE, revoked
from test_e2_inc5b_review import chain, ended, normal                           # noqa: F401  (fixture)

S = SafetyStatus


# --------------------------------------------------------------------------------- F05: within two evaluation periods
def test_h2_a_role_that_fails_within_two_periods_of_the_end_is_not_its_cause(chain, run_dir, evidence):          # noqa: F811
    """The battery reading becomes impossible under a mission: class B. The Sensor Nano driver then publishes its status, with records taken after the end, and 0.12 s after the end it finds
    a failed role, inside the 0.2 s in which 7bafce4 called every failure a cause. The role latches at once; the account of the mission stays. A trial in which the scheduling moved the
    failure out of that interval, or the record in front of the end, shows nothing: it is recorded as invalid and made again. The control with a device that was lost before the end is
    test_e2_battery_chain.py::test_a_lost_device_is_class_a_although_its_battery_goes_first."""
    host = HostFaults(run_dir, "sensor", watch_role=True)
    c = chain(battery_chain=True, env={"sensor_nano_driver": host.env},
              sensor_faults=[{"fault": "adc_out_of_range", "trigger": {"at_signal": n}, "clear": {"duration_us": 2_000_000}} for n in (1, 2, 3)])
    trials = []
    for _ in range(3):
        normal(c, after=time.time() - 0.5)
        c.drive(NAVIGATION)
        at = c.signal_sensor()
        s = ended(c, at)
        end = revoked(s)
        c.forbid(end + 0.30)
        host.role(end + 0.05, end + 0.12)
        e = s.stop_evidence
        first = (list(e.cause_codes), e.loss_class, e.required_outcome.value, e.cancellation_request)
        latched, _ = c.until(lambda s: ROLE in {f.code for f in s.latched_faults}, 3.0, "the latch of the failed role", after=at)
        statuses = [(stamp_s(m.header), m) for _, m in c.up.seen["/sensor_nano/status"] if stamp_s(m.header) > end]
        healthy = [(t, max(t - x.age for x in m.streams if x.age >= 0.0), m.status_sequence) for t, m in statuses
                   if m.role_verification.value == m.role_verification.VERIFIED and m.link_state == m.LINK_STREAMING]
        failed = next((t, m.status_sequence) for t, m in statuses if m.role_verification.value == m.role_verification.FAILED)
        between = [x for x in healthy if x[2] < failed[1] and x[1] > end]
        trials.append({"valid": bool(between) and latched - end <= 0.2, "end": end, "statuses_after_end_s": [(round(t - end, 4), round(d - end, 4), q) for t, d, q in healthy],
                       "failed_status_after_end_s": (round(failed[0] - end, 4), failed[1]), "latch_published_after_end_s": round(latched - end, 4), "first": first})
        if trials[-1]["valid"]:
            break
        c.running["sensor_nano_driver"].stop()
        c.start("sensor_nano_driver")
        normal(c, after=time.time() + 1.0)
        c.clear()
        c.new_mission()
        c.settle()
    evidence.set(trials=json.dumps(trials))
    assert trials[-1]["valid"], f"no valid trial: {trials}"
    time.sleep(1.5)
    after = [m.stop_evidence for q, m in c.up.seen["/safety/status"] if q >= latched]
    want = ([INVALID], S().stop_evidence.CLASS_B_CONDITION, e.required_outcome.ABORTED_SYSTEM_FAILURE)
    evidence.set(outcomes=json.dumps(sorted({x.required_outcome.value for x in after})), codes=json.dumps(sorted({",".join(x.cause_codes) for x in after})))
    assert first[:3] == want and first[3]
    assert {(tuple(x.cause_codes), x.loss_class, x.required_outcome.value, x.cancellation_request, stamp_s(type("H", (), {"stamp": x.revoked_at})) - end < 0.002) for x in after} \
        == {((INVALID,), *want[1:], first[3], True)}
    assert c.status().system_mode == S.MODE_FAULT_LATCHED and not c.request(NAVIGATION).accepted
    c.finish()
