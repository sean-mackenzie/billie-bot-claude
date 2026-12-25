"""E1: a repeated SIGINT does not cut the shutdown of the Motor Nano node short (SW §13.4; #71)."""

import signal

import pytest

from billiebot_base import motor_nano_driver as mnd


@pytest.mark.parametrize("when", ["during the shutdown", "with the first one"])
def test_a_second_interrupt_does_not_end_the_wait_for_the_last_zero(monkeypatch, when):
    """main() is the production one; the node and ROS are replaced, the signals are real."""
    done = []

    class Node:
        def shutdown(self):
            signal.raise_signal(signal.SIGINT)
            done.append("serial thread finished")

        def destroy_node(self):
            done.append("destroyed")

    def spin(node):
        signal.raise_signal(signal.SIGINT)
        if when == "with the first one":
            signal.raise_signal(signal.SIGINT)
    monkeypatch.setattr(mnd, "MotorNanoDriver", Node)
    monkeypatch.setattr(mnd.rclpy, "init", lambda args=None: None)
    monkeypatch.setattr(mnd.rclpy, "spin", spin)
    monkeypatch.setattr(mnd.rclpy, "ok", lambda: False)
    before = signal.getsignal(signal.SIGINT)
    try:
        code = mnd.main([])
    except KeyboardInterrupt:
        code = "interrupted"
    finally:
        signal.signal(signal.SIGINT, before)
    assert code == 0 and done == ["serial thread finished", "destroyed"]
