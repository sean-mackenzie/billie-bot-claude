"""E1: package boundary (SVO-MOB-018, -SAF-005 part, V2-IF-004; INC3-P03, -P04): what the two drivers may
import, subscribe to, publish and write. Read from the source, so that a later change is noticed."""

import ast
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

import billiebot_base
import synthetic as syn

ROOT = syn.repo_root()
PKG = ROOT / "billiebot_ws/src/billiebot_base"
SOURCES = sorted((PKG / "billiebot_base").glob("*.py"))
NODES = ("motor_nano_driver", "sensor_nano_driver")


def tree(name):
    return ast.parse((PKG / "billiebot_base" / f"{name}.py").read_text())


def imports(t):
    out = set()
    for n in ast.walk(t):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            out.add("." * n.level + (n.module or ""))
    return out


def calls(t, method):
    return [n for n in ast.walk(t) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == method]


def strings(t):
    """String constants except docstrings."""
    doc = {id(n.body[0].value) for n in ast.walk(t) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef))
           and n.body and isinstance(n.body[0], ast.Expr)}
    return [n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)) and id(n) not in doc]


def test_the_retired_modules_are_gone():
    names = {p.stem for p in SOURCES}
    assert not names & {"base_bridge", "mock_scan"} and set(NODES) <= names
    assert sorted(p.name for p in (PKG / "launch").iterdir()) == [f"{n}.launch.py" for n in NODES]


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: p.stem)
def test_no_simulator_bench_or_serial_library_import(path):
    for name in imports(ast.parse(path.read_text())):
        assert not re.match(r"(billiebot_(sim|sensor_tests|tests)|serial\b)", name), name


def test_the_protocol_and_arithmetic_modules_are_free_of_ros():
    for name in ("diff_drive", "encoder", "motor_protocol", "authorization", "motor_driver_core", "sensor_protocol", "sensor_stream",
                 "serial_port", "driver_config"):
        assert not [i for i in imports(tree(name)) if re.match(r"(rclpy|launch|ament|.*_msgs|billiebot_interfaces)", i)], name


def test_declared_dependencies():
    deps = {e.text for e in ET.parse(PKG / "package.xml").getroot() if e.tag in ("depend", "exec_depend")}
    assert {"billiebot_common", "billiebot_interfaces", "rclpy"} <= deps
    assert not deps & {"billiebot_sim", "billiebot_sensor_tests", "billiebot_tests", "tf2_ros", "python3-serial"}


def test_the_only_subscriptions_are_the_command_and_the_lease():
    subs = [ast.unparse(c.args[1]) for c in calls(tree("motor_nano_driver"), "create_subscription")]
    assert sorted(subs) == ["COMMAND_TOPIC", "LEASE_TOPIC"] and calls(tree("sensor_nano_driver"), "create_subscription") == []
    for n in NODES:
        for method in ("create_service", "create_client", "sendTransform", "add_on_set_parameters_callback"):
            assert calls(tree(n), method) == []


def test_published_topics():
    from_node = {n: sorted(ast.literal_eval(c.args[1]) for c in calls(tree(n), "create_publisher")) for n in NODES}
    assert from_node == {"motor_nano_driver": ["/base/status", "/joint_states", "/odom"],
                         "sensor_nano_driver": ["/barometer/pressure", "/barometer/temperature", "/imu/data", "/imu/mag",
                                                "/sensor_nano/battery_raw", "/sensor_nano/status"]}


def test_no_forbidden_topic_name_appears_anywhere():
    for p in SOURCES:
        for s in strings(ast.parse(p.read_text())):
            s = s.decode("latin-1") if isinstance(s, bytes) else s
            assert not re.search(r"/(cmd_vel|e_stop|set_mode|battery_state|tf)\b", s), (p.name, s)


def test_motor_side_has_no_battery_path():
    """SVO-MOB-018: no battery publisher, message, conversion constant or ADC request in the motor modules."""
    for name in ("motor_nano_driver", "motor_driver_core", "motor_protocol", "driver_config", "authorization"):
        src = (PKG / "billiebot_base" / f"{name}.py").read_text()
        code = "\n".join(str(s) for s in strings(ast.parse(src))) + "\n".join(imports(ast.parse(src)))
        assert not re.search(r"battery|BatteryState|adc|divider", code, re.I), name


