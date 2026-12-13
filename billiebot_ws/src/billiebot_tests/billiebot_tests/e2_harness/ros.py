"""Isolated ROS graphs for E2: unique domain per test, loopback only, logs in the run directory.

Domains are allocated from 60-99 with an exclusive lock file per domain (fcntl), held for the test,
so that concurrent E2 sessions on one machine never share a graph. Every process of a test gets
ROS_DOMAIN_ID, ROS_LOCALHOST_ONLY=1, ROS_LOG_DIR and HOME inside the run directory, and the
non-physical execution contract (environment.contract_env). The in-process
subscriber uses its own rclpy context bound to the same domain.
"""

from __future__ import annotations

import fcntl
import os
import time
from pathlib import Path
from typing import Any, Callable

from .environment import contract_env

DOMAIN_RANGE = range(60, 100)
LOCK_DIR = Path("/tmp/billiebot-e2-domains")


class DomainLease:
    def __init__(self) -> None:
        LOCK_DIR.mkdir(mode=0o700, exist_ok=True)
        start = os.getpid() % len(DOMAIN_RANGE)
        for k in range(len(DOMAIN_RANGE)):
            domain = DOMAIN_RANGE[(start + k) % len(DOMAIN_RANGE)]
            fh = open(LOCK_DIR / f"{domain}.lock", "a")
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                fh.close()
                continue
            self.domain, self._fh = domain, fh
            return
        raise RuntimeError("no free ROS domain for E2")

    def release(self) -> None:
        fcntl.flock(self._fh, fcntl.LOCK_UN)
        self._fh.close()


def ros_env(base: dict[str, str], run_dir: Path, domain: int) -> dict[str, str]:
    home = run_dir / "home"
    home.mkdir(exist_ok=True)
    env = {k: v for k, v in base.items() if not k.startswith(("ROS_DOMAIN", "ROS_LOCALHOST", "CYCLONEDDS_URI",
                                                                    "FASTRTPS_", "ROS_DISCOVERY"))}
    env.update(ROS_DOMAIN_ID=str(domain), ROS_LOCALHOST_ONLY="1", ROS_LOG_DIR=str(run_dir / "ros_log"),
               HOME=str(home), PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1")
    return contract_env(env)


class Graph:
    """An in-process participant on the test's domain."""

    def __init__(self, domain: int):
        import rclpy
        from rclpy.context import Context
        from rclpy.executors import SingleThreadedExecutor
        self.rclpy = rclpy
        self.context = Context()
        rclpy.init(context=self.context, domain_id=domain)
        self.node = rclpy.create_node(f"e2_probe_{os.getpid()}", context=self.context)
        self.executor = SingleThreadedExecutor(context=self.context)
        self.executor.add_node(self.node)

    def subscribe(self, msg_type, topic: str, qos) -> list[Any]:
        received: list[Any] = []
        self.node.create_subscription(msg_type, topic, received.append, qos)
        return received

    def spin_until(self, predicate: Callable[[], bool], timeout_s: float) -> bool:
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            self.executor.spin_once(timeout_sec=0.05)
            if predicate():
                return True
        return predicate()

    def close(self) -> None:
        self.executor.shutdown()
        self.node.destroy_node()
        self.rclpy.shutdown(context=self.context)
