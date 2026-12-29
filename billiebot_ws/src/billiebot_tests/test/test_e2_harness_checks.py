"""E1: the E2 harness's non-physical preflight and execution contract (INC2-F03; SW §31.3, V2-SIM-003).

Synthetic /sys/class/net and /proc/net trees: a loopback-only namespace is accepted; a non-loopback
path is refused even without a default route; anything that cannot be read fails closed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV
from billiebot_tests.e2_harness import environment
from billiebot_tests.e2_harness.processes import ProcessGroup
from billiebot_tests.e2_harness.resets import after_reset

ROUTE_HEADER = "Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT\n"
LO6 = "00000000000000000000000000000001 80 00000000000000000000000000000000 00 " \
      "00000000000000000000000000000000 00000000 00000002 00000000 80200001       lo\n"


def tree(tmp_path: Path, interfaces: dict[str, str | None], routes: str = "", ipv6: str | None = LO6,
         ipv6_enabled: bool = True) -> tuple[Path, Path, Path]:
    """interfaces: name -> flags (hex text) or None for an unreadable state."""
    sys_net, proc_net, sys6 = tmp_path / "sys" / "net", tmp_path / "proc" / "net", tmp_path / "proc" / "ipv6"
    sys_net.mkdir(parents=True)
    proc_net.mkdir(parents=True)
    (sys_net / "bonding_masters").write_text("")          # a file, not an interface (as in the container)
    for name, flags in interfaces.items():
        (sys_net / name).mkdir()
        if flags is not None:
            (sys_net / name / "flags").write_text(flags + "\n")
    (proc_net / "route").write_text(ROUTE_HEADER + routes)
    if ipv6 is not None:
        (proc_net / "ipv6_route").write_text(ipv6)
    if ipv6_enabled:
        sys6.mkdir(parents=True)
    return sys_net, proc_net, sys6


DOWN_TUNNELS = {"tunl0": "0x80", "sit0": "0x80", "gretap0": "0x1002"}


def test_loopback_only_namespace_is_accepted(tmp_path):
    assert environment.network_paths(*tree(tmp_path, {"lo": "0x9", **DOWN_TUNNELS})) == []


def test_non_loopback_path_without_a_default_route_is_refused(tmp_path):
    """A link-local or subnet route on an up interface is a network path although no default route exists."""
    seen = environment.network_paths(*tree(tmp_path, {"lo": "0x9", "eth0": "0x1003"},
                                           routes="eth0\t000011AC\t00000000\t0001\t0\t0\t0\t0000FFFF\t0\t0\t0\n"))
    assert "interface eth0 is up" in seen and any(s.startswith("ipv4 route via eth0") for s in seen)


def test_up_interface_without_any_route_is_refused(tmp_path):
    assert environment.network_paths(*tree(tmp_path, {"lo": "0x9", "eth0": "0x1003"})) == ["interface eth0 is up"]


def test_ipv6_route_on_another_interface_is_refused(tmp_path):
    v6 = LO6 + LO6.replace("       lo", "     eth0")
    seen = environment.network_paths(*tree(tmp_path, {"lo": "0x9", "eth0": "0x1002"}, ipv6=v6))
    assert seen == ["ipv6 route via eth0"]


@pytest.mark.parametrize("case, expected", [
    ("flags_unreadable", "interface eth0: state unreadable"),
    ("no_sys_net", "network interfaces unreadable"),
    ("no_route_table", "ipv4 routing table unreadable"),
    ("no_ipv6_table_with_ipv6", "ipv6 routing table unreadable"),
    ("no_loopback", "no loopback interface"),
])
def test_what_cannot_be_established_fails_closed(tmp_path, case, expected):
    ifs = {"lo": "0x9", "eth0": None} if case == "flags_unreadable" else {"lo": "0x9"}
    if case == "no_loopback":
        ifs = {}
    sys_net, proc_net, sys6 = tree(tmp_path, ifs, ipv6=None if case == "no_ipv6_table_with_ipv6" else LO6)
    if case == "no_sys_net":
        sys_net = tmp_path / "absent"
    if case == "no_route_table":
        (proc_net / "route").unlink()
    assert expected in environment.network_paths(sys_net, proc_net, sys6)


def test_kernel_without_ipv6_has_no_ipv6_path(tmp_path):
    assert environment.network_paths(*tree(tmp_path, {"lo": "0x9"}, ipv6=None, ipv6_enabled=False)) == []


def test_contract_environment_cannot_be_removed_and_drops_operational_defaults(tmp_path):
    base = {"PATH": "/usr/bin", "BILLIEBOT_SITE_CONFIG": "/site.yaml", "BILLIEBOT_CALIBRATION_OVERRIDE": "/o.yaml",
            "BILLIEBOT_HOST_ROLE": "jetson", "BILLIEBOT_RUNTIME_DIR": "/run/x"}
    env = environment.contract_env(base)
    assert env[NON_PHYSICAL_ENV] == "1" and env["PATH"] == "/usr/bin"
    assert not set(environment.OPERATIONAL_ENV) & set(env)
    group = ProcessGroup(tmp_path, base)
    p = group.start("env", ["env"], env={NON_PHYSICAL_ENV: "", "BILLIEBOT_SITE_CONFIG": "/other.yaml"})
    assert p.wait(10) == 0
    out = dict(line.split("=", 1) for line in p.output().splitlines() if "=" in line)
    assert out[NON_PHYSICAL_ENV] == "1" and "BILLIEBOT_SITE_CONFIG" not in out
    group.close()


def test_non_operational_inputs_state_every_operational_input_absent():
    from billiebot_common.config.resolver import ABSENT, INPUT_OPTIONS
    assert set(environment.NON_OPERATIONAL_INPUTS) == set(INPUT_OPTIONS) - {"config_root", "output_dir", "host_role"}
    assert set(environment.NON_OPERATIONAL_INPUTS.values()) == {ABSENT}


# ------------------------------------------------------------------------------- authority oracle
def test_the_authority_oracle_ends_a_command_with_a_hold():
    """INC3-F02: a non-zero target after hold and release needs a command published after the hold."""
    from billiebot_tests.e2_harness.drivers import unauthorized

    def lease(t, effect):
        return {"t": t, "kind": "lease", "authorizes": effect == "grant", "effect": effect, "validity": 0.30}

    def command(t, authorizes=True):
        return {"t": t, "kind": "command", "authorizes": authorizes, "effect": ""}
    sent = [lease(0.0, "grant"), command(0.0), lease(0.10, "revoke"), command(0.10, False), lease(0.12, "grant")]
    assert unauthorized([(0.05, "m", (31, 31)), (0.11, "m", (0, 0))], sent, 0.05) == ([], 0.0)
    bad, _ = unauthorized([(0.20, "m", (31, 31))], sent, 0.05)
    assert [b[:2] for b in bad] == [(0.2, (31, 31))]
    assert unauthorized([(0.20, "m", (31, 31))], sent + [command(0.19)], 0.05) == ([], 0.0)


def test_the_record_of_a_reset_keeps_the_sequence_apart():
    """A trace written down by hand. What came before the poll that can show the reset and what came after it are never mixed."""
    command = lambda t, cmd, a="", b="": (t, "COMMAND", {"cmd": cmd, "argv1": a, "argv2": b})      # noqa: E731
    reply = lambda t, request, text, kind="REPLY": (t, kind, {"request": request, "text": text + "\r\n"})    # noqa: E731
    rows = [(0, "RESET", {"reason": "port_open_dtr"}), command(70, "m", "31", "31"), command(99, "e"), reply(99, "e", "900 900"),
            (100, "RESET", {"reason": "fault"}), (105, "APPLICATION_START", {}), command(140, "m", "31", "31"), reply(140, "m 31 31", "OK"),
            command(142, "e"), reply(142, "e", "20 20"), command(145, "m", "0", "0"), reply(145, "m 0 0", "OK", "REPLY_SUPPRESSED"),
            command(178, "e"), reply(178, "e", "35 35"), command(211, "e"), reply(211, "e", "35 35"),
            (646, "AUTO_STOP", {"moving_before": 0}), command(700, "m", "5", "0")]

    class Stopped:
        def summary(self):
            return {"wall_start_epoch_s": 1000.0}

        def events(self):
            return [{"t_us": t * 1000, "kind": kind, "detail": d} for t, kind, d in rows]
    r = after_reset(Stopped(), [(1000.05, "before"), (1000.1435, "FAULT_RESET")])
    assert (r["application_start"], r["last_target_before"], r["poll"]) == (5.0, -30.0, 42.0)
    assert r["targets_before_poll"] == [(40.0, (31, 31))] and r["zeros_before_poll"] == [] and r["zeros_after_poll"] == [45.0]
    assert r["targets_after_poll"] == [(600.0, (5, 0))] and r["zero_replies_sent"] == [] and r["zero_replies_lost"] == [45.0]
    assert r["auto_stop_of_a_target"] is None and r["last_measured_motion"] == 78.0 and r["driver"] == [(43.5, "FAULT_RESET")]
    assert r["zeros_after_poll_as_received"] == ["m 0 0"]
    # the same with the first part of the zero, ended by a CR before the next poll, and answered
    k = next(i for i, x in enumerate(rows) if x[0] == 145)
    rows[k:k + 2] = [command(176, "m", "0"), reply(176, "m 0", "OK")]
    r = after_reset(Stopped())
    assert (r["zeros_after_poll"], r["zeros_after_poll_as_received"], r["zero_replies_sent"], r["zero_replies_lost"]) == ([76.0], ["m 0"], [76.0], [])
    assert r["targets_after_poll"] == [(600.0, (5, 0))]


@pytest.mark.parametrize("k, cut", [(0, b""), (4, b"m 0 ")])
@pytest.mark.parametrize("fault", [None, b"3 31"], ids=["no-reply", "reset"])
def test_the_host_fault_cuts_the_zero_after_the_fault_and_no_other(tmp_path, k, cut, fault):
    """The sequence of 2026-12-29: the order is given, the driver withdraws for a reason of its own and writes a zero, starts again, and then the fault
    comes. That zero is written whole; the one after the fault is cut, once."""
    code = f"""
