"""Substitutes for the owners of the shutdown steps in E2 (#44; IG-024): record store, gateway and the two hosts.

They exist in this harness only. Nothing is flushed, shown or stopped: a call is noted with its time and answered as the test says. The stop of a
host is a line in a list. `answers`: step name -> (completed, reasons), or None: the owner takes the request and never answers. A step that is
not in it has no owner.
"""

from __future__ import annotations

import threading
import time
from functools import partial
from typing import Any

STEPS = {"flush_records": 1, "clean_marker": 2, "notify_operator": 3, "stop_pi": 4, "stop_jetson": 5}
DONE = (True, ())


class Owners:
    def __init__(self, domain: int, answers: dict[str, tuple[bool, tuple[str, ...]] | None]):
        import rclpy
        from rclpy.callback_groups import ReentrantCallbackGroup
        from rclpy.context import Context
        from rclpy.executors import MultiThreadedExecutor

        from billiebot_interfaces.srv import ShutdownStep
        self.rclpy, self.answers = rclpy, answers
        self.calls: list[dict[str, Any]] = []
        self._stop = threading.Event()
        self.context = Context()
        rclpy.init(context=self.context, domain_id=domain)
        self.node = rclpy.create_node("e2_shutdown_owners", context=self.context)
        self.executor = MultiThreadedExecutor(num_threads=6, context=self.context)
        self.executor.add_node(self.node)
        for name in answers:
            self.node.create_service(ShutdownStep, f"/shutdown/{name}", partial(self._serve, name), callback_group=ReentrantCallbackGroup())
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self) -> None:
        while not self._stop.is_set():
            self.executor.spin_once(timeout_sec=0.05)

    def _serve(self, name: str, q, a):
        self.calls.append({"t": time.time(), "owner": name, "step": q.step, "supervisor": q.supervisor_instance, "request": q.shutdown_request, "text": q.text})
        answer = self.answers[name]
        if answer is None:
            self._stop.wait(120.0)
        else:
            a.completed, a.reasons = answer[0], list(answer[1])
        return a

    def close(self) -> None:
        self._stop.set()
        self._thread.join(3.0)
        self.executor.shutdown()
        self.node.destroy_node()
        self.rclpy.shutdown(context=self.context)
