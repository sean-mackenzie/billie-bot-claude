"""Non-physical environment preflight (SW §31.3; V2-SIM-003). Fails closed.

E2 runs only where it cannot reach hardware, a network or an operational record store. Each check
reports what it saw; `require_non_physical()` raises if any check fails, and the E2 session does not
start. The checks are about THIS process's view (the development container started with
`--network none`, no `--privileged`, no `--device`):

  privileged        CAP_SYS_ADMIN absent from the effective capability set (/proc/self/status CapEff)
  serial_devices    no /dev/ttyUSB*, /dev/ttyACM*, /dev/ttyS*, /dev/ttyTHS*, /dev/serial, /dev/billiebot
  network           loopback only: every interface other than `lo` is down (IFF_UP clear in
                    /sys/class/net/<if>/flags), and no IPv4 or IPv6 route of any kind (not only a
                    default route) uses an interface other than `lo`. A table or interface state that
                    cannot be read fails the check (an IPv6 table may be absent only when the kernel
                    has no IPv6 at all).
  device_rules      no local udev rule (/etc/udev/rules.d) and no rule anywhere naming BillieBot; rules
                    installed by distribution packages that mention serial adapters are listed as
                    information (udev does not run in the container)
  record_store      no file under /var/lib/billiebot (the legacy operational data directory: event
                    database, snapshots, reports, models); the development image creates its empty
                    directories, which are allowed. The session also checks it is unchanged at the end.
  data_source       the harness labels its data MOCK (never PHYSICAL)

Every check fails closed: a result that cannot be established is a failure, not a pass.

The non-physical execution contract of every E2 subprocess (contract_env) is the environment
variable billiebot_common.runtime_identity.collector.NON_PHYSICAL_ENV, plus the explicit absence of
every operational resolver input (NON_OPERATIONAL_INPUTS): the identity publisher refuses data
source PHYSICAL under it, and no accepted calibration, override, site, PQR or firmware deployment
record is ever selected by default, even if one later exists in its standard location.
"""

from __future__ import annotations

import glob
import os
from pathlib import Path
from typing import Any, Mapping

from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV

CAP_SYS_ADMIN = 21
IFF_UP = 0x1
SYS_NET = Path("/sys/class/net")
PROC_NET = Path("/proc/net")
PROC_SYS_IPV6 = Path("/proc/sys/net/ipv6")
# Resolver inputs that could carry operational records: always stated absent in E2 (`none` is the
# resolver's explicit absence). A test exercising one of them passes its own synthetic fixture.
NON_OPERATIONAL_INPUTS = {"accepted": "none", "override": "none", "site": "none", "pqr": "none",
                          "firmware_identity": "none"}
# Environment defaults of the resolver and of host selection that E2 subprocesses never inherit.
OPERATIONAL_ENV = ("BILLIEBOT_CALIBRATION_OVERRIDE", "BILLIEBOT_SITE_CONFIG", "BILLIEBOT_HOST_ROLE",
                   "BILLIEBOT_RUNTIME_DIR")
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


def network_paths(sys_net: Path = SYS_NET, proc_net: Path = PROC_NET,
                  proc_sys_ipv6: Path = PROC_SYS_IPV6) -> list[str]:
    """Every non-loopback network path seen, or why it could not be established (empty: loopback only)."""
    seen: list[str] = []
    try:
        interfaces = sorted(p for p in sys_net.iterdir() if p.is_dir())
    except OSError:
        return ["network interfaces unreadable"]
    if not any(p.name == "lo" for p in interfaces):
        seen.append("no loopback interface")
    for p in interfaces:
        if p.name == "lo":
            continue
        try:
            flags = int((p / "flags").read_text().strip(), 16)
        except (OSError, ValueError):
            seen.append(f"interface {p.name}: state unreadable")
            continue
        if flags & IFF_UP:
            seen.append(f"interface {p.name} is up")
    try:
        for line in (proc_net / "route").read_text().splitlines()[1:]:
            f = line.split()
            if f and f[0] != "lo":
                seen.append(f"ipv4 route via {f[0]} (destination {f[1] if len(f) > 1 else '?'})")
    except OSError:
        seen.append("ipv4 routing table unreadable")
    try:
        for line in (proc_net / "ipv6_route").read_text().splitlines():
            f = line.split()
            if len(f) != 10:
                seen.append("ipv6 routing table malformed")
                break
            if f[9] != "lo":
                seen.append(f"ipv6 route via {f[9]}")
    except FileNotFoundError:
        if proc_sys_ipv6.exists():
            seen.append("ipv6 routing table unreadable")
    except OSError:
        seen.append("ipv6 routing table unreadable")
    return seen


def contract_env(base: Mapping[str, str]) -> dict[str, str]:
    """The environment of an E2 subprocess: the non-physical contract set, operational defaults removed."""
    env = {k: v for k, v in base.items() if k not in OPERATIONAL_ENV}
    env[NON_PHYSICAL_ENV] = "1"
    return env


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
    paths = network_paths()
    return {
        "privileged": {"ok": cap is not None and not cap >> CAP_SYS_ADMIN & 1,
                       "seen": None if cap is None else f"CapEff={cap:016x}"},
        "serial_devices": {"ok": not serial, "seen": serial},
        "network": {"ok": not paths, "seen": paths},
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
