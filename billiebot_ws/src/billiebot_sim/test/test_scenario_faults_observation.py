"""E1: scenarios, fault scheduling, reproducibility and the synthetic-observation boundary (SW §31.4)."""

from pathlib import Path

import pytest

from billiebot_sim.clock import SimClock
from billiebot_sim.events import EventLog
from billiebot_sim.faults import FaultError, FaultSchedule
from billiebot_sim.observation import ScriptedObservationSource
from billiebot_sim.scenario import Scenario, ScenarioError, nominal

SCENARIOS = sorted((Path(__file__).resolve().parents[1] / "scenarios").glob("*.yaml"))


def test_shipped_scenarios_load_and_are_synthetic():
    assert len(SCENARIOS) >= 4
    for p in SCENARIOS:
        sc = Scenario.load(p)
        ident = sc.identity()
        assert ident["synthetic"] is True and ident["data_source"] == "MOCK" and len(ident["scenario_sha256"]) == 64


def test_scenario_identity_is_canonical_and_sensitive():
    a = Scenario.from_dict({"scenario_id": "x", "device": "motor_nano", "synthetic": True, "seed": 1,
                            "faults": [{"fault": "no_reply", "trigger": {"at_command": 1}}]})
    b = Scenario.from_dict({"faults": [{"trigger": {"at_command": 1}, "fault": "no_reply"}], "seed": 1,
                            "synthetic": True, "device": "motor_nano", "scenario_id": "x"})
    c = Scenario.from_dict({**a.as_dict(), "seed": 2})
    assert a.sha256 == b.sha256 != c.sha256


@pytest.mark.parametrize("bad", [
    {"scenario_id": "x", "device": "motor_nano"},                                     # synthetic missing
    {"scenario_id": "x", "device": "motor_nano", "synthetic": False},
    {"scenario_id": "x", "device": "lidar", "synthetic": True},
    {"scenario_id": "a b", "device": "motor_nano", "synthetic": True},
    {"scenario_id": "x", "device": "motor_nano", "synthetic": True, "physical": True},  # unknown key
    {"scenario_id": "x", "device": "motor_nano", "synthetic": True, "config": {"port": "/dev/ttyUSB0"}},
    {"scenario_id": "x", "device": "sensor_nano", "synthetic": True, "faults": [{"fault": "no_reply",
                                                                                 "trigger": {"at_us": 0}}]},
    {"scenario_id": "x", "device": "motor_nano", "synthetic": True, "seed": "7"},
])
def test_invalid_scenarios_are_rejected(bad):
    with pytest.raises((ScenarioError, FaultError)):
        Scenario.from_dict(bad)


def _schedule(specs):
    clock = SimClock()
    log = EventLog("t", clock.now_us)
    allowed = {"f": {"p"}, "g": set()}
    return FaultSchedule(specs, allowed, log), clock, log


def test_triggers_and_clears():
    s, _, log = _schedule([
        {"fault": "f", "trigger": {"at_us": 1000}, "clear": {"duration_us": 500}},
        {"fault": "g", "trigger": {"at_frame": 3}, "clear": {"count": 2}},
    ])
    s.update(999, frames=0)
    assert s.active("f") is None
    s.update(1000, frames=0)
    assert s.active("f") is not None
    s.update(1500, frames=3)
    assert s.active("f") is None and s.active("g") is not None
    assert s.apply("g") and s.apply("g") and s.apply("g") is None
    kinds = [(e.kind, e.detail["fault"]) for e in log.events]
    assert kinds == [("FAULT_ACTIVATED", "f"), ("FAULT_CLEARED", "f"), ("FAULT_ACTIVATED", "g"),
                     ("FAULT_APPLIED", "g"), ("FAULT_APPLIED", "g"), ("FAULT_CLEARED", "g")]


@pytest.mark.parametrize("spec", [
    {"fault": "f"},                                                    # no trigger
    {"fault": "f", "trigger": {"at_us": 1, "at_frame": 2}},            # two triggers
    {"fault": "f", "trigger": {"at_minute": 1}},
    {"fault": "f", "trigger": {"at_us": -1}},
    {"fault": "f", "trigger": {"at_us": 0}, "clear": {"count": 0}},
    {"fault": "f", "trigger": {"at_us": 0}, "params": {"q": 1}},
    {"fault": "f", "trigger": {"at_us": 0}, "surprise": 1},
])
def test_invalid_fault_specs_are_rejected(spec):
    with pytest.raises(FaultError):
        _schedule([spec])


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.stem)
def test_a_scenario_replays_identically(path):
    def run():
        d = Scenario.load(path).build()
        for k in range(30):
            d.advance(100_000)
            d.write(b"e\r" if k % 2 else b"m 20 20\r")
        d.advance(8_000_000)
        return d.read(), [e.as_dict() for e in d.log.events]
    first, second = run(), run()
    assert first == second and first[1]


def test_scripted_observation_source_and_its_faults():
    items = [{"t_us": t, "kind": "detection", "payload": {"n": n}} for n, t in enumerate((100, 200, 300, 400))]
    src = ScriptedObservationSource(items, {"dropout": [1], "stale_us": 50, "clock_offset_us": 7,
                                            "out_of_order": [[2, 3]]})
    got = src.observations_until(1000)
    assert [o.payload["n"] for o in got] == [0, 3, 2]
    assert [o.stamp_us for o in got] == [57, 357, 257]
    assert {o.data_source for o in got} == {"MOCK"}
    assert src.observations_until(2000) == []
    with pytest.raises(ValueError):
        ScriptedObservationSource(items, {"teleport": 1})


def test_nominal_helper():
    assert nominal("sensor_nano").build().role == "sensor_nano"
