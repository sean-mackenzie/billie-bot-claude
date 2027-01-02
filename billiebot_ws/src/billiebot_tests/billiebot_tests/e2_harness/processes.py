"""Managed processes: own session, captured output, deadline waits and guaranteed termination.

Every process is started in a new session (its own process group) with stdout and stderr written to
files in the test's run directory. `stop()` sends SIGTERM to the whole group, waits, then SIGKILL;
`ProcessGroup.close()` stops every process it started, in reverse order, and is called by the E2
fixtures whether the test passed or failed. Only processes this harness started are ever signalled.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Callable, Mapping, Sequence

from .environment import contract_env


class DeadlineExceeded(AssertionError):
    pass


def wait_for(predicate: Callable[[], object], timeout_s: float, what: str, interval_s: float = 0.05):
    """Poll predicate until it returns a truthy value (returned) or the deadline passes (raises)."""
    deadline = time.monotonic() + timeout_s
    while True:
        value = predicate()
        if value:
            return value
        if time.monotonic() >= deadline:
            raise DeadlineExceeded(f"deadline of {timeout_s:.1f} s exceeded waiting for {what}")
        time.sleep(interval_s)


class ManagedProcess:
    def __init__(self, name: str, argv: Sequence[str], run_dir: Path, env: Mapping[str, str]):
        self.name, self.argv, self.run_dir = name, list(argv), Path(run_dir)
        self.stdout_path = self.run_dir / f"{name}.stdout.log"
        self.stderr_path = self.run_dir / f"{name}.stderr.log"
        self._out = open(self.stdout_path, "xb")
        self._err = open(self.stderr_path, "xb")
        self.proc = subprocess.Popen(self.argv, stdout=self._out, stderr=self._err, stdin=subprocess.DEVNULL,
                                     env=dict(env), cwd=self.run_dir, start_new_session=True)
        self.pid = self.proc.pid
        self.stop_signal: str | None = None

    def alive(self) -> bool:
        return self.proc.poll() is None

    def returncode(self) -> int | None:
        return self.proc.poll()

    def wait(self, timeout_s: float) -> int:
        try:
            return self.proc.wait(timeout_s)
        except subprocess.TimeoutExpired:
            raise DeadlineExceeded(f"{self.name} did not exit within {timeout_s:.1f} s") from None

    def _signal_group(self, sig: int) -> None:
        try:
            os.killpg(self.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass

    def ask_to_stop(self) -> None:
        """The signal of stop(), without the wait; stop() afterwards does not repeat it."""
        if self.alive() and self.stop_signal is None:
            sig = signal.SIGINT if self.argv[:2] == ["ros2", "launch"] else signal.SIGTERM  # launch shuts down on SIGINT
            self.stop_signal = sig.name
            self._signal_group(sig)

    def stop(self, term_timeout_s: float = 5.0) -> int:
        """SIGTERM to the group, then SIGKILL; returns the exit status."""
        if self.alive():
            self.ask_to_stop()
            try:
                self.proc.wait(term_timeout_s)
            except subprocess.TimeoutExpired:
                self.stop_signal = "SIGKILL"
                self._signal_group(signal.SIGKILL)
                self.proc.wait(10)
        self._signal_group(signal.SIGKILL)  # stragglers in the group (children of launch)
        self._out.close()
        self._err.close()
        return self.proc.returncode

    def kill(self) -> None:
        """Abrupt termination (a crash): SIGKILL to the group, nothing written by the process at exit."""
        self.stop_signal = "SIGKILL"
        self._signal_group(signal.SIGKILL)
        self.proc.wait(10)

    def output(self) -> str:
        for f in (self._out, self._err):
            if not f.closed:
                f.flush()
        return self.stdout_path.read_text(errors="replace") + self.stderr_path.read_text(errors="replace")


class ProcessGroup:
    def __init__(self, run_dir: Path, env: Mapping[str, str]):
        self.run_dir, self.env = Path(run_dir), dict(env)
        self.processes: list[ManagedProcess] = []

    def start(self, name: str, argv: Sequence[str], env: Mapping[str, str] | None = None) -> ManagedProcess:
        # The non-physical contract is applied last: a per-process override cannot remove it.
        p = ManagedProcess(name, argv, self.run_dir, contract_env({**self.env, **(env or {})}))
        self.processes.append(p)
        return p

    def close(self) -> list[dict[str, object]]:
        report = []
        for p in reversed(self.processes):
            rc = p.stop()
            report.append({"name": p.name, "pid": p.pid, "returncode": rc, "stopped_by": p.stop_signal})
        return report
