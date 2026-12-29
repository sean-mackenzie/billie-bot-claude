"""Independent E1 check for BillieBot PR #121 at 43ddc8c (INC4B5-F01).

In an isolated, built and sourced checkout, put this file beside
billiebot_ws/src/billiebot_tests/test/test_reset_stop_with_firmware_model.py
and from the repository root run

python3 -m pytest -p no:anyio -q billiebot_ws/src/billiebot_tests/test/test_inc4b5_review.py

Uses the PR's production driver core, controlled clock and RevB model only.
Expected on the reviewed head: 6 pass, 4 fail. The four failures have a
completed partial zero AND a push. The full-write push control detects it.
No real hardware, physical limits or rig modifications are involved.
"""

import pytest

from billiebot_base import motor_driver_core as core
from test_reset_stop_with_firmware_model import Run, reset


@pytest.mark.parametrize("cut", [None, 2, 3, 4, 5])
@pytest.mark.parametrize("push", [False, True])
def test_motion_after_one_completed_reset_zero(cut, push):
    # Derive the reset time from the control so the trigger does not depend
    # on a hard-coded startup duration. Motion begins well after the zero.
    baseline = Run([reset("e")], refuse=cut)
    onset = baseline.t0 + 250_000
    duration = 400_000
    if push:
        force = {
            "fault": "external_motion",
            "trigger": {"at_us": onset},
            "params": {"wheel": "both", "counts_per_s": 400},
            "clear": {"duration_us": duration},
        }
        run = Run([reset("e"), force], refuse=cut)
    else:
        run = baseline
    assert run.t0 == baseline.t0
    assert run.shown.state == core.FAULT_RESET
    assert [target for _, target in run.motor] == [(31, 31), (0, 0)]
    assert run.motor[0][0] < run.polls[0] < run.motor[1][0] < 250
    assert not any(moving for _, moving in run.auto_stops)

    port = run.rig.port
    zero_us = run.t0 + round(1000 * run.motor[1][0])
    log = port.device.log
    zero, = [event for event in log.of_kind("COMMAND")
             if event.t_us == zero_us and event.detail["cmd"] == "m"]
    assert (zero.detail["arg1"], zero.detail["arg2"]) == (0, 0)
    replies = [event for event in log.of_kind("REPLY")
               if zero_us <= event.t_us < onset and event.detail["text"].strip() == "OK"]
    assert len(replies) == 1, replies
    reports = run.reports[run.reports.index(run.shown):]
    assert all(report.state == core.FAULT_RESET for report in reports)
    assert "FLT-BASE-RESTART" in reports[-1].reasons[0]
    assert core.FLT_NO_MOTION not in run.codes and core.FLT_TRACK not in run.codes
    if not push:
        assert core.FLT_UNCOMMANDED not in run.codes
        return

    # Verify a continuous, qualifying series of actual encoder measurements
    # entirely inside the push. Do not count the reset gap or residual coast.
    measured = [report for report in reports if report.sample is not None
                and onset <= port.us(report.sample.t) <= onset + duration]
    assert len(measured) >= 2
    for prev, curr in zip(measured, measured[1:]):
        assert 0 < curr.sample.t - prev.sample.t < 0.05
        assert curr.measured_cpf and all(abs(x) >= 3.0 for x in curr.measured_cpf)
    span = measured[-1].sample.t - measured[0].sample.t
    assert span >= 0.300
    # This tests eventual event production, even allowing the entire 3 s
    # observation. Exact onset-to-detection timing is a separate check.
    assert core.FLT_UNCOMMANDED in run.codes, (
        cut, run.motor, round(span, 4), reports[-1].events,
        [entry for report in reports for entry in report.log],
    )
