"""E1: production Sensor Nano decoder (SW §12.4, §14.4, §14.6; SVO-IF-008, -PWR-003; INC3-P02; #43).

Independent oracles: two literal frames, and `crc`, the standard library's CRC-CCITT (binascii.crc_hqx, a C
implementation) preset to 0xFFFF. No production function builds a line that these tests decode.
"""

import binascii
import math

import pytest

from billiebot_base import sensor_protocol as sp


def crc(data: bytes) -> int:
    return binascii.crc_hqx(data, 0xFFFF)


def frame(payload: str) -> str:
    return f"{payload}*{crc(payload.encode('latin-1')):04X}"


I0 = "I,7,900,1.00000,0.00000,0.00000,0.00000,0.0100,-0.0200,0.0000,0.010,0.020,9.810,3,3,2,1"
S0 = "S,0,900000,1,1,12,0,0,0,0,0"


def test_literal_known_answer_frames():
    assert sp.parse_line("S,0,900000,1,1,12,0,0,0,0,0*DE4B").t_us == 900000
    assert sp.parse_line("B,12,1100000,712.25*DFD4").adc_mean == 712.25


def test_crc_against_the_published_check_value():
    assert crc(b"123456789") == 0x29B1 == sp.crc16_ccitt_false(b"123456789") == sp.CRC16_CHECK_VALUE
    for data in (b"", b"A", bytes(range(256))):
        assert crc(data) == sp.crc16_ccitt_false(data)


def test_every_record_type_is_decoded_exactly():
    r = sp.parse_line(frame(I0))
    assert (r.seq, r.t_us, r.quaternion) == (7, 900, (1.0, 0.0, 0.0, 0.0))
    assert r.angular_velocity == (0.01, -0.02, 0.0) and r.linear_acceleration == (0.01, 0.02, 9.81)
    assert (r.cal_sys, r.cal_gyr, r.cal_acc, r.cal_mag) == (3, 3, 2, 1)
    assert sp.parse_line(frame("B,8,1000,712.25")).adc_mean == 712.25
    p = sp.parse_line(frame("P,9,1000,101325.0,-3.50"))
    assert (p.pressure_pa, p.temperature_c) == (101325.0, -3.5)
    assert sp.parse_line(frame("M,10,1000,20.500,-5.250,40.125")).magnetic_field == (20.5, -5.25, 40.125)
    s = sp.parse_line(frame("S,11,1000,1,0,61,1,2,3,4,65535"))
    assert (s.bno_ok, s.bmp_ok, s.fusion_mode, s.i2c_errors, s.imu_read_errors, s.bmp_errors, s.reinits,
            s.imu_records_dropped) == (1, 0, 61, 1, 2, 3, 4, 65535)
    assert [sp.record_type(sp.parse_line(frame(x))) for x in (I0, S0, "B,8,1000,0.00")] == ["I", "S", "B"]


@pytest.mark.parametrize("value, ok", [("0.00", True), ("1023.00", True), ("1023.01", False), ("1024.00", False), ("-0.01", False),
                                       ("-1", False), ("nan", False), ("NAN", False), ("inf", False), ("1e3", False), ("", False),
                                       ("+5", False), (" 5", False), ("5 ", False), ("5.", False), (".5", False), ("1_0", False),
                                       ("05", False), ("0x10", False), ("5,5", False), ("OVF", False), ("712.2.5", False)])
def test_battery_value_grammar_and_range(value, ok):
    line = frame(f"B,8,1000,{value}")
    if ok:
        assert sp.parse_line(line).adc_mean == float(value)
    else:
        with pytest.raises(sp.MalformedRecordError):
            sp.parse_line(line)


@pytest.mark.parametrize("payload", [
    S0.replace("1,1,12", "2,1,12"), S0.replace("1,1,12", "1,-1,12"), S0.replace(",12,", ",256,"), S0[:-1] + "65536", S0[:-1] + "1.0",
    S0 + ",0", S0[:-2], "X,1,2,3", ",1,2", "", "B,4294967296,0,1.00", "B,-1,0,1.00", "B,1,4294967296,1.00", "B,1.0,0,1.00",
    I0.replace(",3,3,2,1", ",3,4,2,1"), I0.replace("1.00000", "0.89000"), I0.replace("1.00000", "1.10010"),
    I0.replace("9.810", "400.000"), I0.replace("-0.0200", "-36.0000"), "P,1,2,29999.0,20.00", "P,1,2,101325.0,85.01",
    "M,1,2,1.000,2.000", "M,1,2,1.000,2.000,nan", "b,1,2,3.00", "E,crc16_self_check_failed"])
def test_crc_valid_but_wrong_content_is_malformed(payload):
    with pytest.raises(sp.MalformedRecordError):
        sp.parse_line(frame(payload))


@pytest.mark.parametrize("line, error", [
    (frame(S0)[:-1] + "0", sp.CrcError), (frame(S0).replace("900000", "900001"), sp.CrcError), (frame(S0)[:-1], sp.MalformedRecordError),
    (frame(S0) + "0", sp.MalformedRecordError), (frame(S0)[:20], sp.MalformedRecordError), (S0, sp.MalformedRecordError),
    (frame(S0) + "\r", sp.MalformedRecordError), (" " + frame(S0), sp.CrcError), ("", sp.MalformedRecordError),
    (frame("B,1,2,3.00") + frame("B,2,3,4.00"), sp.CrcError), (frame("B,8,1000,712.00").replace("712", "71\ufffd"), sp.MalformedRecordError)])
