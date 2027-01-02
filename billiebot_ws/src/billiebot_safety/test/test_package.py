"""E1: process and package separation (SVO-SAF-001; SW §9.3, §10.3), inspected in the source and the installation metadata."""

import ast
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
CODE = PKG / "billiebot_safety"


def imports(path):
    out = set()
    for n in ast.walk(ast.parse(path.read_text())):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            out |= {("." * n.level) + (n.module or ""), *((("." * n.level) + a.name) for a in n.names if n.level)}
    return out


def test_the_executables_do_not_load_each_other():
    setup = (PKG / "setup.py").read_text()
    assert re.findall(r'"(\w+) = billiebot_safety\.(\w+):main"', setup) == [("safety_supervisor", "supervisor_node"), ("motion_arbiter", "arbiter_node"),
                                                                                       ("battery_monitor", "battery_node"), ("shutdown_coordinator", "shutdown_node")]
    code = ("import sys, billiebot_safety.{0}; print(sorted(m for m in sys.modules if m.startswith('billiebot_') or m == 'rclpy'))")
    for module, others in (("arbiter_node", ("supervisor", "latches", "hold", "battery")), ("supervisor_node", ("arbiter", "battery")),
                           ("battery_node", ("supervisor", "arbiter", "latches", "eligibility")),
                           ("shutdown_node", ("supervisor", "arbiter", "latches", "battery"))):
        loaded = subprocess.run([sys.executable, "-c", code.format(module)], capture_output=True, text=True, check=True).stdout
        assert not any(f"billiebot_safety.{o}" in loaded for o in others), loaded


def test_decision_modules_use_no_ros():
    for name in ("supervisor_core", "arbiter_core", "hold", "evidence", "latches", "compatibility", "eligibility", "settings", "battery_core", "power_history", "power_record", "shutdown_core", "shutdown_record", "spaced"):
        assert not {i for i in imports(CODE / f"{name}.py") if i.split(".")[0] in ("rclpy", "tf2_ros", "billiebot_interfaces")}, name


def test_no_dependency_on_mission_navigation_or_legacy_packages():
    deps = set(re.findall(r"<(?:exec_)?depend>(\w+)<", (PKG / "package.xml").read_text()))
    assert {d for d in deps if d.startswith("billiebot_")} == {"billiebot_base", "billiebot_common", "billiebot_description", "billiebot_interfaces"}
    for f in CODE.glob("*.py"):
        text = f.read_text()
        assert "/cmd_vel" not in text and "nav2_" not in text and "billiebot_mission" not in text, f.name


def test_each_safety_topic_has_one_publishing_file():
    found = {}
    for f in CODE.glob("*.py"):
        for kind in re.findall(r"create_publisher\((?:msg\.)?(\w+)", f.read_text()):
            found.setdefault(kind, []).append(f.name)
    assert found == {"MotionCommand": ["arbiter_node.py"], "MotionAuthorization": ["supervisor_node.py"], "SafetyStatus": ["supervisor_node.py"],
                     "PowerStatus": ["battery_node.py"], "BatteryState": ["battery_node.py"], "ShutdownStatus": ["shutdown_node.py"]}


def test_the_battery_state_has_one_publisher_in_the_workspace():
    """V2-PWR-002 by inspection: no other package publishes /battery_state, under that name or as another BatteryState on it."""
    found = {f.name for f in PKG.parent.rglob("*.py") if not {"test", "e2", "e2_harness", "build", "install"} & set(f.parts)
             and re.search(r"create_publisher\(\s*(sensor_msgs\.msg\.)?BatteryState,\s*['\"]/battery_state", f.read_text())}
    assert found == {"battery_node.py"}
    assert not [f for f in PKG.parent.rglob("*.cpp") if re.search(r"create_publisher<[\w:]*BatteryState", f.read_text())]


@pytest.mark.parametrize("validity", [1, 2, 3, 4])
def test_a_pack_voltage_and_nothing_else_is_stated(validity):
    """V2-PWR-005: no cell voltage, no state of charge, no quantity that is not measured."""
    from types import SimpleNamespace

    from billiebot_safety import battery_core
    from billiebot_safety.battery_node import BatteryMonitor
    from builtin_interfaces.msg import Time
    sent = []
    volts = 11.5 if validity == battery_core.VALID else math.nan
    BatteryMonitor._publish_state(SimpleNamespace(state_publisher=SimpleNamespace(publish=sent.append)), SimpleNamespace(voltage=volts, validity=validity), Time(sec=7))
    m, = sent
    assert len(m.cell_voltage) == len(m.cell_temperature) == 0 and m.header.stamp.sec == 7
    assert all(math.isnan(x) for x in (m.percentage, m.current, m.charge, m.capacity, m.design_capacity, m.temperature))
    assert m.present is (validity == battery_core.VALID) and (abs(m.voltage - 11.5) < 1e-6 if m.present else math.isnan(m.voltage))


