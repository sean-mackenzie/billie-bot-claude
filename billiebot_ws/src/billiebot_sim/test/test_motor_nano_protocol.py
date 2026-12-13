"""E1: Motor Nano RevB serial protocol conformance (SW §12.3; ROSArduinoBridge.ino runCommand()/loop()).

Expected replies are the firmware's Serial.println() text plus CR LF. References are to
firmware/motor_nano/RevB/ROSArduinoBridge/ROSArduinoBridge.ino unless stated.
"""

from conftest import BOOT_MS, booted_motor, cmd

from billiebot_sim.events import UNDEFINED_BEHAVIOUR, UNMODELED_SIDE_EFFECT
from billiebot_sim.motor_nano.device import MotorNanoDevice


def test_baud_query_and_reset_state_encoders():
    d = booted_motor()
    assert cmd(d, "b\r") == b"57600\r\n"          # case GET_BAUDRATE: Serial.println(BAUDRATE)
    assert cmd(d, "e\r") == b"0 0\r\n"            # encoders zero after reset (left, then right)


def test_unknown_servo_and_empty_commands_reply_invalid_command():
    d = booted_motor()
    for text in ("z\r", "s 1 90\r", "t 1\r", "\r", "E\r"):
        assert cmd(d, text) == b"Invalid Command\r\n", text  # default:; USE_SERVOS undefined; cmd 0


def test_only_carriage_return_terminates_and_lf_becomes_the_next_command_letter():
    d = booted_motor()
    assert cmd(d, "b\n") == b""                    # LF does not terminate a command
    assert cmd(d, "\r") == b"Invalid Command\r\n"  # ... it became command letter '\n'
    # "e\r\n": the LF after CR is stored as the next command letter, then overwritten by 'b'
    assert cmd(d, "e\r\nb\r") == b"0 0\r\n57600\r\n"
    # "e\r\n" followed by a bare CR: the LF is executed as a command
    assert cmd(d, "e\r\n\r") == b"0 0\r\nInvalid Command\r\n"


def test_last_letter_wins_and_extra_fields_are_appended_to_argv2():
    d = booted_motor()
    assert cmd(d, "eb\r") == b"57600\r\n"          # every byte at arg 0 replaces cmd
    assert cmd(d, "m 10 20 30\r") == b"OK\r\n"     # arg == 2 ignores spaces: argv2 = "2030"
    ev = d.log.of_kind("COMMAND")[-1].detail
    assert (ev["arg1"], ev["arg2"]) == (10, 2030)
    assert cmd(d, "m  0 7\r") == b"OK\r\n"         # double space: argv1 empty, argv2 = "07"
    ev = d.log.of_kind("COMMAND")[-1].detail
    assert (ev["argv1"], ev["arg1"], ev["arg2"]) == ("", 0, 7)


def test_no_echo_no_checksum_ok_is_only_a_parse_acknowledgement():
    d = booted_motor()
    assert cmd(d, "m 5 5\r") == b"OK\r\n"
    assert cmd(d, "o 0 0\r") == b"OK\r\n"
    assert cmd(d, "r\r") == b"OK\r\n"
    assert cmd(d, "u 20:12:0:50\r") == b"OK\r\n"


def test_signed_32_bit_counts_left_first():
    d = booted_motor()
    d.fw.enc = [5, -7]
    assert cmd(d, "e\r") == b"5 -7\r\n"
    d.fw.enc = [2**31 - 1, 0]
    d.fw.add_counts(0, 1)                          # volatile long wraps
    assert cmd(d, "e\r") == b"-2147483648 0\r\n"


def test_r_zeroes_counts_and_pid_but_not_moving_or_the_autostop_timer():
    d = booted_motor()
    cmd(d, "m 20 20\r", 200)
    assert d.encoder_counts != [0, 0]
    last = d.fw.lastMotorCommand
    assert cmd(d, "r\r", 2) == b"OK\r\n"
    assert d.fw.moving == 1 and d.fw.lastMotorCommand == last        # RESET_ENCODERS: no timer reset
    assert [p.TargetTicksPerFrame for p in d.fw.pid] == [0.0, 0.0]  # resetPID() zeroes the targets


def test_u_sets_gains_in_order_p_d_i_o():
    d = booted_motor()
    cmd(d, "u 7:6:5:4\r")
    assert (d.fw.Kp, d.fw.Kd, d.fw.Ki, d.fw.Ko) == (7, 6, 5, 4)
    cmd(d, "u 1::2\r")                             # strtok_r skips empty fields: 2 values
    assert (d.fw.Kp, d.fw.Kd, d.fw.Ki, d.fw.Ko) == (1, 2, 5, 4)
    assert d.log.of_kind(UNDEFINED_BEHAVIOUR)      # pid_args[2..3] uninitialized: flagged, not invented


def test_argument_overflow_is_flagged_not_silently_accepted():
    d = booted_motor()
    cmd(d, "m 12345678901234567 1\r")
    kinds = [e.detail["what"] for e in d.log.of_kind(UNDEFINED_BEHAVIOUR)]
    assert any("argv overflow" in k for k in kinds) and any("atoi overflow" in k for k in kinds)


def test_generic_pin_commands_reply_but_have_no_simulated_side_effect():
    d = booted_motor()
    assert cmd(d, "x 3 200\r") == b"OK\r\n"        # analogWrite on D3 = IN1 on the robot (HF-01)
    assert cmd(d, "w 9 1\r") == b"OK\r\n"
    assert cmd(d, "c 10 1\r") == b"OK\r\n"
    assert cmd(d, "a 0\r") == b"0\r\n"             # configured value, not a battery reading (HF-08)
    assert cmd(d, "d 2\r") == b"0\r\n"
    d.advance(200_000)
    assert d.controller_output() == [0, 0] and d.encoder_counts == [0, 0]
    funcs = [e["detail"]["function"] for e in d.unmodeled_commands]
    assert funcs == ["analogWrite", "digitalWrite", "pinMode", "analogRead", "digitalRead"]
    assert len(d.log.of_kind(UNMODELED_SIDE_EFFECT)) == 5


def test_ping_blocks_the_loop_then_replies_and_rx_buffer_holds_63_bytes():
    d = booted_motor()
    frames = d.fw.frames
    d.write(b"p 5\r")
    d.advance(500_000)
    assert d.read() == b"" and d.fw.frames == frames   # pulseIn() blocks: no PID frame, no reply
    d.write(b"b\r" * 50)                                # 100 bytes into a 64-byte ring (63 usable)
    d.advance(600_000)
    out = d.read()
    assert out.startswith(b"0\r\n")                     # Ping() of an unconnected pin -> 0
    assert out.count(b"57600\r\n") == 31                # 63 bytes kept = 31 complete "b\r" + one 'b'
    assert d.log.of_kind("RX_OVERFLOW")[0].detail["dropped"] == 37
    assert d.fw.frames > frames


def test_bytes_during_boot_are_discarded_and_nothing_is_sent():
    d = MotorNanoDevice({"boot_silent_ms": BOOT_MS})
    d.advance_to(50_000)
    d.write(b"b\r")
    d.advance_to(BOOT_MS * 1000 + 50_000)
    assert d.read() == b"" and d.discarded_rx == 2
    assert cmd(d, "b\r") == b"57600\r\n"


def test_output_is_paced_at_the_line_rate():
    d = booted_motor()
    d.write(b"e\r")
    d.advance(1000)   # the command runs at the next 1 ms pass; at 57600 baud a byte is 173.6 us
    first = d.read()
    d.advance(5000)
    assert 0 < len(first) < 5 and first + d.read() == b"0 0\r\n"
