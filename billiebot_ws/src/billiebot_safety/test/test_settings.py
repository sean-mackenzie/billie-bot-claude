"""E1: what the two nodes take from the resolved snapshot (V2-CFG-004, V2-SAF-016, -022; #88, #89).

Snapshots come from the production resolver and the synthetic, run-local inputs of billiebot_base's tests.
"""

import importlib.util
import json

import pytest

from billiebot_base import driver_config as dc
from billiebot_base.authorization import SOURCE_MANUAL, SOURCE_NAVIGATION, Envelope
from billiebot_common.config import resolver
from billiebot_safety import eligibility, settings
from world import SPACE, TIMING


def _load(name, rel):
    import os
    from pathlib import Path
    roots = [Path(os.environ["BILLIEBOT_CONFIG_ROOT"])] if os.environ.get("BILLIEBOT_CONFIG_ROOT") else []
    for root in roots + list(Path(__file__).resolve().parents):
        if (root / rel).is_file():
            spec = importlib.util.spec_from_file_location(name, root / rel)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise RuntimeError(rel)


syn = _load("billiebot_base_synthetic", "billiebot_ws/src/billiebot_base/test/synthetic.py")
GEOMETRY = syn.repo_root() / "billiebot_ws/src/billiebot_description/config/geometry.yaml"


def snapshot(tmp_path, name="run", root=None, **kw):
    opts = {"config_root": str(root or syn.repo_root()), "output_dir": str(tmp_path / name), "host_role": "development",
            **{k: "none" for k in ("accepted", "override", "site", "pqr", "firmware_identity")}, **{k: str(v) for k, v in kw.items()}}
    res, _ = resolver.run(opts, {})
    return json.loads(json.dumps(res.identity))


def test_the_repository_configuration_permits_nothing(tmp_path):
    snap = snapshot(tmp_path)
    for source in ("PHYSICAL", "MOCK"):
        c = settings.load(snap, source, GEOMETRY)
        assert all(c.eligibility.reasons[s] for s in (SOURCE_MANUAL, SOURCE_NAVIGATION)) and c.eligibility.limits is None
        assert set(c.power_calibration) == {"power.battery_divider_ratio", "power.adc_reference_voltage"}
    assert sum(g["satisfied"] for g in snap["status"]["calibration_gates"].values()) == 0


def test_values_are_the_designs(tmp_path):
    c = settings.load(snapshot(tmp_path), "MOCK", GEOMETRY)
    assert dict(c.timing) == TIMING and dict(c.space) == SPACE
    assert {i: e.limits() for i, e in c.envelopes.items()} == {1: (0.20, 0.8, 0.25, 0.5, 1.5), 2: (0.10, 0.5, 0.25, 0.5, 1.5), 3: (0.15, 0.6, 0.25, 0.5, 1.5)}
    xs, ys = zip(*c.footprint)
    assert len(c.footprint) == 10 and (min(xs), max(xs), min(ys), max(ys)) == (-0.04, 0.281, -0.168, 0.168)


def test_a_missing_owner_blocks_and_is_named(tmp_path):
    root = syn.config_root(tmp_path / "root", planned=False)
    with pytest.raises(settings.NotEstablished, match="safety.lease_validity"):
        settings.load(snapshot(tmp_path, root=root), "MOCK", GEOMETRY)


def test_another_geometry_file_is_refused(tmp_path):
    other = tmp_path / "geometry.yaml"
    other.write_text(GEOMETRY.read_text().replace("0.281", "0.181"))
    with pytest.raises(dc.ConfigurationInvalid, match="not the geometry"):
        settings.load(snapshot(tmp_path), "MOCK", other)


def test_qualified_limits_reduce_the_envelopes_and_v0_permits_no_mode(tmp_path):
    root, acc = syn.config_root(tmp_path / "root"), syn.accepted(tmp_path)
    motion = snapshot(tmp_path, "first", root, accepted=acc)["motion_relevant_sha256"]
    pqr = syn.direction_record(tmp_path, motion, acc, qualified_operating_envelope=syn.envelope(0.08, 0.7, 0.4, 2.0))
    c = settings.load(snapshot(tmp_path, "run", root, accepted=acc, pqr=pqr, firmware_identity=syn.firmware_record(tmp_path)), "MOCK", GEOMETRY)
    assert c.envelopes[1].limits() == (0.08, 0.7, 0.25, 0.4, 1.5) and c.envelopes[2].limits() == (0.08, 0.5, 0.25, 0.4, 1.5)
    assert all(c.eligibility.reasons.values())


@pytest.mark.parametrize("source, manual, mission, limits, expected", [
    ("PHYSICAL", True, True, True, {2: True, 1: True}), ("PHYSICAL", True, False, True, {2: True, 1: False}), ("PHYSICAL", True, True, False, {2: False, 1: False}),
    ("MOCK", True, True, True, {2: False, 1: False}), ("REPLAY", True, True, True, {2: False, 1: False})])
def test_eligibility_is_the_records_and_physical_only(source, manual, mission, limits, expected):
    q = {"manual_authorized": manual, "mission_authorized": mission, "record_status": "RECORD_VALID", "modes": {},
         "qualified_envelope": {"linear": 0.1, "angular": 0.5, "linear_acceleration": 0.5, "angular_acceleration": 1.5} if limits else None}
    e = eligibility.evaluate({"status": {"qualification": q}}, source)
    assert {s: not r for s, r in e.reasons.items()} == expected
    assert (e.limits is not None) == limits and (not limits or isinstance(e.limits, Envelope))
