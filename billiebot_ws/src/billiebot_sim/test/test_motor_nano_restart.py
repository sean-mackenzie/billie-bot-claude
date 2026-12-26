"""Characterization of the committed RevB firmware: a target after a wheel was turned while the controller was stopped.

updatePID() returns before PrevEnc is taken while `moving` is 0 and the last PrevInput was 0, so the first PID frame after a new target
sees every count since the last reset as speed: full reverse for one frame, then full forward, far above the target for about
0.4 s. `m 0 0` immediately before the target resets the PID and removes the effect. Nothing here says how a real motor responds.
"""

from __future__ import annotations

import pytest

from conftest import booted_motor, cmd


@pytest.mark.parametrize("zero_first", [False, True])
def test_the_first_target_after_a_wheel_was_turned_while_stopped(zero_first):
    d = booted_motor(faults=[{"fault": "external_motion", "trigger": {"at_us": 400_000}, "clear": {"duration_us": 1_000_000},
                              "params": {"wheel": "both", "counts_per_s": 2400}}])
    cmd(d, "m 0 0\r", 200)
    d.advance_to(2_400_000)                                                  # pushed for 1 s, at rest for 1 s
    assert d.controller_output() == [0, 0] and min(d.encoder_counts) > 2000
    if zero_first:
        cmd(d, "m 0 0\r")
    counts, output = [d.encoder_counts[0]], []
    for _ in range(40):
        cmd(d, "m 5 5\r", 33)
        counts.append(d.encoder_counts[0])
        output.append(d.controller_output()[0])
    frames = [b - a for a, b in zip(counts, counts[1:])]
    if zero_first:
        assert min(output) > 0 and max(output) < 60 and min(frames) == 0 and max(frames) <= 6
    else:
        assert output[:2] == [-255, 255] and min(frames[:2]) < 0 and max(frames) > 10 * 5
