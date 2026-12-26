"""E1: process and package separation (SVO-SAF-001; SW §9.3, §10.3), inspected in the source and the installation metadata."""

import ast
import re
import subprocess
import sys
from pathlib import Path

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


def test_two_executables_and_neither_loads_the_other():
    setup = (PKG / "setup.py").read_text()
    assert re.findall(r'"(\w+) = billiebot_safety\.(\w+):main"', setup) == [("safety_supervisor", "supervisor_node"), ("motion_arbiter", "arbiter_node")]
    code = ("import sys, billiebot_safety.{0}; print(sorted(m for m in sys.modules if m.startswith('billiebot_') or m == 'rclpy'))")
    for module, others in (("arbiter_node", ("supervisor", "latches", "hold")), ("supervisor_node", ("arbiter",))):
        loaded = subprocess.run([sys.executable, "-c", code.format(module)], capture_output=True, text=True, check=True).stdout
        assert not any(f"billiebot_safety.{o}" in loaded for o in others), loaded


def test_decision_modules_use_no_ros():
    for name in ("supervisor_core", "arbiter_core", "hold", "evidence", "latches", "compatibility", "eligibility", "settings"):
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
    assert found == {"MotionCommand": ["arbiter_node.py"], "MotionAuthorization": ["supervisor_node.py"], "SafetyStatus": ["supervisor_node.py"]}


def test_there_is_no_switch_that_grants_eligibility():
    """The only parameters are identities, sources and directories; no environment variable is read except by verified_snapshot."""
    text = "".join(f.read_text() for f in CODE.glob("*.py"))
    assert set(re.findall(r'os\.environ(?:\.get\((\w+)\))?', text)) <= {"", "NON_PHYSICAL_ENV"}
    assert text.count("declare_parameter") == 1
    assert "eligible" not in "".join((PKG / "launch" / n).read_text() for n in ("safety_supervisor.launch.py", "motion_arbiter.launch.py"))


def test_no_function_is_called_an_emergency_stop():
    assert not re.search(r"e-?stop|emergency", "".join(f.read_text() for f in CODE.glob("*.py")), re.I)


def test_no_node_method_hides_an_attribute_of_the_ros_node():
    """rclpy.Node keeps its state in instance attributes such as _services, _subscriptions and _context."""
    import rclpy.node
    kept = set(re.findall(r"self\.(_\w+)\s*(?::[^=\n]+)?=", Path(rclpy.node.__file__).read_text()))
    assert {"_services", "_subscriptions", "_context"} <= kept
    for name in ("supervisor_node", "arbiter_node"):
        for n in ast.walk(ast.parse((CODE / f"{name}.py").read_text())):
            if isinstance(n, ast.FunctionDef):
                assert n.name not in kept, (name, n.name)
