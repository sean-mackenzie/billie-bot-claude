"""Motor Nano serial protocol, host side (SW §12.3; V2-MOB-008, -011; IF-SER-MN). No ROS, no port.

The complete set of lines this software can send in operation is what the four functions below return:
`b`, `e`, `r` and `m <left> <right>`, each terminated by CR. There is no function that sends a line given
by the caller, and none for raw PWM, gains or pins.

Replies are strict: ASCII, CR LF terminated, bounded, and exactly of the shape the committed RevB
firmware prints (`57600`; two canonical signed 32-bit decimals separated by one space; `OK`). The
protocol has no sequence number: `ReplyReader` only assembles and classifies lines, and the caller
decides which request a line may answer.
"""

from __future__ import annotations

import re

BAUD = 57600
CR = b"\r"
MAX_REQUEST = 15          # the firmware's argument buffers hold 16 bytes with no bounds check
MAX_REPLY = 32            # longest legal reply is `-2147483648 -2147483648` (23 characters)
INT16_MAX = 32767
BAUD_REPLY, OK, COUNTS, INVALID_COMMAND, MALFORMED = "BAUD", "OK", "COUNTS", "INVALID_COMMAND", "MALFORMED"
_INT = r"(?:0|-?[1-9][0-9]{0,9})"
_COUNTS = re.compile(rf"^({_INT}) ({_INT})$")


class ProtocolBoundError(ValueError):
    """An argument that must not be sent."""


def baud_request() -> bytes:
    return b"b" + CR


def encoder_request() -> bytes:
    return b"e" + CR


def reset_encoders_request() -> bytes:
    return b"r" + CR


def motor_request(left: int, right: int, limit: int) -> bytes:
    """`m left right`: signed counts per PID frame, each within +-limit (the configured count limit)."""
    for name, a in (("left", left), ("right", right)):
        if type(a) is not int:
            raise ProtocolBoundError(f"{name} target must be an int")
        if not 0 <= limit <= INT16_MAX or abs(a) > limit:
            raise ProtocolBoundError(f"{name} target {a} is outside +-{limit}")
    line = b"m %d %d" % (left, right)
    if len(line) > MAX_REQUEST:
        raise ProtocolBoundError(f"request of {len(line)} characters is longer than {MAX_REQUEST}")
    return line + CR


def may_move(fragment: bytes) -> bool:
    """Whether the start of a request, left unterminated in the firmware's line buffer, could execute as a non-zero
    `m`. RevB has no way to discard such a fragment: later characters are appended to it, and the next CR runs
    it with `atoi` of whatever each argument holds, a missing one being 0. Without a digit 1 to 9 both are 0."""
    return fragment.startswith(b"m") and any(c in b"123456789" for c in fragment)


def classify(line: bytes) -> tuple[str, tuple[int, int] | None]:
    """(kind, counts) of one reply line without its CR LF."""
    if line == b"OK":
        return OK, None
    if line == b"%d" % BAUD:
        return BAUD_REPLY, None
    if line == b"Invalid Command":
        return INVALID_COMMAND, None
    try:
        m = _COUNTS.match(line.decode("ascii"))
    except UnicodeDecodeError:
        return MALFORMED, None
    if m and line.count(b"\n") == 0:
        left, right = int(m.group(1)), int(m.group(2))
        if all(-(1 << 31) <= v < (1 << 31) for v in (left, right)):
            return COUNTS, (left, right)
    return MALFORMED, None


class ReplyReader:
    """Bounded CR LF line assembly. A line longer than MAX_REPLY is discarded through its LF and
    reported once as MALFORMED: its tail is never taken for a line."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._skipping = False

    @property
    def partial(self) -> bool:
        return bool(self._buf) or self._skipping

    def clear(self) -> None:
        self._buf.clear()
        self._skipping = False

    def feed(self, data: bytes) -> list[tuple[str, tuple[int, int] | None]]:
        out = []
        for i in range(len(data)):
            byte = data[i:i + 1]
            if byte != b"\n":
                if not self._skipping:
                    self._buf += byte
                    if len(self._buf) > MAX_REPLY + 1:
                        self._buf.clear()
                        self._skipping = True
                continue
            if self._skipping or not self._buf.endswith(b"\r"):
                out.append((MALFORMED, None))
            else:
                out.append(classify(bytes(self._buf[:-1])))
            self.clear()
        return out
