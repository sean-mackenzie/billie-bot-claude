"""E1: Motor Nano RevB closed-loop behaviour (SW §13.6; diff_controller.h, ROSArduinoBridge.ino loop()).

Hand derivations use the firmware's declarations: Kp=20, Kd=12, Ki=0, Ko=50; `long Perror, output`;
`int input`; `output = (Kp*Perror - Kd*(input - PrevInput) + ITerm) / Ko` (C division truncates toward
zero); `output += p->output`; clamp at +-MAX_PWM (255) with ITerm frozen while clamped;
`unsigned long nextPID = PID_INTERVAL (33)` and `if (millis() > nextPID)`, so frames run at millis 34,
67, 100, 133, ...; `long lastMotorCommand = AUTO_STOP_INTERVAL (500)` against unsigned millis().
The firmware model is stepped alone (no wheel model) so encoder counts are set by the test.
"""

from conftest import FwHarness, booted_motor, cmd

from billiebot_sim.cint import u32
from billiebot_sim.motor_nano.firmware import MotorNanoFirmware
from billiebot_sim.events import EventLog

FRAMES = [34 + 33 * k for k in range(40)]


def outputs(h):
    return [p.output for p in h.fw.pid]


def test_first_pid_frame_at_millis_34_then_every_33_ms(fwh):
    fwh.send("m 10 10\r", 1)
    fwh.run(2, 33)
    assert fwh.fw.frames == 0
    fwh.pass_at(34)
    assert fwh.fw.frames == 1
    fwh.run(35, 66)
    assert fwh.fw.frames == 1
    fwh.pass_at(67)
    assert fwh.fw.frames == 2


def test_dead_band_negative_error_of_two_gives_no_output_under_c_truncation(fwh):
    fwh.send("m -2 -2\r", 1)
    fwh.run(2, FRAMES[9])
    # each frame: (20 * -2 - 0 + 0) / 50 = trunc(-0.8) = 0  (Python floor would give -1 per frame)
    assert outputs(fwh) == [0, 0]
    assert [d.signed_pwm for d in fwh.fw.drive] == [0, 0]


def test_negative_error_of_three_steps_by_minus_one_per_frame(fwh):
    fwh.send("m -3 -3\r", 1)
    fwh.run(2, FRAMES[2])
    # each frame: trunc(-60 / 50) = -1; floor division would give -2
    assert outputs(fwh) == [-3, -3]
    assert [d.signed_pwm for d in fwh.fw.drive] == [-3, -3]
    assert all(d.reverse for d in fwh.fw.drive)


def test_positive_dead_band(fwh):
    fwh.send("m 2 2\r", 1)
    fwh.run(2, FRAMES[5])
    assert outputs(fwh) == [0, 0]  # 40 / 50 = 0


def test_saturation_and_integral_freeze_with_ki(fwh):
    fwh.send("u 20:12:5:50\r", 1)
    fwh.send("m 100 100\r", 2)
    got = []
    for f in FRAMES[:6]:
        fwh.run(f - 32 if f > 34 else 3, f)
        got.append((fwh.fw.pid[0].output, fwh.fw.pid[0].ITerm))
    # num = 20*100 + ITerm; ITerm += 5*100 while unclamped
    assert got == [(40, 500), (90, 1000), (150, 1500), (220, 2000), (255, 2000), (255, 2000)]


def test_derivative_on_measurement_with_negative_truncation(fwh):
    fwh.send("m 10 10\r", 1)
    deltas = [6, 6, 12]
    got = []
    prev = 3
    for f, dlt in zip(FRAMES, deltas):
        fwh.run(prev, f - 1)
        fwh.fw.add_counts(0, dlt)
        fwh.fw.add_counts(1, dlt)
        fwh.pass_at(f)
        prev = f + 1
        got.append(fwh.fw.pid[0].output)
    # frame 1: input 6, Perror 4, (80 - 12*6)/50 = 8/50 = 0          -> 0
    # frame 2: input 6, Perror 4, (80 - 0)/50 = 1                    -> 1
    # frame 3: input 12, Perror -2, (-40 - 72)/50 = trunc(-2.24) = -2 -> -1  (floor: -3 -> -2)
    assert got == [0, 1, -1]


def test_controller_output_is_undriven_until_the_first_auto_stop_pass():
    fw = MotorNanoFirmware(EventLog("motor_nano", lambda: 0))
    assert fw.drive == [None, None]          # pins left as inputs by the bootloader until setMotorSpeeds
    fw.millis = 0
    fw.loop_pass()                           # 0 - 500 as unsigned is > 500: auto-stop drives zero
    assert [d.signed_pwm for d in fw.drive] == [0, 0]