import json, os, pty, tty
from pathlib import Path
device, host = pty.openpty()
tty.setraw(host)
device = open(device, "r+b", buffering=0)          # not through the functions that the hook replaced
def exchange(request, reply=b"OK"):
    try:
        sent = os.write(host, request)
    except BlockingIOError:
        sent = 0
    if reply and sent == len(request):
        device.read(100)
        for part in (reply[:1], reply[1:] + b"\\r\\n"):   # a reply can come in pieces
            device.write(part)
            os.read(host, 100)
    return sent
exchange(b"e\\r", b"-900 850")
exchange(b"e\\r", None)                          # before the order: does not count
Path({str(tmp_path)!r}, "zero_write").write_text(json.dumps({{"bytes": {k}}}))
got = [exchange(b"e\\r", b"-930 880")]
got += [exchange(x) for x in (b"m 31 31\\r", b"m 0 0\\r", b"m 0 0\\r", b"m 31 31\\r")]
exchange(b"e\\r", {fault!r})
got += [exchange(x) for x in (b"m 31 31\\r", b"m 0 0\\r")]
got.append(exchange(b"m 0 0\\r"[{k}:]))            # the driver tries the rest of its line until its time is over
got += [exchange(x) for x in (b"e\\r", b"m 0 0\\r")]
print(got)
"""
    hook = Path(__file__).parents[1] / "e2/host_faults"
    env = {**os.environ, "E2_HOST_FAULTS": str(tmp_path), "PYTHONPATH": f"{hook}:{os.environ.get('PYTHONPATH', '')}"}
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [2, 8, 6, 6, 8, 8, k, 0, 2, 6]
    log = [json.loads(x) for f in tmp_path.glob("host-*.jsonl") for x in f.read_text().splitlines()]
    assert [x["write"].encode() for x in log if x.get("fault") == "zero_write"] == [cut] and not (tmp_path / "zero_write").exists()
