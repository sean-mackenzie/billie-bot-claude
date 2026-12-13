"""ATmega328P / avr-gcc arithmetic semantics used by the firmware models.

On the AVR target `int` is 16 bits, `long` is 32 bits and `double` is IEEE single precision.
Signed overflow is undefined behaviour in ISO C; avr-gcc wraps in two's complement in practice,
which is what these helpers do. Callers record an event when a wrap changed a value, so that a
scenario that relies on it is visible rather than silent.

Division truncates toward zero (C99 §6.5.5), unlike Python's floor division: -40 / 50 is 0 in C
and -1 with `//`. `c_div` is the only division used by the PID model.
"""

from __future__ import annotations

import struct

INT16_MIN, INT16_MAX = -(1 << 15), (1 << 15) - 1
INT32_MIN, INT32_MAX = -(1 << 31), (1 << 31) - 1
UINT32_MOD = 1 << 32


def wrap16(v: int) -> int:
    """Two's-complement conversion to int16 (avr-gcc behaviour for int and int16_t)."""
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def wrap32(v: int) -> int:
    """Two's-complement conversion to int32 (avr-gcc behaviour for long)."""
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v


def u32(v: int) -> int:
    """Conversion to unsigned long (modulo 2^32)."""
    return v & 0xFFFFFFFF


def c_div(a: int, b: int) -> int:
    """C integer division: truncation toward zero. Raises ZeroDivisionError for b == 0."""
    if b == 0:
        raise ZeroDivisionError("integer division by zero")
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def f32(x: float) -> float:
    """Round a Python float to IEEE single precision (the AVR `double` and `float`)."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


_C_SPACE = b" \t\n\v\f\r"


def avr_atoi(text: bytes) -> tuple[int, bool]:
    """avr-libc atoi(): optional leading white space (isspace), optional sign, decimal digits.

    Returns (value, overflowed). avr-libc documents that atoi does not detect overflow and that
    its result is then not predictable; this model accumulates modulo 2^16 (the 16-bit register
    arithmetic of the library routine) and reports `overflowed` so that the caller records it.
    Parsing stops at the first non-digit; no digits gives 0.
    """
    i, n = 0, len(text)
    while i < n and text[i] in _C_SPACE:
        i += 1
    neg = False
    if i < n and text[i] in b"+-":
        neg = text[i] == ord("-")
        i += 1
    exact = 0
    while i < n and 48 <= text[i] <= 57:
        exact = exact * 10 + (text[i] - 48)
        i += 1
    value = -exact if neg else exact
    return wrap16(value), not (INT16_MIN <= value <= INT16_MAX)


def println(value: int | str) -> bytes:
    """Arduino Serial.println(): the text followed by CR LF."""
    return f"{value}\r\n".encode("ascii")
