"""E1 tests of the V2 interface definitions (#94; V2-IF-003, V2-IF-005; SW §11.4, Appendix A).

Inspection checks run on the definition files; generation checks import, construct and serialize
the generated Python types. Run by `colcon test` (ament_add_pytest_test, CMakeLists.txt).
"""

from __future__ import annotations

import importlib
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / 'scripts'))
import interface_digest  # noqa: E402

REGISTER = yaml.safe_load((PKG / 'interface_register.yaml').read_text(encoding='utf-8'))
V2 = REGISTER['v2']
LEGACY = REGISTER['legacy']

# Types sketched in SW Appendix A (and the record envelope of IF-FILE-03).
APPENDIX_A = {
    'MotionCommand', 'MotionAuthorization', 'BaseStatus', 'BatteryRaw', 'SensorNanoStatus',
    'PowerStatus', 'SafetyStatus', 'RequestStop', 'ClearFault', 'RequestMotion', 'ReleaseMotion',
    'OpenSession', 'CloseSession', 'OperatorHeartbeat', 'NodeStatus', 'Readiness',
    'RuntimeIdentity', 'DogDetection', 'DogDetectionArray', 'ThermalCandidate',
    'ThermalCandidateArray', 'AcousticActivity', 'AcousticEvent', 'DogState', 'DogEvent',
    'ExecuteMission', 'MissionStatus', 'IngestRecords', 'StoreStatus', 'HostStatus',
    'Record envelope',
}
# Custom-type interfaces of the register (SW §11.4 Table 11-1); the others use standard types.
REGISTER_IDS = {
    'IF-ROS-01', 'IF-ROS-02', 'IF-ROS-28',     # OD-INC4-01 extensions
    'IF-ROS-03', 'IF-ROS-04', 'IF-ROS-05', 'IF-ROS-11', 'IF-ROS-12', 'IF-ROS-16', 'IF-ROS-17',
    'IF-ROS-18', 'IF-ROS-19', 'IF-ROS-20', 'IF-ROS-21', 'IF-ROS-22', 'IF-ROS-23', 'IF-ROS-25',
    'IF-ROS-26', 'IF-ROS-31', 'IF-ROS-32', 'IF-ROS-33', 'IF-ROS-34', 'IF-ROS-35', 'IF-ROS-36',
    'IF-ROS-37', 'IF-ROS-38', 'IF-ROS-39', 'IF-ROS-40', 'IF-ROS-41', 'IF-FILE-03',
}
NUMERIC = re.compile(r'^(u?int(8|16|32|64)|float(32|64)|byte|char)(\[\d*\])?$')
PRIMITIVE = re.compile(r'^(bool|string|u?int(8|16|32|64)|float(32|64)|byte|char)(\[\d*\])?$')
# A default-constructed message must not assert anything: the zero value of each enumeration is
# a non-asserting state (V2-IF-003, V2-DEP-005).
NON_ASSERTING = ('UNKNOWN', 'NONE', 'NOT_', 'NO_DATA', 'STARTING', 'CLOSED', 'UNAVAILABLE',
                 'UNATTRIBUTED', 'NOMINAL')


@dataclass
class Line:
    kind: str       # 'const' or 'field'
    type: str
    name: str
    value: str | None
    comment: str


def parse(rel: str) -> list[list[Line]]:
    """Definition file -> sections (split at ---) of constants and fields."""
    sections: list[list[Line]] = [[]]
    for raw in (PKG / rel).read_text(encoding='utf-8').splitlines():
        body, _, comment = raw.partition('#')
        body = body.strip()
        if not body:
            continue
        if body == '---':
            sections.append([])
            continue
        typ, rest = body.split(None, 1)
        if '=' in rest:
            name, value = (s.strip() for s in rest.split('=', 1))
            sections[-1].append(Line('const', typ, name, value, comment.strip()))
        else:
            parts = rest.split()
            sections[-1].append(Line('field', typ, parts[0], ' '.join(parts[1:]) or None,
                                     comment.strip()))
    return sections


def all_lines(rel: str) -> list[Line]:
    return [ln for sec in parse(rel) for ln in sec]


def type_name(rel: str) -> str:
    return Path(rel).stem


def definition_files() -> set[str]:
    return {str(p.relative_to(PKG)) for d in ('msg', 'srv', 'action') for p in (PKG / d).iterdir()}


# ---------------------------------------------------------------------------- register (inspection)
def test_every_definition_file_is_registered_exactly_once():
    assert not set(V2) & set(LEGACY)
    assert definition_files() == set(V2) | set(LEGACY)


def test_every_registered_file_is_generated():
    cmake = (PKG / 'CMakeLists.txt').read_text(encoding='utf-8')
    missing = [rel for rel in list(V2) + list(LEGACY) if f'"{rel}"' not in cmake]
    assert not missing