def test_no_message_type_of_the_retired_interfaces_is_used():
    for p in SOURCES:
        assert not re.search(r"\b(EStop|BatteryStatus)\b", p.read_text()), p.name


def test_launch_files_name_no_default_authority():
    src = (PKG / "billiebot_base/launch_support.py").read_text()
    assert 'default_value=""' in src and "PHYSICAL refused" in src
    for bad in ("/dev/", "ttyUSB", "ttyACM", "MOCK\""):
        assert bad not in src
    for p in SOURCES:
        assert "/dev/tty" not in p.read_text(), p.name


def test_protected_configuration_is_exact():
    assert yaml.safe_load((PKG / "config/base_driver.yaml").read_text()) == {"base_bridge": {"ros__parameters": {
        "wheel_radius": 0.034, "wheel_separation": 0.31, "odom_frame": "odom", "base_frame": "base_link",
        "left_joint_name": "left_wheel_joint", "right_joint_name": "right_wheel_joint"}}}


def test_qos_contracts():
    from rclpy.duration import Duration
    from rclpy.qos import DurabilityPolicy, HistoryPolicy, ReliabilityPolicy

    from billiebot_common import qos
    c, s = qos.q_cmd(30.0), qos.q_cmd(10.0)
    assert c.reliability == s.reliability == ReliabilityPolicy.RELIABLE and c.history == HistoryPolicy.KEEP_LAST and c.depth == 1
    assert c.deadline == Duration(nanoseconds=66666667) and s.deadline == Duration(nanoseconds=200000000)
    assert (qos.Q_STATE.reliability, qos.Q_STATE.depth) == (ReliabilityPolicy.RELIABLE, 10)
    assert (qos.Q_SENSOR.reliability, qos.Q_SENSOR.depth) == (ReliabilityPolicy.BEST_EFFORT, 5)
    assert (qos.Q_LATCHED.durability, qos.Q_LATCHED.depth) == (DurabilityPolicy.TRANSIENT_LOCAL, 1)
    assert qos.NOMINAL_RATE_HZ == {"/motion/cmd_manual": 10.0, "/motion/cmd_authorized": 30.0, "/safety/motion_authorization": 10.0,
                                   "/operator/heartbeat": 2.0}


def test_message_constants_equal_the_internal_ones():
    from billiebot_interfaces.msg import BaseStatus, MotionEnvelope, MotionSource, RoleVerification, SensorNanoStatus

    from billiebot_base import authorization as az
    from billiebot_base import motor_driver_core as core
    from billiebot_base import sensor_stream as st
    for name in core.STATE_NAMES:
        assert getattr(BaseStatus, f"STATE_{name}") == getattr(core, name)
    for name in ("CLOSED", "SETTLING", "VERIFYING", "STREAMING", "LOST", "FAULT_ROLE", "FAULT"):
        assert getattr(SensorNanoStatus, f"LINK_{name}") == getattr(st, name)
    assert (MotionSource.NONE, MotionSource.MANUAL, MotionSource.NAVIGATION) == (az.SOURCE_NONE, az.SOURCE_MANUAL, az.SOURCE_NAVIGATION)
    for mod in (core, st):
        for a, b in (("ROLE_NOT_ATTEMPTED", "NOT_ATTEMPTED"), ("ROLE_IN_PROGRESS", "IN_PROGRESS"), ("ROLE_VERIFIED", "VERIFIED"),
                     ("ROLE_FAILED", "FAILED")):
            assert getattr(mod, a) == getattr(RoleVerification, b)
    for name in ("NONE", "NORMAL", "NEAR_DOG", "MANUAL", "ZERO"):
        assert getattr(MotionEnvelope, f"ENVELOPE_{name}") == getattr(az, f"ENV_{name}")


def test_the_package_under_test_is_the_checkout_or_its_build():
    assert Path(billiebot_base.__file__).name == "__init__.py"
