"""E1: what the RevB controller does at a start, with the production driver core in front of it (OD-INC4B-01; #71, #73).

The controller, wheels and line are the models of billiebot_sim. The numbers describe the model, not a motor. The firmware alone
still shows the defect (billiebot_sim/test/test_motor_nano_restart.py); the driver is what prevents it here."""

import pytest

from billiebot_base import motor_driver_core as core
from revb_rig import ModelRig

SLOW = 60                                                    # counts/s: 2 counts/frame, below what counts as uncommanded motion


def push(speed, seconds, wheel="both", at=6.0):
    return {"fault": "external_motion", "trigger": {"at_us": round(at * 1e6)}, "clear": {"duration_us": round(seconds * 1e6)},
            "params": {"wheel": wheel, "counts_per_s": speed}}


def start(rig, speed, cycles=12):
    """Drives from rest. Per PID frame from the first one under a target: (outputs, counts of that frame, input the PID took)."""
    n, t = len(rig.port.device.fw.frame_trace), rig.clock.t
    return frames(rig, rig.drive(*speed, cycles=cycles), n, t)


def frames(rig, report, n, t):
    trace = rig.port.device.fw.frame_trace
    first = next(i for i in range(n, len(trace)) if any(trace[i]["target"]))
    rows = [(b["output"], [y - x for x, y in zip(a["enc"], b["enc"])], b["prev_input"]) for a, b in zip(trace[first - 1:], trace[first:])]
    return report, rows, [x for _, x in rig.port.commands(t)]


def check(rows, wire, moved):
    """The first frame's speed is what the wheels did in this frame and the one before, not what they did since the stop."""
    for i in (0, 1):
        assert abs(rows[0][2][i]) <= moved[i] + 1, f"taken for speed: {rows[0][2]}, turned: {moved}; outputs {[r[0] for r in rows[:4]]}"
    assert wire[0] == (0, 0) and all(x != (0, 0) for x in wire[1:])


def at_rest(rig):
    """The largest count per frame of the last frames: 0 when the wheels stand."""
    t = rig.port.device.fw.frame_trace[-3:]
    return [2 * max(abs(b["enc"][i] - a["enc"][i]) for a, b in zip(t, t[1:])) for i in (0, 1)]


@pytest.mark.parametrize("speed", [(0.2, 0.0), (-0.2, 0.0), (0.0, 0.8), (0.1, 0.4)], ids=["ahead", "back", "pivot", "arc"])
@pytest.mark.parametrize("before", ["stop", "zero target", "pushed slowly", "pushed back slowly", "one wheel pushed"])
def test_a_start_after_the_wheels_turned_unregulated_is_like_the_first_one(before, speed):
    fresh = ModelRig()
    fresh.ready()
    fresh.sup.standby()
    _, reference, _ = start(fresh, speed)
    faults = {"pushed slowly": [push(SLOW, 5)], "pushed back slowly": [push(-SLOW, 5)], "one wheel pushed": [push(SLOW, 5, "left")]}
    rig = ModelRig(faults.get(before, ()))
    rig.ready()
    rig.sup.standby()
    if before in ("stop", "zero target"):
        rig.drive(0.2, cycles=30)
        if before == "stop":
            rig.sup.standby()
            rig.rest(1.0)
        else:
            rig.drive(0.0, cycles=30)
    else:
        rig.rest(9.0)
        assert max(map(abs, rig.port.device.encoder_counts)) >= 290                          # the reference is that old
    assert at_rest(rig) == [0, 0]
    report, rows, wire = start(rig, speed)
    check(rows, wire, (1, 1))
    assert report.state == core.ACTIVE and not any(report.events.values())
    for (out, counts, _), (out0, counts0, _) in zip(rows, reference):
        assert max(abs(a - b) for a, b in zip(out + counts, out0 + counts0)) <= 8, (rows, reference)
    for i, sign in enumerate((speed[0] - 0.155 * speed[1], speed[0] + 0.155 * speed[1])):       # never against the target
        assert all(out[i] * sign >= 0 and counts[i] * sign >= 0 for out, counts, _ in rows)


