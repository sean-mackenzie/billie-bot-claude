"""E1: Sensor Nano protocol, schedule and fault conformance (SW §12.4; firmware/sensor_nano/sensor_nano.ino).

Every emitted line is decoded by reference_decoder.py, a test-only decoder that shares no code with the
emitter under test or with the production decoder of billiebot_base. Expected values are
derived from the firmware source: periods 20/100/200/500/1000 ms; one shared uint32 sequence;
uint32 micros() time stamps; the S record formed at the end of setup() with seq 0.
Synthetic configuration used here: setup() lasts 900 ms, loop() passes every 250 us.
"""

import pytest

from reference_decoder import decode as parse, reference_crc

from billiebot_sim.sensor_nano.device import SensorNanoDevice
from billiebot_sim.sensor_nano.framing import CRC_CHECK_VALUE, crc16_ccitt_false, frame

BOOT_MS = 100
SETUP_US = 900_000
APP0 = BOOT_MS * 1000  # simulation time at which setup() starts


def device(config=None, faults=None, seed=0):
    return SensorNanoDevice({"boot_silent_ms": BOOT_MS, **(config or {})}, faults, seed)


def lines_until(d, t_us):
    d.advance_to(t_us)
    d.advance(50_000)  # let the line-rate pacing drain (5 records due at once: ~250 bytes, 22 ms)
    return d.read()


@pytest.mark.parametrize("data", [b"123456789", b"", b"A", b"S,0,900000,1,1,12,0,0,0,0,0", bytes(range(256))])
def test_crc16_ccitt_false_vectors(data):
    assert crc16_ccitt_false(data) == reference_crc(data)


def test_crc_check_value_is_0x29b1():
    assert CRC_CHECK_VALUE == 0x29B1 == crc16_ccitt_false(b"123456789")
    assert frame("X,1") == b"X,1*%04X\n" % reference_crc(b"X,1")


def test_boot_silence_then_startup_status_record_with_seq_zero():
    d = device()
    d.advance_to(APP0 + SETUP_US - 1000)
    assert d.read() == b""                                     # bootloader and setup(): nothing sent
    recs, errors, _ = parse(lines_until(d, APP0 + SETUP_US))
    assert not errors
    kind, first = recs[0]
    assert kind == "S" and first.seq == 0 and first.t_us == SETUP_US
    assert (first.bno_ok, first.bmp_ok, first.fusion_mode) == (1, 1, 12)
    assert (first.i2c_errors, first.imu_read_errors, first.reinits) == (0, 0, 0)


def test_rates_shared_sequence_and_monotonic_time_over_ten_seconds():
    d = device()
    recs, errors, stats = parse(lines_until(d, APP0 + SETUP_US + 10_000_000))
    assert not errors and stats.sequence_gaps == 0 and stats.stream_restarts == 0
    assert [r.seq for _, r in recs] == list(range(len(recs)))  # one counter for every type
    times = [r.t_us for _, r in recs]
    assert times == sorted(times)
    window = [k for k, r in recs if SETUP_US < r.t_us <= SETUP_US + 10_000_000]
    counts = {k: window.count(k) for k in "IMBPS"}
    assert counts == {"I": 500, "M": 100, "B": 50, "P": 20, "S": 10}
    imu = [r.t_us for k, r in recs if k == "I"]
    assert {b - a for a, b in zip(imu, imu[1:])} == {20_000}


def test_record_contents_and_conversions():
    d = device()
    recs, _, _ = parse(lines_until(d, APP0 + SETUP_US + 1_000_000))
    i = next(r for k, r in recs if k == "I")
    assert abs(i.qw ** 2 + i.qz ** 2 - 1) < 1e-3 and i.qx == i.qy == 0.0
    assert i.gz == pytest.approx(0.1004, abs=1e-4)               # round(5.7296 dps * 16) / 16 in rad/s
    assert (i.ax, i.ay, i.az) == (0.0, 0.0, 9.81)                 # 981 / 100
    assert (i.cal_sys, i.cal_gyr, i.cal_acc, i.cal_mag) == (3, 3, 3, 3)
    m = next(r for k, r in recs if k == "M")
    assert (m.mx, m.my, m.mz) == (20.0, 5.0, -40.0)               # raw / 16 uT
    p = next(r for k, r in recs if k == "P")
    assert (p.pressure_pa, p.temperature_c) == (101325.0, 22.5)
    b = next(r for k, r in recs if k == "B")
    assert b.adc_mean == 700.0                                     # raw ADC count, no voltage meaning