def test_damaged_lines(line, error):
    with pytest.raises(error):
        sp.parse_line(line)


def test_lower_case_crc_is_not_what_the_device_sends():
    payload = next(f"B,{n},1000,1.00" for n in range(100) if any(c.isalpha() for c in f"{crc(b'B,%d,1000,1.00' % n):04X}"))
    with pytest.raises(sp.MalformedRecordError):
        sp.parse_line(frame(payload).split("*")[0] + "*" + frame(payload).split("*")[1].lower())


def test_self_check_line_is_matched_exactly():
    assert sp.is_self_check_failure("E,crc16_self_check_failed\r")
    for other in ("E,crc16_self_check_failed!", " E,crc16_self_check_failed", "E,crc16_self_check_faile", frame(S0)):
        assert not sp.is_self_check_failure(other)


# ----------------------------------------------------------------- INC3-P02 migration regressions
B1, B2 = frame("B,1,1000,500.00"), frame("B,2,2000,501.00")


@pytest.mark.parametrize("size", [1, 2, 7, 1000])
def test_fragments_and_merged_reads_reconstruct_once_in_order(size):
    raw, asm, out = (B1 + "\n" + B2 + "\n").encode(), sp.SerialLineAssembler(), []
    for i in range(0, len(raw), size):
        out += asm.feed(raw[i:i + size])
    assert out == [B1, B2] and asm.overlong_discards == 0


def test_the_length_limit_applies_before_any_stripping():
    asm = sp.SerialLineAssembler(512)
    assert asm.feed(b" " * 513 + B1.encode() + b"\n" + B2.encode() + b"\n") == [B2]
    assert asm.overlong_discards == 1


def test_the_tail_of_an_overlong_line_is_never_a_record():
    asm = sp.SerialLineAssembler(512)
    assert asm.feed(b"\x55" * 513) == [] and asm.overlong_discards == 1
    assert asm.feed(B1.encode() + b"\n") == []
    assert asm.feed(B2.encode() + b"\n") == [B2] and asm.overlong_discards == 1


def test_the_buffer_is_bounded_without_a_line_feed():
    asm = sp.SerialLineAssembler(512)
    for _ in range(1000):
        asm.feed(b"x" * 100)
    assert len(asm._buffer) <= 512 and asm.overlong_discards == 1
    asm = sp.SerialLineAssembler(10)
    assert asm.feed(b"0123456789\n") == ["0123456789"] and asm.feed(b"01234567890\n") == []


def test_discard_to_lf_after_lost_bytes():
    asm = sp.SerialLineAssembler()
    asm.feed(b"B,1,10")
    asm.discard_to_lf()
    assert asm.feed(b"00,5.00*0000\n" + B2.encode() + b"\n") == [B2]


# ----------------------------------------------------------------------------------- continuity
def rec(seq, t_us, kind="B"):
    return sp.parse_line(frame(f"B,{seq},{t_us},1.00" if kind == "B" else f"S,{seq},{t_us},1,1,12,{kind},0,0,0,0"))


@pytest.mark.parametrize("first, second, host, event", [
    ((5, 2_500_000), (6, 2_500_000), 0.0, sp.NEXT),                         # one loop() pass: equal times are valid
    ((5, 2_500_000), (6, 100), 0.02, sp.RESTART),                           # INC3-P02: rising seq, falling time
    ((5, 2_500_000), (0, 900_000), 2.0, sp.RESTART), ((5, 100_000), (0, 900_000), 2.0, sp.RESTART),
    ((5, 2**32 - 10_000), (6, 10_000), 0.02, sp.NEXT), ((2**32 - 1, 1000), (0, 2000), 0.001, sp.NEXT),
    ((2**32 - 1, 2**32 - 500), (0, 500), 0.001, sp.NEXT), ((5, 2**32 - 10_000), (0, 900_000), 2.0, sp.RESTART),
    ((5, 1000), (8, 2000), 0.001, sp.GAP), ((5, 1000), (5, 1000), 0.0, sp.DUPLICATE), ((5, 1000), (5, 9000), 0.0, sp.DUPLICATE),
    ((5, 1000), (4, 2000), 0.001, sp.RESTART), ((5, 1000), (5_000_000, 2000), 0.001, sp.RESTART)])
@pytest.mark.parametrize("with_host", [True, False])
def test_continuity_events(first, second, host, event, with_host):
    st = sp.StreamStats()
    assert st.note_record(rec(*first), 50.0 if with_host else None) == sp.FIRST
    assert st.note_record(rec(*second), 50.0 + host if with_host else None) == event
    assert st.micros_rollovers == int(event == sp.NEXT and second[1] < first[1])
    assert st.stream_restarts == int(event == sp.RESTART)


def test_a_decreasing_status_counter_is_a_restart():
    st = sp.StreamStats()
    st.note_record(rec(5, 1000, "4"))
    assert st.note_record(rec(6, 2000, "4")) == sp.NEXT and st.note_record(rec(7, 3000, "3")) == sp.RESTART


def test_quaternion_is_accepted_over_the_firmware_window():
    for q in ("0.90010", "1.09990"):
        assert math.isclose(sp.parse_line(frame(I0.replace("1.00000", q))).qw, float(q))
