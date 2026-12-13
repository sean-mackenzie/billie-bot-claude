"""Linux pseudoterminal transport for E2 (ID-INC2-01).

The simulator owns the PTY master only; the client (a driver, a test client) opens the slave path
like any serial port. Holding no slave descriptor lets the simulator see the connection lifecycle:
the master reports POLLHUP while no client has the slave open. Linux pty ioctls on the master act on
the slave, so the client's configured baud rate and HUPCL flag are read from the master's termios.

What a PTY does NOT reproduce (limitations, stated wherever E2 evidence is reported):
  * no USB, no CH340, no DTR line, no electrical behaviour: the reset on open is modelled by the
    device (device.py), from the open/close events seen here;
  * no baud-rate timing: bytes move as fast as the kernel moves them; the device paces its output at
    the nominal line rate in simulation time, and a client baud different from the device's is turned
    into noise by the device model;
  * timing is the host's scheduling: the pump maps wall time onto simulation time and runs the
    device in 1 ms steps, with jitter of the container's scheduler. E2 results therefore never
    establish serial timing on the targets (SW §32.8).
Bytes written while no client is open are discarded (as the kernel discards them on reopen).
"""

from __future__ import annotations

import errno
import os
import select
import sys
import termios
import threading
import time
import tty
from collections import deque

from ..device import SimDevice

_BAUD_BY_CONSTANT = {getattr(termios, n): int(n[1:]) for n in dir(termios)
                     if n.startswith("B") and n[1:].isdigit()}


class PtyEndpoint:
    def __init__(self) -> None:
        if not sys.platform.startswith("linux"):
            raise RuntimeError("the PTY transport is Linux-only (E2 runs in the development container)")
        self.master, slave = os.openpty()
        try:
            self.path = os.ttyname(slave)
            tty.setraw(slave)
            st = os.fstat(slave)
            self.rdev = (os.major(st.st_rdev), os.minor(st.st_rdev))
        finally:
            os.close(slave)
        os.set_blocking(self.master, False)
        self._poll = select.poll()
        self._poll.register(self.master, select.POLLIN | select.POLLHUP)

    def client_present(self) -> bool:
        for _, ev in self._poll.poll(0):
            if ev & select.POLLHUP:
                return False
        return True

    def client_termios(self) -> tuple[int | None, bool | None]:
        try:
            attrs = termios.tcgetattr(self.master)
        except termios.error:
            return None, None
        return _BAUD_BY_CONSTANT.get(attrs[5]), bool(attrs[2] & termios.HUPCL)

    def wait(self, timeout_s: float) -> None:
        select.select([self.master], [], [], timeout_s)

    def read(self) -> bytes:
        try:
            return os.read(self.master, 4096)
        except BlockingIOError:
            return b""
        except OSError as exc:
            if exc.errno == errno.EIO:  # no client
                return b""
            raise

    def write(self, data: bytes) -> int:
        try:
            return os.write(self.master, data)
        except BlockingIOError:
            return 0
        except OSError as exc:
            if exc.errno == errno.EIO:
                return 0
            raise

    def close(self) -> None:
        if self.master >= 0:
            os.close(self.master)
            self.master = -1


class Pump:
    """Runs a device against a PTY endpoint in real time (simulation time = wall time since start)."""

    def __init__(self, device: SimDevice, endpoint: PtyEndpoint, tick_s: float = 0.001):
        self.device, self.endpoint, self.tick_s = device, endpoint, tick_s
        self.stop = threading.Event()
        self.wall_start: float | None = None
        self.max_lag_us = 0
        self._pending: deque[bytes] = deque()

    def run(self, duration_s: float | None = None) -> None:
        dev, ep = self.device, self.endpoint
        dev.disconnect()  # no client yet
        present, hupcl = False, None
        t0 = time.monotonic()
        self.wall_start = time.time()
        while not self.stop.is_set():
            elapsed = time.monotonic() - t0
            if duration_s is not None and elapsed >= duration_s:
                break
            now = int(elapsed * 1e6)
            dev.advance_to(now)
            pres = ep.client_present()
            if pres and not present:
                baud, hupcl = ep.client_termios()
                dev.connect(baud, hupcl)
            elif present and not pres:
                dev.disconnect(hupcl)
                self._pending.clear()
            elif pres:
                baud, hupcl = ep.client_termios()
                dev.set_client_baud(baud)
            present = pres
            if present:
                data = ep.read()
                if data:
                    dev.write(data)
            out = dev.read()
            if out:
                if present:
                    self._pending.append(out)
                else:
                    dev.discarded_tx += len(out)
            while present and self._pending:
                chunk = self._pending.popleft()
                n = ep.write(chunk)
                if n < len(chunk):
                    self._pending.appendleft(chunk[n:])
                    break
            self.max_lag_us = max(self.max_lag_us, int((time.monotonic() - t0) * 1e6) - now)
            ep.wait(self.tick_s)