def test_battery_mean_covers_every_sample_since_the_previous_record():
    # step to 800 counts between two B records (B at 1.1, 1.3, 1.5 s after reset): 400 samples each side
    d = device({"sources": {"adc_steps": [(1_200_100, 800)]}})
    recs, _, _ = parse(lines_until(d, APP0 + 1_600_000))
    assert [r.adc_mean for k, r in recs if k == "B"] == [700.0, 750.0, 800.0]


def test_crc_self_check_failure_line_precedes_the_startup_record():
    d = device(faults=[{"fault": "crc_self_check_failure", "trigger": {"at_us": 0}}])
    raw = lines_until(d, APP0 + SETUP_US)
    assert raw.startswith(b"E,crc16_self_check_failed\r\nS,0,")


def test_reset_restarts_sequence_and_time():
    d = device(faults=[{"fault": "reset", "trigger": {"at_us": 3_000_000}}])
    recs, errors, stats = parse(lines_until(d, 3_000_000 + APP0 + SETUP_US + 500_000))
    assert not errors and stats.stream_restarts == 1
    restart = next(n for n, (_, r) in enumerate(recs) if n and r.seq == 0)
    assert recs[restart][0] == "S" and recs[restart][1].t_us == SETUP_US


def test_micros_and_sequence_rollover():
    d = device({"micros_offset_us": 2**32 - SETUP_US - 1_000_000, "seq_offset": 2**32 - 3})
    recs, errors, stats = parse(lines_until(d, APP0 + SETUP_US + 2_000_000))
    seqs = [r.seq for _, r in recs]
    assert seqs[:4] == [2**32 - 3, 2**32 - 2, 2**32 - 1, 0]
    assert stats.sequence_gaps == 0 and stats.stream_restarts == 0 and stats.micros_rollovers == 1
    assert d.log.of_kind("TEST_PRESET")


def test_transport_loss_is_a_sequence_gap_but_a_sample_failure_is_not():
    lost = device(faults=[{"fault": "sequence_gap", "trigger": {"at_record": 20}, "clear": {"count": 1}}])
    recs, _, stats = parse(lines_until(lost, APP0 + SETUP_US + 1_000_000))
    assert stats.sequence_gaps == 1 and stats.records_missed == 1
    failed = device(faults=[{"fault": "imu_read_failure", "trigger": {"at_us": APP0 + SETUP_US + 300_000},
                             "clear": {"count": 3}}])
    recs2, _, stats2 = parse(lines_until(failed, APP0 + SETUP_US + 1_000_000))
    assert stats2.sequence_gaps == 0 and stats2.records_missed == 0       # no seq consumed
    imu = [r.t_us for k, r in recs2 if k == "I"]
    assert sorted({b - a for a, b in zip(imu, imu[1:])}) == [20_000, 80_000]  # a 3-sample hole in time
    last_status = [r for k, r in recs2 if k == "S"][-1]
    assert last_status.imu_read_errors == 3 and last_status.i2c_errors == 0


def test_crc_error_consumes_a_sequence_number():
    d = device(faults=[{"fault": "crc_error", "trigger": {"at_record": 10}, "clear": {"count": 1}}], seed=3)
    recs, errors, stats = parse(lines_until(d, APP0 + SETUP_US + 1_000_000))
    assert [e[0] for e in errors] == ["crc"] and stats.crc_errors == 1
    assert stats.sequence_gaps == 1 and stats.records_missed == 1           # the corrupted line's seq


def test_reinitialization_pause_blocks_every_record_and_is_reported():
    t_fault = APP0 + SETUP_US + 1_000_000
    d = device(faults=[{"fault": "reinit_pause", "trigger": {"at_us": t_fault}}])
    recs, errors, stats = parse(lines_until(d, APP0 + 8_000_000))
    assert not errors and stats.sequence_gaps == 0
    attempt = d.log.of_kind("REINITIALIZATION")[0].detail
    assert attempt["attempt"] == 1 and attempt["bno"] and attempt["blocked_us"] == 1_000_000
    # micros() of the attempt: the 5 s cool-down from 0, after >= 25 failures; then 1 s with no record
    times = [r.t_us for _, r in recs]
    gaps = [(a, b) for a, b in zip(times, times[1:]) if b - a >= 1_000_000]
    assert len(gaps) == 1 and gaps[0][0] < 5_000_000 <= gaps[0][1] - 1_000_000 + 250
    after = [k for k, r in recs if r.t_us >= gaps[0][1]][:3]
    assert set(after) >= {"B", "S"}                                         # not re-armed: fire at once
    status = [r for k, r in recs if k == "S"][-1]
    assert status.reinits == 1 and status.bno_ok == 1
    stuck = [r for k, r in recs if k == "S" and t_fault - APP0 + 100_000 < r.t_us < gaps[0][0]]
    assert stuck and all(s.bno_ok == 0 and s.fusion_mode == 0x3D for s in stuck)   # read8() bug


