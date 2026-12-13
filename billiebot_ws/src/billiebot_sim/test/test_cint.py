"""E1: avr-gcc integer semantics used by the firmware models (C99 §6.5.5; avr-libc atoi)."""

import pytest

from billiebot_sim.cint import avr_atoi, c_div, f32, println, u32, wrap16, wrap32


@pytest.mark.parametrize("a,b,c_result,floor_result", [
    (-40, 50, 0, -1),     # trunc(-0.8): the SW §13.6 dead band for e = -2
    (-60, 50, -1, -2),    # trunc(-1.2)
    (-88, 50, -1, -2),
    (-20, 50, 0, -1),
    (40, 50, 0, 0),
    (200, 50, 4, 4),
    (-200, 50, -4, -4),
    (7, -2, -3, -4),
])
def test_division_truncates_toward_zero_unlike_floor_division(a, b, c_result, floor_result):
    assert c_div(a, b) == c_result
    assert a // b == floor_result  # documents why Python's // must not be used


def test_division_by_zero_raises():
    with pytest.raises(ZeroDivisionError):
        c_div(1, 0)


def test_twos_complement_wraps():
    assert wrap16(32767) == 32767 and wrap16(32768) == -32768 and wrap16(-32769) == 32767
    assert wrap16(65535) == -1 and wrap16(-(-32768)) == -32768
    assert wrap32(2**31 - 1) == 2**31 - 1 and wrap32(2**31) == -(2**31) and wrap32(-(2**31) - 1) == 2**31 - 1
    assert u32(-1) == 0xFFFFFFFF and u32(2**32 + 5) == 5


@pytest.mark.parametrize("text,value,overflow", [
    (b"123", 123, False), (b"-5", -5, False), (b"+7", 7, False), (b"", 0, False), (b"abc", 0, False),
    (b"12ab", 12, False), (b"32767", 32767, False), (b"-32768", -32768, False),
    (b"32768", -32768, True), (b"70000", 70000 - 65536, True), (b"\n5", 5, False), (b"\t-9", -9, False),
    (b"--5", 0, False), (b"5 6", 5, False),
])
def test_avr_atoi(text, value, overflow):
    assert avr_atoi(text) == (value, overflow)


def test_single_precision_and_println():
    assert f32(0.1) != 0.1 and f32(0.5) == 0.5
    assert println(57600) == b"57600\r\n"
