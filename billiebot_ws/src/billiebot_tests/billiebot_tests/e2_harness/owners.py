"""Substitutes for the owners of the shutdown steps in E2 (#44; IG-024): record store, gateway and the two hosts.

They exist in this harness only. Nothing is flushed, shown or stopped: a call is noted with its time and answered as the test says. The stop of a
host is a line in a list.

Three things are kept apart, in the ledger `owner-ledger.jsonl` of the run and here: a call (the request arrived), an effect (the owner did the step) and an answer (it said so).
The owner's part of the contract (ShutdownStep.srv): the number of the shutdown and the step identify what is asked; a step that is done is answered and not done again.
`hold` stops one call of an owner before its effect or between effect and answer, so that a test can end the coordinator there. That no answer arrives does not say whether
there was an effect; only this ledger does. Whether a real owner keeps that part is its own proof (#105).

`answers`: step name -> (completed, reasons), or None: the owner takes the request and never answers. A step that is
not in it has no owner.
"""

from __future__ import annotations

import json
import threading
import time
from functools import partial
from pathlib import Path
from typing import Any

STEPS = {"flush_records": 1, "clean_marker": 2, "notify_operator": 3, "stop_pi": 4, "stop_jetson": 5}
DONE = (True, ())


class Owners:
    def __init__(self, domain: int, answers: dict[str, tuple[bool, tuple[str, ...]] | None], ledger: Path | None = None):
        import rclpy
        from rclpy.callback_groups import ReentrantCallbackGroup
        from rclpy.context import Context
        from rclpy.executors import MultiThreadedExecutor

        from billiebot_interfaces.srv import ShutdownStep
        self.rclpy, self.answers = rclpy, answers
        self.calls: list[dict[str, Any]] = []
        self.effects: list[dict[str, Any]] = []
        self.answered: list[dict[str, Any]] = []
        self.ledger, self._held, self._gates, self._lock = ledger, {}, [], threading.Lock()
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

    def hold(self, name: str, where: str) -> threading.Event:
        """The next call of this owner stops "before" its effect or "after" it, until the event is set."""
        self._held[name] = where, threading.Event()
        self._gates.append(self._held[name][1])
        return self._gates[-1]

    def _note(self, kind: str, rows: list, q, name: str, **more) -> None:
        row = {"t": time.time(), "owner": name, "step": q.step, "supervisor": q.supervisor_instance, "request": q.shutdown_request, "text": q.text, **more}
        rows.append(row)
        if self.ledger is not None:
            with open(self.ledger, "a", encoding="utf-8") as f:
                f.write(json.dumps({"kind": kind, **row}) + "\n")

    def _serve(self, name: str, q, a):
        with self._lock:
            self._note("call", self.calls, q, name)
            where, gate = self._held.pop(name, ("", None))
        answer = self.answers[name]
        if answer is None:
            self._stop.wait(120.0)
            return a
        if where == "before":
            gate.wait(120.0)
        with self._lock:
            if answer[0] and not any((x["request"], x["step"]) == (q.shutdown_request, q.step) for x in self.effects):
                self._note("effect", self.effects, q, name)
        if where == "after":
            gate.wait(120.0)
        a.completed, a.reasons = answer[0], list(answer[1])
        with self._lock:
            self._note("answer", self.answered, q, name, completed=a.completed)
        return a

    def close(self) -> None:
        self._stop.set()
        for gate in self._gates:
            gate.set()
        self._thread.join(3.0)
        self.executor.shutdown()
        self.node.destroy_node()
        self.rclpy.shutdown(context=self.context)
