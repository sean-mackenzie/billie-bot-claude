"""E2: endpoint isolation, simulator lifecycle and harness cleanup (SW §31.3; V2-SIM-003; #104)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from billiebot_sim.isolation import EndpointError, open_validated, read_endpoint_record, validate_endpoint
from billiebot_tests.e2_harness import environment
from billiebot_tests.e2_harness.processes import DeadlineExceeded, wait_for
from billiebot_tests.e2_harness.simulators import SerialClient, start_simulator

HERE = Path(__file__).resolve().parent


def test_environment_is_non_physical(evidence):
    result = environment.check()
    assert all(v["ok"] for v in result.values()), result
    assert result["network"]["seen"] == []                     # loopback only: interfaces and every route
    with pytest.raises(environment.EnvironmentNotIsolated):
        environment.require_non_physical("PHYSICAL")


def test_every_subprocess_runs_under_the_non_physical_contract(procs, evidence):
    """The contract cannot be removed by a per-process override, and operational defaults are not inherited."""
    p = procs.start("env", ["env"], env={"BILLIEBOT_NON_PHYSICAL": "", "BILLIEBOT_SITE_CONFIG": "/somewhere/site.yaml",
                                         "BILLIEBOT_CALIBRATION_OVERRIDE": "/somewhere/override.yaml"})
    assert p.wait(10) == 0
    seen = dict(line.split("=", 1) for line in p.output().splitlines() if "=" in line)
    assert seen.get("BILLIEBOT_NON_PHYSICAL") == "1"
    assert not {k for k in seen if k in environment.OPERATIONAL_ENV}


def test_live_endpoint_is_accepted_aliases_and_foreign_ptys_are_not(procs, evidence, run_dir):
    sim = start_simulator(procs, "motor", device="motor_nano")
    evidence.scenario(sim)
    assert sim.validate() == sim.path
    rec = read_endpoint_record(sim.run_dir, "motor_nano")
    alias = run_dir / "ttyBillie"
    alias.symlink_to(sim.path)
    with pytest.raises(EndpointError):
        validate_endpoint(str(alias), {**rec, "path": str(alias)})
    m, s = os.openpty()
    try:
        foreign = os.ttyname(s)
        with pytest.raises(EndpointError):
            validate_endpoint(foreign, rec)                                  # not this run's endpoint
        st = os.fstat(s)
        with pytest.raises(EndpointError):                                   # simulator does not hold it
            validate_endpoint(foreign, {**rec, "path": foreign, "rdev": [os.major(st.st_rdev), os.minor(st.st_rdev)]})
    finally:
        os.close(s)
        os.close(m)
    with pytest.raises(EndpointError):
        read_endpoint_record(sim.run_dir, "sensor_nano")                     # wrong role


def test_killed_simulator_leaves_a_stale_endpoint_that_is_refused(procs, evidence):
    sim = start_simulator(procs, "motor", device="motor_nano")
    evidence.scenario(sim)
    rec = read_endpoint_record(sim.run_dir, "motor_nano")
    sim.process.kill()
    with pytest.raises(EndpointError):
        open_validated(sim.path, rec)
    assert not (sim.run_dir / "events.jsonl").exists()                      # a crash writes nothing at exit


def test_graceful_stop_writes_the_event_history(procs, evidence):
    sim = start_simulator(procs, "motor", device="motor_nano")
    evidence.scenario(sim)
    c = SerialClient(sim, 57600)
    time.sleep(1.2)
    c.write(b"x 3 200\r")                                                   # generic pin command
    assert c.read_until(b"\r\n", 1.0) == b"OK\r\n"
    c.close()
    assert sim.stop() == 0 and sim.process.stop_signal == "SIGTERM"
    kinds = [e["kind"] for e in sim.events()]
    assert "SCENARIO" in kinds and "UNMODELED_SIDE_EFFECT" in kinds
    summary = sim.summary()
    assert summary["data_source"] == "MOCK" and summary["transport"] == "linux-pty"
    with pytest.raises(EndpointError):
        sim.validate()


def test_missing_or_invalid_simulator_fails_closed(procs, evidence, run_dir):
    empty = run_dir / "nothing"
    empty.mkdir()
    with pytest.raises(EndpointError, match="missing simulator"):
        read_endpoint_record(empty, "motor_nano")
    bad = run_dir / "bad.yaml"
    bad.write_text("scenario_id: x\ndevice: motor_nano\nsynthetic: true\nconfig: {port: /dev/ttyUSB0}\n")
    with pytest.raises(AssertionError, match="exited"):
        start_simulator(procs, "bad", scenario=bad, timeout_s=10)


def test_simulator_refuses_a_reused_run_directory(procs, evidence):
    sim = start_simulator(procs, "motor", device="motor_nano")
    p = procs.start("second", [sys.executable, "-m", "billiebot_sim.serve", "--run-dir", str(sim.run_dir),
                               "--device", "motor_nano"])
    assert p.wait(15) != 0 and "nothing is replaced" in p.output()
    assert json.loads((sim.run_dir / "endpoint.json").read_text())["pid"] == sim.process.pid


def test_stop_escalates_to_sigkill_and_deadlines_raise(procs, evidence):
    stubborn = procs.start("stubborn", [sys.executable, "-c", "import signal, time\n"
                                        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('ready', flush=True)\n"
                                        "time.sleep(120)"])
    wait_for(lambda: "ready" in stubborn.output(), 10, "stubborn process start")
    t0 = time.monotonic()
    stubborn.stop(term_timeout_s=1.0)
    assert stubborn.stop_signal == "SIGKILL" and not stubborn.alive() and time.monotonic() - t0 < 5
    with pytest.raises(DeadlineExceeded):
        wait_for(lambda: False, 0.2, "nothing")


def test_a_failing_e2_test_fails_and_still_cleans_up(tmp_path, evidence):
    """Controlled failure: an inner E2 session whose test starts a simulator and then fails."""
    inner = tmp_path / "inner"
    inner.mkdir()
    (inner / "conftest.py").write_text((HERE / "conftest.py").read_text())
    (inner / "test_inner.py").write_text(textwrap.dedent("""
        from billiebot_tests.e2_harness.simulators import start_simulator

        def test_fails_after_starting_a_simulator(procs, tmp_path_factory):
            sim = start_simulator(procs, "motor", device="motor_nano")
            (tmp_path_factory.getbasetemp().parent / "inner_pid").write_text(str(sim.process.pid))
            assert False, "controlled failure"
    """))
    env = {k: v for k, v in os.environ.items() if k != "E2_OUTPUT_DIR"}
    junit = tmp_path / "inner.xml"
    (tmp_path / "bt").mkdir()
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:anyio", "-p", "no:cacheprovider",
                        f"--junit-xml={junit}", f"--basetemp={tmp_path / 'bt' / 'b'}", str(inner)],
                       capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 1, r.stdout[-2000:]
    assert "controlled failure" in r.stdout
    suite = ET.parse(junit).getroot()
    suite = suite if suite.tag == "testsuite" else suite.find("testsuite")
    assert (suite.get("failures"), suite.get("errors")) == ("1", "0")
    pid = int((tmp_path / "bt" / "inner_pid").read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