def test_appendix_a_and_register_are_covered():
    assert {e['appendix_a'] for e in V2.values() if 'appendix_a' in e} == APPENDIX_A
    assert {e['register'] for e in V2.values() if 'register' in e} == REGISTER_IDS


def test_every_v2_entry_is_a_register_type_or_a_used_supporting_type():
    v2_types = {type_name(r) for r in V2}
    for rel, entry in V2.items():
        assert ('register' in entry) != ('supporting' in entry), rel
        for user in entry.get('supporting', []):
            assert user in v2_types, f'{rel}: supporting type of unknown {user}'
            user_rel = next(r for r in V2 if type_name(r) == user)
            used = {ln.type.split('/')[-1].split('[')[0] for ln in all_lines(user_rel)}
            assert type_name(rel) in used, f'{rel} is not used by {user}'


def test_v2_names_do_not_collide_with_legacy_names():
    legacy = {type_name(r) for r in LEGACY}
    v2 = {type_name(r) for r in V2}
    assert not legacy & v2
    # The two collisions identified in review are resolved with a V2 suffix.
    assert {'DogStateV2', 'MissionStatusV2'} <= v2 and {'DogState', 'MissionStatus'} <= legacy


def test_v2_definitions_depend_on_no_legacy_type():
    legacy = {type_name(r) for r in LEGACY}
    for rel in V2:
        for ln in all_lines(rel):
            assert ln.type.split('/')[-1].split('[')[0] not in legacy, f'{rel}: {ln.name}'


# ----------------------------------------------------------------------------- version (V2-IF-005)
def test_interface_digest_matches_the_version_constant():
    declared = interface_digest.declared()
    digest = interface_digest.compute()
    assert declared['DEFINITIONS_SHA256'] == digest, (
        'V2 definitions changed: bump InterfaceVersion.VERSION, record the new digest in '
        f'InterfaceVersion.msg and interface_register.yaml version_history ({digest})')
    assert declared['VERSION'] == str(REGISTER['interface_version'])
    assert REGISTER['version_history'][REGISTER['interface_version']] == digest


def test_version_history_has_one_digest_per_version():
    digests = list(REGISTER['version_history'].values())
    assert len(digests) == len(set(digests))
    assert re.fullmatch(r'\d+\.\d+\.\d+', str(REGISTER['interface_version']))


def test_comment_only_edits_do_not_change_the_digest(tmp_path):
    import shutil
    for d in ('msg', 'srv', 'action'):
        shutil.copytree(PKG / d, tmp_path / d)
    shutil.copy(PKG / 'interface_register.yaml', tmp_path)
    base = interface_digest.compute(tmp_path)
    f = tmp_path / 'msg' / 'PowerStatus.msg'
    f.write_text('# extra comment\n' + f.read_text().replace('float64 filtered_voltage', 'float64   filtered_voltage'))
    assert interface_digest.compute(tmp_path) == base
    f.write_text(f.read_text().replace('float64   filtered_voltage', 'float32 filtered_voltage'))
    assert interface_digest.compute(tmp_path) != base


# ------------------------------------------------------------------- definition rules (inspection)
@pytest.mark.parametrize('rel', sorted(V2))
def test_numeric_fields_declare_units(rel):
    """Every numeric field states its unit, [enum], [count], [seq] or [1] (dimensionless)."""
    for ln in all_lines(rel):
        if ln.kind == 'field' and NUMERIC.match(ln.type):
            assert re.search(r'\[[^\]]+\]', ln.comment), f'{rel}: {ln.name} has no [unit]'


@pytest.mark.parametrize('rel', sorted(V2))
def test_fields_have_no_default_values(rel):
    """No field carries a default: a default would be an in-range value standing for 'unset'."""
    assert [ln.name for ln in all_lines(rel) if ln.kind == 'field' and ln.value] == []


@pytest.mark.parametrize('rel', sorted(V2))
def test_enumerations_are_named_unique_and_default_safe(rel):
    lines = all_lines(rel)
    consts = {ln.name: int(ln.value) for ln in lines if ln.kind == 'const' and ln.type.startswith('uint')}
    for ln in lines:
        m = re.match(r'\[enum\]\s+(\*|[A-Z][A-Z0-9_]*_\*)', ln.comment) if ln.kind == 'field' else None
        if not m:
            continue
        prefix = '' if m.group(1) == '*' else m.group(1)[:-1]
        group = {n: v for n, v in consts.items() if n.startswith(prefix)}
        assert group, f'{rel}: {ln.name} names no constants'
        assert len(set(group.values())) == len(group), f'{rel}: duplicate values in {prefix}*'
        zero = [n for n, v in group.items() if v == 0]
        assert len(zero) == 1, f'{rel}: {prefix}* needs exactly one zero value'
        assert len(group) == 1 or any(t in zero[0] for t in NON_ASSERTING), (
            f'{rel}: default {zero[0]} of {ln.name} asserts a state')


