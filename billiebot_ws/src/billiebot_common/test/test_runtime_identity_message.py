"""E1 tests: IF-ROS-26 RuntimeIdentity message from the start-up artifact (serialization, enumerations).

No ROS graph: the message is built, serialized with the ROS 2 type support and deserialized. The
late-joiner and two-host behaviour on a real graph is tested in E2 (billiebot_tests/e2).
"""

from __future__ import annotations

import pytest
from rclpy.serialization import deserialize_message, serialize_message

from billiebot_interfaces.msg import DataSource, IdentityElement, InterfaceVersion, QualificationStatus, RuntimeIdentity

from billiebot_common.config import identity as cfg_identity
from billiebot_common.config import pqr
from billiebot_common.config.resolver import ResolverInputs, resolve_configuration, write_outputs
from billiebot_common.runtime_identity.collector import ELEMENTS, collect
from billiebot_common.runtime_identity.host_monitor import Q_LATCHED, TOPIC
from billiebot_common.runtime_identity.qos import IF_ROS_26_SUBSCRIBER
from billiebot_common.runtime_identity.message import qualification_message, to_message

from conftest import FIRMWARE_RUNNING, HARDWARE_RUNNING, NOW, pqr_doc, pqr_file, resolved

pytestmark = pytest.mark.usefixtures("configuration_evidence")  # conftest: the identity each test resolved


@pytest.fixture
def artifact(full_root, tmp_path, configuration_evidence):
    def make(data_source="MOCK", **kw):
        kw.setdefault("now", NOW)
        res = resolve_configuration(ResolverInputs(full_root, **kw))
        resolved(configuration_evidence, res.identity)
        eff = write_outputs(res, tmp_path / f"rt-{data_source}-{len(list(tmp_path.glob('rt-*')))}")
        return collect(eff, host="e1-host", data_source=data_source,
                       configuration_identity=res.identity["configuration_sha256"],
                       snapshot_identity=cfg_identity.snapshot_digest(res.identity), stamp=None, now=NOW, env={})
    return make


def test_round_trip_serialization(artifact):
    a = artifact()
    msg = to_message(a)
    back = deserialize_message(serialize_message(msg), RuntimeIdentity)
    assert back == msg
    assert back.host == "e1-host" and back.data_source.value == DataSource.MOCK
    assert back.interface_version.version == InterfaceVersion.VERSION
    assert back.interface_version.definitions_sha256 == InterfaceVersion.DEFINITIONS_SHA256
    assert back.header.stamp.sec == int(NOW.timestamp())
    for name in ELEMENTS:
        e = getattr(back, name)
        assert e.value == a["elements"][name]["value"] and e.detail == a["elements"][name]["detail"]
    assert back.motor_nano_firmware.status == IdentityElement.NOT_ESTABLISHED
    assert back.configuration_identity.status == IdentityElement.ESTABLISHED


def test_default_configuration_is_unqualified_in_the_message(artifact):
    q = to_message(artifact()).qualification
    assert q.record_status == QualificationStatus.RECORD_NOT_ESTABLISHED and not q.version_known
    assert q.firmware_match == q.configuration_match == QualificationStatus.MATCH_NOT_EVALUATED
    assert not q.manual_authorized and not q.mission_authorized and q.record_sha256 == ""
    assert q.reasons and "no physical qualification record" in q.reasons[0]


def test_valid_synthetic_record_maps_field_by_field(artifact, tmp_path):
    rec = pqr_file(tmp_path / "pqr.yaml", pqr_doc())
    a = artifact("PHYSICAL", pqr=rec, firmware_identity=FIRMWARE_RUNNING, hardware_identity=HARDWARE_RUNNING)
    q, src = to_message(a).qualification, a["qualification"]
    assert q.record_status == QualificationStatus.RECORD_VALID and q.version_known and q.record_version == 1
    assert q.record_sha256 == src["record_sha256"] and len(q.record_sha256) == 64
    assert q.firmware_match == QualificationStatus.MATCH_MATCHED
    assert q.configuration_match == QualificationStatus.MATCH_NOT_ESTABLISHED
    # the EVALUATED result, not the record's declared `authorized_modes.manual: true`
    assert src["declared_modes"]["manual"] is True and q.manual_authorized is False
    assert list(q.authorized_activities) == ["CB-2"] and list(q.reasons) == src["reasons"]
    # stage, scope, restrictions and what stands against each mode (4.0.0)
    assert (q.qualification_stage, q.mission_scope) == (QualificationStatus.STAGE_V1, QualificationStatus.MISSION_SCOPE_NOT_PERMITTED)
    assert q.supersession == QualificationStatus.SUPERSESSION_CONSISTENT and q.hardware_match == QualificationStatus.MATCH_MATCHED
    assert list(q.manual_unmet) == src["modes"]["manual"]["unmet"] and "stage_evidence" in q.manual_unmet and "qualification_stage" in q.mission_unmet
    assert list(q.restrictions) == src["restrictions"] and list(q.map_ids) == []


def test_invalid_record(artifact, tmp_path):
    rec = tmp_path / "pqr.yaml"
    rec.write_text("schema_version: 1\n")
    q = to_message(artifact(pqr=rec)).qualification
    assert q.record_status == QualificationStatus.RECORD_INVALID and len(q.record_sha256) == 64


@pytest.mark.parametrize("state, value", [(pqr.MATCH_NOT_EVALUATED, 0), (pqr.MATCH_MATCHED, 1),
                                          (pqr.MATCH_MISMATCHED, 2), (pqr.MATCH_NOT_ESTABLISHED, 3)])
def test_match_enumeration(state, value):
    q = pqr._status(pqr.RECORD_VALID, record_version=3, firmware_match=state, configuration_match=state)
    m = qualification_message(q)
    assert m.firmware_match == m.configuration_match == value


def test_unknown_states_are_refused_not_defaulted():
    with pytest.raises(KeyError):
        qualification_message(pqr._status("RECORD_PROBABLY_FINE"))


def test_latched_qos_and_topic():
    from rclpy.qos import DurabilityPolicy, HistoryPolicy, ReliabilityPolicy
    assert TOPIC == "/system/runtime_identity"
    assert (Q_LATCHED.reliability, Q_LATCHED.durability, Q_LATCHED.history, Q_LATCHED.depth) == (
        ReliabilityPolicy.RELIABLE, DurabilityPolicy.TRANSIENT_LOCAL, HistoryPolicy.KEEP_LAST, 1)
    # OD-INC2-01: subscribers keep every host's latched sample (keep last 10), otherwise as Q-LATCHED.
    s = IF_ROS_26_SUBSCRIBER
    assert (s.reliability, s.durability, s.history, s.depth) == (
        ReliabilityPolicy.RELIABLE, DurabilityPolicy.TRANSIENT_LOCAL, HistoryPolicy.KEEP_LAST, 10)
