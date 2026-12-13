"""Device simulators on PTYs for E2, and a minimal serial client that opens only validated endpoints.

`start_simulator()` creates a fresh directory for one simulator, starts `billiebot_sim.serve` in it,
waits (deadline) for its endpoint record and validates the endpoint (billiebot_sim.isolation).
The client opens exactly that endpoint (O_NOCTTY), configures raw mode at the requested baud rate
and reads with deadlines. There is no discovery, no default path and no fallback: a missing or
invalid simulator is a test failure.
"""

from __future__ import annotations

import json
import os
import select
import sys
import termios
import time
import tty
from pathlib import Path
from typing import Any

from billiebot_sim.isolation import ENDPOINT_FILE, open_validated, read_endpoint_record, validate_endpoint

from .processes import ManagedProcess, ProcessGroup, wait_for

BAUD = {57600: termios.B57600, 115200: termios.B115200, 9600: termios.B9600}


class Simulator:
    def __init__(self, process: ManagedProcess, run_dir: Path, record: dict[str, Any]):
        self.process, self.run_dir, self.record = process, run_dir, record
        self.path: str = record["path"]
        self.role: str = record["role"]

    @property
    def scenario(self) -> dict[str, Any]:
        return self.record["scenario"]

    def validate(self) -> str:
        return validate_endpoint(self.path, read_endpoint_record(self.run_dir, self.role))

    def events(self) -> list[dict[str, Any]]:
        p = self.run_dir / "events.jsonl"
        return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []

    def summary(self) -> dict[str, Any] | None:
        p = self.run_dir / "summary.json"
        return json.loads(p.read_text()) if p.exists() else None

    def stop(self) -> int:
        return self.process.stop()


def start_simulator(group: ProcessGroup, name: str, *, device: str | None = None, scenario: Path | None = None,
                    timeout_s: float = 10.0) -> Simulator:
    run_dir = group.run_dir / name
    run_dir.mkdir(mode=0o700)
    argv = [sys.executable, "-m", "billiebot_sim.serve", "--run-dir", str(run_dir)]
    argv += ["--scenario", str(scenario)] if scenario else ["--device", device]
    proc = group.start(name, argv)

    def ready():
        if not proc.alive():
            raise AssertionError(f"simulator {name} exited ({proc.returncode()}): {proc.output()[-2000:]}")
        return (run_dir / ENDPOINT_FILE).exists()
    wait_for(ready, timeout_s, f"simulator {name} endpoint")
    role = device or json.loads((run_dir / ENDPOINT_FILE).read_text())["role"]  # written atomically by serve
    record = read_endpoint_record(run_dir, role)
    validate_endpoint(record["path"], record)
    return Simulator(proc, run_dir, record)


class SerialClient:
    """A host-side port on a validated simulator endpoint."""

    def __init__(self, sim: Simulator, baud: int, hupcl: bool = True):
        self.fd = open_validated(sim.path, read_endpoint_record(sim.run_dir, sim.role))
        tty.setraw(self.fd)
        attrs = termios.tcgetattr(self.fd)
        attrs[4] = attrs[5] = BAUD[baud]
        attrs[2] = (attrs[2] | termios.HUPCL) if hupcl else (attrs[2] & ~termios.HUPCL)
        termios.tcsetattr(self.fd, termios.TCSANOW, attrs)
        self.chunks: list[int] = []

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            n = os.write(self.fd, view)
            view = view[n:]

    def read_for(self, duration_s: float) -> bytes:
        out = bytearray()
        end = time.monotonic() + duration_s
        while (left := end - time.monotonic()) > 0:
            r, _, _ = select.select([self.fd], [], [], left)
            if r:
                try:
                    chunk = os.read(self.fd, 4096)
                except BlockingIOError:
                    continue
                self.chunks.append(len(chunk))
                out += chunk
        return bytes(out)

    def read_until(self, terminator: bytes, timeout_s: float) -> bytes | None:
        """Bytes up to and including terminator, or None at the deadline (a time-out, not an error)."""
        out = bytearray()
        end = time.monotonic() + timeout_s
        while terminator not in out:
            left = end - time.monotonic()
            if left <= 0:
                return None
            r, _, _ = select.select([self.fd], [], [], left)
            if r:
                try:
                    chunk = os.read(self.fd, 1)
                except BlockingIOError:
                    continue
                self.chunks.append(len(chunk))
                out += chunk
        return bytes(out)

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1