def test_rate_change_and_frozen_values():
    d = device(faults=[{"fault": "rate_change", "trigger": {"at_us": 0}, "params": {"record": "I", "period_us": 40_000}},
                       {"fault": "frozen_value", "trigger": {"at_us": 0}, "params": {"records": ["I"]}}])
    recs, _, _ = parse(lines_until(d, APP0 + SETUP_US + 2_000_000))
    imu = [r for k, r in recs if k == "I"]
    assert {b.t_us - a.t_us for a, b in zip(imu, imu[1:])} == {40_000}
    assert len({(r.qw, r.qz) for r in imu}) == 1 and len({r.seq for r in imu}) == len(imu)


def test_adc_out_of_range_is_carried_with_a_valid_crc():
    d = device(faults=[{"fault": "adc_out_of_range", "trigger": {"at_us": 0}, "clear": {"count": 1},
                        "params": {"value": 1100.0}}])
    recs, errors, _ = parse(lines_until(d, APP0 + SETUP_US + 500_000))
    assert not errors
    assert [r.adc_mean for k, r in recs if k == "B"][:2] == [1100.0, 700.0]


@pytest.mark.parametrize("fault, params, lost", [
    ("truncated", {}, 2), ("truncated", {"bytes": 1}, 2), ("truncated", {"bytes": 500}, 2),       # 500: only the LF is missing
    ("interleaved", {}, 2), ("interleaved", {"mode": "alternate"}, 2)])
def test_broken_framing_loses_exactly_the_records_involved(fault, params, lost):
    """The reference decoder accepts nothing of the damaged lines and is in step again with the next complete line."""
    d = device(faults=[{"fault": fault, "trigger": {"at_record": 20}, "clear": {"count": 1}, "params": params}])
    raw = lines_until(d, APP0 + SETUP_US + 1_000_000)
    recs, errors, stats = parse(raw)
    clean, _, _ = parse(lines_until(device(), APP0 + SETUP_US + 1_000_000))
    seqs = [r.seq for _, r in recs]
    assert (stats.sequence_gaps, stats.records_missed) == (1, lost) and sorted(set(range(max(seqs))) - set(seqs)) == [19, 20]
    assert len(errors) == {"truncated": 1, "interleaved": 2}[fault]
    good = {r.seq: vars(r) for _, r in clean}
    assert all(vars(r) == good[r.seq] for _, r in recs), "what is accepted is what the firmware formed"


def test_a_pair_is_not_held_over_a_reset():
    d = device(faults=[{"fault": "interleaved", "trigger": {"at_record": 1}, "clear": {"count": 1}}, {"fault": "reset", "trigger": {"at_us": APP0 + 5_000}}])
    recs, errors, _ = parse(lines_until(d, 2 * APP0 + SETUP_US + 500_000))
    assert not errors and [r.seq for _, r in recs][:3] == [0, 1, 2]


def test_a_level_holds_while_it_is_active_and_starts_on_a_signal():
    d = device(faults=[{"fault": "adc_level", "trigger": {"at_signal": 2}, "clear": {"duration_us": 1_000_000}, "params": {"value": 330.0}}])
    d.advance_to(APP0 + SETUP_US + 1_000_000)
    d.signals += 1
    d.advance(500_000)
    assert all(r.adc_mean == 700.0 for k, r in parse(d.read())[0] if k == "B")
    d.signals += 1
    d.advance(2_000_000)
    values = [r.adc_mean for k, r in parse(d.read())[0] if k == "B"]
    assert values.count(330.0) == 5 and values[0] == 330.0 and values[-1] == 700.0


def test_input_is_ignored_and_baud_mismatch_is_noise():
    d = device()
    d.write(b"anything\r")
    d.connected = False
    d.connect(client_baud=57600)
    raw = lines_until(d, APP0 * 2 + SETUP_US + 500_000)
    recs, errors, _ = parse(raw)
    assert not recs
    assert d.log.of_kind("BAUD_MISMATCH")
