"""E2: device simulators through Linux PTYs (SW §12.3, §12.4, §31.4; #102, #104).

A real host-side serial client (termios, raw mode, select) talks to the simulator processes. These
results show the simulators and the transport, not a driver (see test_e2_motor_nano_driver.py and
test_e2_sensor_nano_driver.py) and not the devices.
PTY limits (no USB, DTR, electrical behaviour or baud timing) are listed in billiebot_sim/README.md.
"""

from __future__ import annotations

import importlib.util
import os
import time
from pathlib import Path

from ament_index_python.packages import get_package_share_directory

from billiebot_tests.e2_harness.simulators import SerialClient, start_simulator


def _reference_decoder():
    """billiebot_sim's test-only decoder, loaded from its source file. It shares no code with the
    production decoder (billiebot_base) or with the simulator's emitter."""
    path = Path(os.environ.get("BILLIEBOT_CONFIG_ROOT", "/repo")) / "billiebot_ws/src/billiebot_sim/test/reference_decoder.py"
    spec = importlib.util.spec_from_file_location("sensor_nano_reference_decoder", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


decode = _reference_decoder().decode

SCENARIOS = Path(get_package_share_directory("billiebot_sim")) / "scenarios"
BOOT_S = 1.0  # SYNTHETIC boot interval of the shipped scenarios


def booted_client(sim, baud=57600):
    c = SerialClient(sim, baud)
    time.sleep(BOOT_S + 0.2)
    return c


def test_motor_nano_boot_silence_then_contract_replies(procs, evidence):
    sim = start_simulator(procs, "motor", scenario=SCENARIOS / "motor_nano_nominal.yaml")
    evidence.scenario(sim)
    c = SerialClient(sim, 57600)
    c.write(b"b\r")                                     # during the boot interval: discarded
    assert c.read_for(0.6) == b""
    time.sleep(BOOT_S - 0.4)
    c.write(b"b\r")
    assert c.read_until(b"\r\n", 1.0) == b"57600\r\n"
    c.write(b"e\r")
    assert c.read_until(b"\r\n", 1.0) == b"0 0\r\n"
    c.write(b"z\r")
    assert c.read_until(b"\r\n", 1.0) == b"Invalid Command\r\n"
    c.close()


def test_fragmented_writes_partial_reads_and_motion(procs, evidence):
    sim = start_simulator(procs, "motor", scenario=SCENARIOS / "motor_nano_nominal.yaml")
    evidence.scenario(sim)
    c = booted_client(sim)
    for b in b"m 20 20\r":                               # one byte at a time, 20 ms apart
        c.write(bytes([b]))
        time.sleep(0.02)
    assert c.read_until(b"\r\n", 1.0) == b"OK\r\n"
    time.sleep(0.3)
    c.write(b"e\r")
    reply = c.read_until(b"\r\n", 1.0)
    left, right = (int(v) for v in reply.split())
    assert left > 0 and right > 0                       # synthetic wheels moved under the firmware PID
    assert len(c.chunks) >= len(b"OK\r\n") + len(reply)  # the client reassembled byte-wise reads
    c.close()


def test_every_open_resets_the_device(procs, evidence):
    sim = start_simulator(procs, "motor", scenario=SCENARIOS / "motor_nano_nominal.yaml")
    evidence.scenario(sim)
    c = booted_client(sim)
    c.write(b"m 20 20\r")
    c.read_until(b"\r\n", 1.0)
    time.sleep(0.3)
    c.write(b"e\r")
    assert c.read_until(b"\r\n", 1.0) != b"0 0\r\n"
    c.close()
    time.sleep(0.2)
    c = booted_client(sim)                              # reset on open (SW §12.3): counts back to zero
    c.write(b"e\r")
    assert c.read_until(b"\r\n", 1.0) == b"0 0\r\n"
    c.close()
    sim.stop()
    kinds = [e["kind"] for e in sim.events()]
    assert kinds.count("CONNECT") == 2 and kinds.count("DISCONNECT") >= 1 and kinds.count("RESET") >= 3


def test_reply_faults_are_observable_as_timeouts_and_corruption(procs, evidence):
    sim = start_simulator(procs, "motor", scenario=SCENARIOS / "motor_nano_link_faults.yaml")
    evidence.scenario(sim)
    c = booted_client(sim)
    got = []
    for n in range(1, 8):
        c.write(b"b\r")
        r = c.read_until(b"\r\n", 0.2)
        if r is None:
            r = c.read_until(b"\r\n", 0.6)              # late reply arrives; a missing one never does
            got.append(("late", r) if r is not None else ("none", None))
        else:
            got.append(("ok", r))
    assert got[2][0] == "late" and got[2][1] == b"57600\r\n"          # command 3: 300 ms late
    assert got[4] == ("none", None)                                    # command 5: no reply
    assert got[6][0] == "ok" and got[6][1] != b"57600\r\n"             # command 7: corrupted
    assert all(g == ("ok", b"57600\r\n") for i, g in enumerate(got) if i in (0, 1, 3, 5))
    c.close()
    sim.stop()
    activated = [e["detail"]["fault"] for e in sim.events() if e["kind"] == "FAULT_ACTIVATED"]
    assert activated[:3] == ["late_reply", "no_reply", "corrupted_reply"]


def test_sensor_nano_stream_through_a_pty(procs, evidence):
    sim = start_simulator(procs, "sensor", scenario=SCENARIOS / "sensor_nano_nominal.yaml")
    evidence.scenario(sim)
    c = SerialClient(sim, 115200)
    raw = c.read_for(4.0)
    c.close()
    recs, errors, stats = decode(raw)
    assert not errors
    assert recs[0][0] == "S" and recs[0][1].seq == 0
    assert stats.crc_errors == stats.sequence_gaps == stats.stream_restarts == 0
    imu = [r.t_us for k, r in recs if k == "I"]
    assert len(imu) >= 50 and {b - a for a, b in zip(imu, imu[1:])} == {20_000}


def test_sensor_nano_stream_faults_through_a_pty(procs, evidence):
    sim = start_simulator(procs, "sensor", scenario=SCENARIOS / "sensor_nano_stream_faults.yaml")
    evidence.scenario(sim)
    c = SerialClient(sim, 115200)
    raw = c.read_for(9.0)
    c.close()
    _, errors, stats = decode(raw)
    assert stats.sequence_gaps == 2 and stats.records_missed == 2       # the corrupted line + the lost record
    assert stats.stream_restarts == 1                                    # the reset fault at 6 s
    sim.stop()
    events = sim.events()
    failed = [e for e in events if e["kind"] == "SAMPLE_FAILED"]
    assert len(failed) == 3 and all(not e["detail"]["seq_consumed"] for e in failed)
    assert [e["kind"] for e in events].count("CRC_ERROR_INJECTED") == 1
    # A reset that interrupts a line leaves a fragment that joins the first line after the boot: one more
    # damaged line at the host (a CRC failure, or a malformed frame if the cut was inside the CRC field).
    # Whether a line was in flight depends on wall-clock timing.
    reset = next(e for e in events if e["kind"] == "RESET" and e["detail"]["reason"] == "fault")
    truncated = 1 if reset["detail"]["pending_tx_discarded"] else 0
    assert len(errors) == 1 + truncated and stats.crc_errors >= 1


def test_baud_mismatch_yields_no_valid_record(procs, evidence):
    sim = start_simulator(procs, "sensor", device="sensor_nano")
    evidence.scenario(sim)
    c = SerialClient(sim, 57600)
    raw = c.read_for(3.5)
    c.close()
    assert decode(raw)[0] == []
    sim.stop()
    assert any(e["kind"] == "BAUD_MISMATCH" for e in sim.events())
