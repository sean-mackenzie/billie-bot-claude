"""Characterization of the committed RevB firmware: a target after a wheel was turned while the controller was stopped.

updatePID() returns before PrevEnc is taken while `moving` is 0 and the last PrevInput was 0, so the first PID frame after a new target
sees every count since the last reset as speed: full reverse for one frame, then full forward, far above the target for about
0.4 s. `m 0 0` immediately before the target resets the PID and removes the effect. Nothing here says how a real motor responds.
The firmware alone does this, whatever a driver in front of it prevents (OD-INC4B-01: the driver sends that zero).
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


def start_after(d, zero_first):
    """12 targets of 15 counts/frame, one per frame; (outputs, counts per frame) of the left wheel."""
    if zero_first:
        cmd(d, "m 0 0\r")
    counts, output = [d.encoder_counts[0]], []
    for _ in range(12):
        cmd(d, "m 15 15\r", 33)
        counts.append(d.encoder_counts[0])
        output.append(d.controller_output()[0])
    return output, [b - a for a, b in zip(counts, counts[1:])]


@pytest.mark.parametrize("zero_first", [False, True])
def test_an_ordinary_stop_is_enough(zero_first):
    """Driven, stopped with `m 0 0`, coasted to rest, nobody touched it: the counts of the coasting are the first frame's speed."""
    d = booted_motor()
    for _ in range(40):
        cmd(d, "m 61 61\r", 33)
    cmd(d, "m 0 0\r")
    stop = d.encoder_counts[0]
    d.advance(1_500_000)
    coasted, rest = d.encoder_counts[0] - stop, d.encoder_counts[0]
    d.advance(100_000)
    assert coasted > 40 and d.encoder_counts[0] == rest and d.controller_output() == [0, 0]
    output, frames = start_after(d, zero_first)
    assert (min(output) > 0 and min(frames) >= 0) if zero_first else (output[0] < 0 and min(frames) < 0)


@pytest.mark.parametrize("zero_first", [False, True])
@pytest.mark.parametrize("speed", [60, -60])
def test_a_slow_displacement_is_enough(speed, zero_first):
    """2 counts/frame for 5 s, below what any protection calls motion: some 300 counts."""
    d = booted_motor(faults=[{"fault": "external_motion", "trigger": {"at_us": 400_000}, "clear": {"duration_us": 5_000_000},
                              "params": {"wheel": "both", "counts_per_s": speed}}])
    cmd(d, "m 0 0\r", 200)
    d.advance_to(6_000_000)
    assert 280 <= abs(d.encoder_counts[0]) <= 320
    output, frames = start_after(d, zero_first)
    if zero_first:
        assert min(output) > 0 and max(output) < 80 and min(frames) >= 0
    elif speed > 0:
        assert output[0] < -100 and min(frames) < 0
    else:
        assert output[0] > 100 and max(frames) > 1.5 * 15
