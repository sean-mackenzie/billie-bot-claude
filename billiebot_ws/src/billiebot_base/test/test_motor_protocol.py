"""E1: Motor Nano protocol, host side (SW §12.3; SVO-MOB-008, -011, IF-003; #71)."""

import inspect

import pytest

from billiebot_base import motor_protocol as mp


def test_the_complete_request_set():
    assert (mp.baud_request(), mp.encoder_request(), mp.reset_encoders_request()) == (b"b\r", b"e\r", b"r\r")
    assert mp.motor_request(18, -77, 77) == b"m 18 -77\r"
    builders = [n for n, f in vars(mp).items() if inspect.isfunction(f) and n.endswith("_request")]
    assert sorted(builders) == ["baud_request", "encoder_request", "motor_request", "reset_encoders_request"]


@pytest.mark.parametrize("left, right, limit", [(78, 0, 77), (0, -78, 77), (32768, 0, 40000), (1.0, 0, 77), (True, 0, 77),
                                                (0, "1", 77), (0, 0, -1), (None, 0, 77)])
def test_out_of_bound_targets_are_never_formed(left, right, limit):
    with pytest.raises(mp.ProtocolBoundError):
        mp.motor_request(left, right, limit)


def test_the_longest_request_fits_the_firmware_buffers():
    line = mp.motor_request(-32767, -32767, 32767)
    assert len(line) == 16 and all(len(arg) < 16 for arg in line.rstrip(b"\r").split(b" "))


@pytest.mark.parametrize("line, kind, counts", [
    (b"OK", mp.OK, None), (b"57600", mp.BAUD_REPLY, None), (b"Invalid Command", mp.INVALID_COMMAND, None),
    (b"0 0", mp.COUNTS, (0, 0)), (b"-1969 1970", mp.COUNTS, (-1969, 1970)),
    (b"2147483647 -2147483648", mp.COUNTS, (2**31 - 1, -2**31))])
def test_valid_replies(line, kind, counts):
    assert mp.classify(line) == (kind, counts)


@pytest.mark.parametrize("line", [
    b"", b" 0 0", b"0 0 ", b"0  0", b"0 0 0", b"0", b"+1 0", b"01 0", b"-0 0", b"1.0 0", b"2147483648 0", b"0 -2147483649",
    b"99999999999 0", b"ok", b"OK ", b"57600 ", b"5760", b"0\t0", b"0 0\n", b"\xb2 0", b"1_0 0", b"nan 0", "٣ 0".encode()])
def test_anything_else_is_malformed(line):
    assert mp.classify(line) == (mp.MALFORMED, None)


def test_reader_reassembles_fragments_and_splits_merged_lines():
    r = mp.ReplyReader()
    out = [x for i in range(len(b"12 -34\r\nOK\r\n")) for x in r.feed(b"12 -34\r\nOK\r\n"[i:i + 1])]
    assert out == [(mp.COUNTS, (12, -34)), (mp.OK, None)]
    assert mp.ReplyReader().feed(b"OK\r\n57600\r\n") == [(mp.OK, None), (mp.BAUD_REPLY, None)]
    assert mp.ReplyReader().feed(b"OK\n") == [(mp.MALFORMED, None)]           # CR LF is required


def test_an_overlong_line_is_one_malformed_line_and_its_tail_answers_nothing():
    r = mp.ReplyReader()
    assert r.feed(b"x" * 500) == [] and r.partial
    assert r.feed(b"OK\r\n") == [(mp.MALFORMED, None)]
    assert r.feed(b"OK\r\n") == [(mp.OK, None)] and not r.partial
