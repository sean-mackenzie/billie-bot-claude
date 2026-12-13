"""Non-physical environment preflight (SW §31.3; V2-SIM-003). Fails closed.

E2 runs only where it cannot reach hardware, a network or an operational record store. Each check
reports what it saw; `require_non_physical()` raises if any check fails, and the E2 session does not
start. The checks are about THIS process's view (the development container started with
`--network none`, no `--privileged`, no `--device`):

  privileged        CAP_SYS_ADMIN absent from the effective capability set (/proc/self/status CapEff)
  serial_devices    no /dev/ttyUSB*, /dev/ttyACM*, /dev/ttyS*, /dev/ttyTHS*, /dev/serial, /dev/billiebot
  network           no default route (/proc/net/route) and no non-loopback IPv6 default route
  device_rules      no local udev rule (/etc/udev/rules.d) and no rule anywhere naming BillieBot; rules
                    installed by distribution packages that mention serial adapters are listed as
                    information (udev does not run in the container)
  record_store      no file under /var/lib/billiebot (the legacy operational data directory: event
                    database, snapshots, reports, models); the development image creates its empty
                    directories, which are allowed. The session also checks it is unchanged at the end.
  data_source       the harness labels its data MOCK (never PHYSICAL)
"""

from __future__ import annotations

import glob
import os
from pathlib import Path
from typing import Any

CAP_SYS_ADMIN = 21
SERIAL_PATTERNS = ("/dev/ttyUSB*", "/dev/ttyACM*", "/dev/ttyS*", "/dev/ttyTHS*", "/dev/ttyAMA*", "/dev/serial",
                   "/dev/billiebot")
RECORD_STORE = Path("/var/lib/billiebot")
RULE_DIRS = ("/etc/udev/rules.d", "/lib/udev/rules.d", "/usr/lib/udev/rules.d")
SERIAL_MARKERS = ("1a86", "ch340", "ttyusb", "ttyacm", "ttyths")
DATA_SOURCE = "MOCK"
LABELS = ("MOCK", "SIMULATED", "REPLAY")


class EnvironmentNotIsolated(RuntimeError):
    pass


def _cap_eff() -> int | None:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("CapEff:"):
                return int(line.split()[1], 16)
    except OSError:
        return None
    return None


def _default_routes() -> list[str]:
    routes = []
    try:
        for line in Path("/proc/net/route").read_text().splitlines()[1:]:
            f = line.split()
            if len(f) > 2 and f[1] == "00000000" and f[0] != "lo":
                routes.append(f"ipv4 via {f[0]}")
    except OSError:
        routes.append("ipv4 routing table unreadable")
    try:
        for line in Path("/proc/net/ipv6_route").read_text().splitlines():
            f = line.split()
            if len(f) == 10 and f[0] == "0" * 32 and f[1] == "00" and f[9] != "lo":
                routes.append(f"ipv6 via {f[9]}")
    except OSError:
        pass
    return routes


def record_store_files() -> list[str]:
    if not RECORD_STORE.exists():
        return []
    return sorted(str(p) for p in RECORD_STORE.rglob("*") if not p.is_dir())


def device_rules() -> tuple[list[str], list[str]]:
    """(BillieBot or local rules: not allowed, distribution rules mentioning serial adapters: information)."""
    bad, info = [], []
    local = Path(RULE_DIRS[0])
    if local.is_dir():
        bad += sorted(str(p) for p in local.iterdir())
    for d in RULE_DIRS[1:]:
        for p in sorted(Path(d).glob("*.rules")) if Path(d).is_dir() else []:
            try:
                text = p.read_text(errors="replace").lower()
            except OSError:
                continue
            if "billiebot" in text or "billiebot" in p.name.lower():
                bad.append(str(p))
            elif any(m in text for m in SERIAL_MARKERS):
                info.append(str(p))
    return bad, info


def check(data_source: str = DATA_SOURCE) -> dict[str, dict[str, Any]]:
    cap = _cap_eff()
    rules, distribution_rules = device_rules()
    store = record_store_files()
    serial = sorted(p for pat in SERIAL_PATTERNS for p in glob.glob(pat))
    routes = _default_routes()
    return {
        "privileged": {"ok": cap is not None and not cap >> CAP_SYS_ADMIN & 1,
                       "seen": None if cap is None else f"CapEff={cap:016x}"},
        "serial_devices": {"ok": not serial, "seen": serial},
        "network": {"ok": not routes, "seen": routes},
        "device_rules": {"ok": not rules, "seen": rules, "distribution_rules": distribution_rules},
        "record_store": {"ok": not store, "seen": store},
        "data_source": {"ok": data_source in LABELS, "seen": data_source},
    }


def require_non_physical(data_source: str = DATA_SOURCE) -> dict[str, dict[str, Any]]:
    result = check(data_source)
    bad = {k: v["seen"] for k, v in result.items() if not v["ok"]}
    if bad:
        raise EnvironmentNotIsolated(f"E2 refuses to run in this environment: {bad}")
    return result


def platform_identity() -> dict[str, str]:
    import platform
    return {"machine": platform.machine(), "kernel": platform.release(), "python": platform.python_version(),
            "ros_distro": os.environ.get("ROS_DISTRO", ""), "rmw": os.environ.get("RMW_IMPLEMENTATION", "")}
