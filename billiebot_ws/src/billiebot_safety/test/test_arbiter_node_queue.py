"""E1: the arbiter's own reader keeps every navigation context until it is looked at (INC4B-F01; V2-SAF-003; #89).

The production node with rclpy, in a domain of its own on this host. Its decision core is replaced by a recorder: what it does with a
context is in test_arbiter_input_evidence.py."""

import time
from types import SimpleNamespace

import pytest

rclpy = pytest.importorskip("rclpy")

from billiebot_common.qos import Q_LATCHED                   # noqa: E402
from billiebot_interfaces.msg import NavigationCommandContext      # noqa: E402
from billiebot_safety import arbiter_node                    # noqa: E402


@pytest.fixture
def arbiter(monkeypatch):
    monkeypatch.setenv("ROS_LOCALHOST_ONLY", "1")
    rclpy.init(domain_id=57)
    node = arbiter_node.MotionArbiter()
    for t in node.timers:
        t.cancel()
    yield node
    node.destroy_node()
    rclpy.shutdown()


@pytest.mark.parametrize("names", [("A", "", "A"), ("A", "", "B"), ("A", "B", "A"), tuple("ABCDEFGH")], ids=lambda n: "-".join(x or "nameless" for x in n))
def test_contexts_that_arrive_together_are_all_looked_at_in_order(arbiter, names):
    """A context is published and the next one directly after it, before the executor runs. With a queue of one only the last was seen."""
    seen = []
    arbiter.core = SimpleNamespace(on_context=lambda m, t: seen.append(m.instance_id))
    other = rclpy.create_node("producer")
    try:
        publisher = other.create_publisher(NavigationCommandContext, arbiter_node.CONTEXT, Q_LATCHED)
        limit = time.monotonic() + 10.0
        while not (publisher.get_subscription_count() and arbiter.count_publishers(arbiter_node.CONTEXT)):
            assert time.monotonic() < limit, "the endpoints did not find each other"
            time.sleep(0.01)
        for name in names:
            publisher.publish(NavigationCommandContext(instance_id=name))
        time.sleep(0.3)
        limit = time.monotonic() + 1.0
        while len(seen) < len(names) and time.monotonic() < limit:
            rclpy.spin_once(arbiter, timeout_sec=0.05)
        assert tuple(seen) == names
    finally:
        other.destroy_node()