# --------------------------------------------------------------------------- generation (E1, Python)
def _generated(rel: str):
    kind = rel.split('/')[0]
    module = importlib.import_module(f'billiebot_interfaces.{kind}')
    return getattr(module, type_name(rel))


@pytest.mark.parametrize('rel', sorted(V2))
def test_v2_type_is_generated_and_default_constructible(rel):
    cls = _generated(rel)
    kind = rel.split('/')[0]
    names = {'msg': [], 'srv': ['Request', 'Response'], 'action': ['Goal', 'Result', 'Feedback']}[kind]
    parts = [getattr(cls, n) for n in names] or [cls]
    for part in parts:
        part()
    defined = [ln.name for sec in parse(rel) for ln in sec if ln.kind == 'field']
    present = {f for p in parts for f in p.get_fields_and_field_types()}
    assert set(defined) <= present


@pytest.mark.parametrize('rel', sorted(LEGACY))
def test_legacy_type_is_still_generated(rel):
    _generated(rel)


def test_interface_version_constant_is_available_at_runtime():
    from billiebot_interfaces.msg import InterfaceVersion
    assert InterfaceVersion.VERSION == str(REGISTER['interface_version'])
    assert InterfaceVersion.DEFINITIONS_SHA256 == interface_digest.compute()
    observed = InterfaceVersion(version=InterfaceVersion.VERSION,
                                definitions_sha256=InterfaceVersion.DEFINITIONS_SHA256)
    assert observed.version == InterfaceVersion.VERSION


def test_unavailable_values_travel_as_nan_not_zero():
    """NaN survives serialization; a default-constructed status asserts nothing (V2-IF-003)."""
    from rclpy.serialization import deserialize_message, serialize_message
    from billiebot_interfaces.msg import BaseStatus, DogDetection, IdentityElement, PowerStatus

    p = PowerStatus()
    assert (p.validity, p.policy_state, p.calibration_basis, p.calibrated) == (
        PowerStatus.VALIDITY_UNKNOWN, PowerStatus.POLICY_NO_DATA, PowerStatus.CALIBRATION_BASIS_NOMINAL, False)
    p.filtered_voltage = math.nan
    p.measurement_age = math.nan
    q = deserialize_message(serialize_message(p), PowerStatus)
    assert math.isnan(q.filtered_voltage) and math.isnan(q.measurement_age)

    b = BaseStatus()
    assert b.motor_power == BaseStatus.MOTOR_POWER_NOT_SENSED and not b.measured_valid
    b.measured_wheel_speed = [math.nan, math.nan]
    assert all(math.isnan(v) for v in deserialize_message(serialize_message(b), BaseStatus).measured_wheel_speed)

    d = DogDetection()
    assert d.position_validity == DogDetection.POSITION_NOT_COMPUTED
    d.position.x = d.position.y = d.position.z = math.nan
    r = deserialize_message(serialize_message(d), DogDetection)
    assert all(math.isnan(v) for v in (r.position.x, r.position.y, r.position.z))

    assert IdentityElement().status == IdentityElement.NOT_ESTABLISHED


def test_record_envelope_and_mission_outcomes_are_closed_sets():
    from billiebot_interfaces.msg import DataSource, MissionOutcome
    outcomes = {n for n in dir(MissionOutcome) if n.isupper() and isinstance(getattr(MissionOutcome, n), int)}
    assert outcomes == {'NONE', 'COMPLETED_PATROL', 'COMPLETED_FOUND', 'COMPLETED_NOT_FOUND',
                        'CANCELED_BY_OPERATOR', 'TIMEOUT', 'ABORTED_SAFETY', 'ABORTED_SYSTEM_FAILURE',
                        'ABORTED_NAVIGATION', 'REJECTED', 'ABORTED_RESTART'}
    sources = {n for n in dir(DataSource) if n.isupper() and isinstance(getattr(DataSource, n), int)}
    assert sources == {'UNKNOWN', 'PHYSICAL', 'SIMULATED', 'MOCK', 'REPLAY'}


def test_primitive_types_only_where_expected():
    """Sanity check of the parser: every V2 field type is a primitive or a known message type."""
    known = {type_name(r) for r in V2 if r.startswith('msg/')}
    external = {'std_msgs/Header', 'builtin_interfaces/Time', 'geometry_msgs/Point'}
    for rel in V2:
        for ln in all_lines(rel):
            base = ln.type.split('[')[0]
            assert PRIMITIVE.match(ln.type) or base in external or base.split('/')[-1] in known, (rel, ln.type)