def test_there_is_no_switch_that_grants_eligibility():
    """The only parameters are identities, sources and directories; no environment variable is read except by verified_snapshot."""
    text = "".join(f.read_text() for f in CODE.glob("*.py"))
    assert set(re.findall(r'os\.environ(?:\.get\((\w+)\))?', text)) <= {"", "NON_PHYSICAL_ENV"}
    # node_common for all; battery_monitor takes its two conversion constants from the overlay and compares them with the snapshot
    assert text.count("declare_parameter") == 2
    assert "eligible" not in "".join((PKG / "launch" / n).read_text() for n in ("safety_supervisor.launch.py", "motion_arbiter.launch.py"))


def test_the_coordinator_has_no_effect_of_its_own():
    """It asks services. Nothing in the package can stop a host or a process."""
    for f in CODE.glob("*.py"):
        assert not imports(f) & {"subprocess", "dbus", "socket", "ctypes"} and not re.search(r"os\.(system|exec|kill|spawn|popen)|systemctl|poweroff", f.read_text()), f.name


def test_no_function_is_called_an_emergency_stop():
    assert not re.search(r"e-?stop|emergency", "".join(f.read_text() for f in CODE.glob("*.py")), re.I)


def test_no_node_method_hides_an_attribute_of_the_ros_node():
    """rclpy.Node keeps its state in instance attributes such as _services, _subscriptions and _context."""
    import rclpy.node
    kept = set(re.findall(r"self\.(_\w+)\s*(?::[^=\n]+)?=", Path(rclpy.node.__file__).read_text()))
    assert {"_services", "_subscriptions", "_context"} <= kept
    for name in ("supervisor_node", "arbiter_node", "battery_node", "shutdown_node"):
        for n in ast.walk(ast.parse((CODE / f"{name}.py").read_text())):
            if isinstance(n, ast.FunctionDef):
                assert n.name not in kept, (name, n.name)


def test_the_six_motion_status_items_and_no_power_feedback():
    """SVO-SAF-011: six separate fields; motor power has one value, not sensed."""
    from billiebot_interfaces.msg import BaseStatus, MotionChainStatus, SafetyStatus
    assert list(MotionChainStatus.get_fields_and_field_types()) == [
        "command_acceptance", "mission_authorization", "software_motion_authorization", "motor_power_availability",
        "execution_acknowledgement", "measured_motion"]
    for kind in (MotionChainStatus, BaseStatus):
        assert [n for n in dir(kind) if n.startswith("MOTOR_POWER_")] == ["MOTOR_POWER_NOT_SENSED"] and kind.MOTOR_POWER_NOT_SENSED == 0
    assert SafetyStatus.get_fields_and_field_types()["motion_status"] == "billiebot_interfaces/MotionChainStatus"
    source = (CODE / "supervisor_node.py").read_text()
    assert re.findall(r"motor_power_availability = (\S+)", source) == ["C.MOTOR_POWER_NOT_SENSED"]


def test_requested_and_offered_qos():
    """SW §11.3: the pairs this package takes part in connect, and a shorter requested deadline or a volatile offer does not. This is
    why /motion/cmd_nav is subscribed without a deadline: a standard Nav2 publisher offers none."""
    from rclpy.qos import QoSCompatibility, QoSProfile, qos_check_compatible

    from billiebot_common import qos as q
    error = QoSCompatibility.ERROR                  # rclpy answers WARNING, not OK, wherever liveliness is left at its default
    for rate in q.NOMINAL_RATE_HZ.values():
        assert qos_check_compatible(q.q_cmd(rate), q.q_cmd(rate))[0] != error
        assert qos_check_compatible(q.q_cmd(rate), q.q_cmd(rate * 1.5))[0] == error
        assert qos_check_compatible(QoSProfile(depth=1), q.q_cmd(rate))[0] == error
    assert qos_check_compatible(QoSProfile(depth=1), q.Q_CMD_UNTIMED)[0] != error
    for latched in (q.Q_LATCHED, q.Q_LATCHED_MANY):
        assert qos_check_compatible(q.Q_LATCHED, latched)[0] != error and qos_check_compatible(q.Q_STATE, latched)[0] == error
    assert qos_check_compatible(q.Q_SENSOR, q.Q_STATE)[0] == error
