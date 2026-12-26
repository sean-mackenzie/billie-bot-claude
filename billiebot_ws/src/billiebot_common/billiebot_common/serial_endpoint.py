"""Fail-closed validation of simulator serial endpoints (SW §31.3, V2-SIM-003).

Shared by the simulator package and its test client (billiebot_sim.isolation re-exports this module) and
by the production Nano drivers (billiebot_base), which open a serial device through it only. It depends
on neither the simulator nor any bench package: the simulator's record format and process names are the
contract checked here. Standard library only, no ROS.

A serial path is accepted only when ALL of the following hold; otherwise EndpointError is raised and
nothing is opened. There is no fallback, no discovery and no other path.

  1. The endpoint record (`endpoint.json`) is a regular file (not a link) in the run directory the
     harness created, in the simulator's format, naming the expected device role.
  2. The path is exactly the path in that record: absolute, already canonical (realpath equals it),
     not a symbolic link - an alias of the endpoint is refused rather than resolved.
  3. The path is a character device whose major number is a Unix98 PTY slave (136-143). A USB
     serial adapter (ttyUSB 188, ttyACM 166), an on-board UART (ttyS 4) or anything else is refused
     whatever its name.
  4. Its device number equals the one the simulator recorded when it created the PTY.
  5. The simulator process named in the record is alive, is a billiebot_sim device simulator, and
     is SEEN to hold the PTY master of that slave (Linux /proc fdinfo tty-index) - a stale record whose
     simulator has exited, or a PTY number reused by another program, is refused, and so is an
     endpoint whose ownership cannot be established (fdinfo unreadable or without tty-index).

`open_validated()` then opens without becoming the controlling terminal and re-checks, on the opened
descriptor, that it is the recorded character device, and that the simulator is still alive and still
holds the master: an endpoint replaced or abandoned between the check and the open is refused.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

ENDPOINT_FILE = "endpoint.json"
FORMAT = "billiebot.sim_endpoint/1"
PTY_SLAVE_MAJORS = range(136, 144)


class EndpointError(RuntimeError):
    pass


def read_endpoint_record(run_dir: Path, role: str) -> dict[str, Any]:
    p = Path(run_dir) / ENDPOINT_FILE
    try:
        st = os.lstat(p)
    except FileNotFoundError:
        raise EndpointError(f"no simulator endpoint record for {role} (missing simulator)") from None
    if not stat.S_ISREG(st.st_mode):
        raise EndpointError("endpoint record is not a regular file")
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise EndpointError(f"endpoint record unreadable: {exc}") from None
    if not isinstance(rec, dict) or rec.get("format") != FORMAT:
        raise EndpointError("endpoint record has an unknown format")
    if rec.get("role") != role:
        raise EndpointError(f"endpoint record is for role {rec.get('role')!r}, expected {role!r}")
    for k, t in (("path", str), ("pid", int), ("rdev", list)):
        if not isinstance(rec.get(k), t):
            raise EndpointError(f"endpoint record field {k!r} missing or invalid")
    return rec


def _master_held(pid: int, minor: int) -> bool | None:
    """True/False when /proc shows whether `pid` holds the master of pts `minor`; None if not observable."""
    fdinfo = Path(f"/proc/{pid}/fdinfo")
    try:
        entries = list(fdinfo.iterdir())
    except OSError:
        return None
    seen_index = False
    for e in entries:
        try:
            text = e.read_text()
        except OSError:
            continue
        for line in text.splitlines():
            if line.startswith("tty-index:"):
                seen_index = True
                if int(line.split(":", 1)[1]) == minor:
                    return True
    return False if seen_index else None


def _check_owner(record: dict[str, Any], minor: int) -> None:
    """The recorded simulator is alive, is a billiebot_sim simulator and is seen to hold the master."""
    pid = record["pid"]
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        raise EndpointError(f"simulator process {pid} is not running (stale endpoint)") from None
    except PermissionError:
        raise EndpointError(f"simulator process {pid} is not ours") from None
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ")
    except OSError:
        cmdline = b""
    if b"billiebot_sim" not in cmdline and b"device_simulator" not in cmdline:
        raise EndpointError(f"process {pid} is not a billiebot_sim device simulator")
    held = _master_held(pid, minor)
    if held is None:
        raise EndpointError("simulator ownership of this PTY cannot be established (fdinfo unreadable or "
                            "without tty-index); the endpoint is refused")
    if held is not True:
        raise EndpointError("the simulator no longer holds this PTY (stale or reused endpoint)")


def validate_endpoint(path: Any, record: dict[str, Any]) -> str:
    if not isinstance(path, str) or not path:
        raise EndpointError("endpoint path must be a non-empty string")
    if path != record["path"]:
        raise EndpointError(f"path {path!r} is not the simulator endpoint of this run")
    if not os.path.isabs(path) or os.path.realpath(path) != path:
        raise EndpointError("endpoint path must be absolute and canonical (aliases are refused)")
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        raise EndpointError("endpoint does not exist (stale record)") from None
    if stat.S_ISLNK(st.st_mode):
        raise EndpointError("endpoint path is a symbolic link (aliases are refused)")
    if not stat.S_ISCHR(st.st_mode):
        raise EndpointError("endpoint is not a character device")
    major, minor = os.major(st.st_rdev), os.minor(st.st_rdev)
    if major not in PTY_SLAVE_MAJORS:
        raise EndpointError(f"device {major}:{minor} is not a pseudoterminal: physical or unknown serial "
                            "devices are never opened in a non-physical environment")
    if [major, minor] != list(record["rdev"]):
        raise EndpointError("device number differs from the one the simulator created (stale or reused PTY)")
    _check_owner(record, minor)
    return path


def open_validated(path: str, record: dict[str, Any], *, read_only: bool = False) -> int:
    """Validate, open (O_RDWR, or O_RDONLY when read_only; O_NOCTTY | O_NONBLOCK) and re-check the
    descriptor's device number and the simulator's ownership. The returned descriptor is the one to use:
    nothing may reopen the path."""
    validate_endpoint(path, record)
    fd = os.open(path, (os.O_RDONLY if read_only else os.O_RDWR) | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        st = os.fstat(fd)
        if not stat.S_ISCHR(st.st_mode) or [os.major(st.st_rdev), os.minor(st.st_rdev)] != list(record["rdev"]):
            raise EndpointError("opened descriptor is not the validated endpoint")
        _check_owner(record, os.minor(st.st_rdev))  # still the live simulator's PTY after the open
    except BaseException:
        os.close(fd)
        raise
    return fd
