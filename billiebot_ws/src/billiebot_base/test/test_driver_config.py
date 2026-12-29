"""E1: what the driver takes from the resolved configuration (SW §26.4, §13.10; V2-MOB-016; SVO-MOB-016 part, -019,
-SAF-013 part; OD-INC3-01, INC3-P03; #71, #72).

The snapshots are resolved by the production resolver from synthetic, run-local inputs (synthetic.py). One
working control; then one prerequisite removed or changed at a time.
"""

import copy
import json
import shutil

import pytest
import yaml

import synthetic as syn
from billiebot_base import authorization as az
from billiebot_base import driver_config as dc
from billiebot_common.config import identity, resolver

ENV = {"BILLIEBOT_NON_PHYSICAL": "1"}


class Snapshot:
    def __init__(self, tmp_path, name="run", root=None, acc=None, pqr=None, firmware=None, override=None):
        root = root or syn.config_root(tmp_path / "root")
        opts = {"config_root": str(root), "output_dir": str(tmp_path / name), "host_role": "development",
                "accepted": str(acc) if acc else "none", "override": str(override) if override else "none", "site": "none",
                "pqr": str(pqr) if pqr else "none", "firmware_identity": str(firmware) if firmware else "none"}
        self.res, self.dir = resolver.run(opts, {})
        self.configuration = self.res.identity["configuration_sha256"]
        self.motion = self.res.identity["motion_relevant_sha256"]
        self.snapshot = identity.snapshot_digest(self.res.identity)
        doc = yaml.safe_load((self.dir / "ros" / "motor_nano_driver.yaml").read_text())
        self.overlay = {k: v for k, v in doc["motor_nano_driver"]["ros__parameters"].items() if not k.startswith("configuration_")}

    def load(self, data_source="MOCK", env=ENV, **changes):
        args = {"effective_dir": str(self.dir), "configuration_identity": self.configuration, "snapshot_id": self.snapshot,
                "overlay": self.overlay, **changes}
        return dc.load_motor_configuration(data_source=data_source, env=env, **args)


@pytest.fixture
def qualified(tmp_path):
    """Builder of a direction-qualified synthetic snapshot; every part can be replaced."""
    def build(motor=(1, 1), encoder=(1, 1), pqr=None, firmware=None, name="run", mutate=None, override=None, signs=True, **root):
        r = syn.config_root(tmp_path / "root", **root) if not (tmp_path / "root").exists() else tmp_path / "root"
        acc = syn.accepted(tmp_path, motor, encoder, signs=signs, imu=not signs)
        first = Snapshot(tmp_path, "first", r, acc, override=override)
        record = syn.direction_record(tmp_path, first.motion, acc, **(pqr or {}))
        fw = syn.firmware_record(tmp_path, **(firmware or {}))
        if mutate:
            mutate(tmp_path, r, acc)
        return Snapshot(tmp_path, name, r, acc, record, fw, override)
    return build


@pytest.fixture(autouse=True)
def evidence(record_property, request):
    seen = []
    original = Snapshot.__init__

    def init(self, *a, **k):
        original(self, *a, **k)
        seen.append(self.configuration)
    Snapshot.__init__ = init
    yield
    Snapshot.__init__ = original
    record_property("configuration_identity", seen[-1] if seen else "NOT_APPLICABLE: no configuration was resolved")


# ------------------------------------------------------------------------------------- mapping
def test_the_parameter_mapping_is_the_registry_mapping():
    reg = yaml.safe_load((syn.repo_root() / syn.bc.REGISTRY).read_text())["parameters"]
    declared = {t["name"]: pid for pid, p in reg.items() for t in p.get("ros_parameters", []) if t["node"] == "motor_nano_driver"}
    assert declared == dc.MOTOR_PARAMETERS


