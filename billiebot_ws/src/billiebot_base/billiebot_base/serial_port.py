"""The one place a Nano driver opens, locks, reads and writes a serial device (SW §12.2, §23.10; V2-SIM-003).

Execution authority. `Endpoint` decides whether a device may be opened at all:
  * data source MOCK: only the pseudoterminal of a live device simulator, named by the endpoint record of
    this run, and only under the non-physical execution contract (BILLIEBOT_NON_PHYSICAL). Validated
    before the open and again on the opened descriptor (billiebot_common.serial_endpoint).
  * data source PHYSICAL: refused. A physical port may be opened only under a physical deployment profile
    (SW §13.4), and no profile manifest exists yet (#97, INC-6). There is no code path here that
    opens a physical device; the authority that would allow it is added with the profiles.
  * anything else: refused.
The descriptor returned by the validation is the one used for all I/O; the path is never reopened.

`SerialPort` takes an exclusive advisory lock (flock) before it changes anything on the device, so that a
second driver or tool is refused without a byte or a line-setting change; clears HUPCL so that a close
does not drop DTR; and reads and writes with deadlines. End of file or an I/O error is PortLost.
"""

from __future__ import annotations

import errno
import fcntl
import os
import select
import termios
import time
from pathlib import Path
from typing import Mapping

from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV
from billiebot_common.serial_endpoint import EndpointError, open_validated, read_endpoint_record, validate_endpoint

BAUD = {57600: termios.B57600, 115200: termios.B115200}


class PortError(RuntimeError):
    """The port cannot be used (refused, busy, not configurable)."""


class PortLost(PortError):
    """The device disappeared while the port was open."""


class Endpoint:
    def __init__(self, role: str, data_source: str, port: str, endpoint_dir: str, env: Mapping[str, str]):
        self.role, self.data_source, self.port, self.endpoint_dir = role, data_source, port, endpoint_dir
        self.refusal = self._refusal(env)

    def _refusal(self, env: Mapping[str, str]) -> str:
        non_physical = bool(env.get(NON_PHYSICAL_ENV))
        if self.data_source == "PHYSICAL":
            return ("physical devices are refused under the non-physical execution contract" if non_physical else
                    "no physical deployment profile is established (#97): opening a physical device is not authorized")
        if self.data_source != "MOCK":
            return f"data source {self.data_source or 'not given'} has no serial device"
        if not non_physical:
            return f"a simulator endpoint is used only under the non-physical execution contract ({NON_PHYSICAL_ENV})"
        if not self.port or not self.endpoint_dir or not os.path.isabs(self.endpoint_dir):
            return "port and endpoint_dir must name this run's simulator endpoint"
        return ""

    def _record(self) -> dict:
        if self.refusal:
            raise PortError(self.refusal)
        record = read_endpoint_record(Path(self.endpoint_dir), self.role)
        if record.get("data_source") != self.data_source:
            raise EndpointError(f"endpoint data source {record.get('data_source')!r} is not {self.data_source}")
        return record

    def problem(self) -> str:
        """Why the bound endpoint cannot be used now; empty when it is present and valid. Opens nothing."""
        try:
            validate_endpoint(self.port, self._record())
            return ""
        except (PortError, EndpointError, OSError) as exc:
            return str(exc)

    def available(self) -> bool:
        return not self.problem()

    def open(self, baud: int, *, read_only: bool = False) -> "SerialPort":
        try:
            fd = open_validated(self.port, self._record(), read_only=read_only)
        except (EndpointError, OSError) as exc:
            raise PortError(f"endpoint refused: {exc}") from None
        return SerialPort(fd, baud, read_only=read_only)


class SerialPort:
    def __init__(self, fd: int, baud: int, *, read_only: bool = False):
        self.fd, self.read_only = fd, read_only
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise PortError("the device is locked by another owner") from None
            self._configure(baud)
        except (OSError, termios.error) as exc:
            self.close()
            raise PortError(f"port cannot be configured: {exc}") from None
        except PortError:
            self.close()
            raise

    def _configure(self, baud: int) -> None:
        iflag, oflag, cflag, lflag, _, _, cc = termios.tcgetattr(self.fd)
        iflag = oflag = lflag = 0                                    # raw: no echo, no translation, no flow control
        cflag &= ~(termios.HUPCL | termios.CSIZE | termios.PARENB | termios.CSTOPB | getattr(termios, "CRTSCTS", 0))
        cflag |= termios.CS8 | termios.CREAD | termios.CLOCAL        # 8N1
        cc[termios.VMIN], cc[termios.VTIME] = 1, 0                   # with O_NONBLOCK: no data is EAGAIN, 0 bytes is EOF
        termios.tcsetattr(self.fd, termios.TCSANOW, [iflag, oflag, cflag, lflag, BAUD[baud], BAUD[baud], cc])
        got = termios.tcgetattr(self.fd)
        if got[4] != BAUD[baud] or got[5] != BAUD[baud] or got[2] & termios.HUPCL:
            raise PortError("line settings were not accepted")
        termios.tcflush(self.fd, termios.TCIFLUSH)

    def read(self, timeout_s: float) -> bytes:
        """Up to 4096 bytes; b"" when nothing arrived within the time."""
        if self.fd < 0:
            raise PortLost("port is closed")
        try:
            ready, _, _ = select.select([self.fd], [], [], max(0.0, timeout_s))
            if not ready:
                return b""
            data = os.read(self.fd, 4096)
        except BlockingIOError:
            return b""
        except OSError as exc:
            raise PortLost(f"read failed: {errno.errorcode.get(exc.errno, exc.errno)}") from None
        if not data:
            raise PortLost("end of file: the device is gone")
        return data

    def write(self, data: bytes, timeout_s: float) -> int:
        """Bytes written within the time; the caller treats an incomplete write as a failure."""
        if self.read_only:
            raise PortError("this port is receive-only")
        if self.fd < 0:
            raise PortLost("port is closed")
        end, sent = time.monotonic() + timeout_s, 0
        while sent < len(data):
            try:
                _, ready, _ = select.select([], [self.fd], [], max(0.0, end - time.monotonic()))
                if not ready:
                    return sent
                sent += os.write(self.fd, data[sent:])
            except BlockingIOError:
                if time.monotonic() >= end:
                    return sent
            except OSError as exc:
                raise PortLost(f"write failed: {errno.errorcode.get(exc.errno, exc.errno)}") from None
        return sent

    def close(self) -> None:
        if self.fd >= 0:
            fd, self.fd = self.fd, -1
            os.close(fd)                                             # also releases the lock
