"""E1: Motor Nano fault injection (SW §31.4) - deterministic, scheduled, recorded."""

import pytest

from conftest import booted_motor, cmd

from billiebot_sim.faults import FaultError


def test_no_reply_suppresses_the_reply_but_the_command_executes():
    d = booted_motor(faults=[{"fault": "no_reply", "trigger": {"at_command": 2}, "clear": {"count": 1}}])
    assert cmd(d, "e\r") == b"0 0\r\n"
    assert cmd(d, "m 20 20\r") == b""
    assert d.fw.moving == 1                                   # executed
    assert cmd(d, "b\r") == b"57600\r\n"                      # cleared after one application
    kinds = [e.kind for e in d.log.events]
    assert kinds.count("FAULT_ACTIVATED") == 1 and kinds.count("FAULT_CLEARED") == 1


def test_no_reply_can_be_limited_to_one_request_and_every_reply_names_its_command():
    d = booted_motor(faults=[{"fault": "no_reply", "trigger": {"at_command": 2}, "params": {"request": "m 0 0"}},
                             {"fault": "late_reply", "trigger": {"at_command": 2}, "params": {"delay_ms": 50}}])
    assert cmd(d, "m 0 0\r") == b"OK\r\n"                     # not active yet
    d.write(b"m 20 20\rm 0 0\re\r")                           # executed in one pass; the second one is not answered
    d.advance(100_000)
    assert d.read() == b"OK\r\n0 0\r\n" and d.fw.moving == 0
    seen = [(e.kind, e.detail["command"], e.detail["request"]) for e in d.log.events if e.kind.startswith("REPLY")]
    assert seen == [("REPLY", 1, "m 0 0"), ("REPLY", 2, "m 20 20"), ("REPLY_SUPPRESSED", 3, "m 0 0"), ("REPLY", 4, "e")]


def test_late_reply_delays_and_queues_later_replies():
    d = booted_motor(faults=[{"fault": "late_reply", "trigger": {"at_command": 1}, "clear": {"count": 1},
                              "params": {"delay_ms": 300}}])
    d.write(b"b\r")
    d.advance(100_000)
    assert d.read() == b""
    d.write(b"e\r")
    d.advance(100_000)
    assert d.read() == b""                                    # in-order: queued behind the late reply
    d.advance(150_000)
    assert d.read() == b"57600\r\n0 0\r\n"


@pytest.mark.parametrize("mode,check", [
    ("truncate", lambda out: out == b"57600"),
    ("bitflip", lambda out: out != b"57600\r\n" and len(out) == 7 and out.endswith(b"\r\n")),
    ("garbage", lambda out: out != b"57600\r\n" and out.endswith(b"\r\n")),
])
def test_corrupted_reply_modes_are_deterministic(mode, check):
    def run():
        d = booted_motor(faults=[{"fault": "corrupted_reply", "trigger": {"at_command": 1},
                                  "clear": {"count": 1}, "params": {"mode": mode}}], seed=11)
        return cmd(d, "b\r"), d
    out, d = run()
    assert check(out)
    assert run()[0] == out                                    # same seed, same corruption
    assert d.log.of_kind("REPLY_CORRUPTED")[0].detail["mode"] == mode


def test_torn_encoder_count_mixes_bytes_of_the_old_and_new_value():
    d = booted_motor(faults=[{"fault": "torn_encoder_count", "trigger": {"at_command": 1}, "clear": {"count": 1},
                              "params": {"wheel": "left", "preset": 0x0000FFFF, "step": 1, "split_bytes": 2}}])
    # old 0x0000FFFF, new 0x00010000; low 2 bytes read before the ISR (0xFFFF), high 2 after (0x0001)
    assert cmd(d, "e\r") == b"131071 0\r\n"                   # 0x0001FFFF
    assert cmd(d, "e\r") == b"65536 0\r\n"                    # the count itself is consistent
    torn = d.log.of_kind("TORN_READ")[0].detail
    assert (torn["before"], torn["after"], torn["reported"]) == (0xFFFF, 0x10000, 0x1FFFF)


def test_torn_read_downward_across_a_byte_boundary():
    d = booted_motor(faults=[{"fault": "torn_encoder_count", "trigger": {"at_command": 1}, "clear": {"count": 1},
                              "params": {"wheel": "right", "preset": 256, "step": -1, "split_bytes": 1}}])
    # old 0x00000100, new 0x000000FF; low byte old (0x00), upper bytes new (0x000000) -> 0
    assert cmd(d, "e\r") == b"0 0\r\n"
    assert cmd(d, "e\r") == b"0 255\r\n"


def test_reset_during_operation_is_silent_then_back_in_reset_state():
    d = booted_motor(faults=[{"fault": "reset", "trigger": {"at_us": 400_000}, "params": {"boot_silent_ms": 1000}}])
    cmd(d, "m 30 30\r", 250)
    assert d.encoder_counts[0] > 0
    d.advance_to(400_000)
    assert d.state == "BOOT" and d.controller_output() == [None, None]
    assert cmd(d, "b\r", 50) == b""                           # discarded during the boot interval
    d.advance_to(1_399_000)
    assert d.state == "BOOT"                                   # the fault's 1000 ms boot interval
    d.advance_to(1_420_000)                                    # the wheel stopped during the boot
    assert cmd(d, "e\r") == b"0 0\r\n"
    assert len(d.log.of_kind("RESET")) == 2                   # power on, then the fault


def test_wrong_role_presents_a_sensor_nano_that_a_57600_client_sees_as_noise():
    d = booted_motor(faults=[{"fault": "wrong_role", "trigger": {"at_us": 120_000}}])
    d.connected = False
    d.connect(client_baud=57600)
    d.advance_to(2_500_000)
    noise = d.read()
    assert noise and b"57600" not in noise and b"S,0," not in noise
    d.disconnect()
    d.connect(client_baud=115200)                              # an open resets the impostor too
    d.advance(2_500_000)
    text = d.read()
    assert b"S,0," in text and b"\nI," in text
    assert cmd(d, "b\r") == b"" or b"57600" not in d.read()   # it reads no input


def test_reversed_feedback_sign_makes_the_firmware_pid_run_away():
    d = booted_motor(faults=[{"fault": "reversed_feedback_sign", "trigger": {"at_us": 0},
                              "params": {"wheel": "left"}}])
    for _ in range(6):                                        # keep commanding (no auto-stop)
        cmd(d, "m 20 20\r", 200)
    out = d.controller_output()
    assert out[0] == 255 and out[1] < 255                     # positive feedback saturates the left wheel
    assert d.encoder_counts[0] < 0 < d.encoder_counts[1]


def test_unknown_fault_or_parameter_is_rejected():
    with pytest.raises(FaultError):
        booted_motor(faults=[{"fault": "explode", "trigger": {"at_us": 0}}])
    with pytest.raises(FaultError):
        booted_motor(faults=[{"fault": "late_reply", "trigger": {"at_us": 0}, "params": {"delay": 1}}])