def test_auto_stop_window_after_reset_and_after_1000_ms(fwh):
    firing = {}
    for m in (1, 250, 499, 500, 750, 1000, 1001, 5000):
        fwh.run(max(1, m - 1), m) if m > 1 else fwh.pass_at(1)
        firing[m] = fwh.fw.autostop_firing
    assert firing == {1: True, 250: True, 499: True, 500: False, 750: False, 1000: False, 1001: True,
                      5000: True}


def test_auto_stop_zeroes_the_drive_but_keeps_targets_and_pid_state(fwh):
    fwh.run(1, 1000)
    fwh.send("m 50 50\r", 1000)
    fwh.run(1001, 1500)
    before = outputs(fwh)
    assert before[0] > 0 and fwh.fw.drive[0].signed_pwm == before[0] and fwh.fw.moving == 1
    fwh.pass_at(1501)                         # 1501 - 1000 = 501 > 500
    assert [d.signed_pwm for d in fwh.fw.drive] == [0, 0] and fwh.fw.moving == 0
    fwh.run(1502, 1700)
    assert [p.TargetTicksPerFrame for p in fwh.fw.pid] == [50.0, 50.0]
    assert outputs(fwh) == before             # PrevInput is 0 with static encoders: no resetPID()
    assert len(fwh.fw.log.of_kind("AUTO_STOP")) == 2   # the reset window, then this one


def test_m_zero_zero_resets_pid_and_targets(fwh):
    fwh.send("m 50 50\r", 1)
    fwh.run(2, 200)
    fwh.send("m 0 0\r", 201)
    assert outputs(fwh) == [0, 0] and fwh.fw.moving == 0
    assert [p.TargetTicksPerFrame for p in fwh.fw.pid] == [0.0, 0.0]
    assert [d.signed_pwm for d in fwh.fw.drive] == [0, 0]


def test_o_drives_raw_pwm_clamped_and_is_auto_stopped(fwh):
    fwh.send("o 300 -300\r", 1)
    assert [d.signed_pwm for d in fwh.fw.drive] == [255, -255] and fwh.fw.moving == 0
    fwh.run(2, 501)
    assert [d.signed_pwm for d in fwh.fw.drive] == [255, -255]
    fwh.pass_at(502)
    assert [d.signed_pwm for d in fwh.fw.drive] == [0, 0]


def test_pid_frames_every_pass_after_nextpid_wraps_before_millis_does(fwh):
    # nextPID is unsigned long += 33; when it wraps past 2^32 while millis() has not, millis > nextPID
    # holds on every pass until millis() wraps too (reproduced firmware behaviour at ~49.7 days)
    fwh.fw.nextPID = 0xFFFFFFFF - 10
    start = fwh.fw.frames
    for m in range(0xFFFFFFFF - 5, 0xFFFFFFFF + 1):
        fwh.pass_at(m)
    assert fwh.fw.frames - start == 6
    assert fwh.fw.nextPID == u32(0xFFFFFFFF - 10 + 33 * 6)


def test_device_separates_ack_controller_output_and_encoder_movement():
    d = booted_motor()
    assert cmd(d, "m 30 30\r", 2) == b"OK\r\n"
    assert d.controller_output() == [0, 0] and d.encoder_counts == [0, 0]  # no PID frame yet
    d.advance(300_000)
    out = d.controller_output()
    assert out[0] > 0 and out == out[::-1]
    assert d.encoder_counts[0] > 0
    d.advance(300_000)                        # auto-stop: drive zero, the wheel coasts down
    assert d.controller_output() == [0, 0]


def test_reset_returns_to_reset_state_and_undriven_outputs():
    d = booted_motor()
    cmd(d, "m 30 30\r", 300)
    cmd(d, "u 1:2:3:4\r")
    d.reset("test")
    assert d.controller_output() == [None, None]
    while d.state == "BOOT":
        d.advance(1000)
    # at application start: counts, gains and PID state are the firmware's reset state. A wheel still
    # coasting from before the reset keeps turning and its counts are counted from zero afterwards.
    assert d.fw.enc == [0, 0] and (d.fw.Kp, d.fw.Kd, d.fw.Ki, d.fw.Ko) == (20, 12, 0, 50)
    assert d.fw.moving == 0 and [p.TargetTicksPerFrame for p in d.fw.pid] == [0.0, 0.0]