@pytest.mark.parametrize("phase", range(0, 33, 4))
@pytest.mark.parametrize("answer_ms", [0, 6, 12])
@pytest.mark.parametrize("coast", [0.07, 0.15, 0.4])
def test_a_start_while_the_wheels_still_coast(coast, answer_ms, phase):
    """Any phase of the PID frame and any reply delay the driver accepts. The controller may brake a wheel that turns faster than
    its target; what it takes for speed is what the wheel does now."""
    rig = ModelRig([{"fault": "late_reply", "trigger": {"at_us": 0}, "params": {"delay_ms": answer_ms}}] if answer_ms else ())
    rig.ready()
    rig.sup.standby()
    rig.drive(0.2, cycles=30)
    rig.sup.standby()
    rig.rest(coast)
    rig.clock.t += phase * 1e-3
    rig.sup.standby()
    moved = at_rest(rig)
    report, rows, wire = start(rig, (0.2, 0.0))
    check(rows, wire, moved)
    assert report.state == core.ACTIVE and report.measured_cpf[0] > 20


@pytest.mark.parametrize("speed", [(0.2, 0.0), (-0.2, 0.0), (0.0, 0.8)], ids=["ahead", "back", "pivot"])
@pytest.mark.parametrize("before", ["coasting", "at rest", "pushed slowly", "pushed back slowly"])
def test_a_zero_target_that_becomes_a_start_in_the_same_cycle(before, speed):
    """INC4B2-F01: the driver has held a zero target for a while; the command arrives after it has computed the zero of this cycle and
    directly before its last look at its authority. The first frame must not take what the wheels did since for speed."""
    faults = {"pushed slowly": [push(SLOW, 5, at=6.0)], "pushed back slowly": [push(-SLOW, 5, at=6.0)]}
    rig = ModelRig(faults.get(before, ()))
    rig.ready()
    rig.sup.standby()
    if before in ("coasting", "at rest"):
        rig.drive(0.2, cycles=30)
    rig.drive(0.0, cycles={"coasting": 3, "at rest": 30}.get(before, 9 * 30))
    assert rig.driver.state == core.ACTIVE and (before == "coasting" or at_rest(rig) == [0, 0])
    moved, n, t = at_rest(rig), len(rig.port.device.fw.frame_trace), rig.clock.t
    plan, evaluate, state = rig.driver._plan, rig.gate.evaluate, []

    def planned(d):
        out = plan(d)
        state.append(out[0].counts)
        return out

    def look(now):
        if len(state) == 1:
            rig.sup.command(*speed)
        return evaluate(now)
    rig.driver._plan, rig.gate.evaluate = planned, look
    rig.drive(0.0)
    del rig.driver._plan, rig.gate.evaluate
    assert state[0] == (0, 0)
    report, rows, wire = frames(rig, rig.drive(*speed, cycles=11), n, t)
    check(rows, wire, moved)
    assert report.state == core.ACTIVE and not any(report.events.values())


def test_a_fast_push_latches_and_moves_nothing_until_it_is_authorized_again():
    """2,400 counts/s for one second. The protection against uncommanded motion comes first; it is not switched off for the test.
    The restart is shown with a new authorization after the wheels stand."""
    rig = ModelRig([push(2400, 1)])
    rig.ready()
    rig.sup.standby()
    rig.rest(5.0)
    t = rig.clock.t
    report = rig.drive(0.2, cycles=10)
    assert report.events[core.FLT_UNCOMMANDED] == 2 and report.state == core.INHIBITED
    assert all(x == (0, 0) for _, x in rig.port.commands(t))
    rig.sup.standby()
    rig.rest(0.1)
    report, rows, wire = start(rig, (0.02, 0.0), cycles=30)
    check(rows, wire, (0, 0))
    out = [o[0] for o, _, _ in rows]
    assert report.state == core.ACTIVE and min(out) >= 0 and max(out) < 60 and max(c[0] for _, c, _ in rows) <= 8


def test_regulation_is_not_interrupted_while_the_wheels_are_driven():
    rig = ModelRig()
    rig.ready()
    rig.sup.standby()
    rig.drive(0.2, cycles=30)
    t = rig.clock.t
    for speed in ((0.2, 0.0), (0.1, 0.3), (0.0, 0.8), (-0.2, 0.0), (0.2, 0.0)):
        rig.drive(*speed, cycles=30)
    wire = [x for _, x in rig.port.commands(t)]
    starts = [i for i, x in enumerate(wire) if x == (0, 0)]
    assert len(wire) >= 150 and len(starts) <= 4 and wire[-1] == (61, 61)                   # zero only where a reversal passes it