def test_nominal_values_and_provenance(tmp_path):
    """The real repository configuration, without any optional input: valid, and inhibited with every reason."""
    s = Snapshot(tmp_path, root=syn.repo_root())
    c = s.load()
    assert (c.r, c.b, c.n, c.tf, c.auto_stop, c.min_effective) == (0.034, 0.31, 2000.0, 0.033, 0.5, 3.0)
    assert (c.motor_signs, c.encoder_signs) == ((1, 1), (1, 1))
    assert (c.freshness, c.lease_validity, c.wheel_max, c.step_factor) == (0.25, 0.30, 0.25, 2.0) and c.monitor == dc.MonitorLimits()
    assert {i: (e.linear, e.angular) for i, e in c.envelopes.items()} == {1: (0.20, 0.8), 2: (0.10, 0.5), 3: (0.15, 0.6)}
    assert set(c.layers.values()) == {"nominal"} and c.identity.firmware == ""
    text = "\n".join(c.motion_blocks)
    assert "not established in the configuration" not in text              # the limits exist; every permission is missing
    assert "no accepted motor and encoder signs" in text and "no valid physical qualification record" in text
    st = s.res.identity["status"]
    assert not st["qualification"]["manual_authorized"] and not any(g["satisfied"] for g in st["calibration_gates"].values())


# ------------------------------------------------------------------------------------- control
def test_positive_control_has_no_block_and_authorizes_no_mode(qualified):
    s = qualified()
    c = s.load()
    assert c.motion_blocks == ()
    q = s.res.identity["status"]["qualification"]
    assert q["record_status"] == "RECORD_VALID" and not q["manual_authorized"] and not q["mission_authorized"]
    assert q["authorized_activities"] == []
    assert c.identity.firmware == ""                        # MOCK: the record is an input, not the simulator's build
    assert c.freshness < c.lease_validity < c.auto_stop and set(c.envelopes) == {1, 2, 3}
    assert c.layers["drive.motor_signs"] == "accepted_calibration" and c.layers["drive.wheel_radius"] == "nominal"


@pytest.mark.parametrize("motor, encoder, sides", [((1, -1), (1, -1), ()), ((-1, -1), (-1, -1), ()), ((1, -1), (1, 1), ("right",)),
                                                   ((-1, 1), (1, -1), ("left", "right"))])
def test_inconsistent_sign_records_block(qualified, motor, encoder, sides):
    blocks = qualified(motor, encoder).load().motion_blocks
    assert len(blocks) == len(sides) and all(f"for the {s} wheel" in b for s, b in zip(sides, blocks))


def test_the_qualified_limits_are_never_exceeded(qualified):
    """The smaller of the configured and the qualified value, component by component; a wider record widens nothing."""
    c = qualified(pqr={"qualified_operating_envelope": syn.envelope(0.12, 5.0, 0.3, 9.0)}).load()
    assert c.motion_blocks == () and c.wheel_max == 0.25
    assert {i: e.limits() for i, e in c.envelopes.items()} == {
        1: (0.12, 0.8, 0.25, 0.3, 1.5), 2: (0.10, 0.5, 0.25, 0.3, 1.5), 3: (0.12, 0.6, 0.25, 0.3, 1.5)}


def test_a_record_without_an_envelope_blocks(qualified):
    c = qualified(pqr={"qualified_operating_envelope": {"speed": None, "acceleration": None}}).load()
    assert len(c.motion_blocks) == 1 and "qualified operating envelope" in c.motion_blocks[0]


# ------------------------------------------------------------------------------- one gate removed
def side(left=True, right=True, harness="test-harness", evidence="synthetic"):
    return {"left": syn.bc.wheel(left), "right": syn.bc.wheel(right), "harness_identity": harness, "evidence": evidence}


@pytest.mark.parametrize("change, expected", [
    (dict(pqr={"motor_direction_encoder_sign": side(right=False)}), "direction and encoder-sign"),
    (dict(pqr={"motor_direction_encoder_sign": side(left=False)}), "direction and encoder-sign"),
    (dict(pqr={"motor_direction_encoder_sign": {**side(), "left": syn.bc.wheel(feedback=False)}}), "internal negative feedback"),
    (dict(pqr={"motor_direction_encoder_sign": {**side(), "right": syn.bc.wheel(motor=-1, encoder=-1)}}), "wheel signs in effect"),
    (dict(pqr={"history": False}), "owner acceptance"),
    (dict(firmware={"hardware": None}), "harness and DD-01"),
    (dict(firmware={"hardware": {"harness_identity": "another", "dd01_identity": "test-dd01"}}), "harness and DD-01"),
    (dict(pqr={"motor_direction_encoder_sign": side(harness=None)}), "qualification record"),
    (dict(pqr={"motor_direction_encoder_sign": side(evidence=None)}), "qualification record"),
    (dict(pqr={"configuration_identity__motion_relevant_sha256": "0" * 64}), "configuration identity"),
    (dict(pqr={"calibration_status__accepted_calibration_sha256": "0" * 64}), "accepted-calibration record"),
    (dict(firmware={"motor_nano": None}), "firmware applicability"),
    (dict(firmware={"motor_nano": {"source_commit": "abc1234", "build": "another"}}), "firmware applicability"),
    (dict(signs=False), "no accepted motor and encoder signs")])
def test_each_missing_prerequisite_blocks(qualified, change, expected):
    blocks = qualified(**change).load().motion_blocks
    assert blocks and any(expected in b for b in blocks), blocks


@pytest.mark.parametrize("missing", ["pqr", "firmware"])
def test_absent_records_block(tmp_path, missing):
    root, acc = syn.config_root(tmp_path / "root"), syn.accepted(tmp_path)
    first = Snapshot(tmp_path, "first", root, acc)
    kw = {"pqr": syn.direction_record(tmp_path, first.motion, acc), "firmware": syn.firmware_record(tmp_path)}
    kw[missing] = None
    assert Snapshot(tmp_path, "run", root, acc, **kw).load().motion_blocks


def test_absent_safety_owners_block_and_are_named(tmp_path):
    root, acc = syn.config_root(tmp_path / "root", planned=False), syn.accepted(tmp_path)
    first = Snapshot(tmp_path, "first", root, acc)
    c = Snapshot(tmp_path, "run", root, acc, syn.direction_record(tmp_path, first.motion, acc), syn.firmware_record(tmp_path)).load()
    assert len(c.motion_blocks) == 1 and "motion.wheel_speed_limit" in c.motion_blocks[0] and c.envelopes == {}


# --------------------------------------------------------------------- invalid: never a port opened
def test_a_changed_snapshot_is_refused(tmp_path):
    s = Snapshot(tmp_path)
    s.load()
    f = s.dir / "identity.json"
    text = f.read_text()
    f.chmod(0o644)
    for old, new in (("0.034", "0.035"), ("NOT_ESTABLISHED", "ESTABLISHED"), ("{", "")):
        assert old in text
        f.write_text(text.replace(old, new, 1))
        with pytest.raises(dc.ConfigurationInvalid):
            s.load()
    f.write_text(text)
    s.load()


def test_a_changed_status_with_a_matching_configuration_is_refused(tmp_path):
    """Qualification and gates are outside the configuration identity; the snapshot identity covers them."""
    s = Snapshot(tmp_path)
    copy_dir = tmp_path / "status"
    shutil.copytree(s.dir, copy_dir)
    f = copy_dir / "identity.json"
    f.chmod(0o644)
    doc = json.loads(f.read_text())
    for g in doc["status"]["calibration_gates"].values():
        g["satisfied"] = True
    f.write_text(json.dumps(doc))
    with pytest.raises(dc.ConfigurationInvalid):
        s.load(effective_dir=str(copy_dir))


@pytest.mark.parametrize("change", [dict(configuration_identity="0" * 64), dict(snapshot_id="0" * 64), dict(configuration_identity=""),
                                    dict(snapshot_id=""), dict(effective_dir=""), dict(effective_dir="/nonexistent")])
def test_wrong_or_missing_launch_identities_are_refused(tmp_path, change):
    with pytest.raises(dc.ConfigurationInvalid):
        Snapshot(tmp_path).load(**change)


@pytest.mark.parametrize("name, value", [("wheel_radius", 0.035), ("wheel_separation", 0.298), ("encoder_counts_per_wheel_rev", 1970.0),
                                         ("motor_signs", [1, -1]), ("motor_signs", [1]), ("encoder_signs", [1, 0]), ("motor_signs", [1.0, 1.0]),
                                         ("wheel_radius", "0.034"), ("wheel_radius", float("nan")), ("wheel_radius", True), ("lease_validity", 0.45),
                                         ("mock", True), ("cmd_timeout_sec", 0.5)])
def test_a_mismatched_overlay_is_refused(tmp_path, name, value):
    s = Snapshot(tmp_path)
    overlay = {**copy.deepcopy(s.overlay), name: value}
    with pytest.raises(dc.ConfigurationInvalid, match=name):
        s.load(overlay=overlay)


def test_a_missing_overlay_value_is_refused(tmp_path):
    s = Snapshot(tmp_path)
    for name in s.overlay:
        with pytest.raises(dc.ConfigurationInvalid, match=name):
            s.load(overlay={k: v for k, v in s.overlay.items() if k != name})


def test_an_overlay_value_without_an_owner_is_refused(tmp_path):
    s = Snapshot(tmp_path, root=syn.config_root(tmp_path / "root", planned=False))
    with pytest.raises(dc.ConfigurationInvalid, match="does not establish"):
        s.load(overlay={**s.overlay, "lease_validity": 0.3})


@pytest.mark.parametrize("source, env", [("", ENV), ("mock", ENV), ("PHYSICAL", ENV), ("UNKNOWN", ENV)])
def test_data_source_is_explicit_and_consistent(tmp_path, source, env):
    with pytest.raises(dc.ConfigurationInvalid):
        Snapshot(tmp_path).load(data_source=source, env=env)


def test_a_mock_process_refuses_a_snapshot_with_physical_authorization(qualified):
    s = qualified(pqr={"authorized_commissioning_activities": [syn.bc.entry()]})
    with pytest.raises(dc.ConfigurationInvalid, match="physical operational authorization"):
        s.load()


# ------------------------------------------------------------------------- overrides and limits
def test_an_active_override_is_used_and_its_expiry_known(qualified, tmp_path):
    ovr = syn.override(tmp_path, hours=2.0)
    c = qualified(override=ovr).load()
    assert c.r == 0.0345 and c.layers["drive.wheel_radius"] == "temporary_override" and c.override_expires is not None


def test_signs_cannot_be_overridden(tmp_path):
    for pid in ("drive.motor_signs", "drive.encoder_signs"):
        ovr = syn.override(tmp_path, 2.0, pid, [1, -1], "1")
        try:
            c = Snapshot(tmp_path, pid, override=ovr).load()
        except resolver.ResolutionError:
            continue
        assert c.motor_signs == c.encoder_signs == (1, 1)


def test_the_lease_never_raises_a_configured_limit(qualified):
    c = qualified().load()
    wide = az.Envelope(az.ENV_NEAR_DOG, 9.0, 9.0, 9.0, 9.0, 9.0)
    assert c.limits_for(wide) == c.envelopes[az.ENV_NEAR_DOG]
    assert not any(c.limits_for(az.Envelope(4, 1.0, 1.0, 1.0, 1.0, 1.0)).limits())


# ------------------------------------------------------------------------------ protected names
def test_frame_names_come_from_the_protected_file(tmp_path):
    f = syn.repo_root() / "billiebot_ws/src/billiebot_base/config/base_driver.yaml"
    assert dc.protected_frame_names(f) == {"odom_frame": "odom", "base_frame": "base_link", "left_joint_name": "left_wheel_joint",
                                           "right_joint_name": "right_wheel_joint"}
    doc = yaml.safe_load(f.read_text())
    assert len(doc["base_bridge"]["ros__parameters"]) == 6
    doc["base_bridge"]["ros__parameters"]["encoder_ticks_per_rev"] = 2000
    (tmp_path / "x.yaml").write_text(yaml.safe_dump(doc))
    with pytest.raises(dc.ConfigurationInvalid, match="retired"):
        dc.protected_frame_names(tmp_path / "x.yaml")
    with pytest.raises(dc.ConfigurationInvalid):
        dc.frame_names({"odom_frame": "odom", "base_frame": "", "left_joint_name": "a", "right_joint_name": "b"})
