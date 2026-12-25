"""E1: Sensor Nano stream states, freshness and resets (SW §14.3-14.6; SVO-PWR-006, -010, MOB-007; #43)."""

import binascii

import pytest

from billiebot_base import sensor_stream as st

T0 = 50.0


def frame(payload: str) -> str:
    return f"{payload}*{binascii.crc_hqx(payload.encode(), 0xFFFF):04X}"


class Device:
    """Emits the nominal schedule of the firmware into a SensorStream, with host receipt = device time + 2 ms."""

    PERIOD = {"I": 20_000, "M": 100_000, "B": 200_000, "P": 500_000, "S": 1_000_000}

    def __init__(self, stream=None, t0=T0):
        self.s = stream or st.SensorStream()
        self.boot(t0)
        self.out: list[st.Measurement] = []
        self.mute: set[str] = set()
        self.adc = "712.00"
        self.bno, self.counters = 1, "0,0,0,0,0"

    def boot(self, t0, seq=0, t_us=900_000):
        """Time t0 is the application start; the first record is `S` at the end of setup()."""
        self.t0, self.seq, self.us, self.first = t0, seq, t_us, True
        self.last = {k: t_us for k in self.PERIOD}

    @property
    def now(self):
        return self.t0 + self.us * 1e-6 + 0.002

    def payload(self, kind):
        body = {"I": "1.00000,0.00000,0.00000,0.00000,0.0000,0.0000,0.0000,0.000,0.000,9.810,3,3,3,3",
                "M": "20.000,-5.000,40.000", "B": self.adc, "P": "101325.0,21.50", "S": f"{self.bno},1,12,{self.counters}"}[kind]
        return f"{kind},{self.seq % 2**32},{self.us % 2**32},{body}"

    def emit(self, kind, line=None, delay=0.0):
        m = self.s.on_line(line if line is not None else frame(self.payload(kind)), self.now, self.now + delay)
        self.seq += 1
        if m is not None:
            self.out.append(m)
        return m

    def run(self, seconds):
        end = self.us + round(seconds * 1e6)
        if self.first:
            self.emit("S")
            self.first = False
        while self.us < end:
            self.us += 20_000
            self.s.tick(self.now)
            for k, p in self.PERIOD.items():
                if self.us - self.last[k] >= p:
                    self.last[k] = self.us
                    if k not in self.mute:
                        self.emit(k)
        return self

    def silence(self, seconds):
        for _ in range(round(seconds / 0.02)):
            self.us += 20_000
            self.s.tick(self.now)
        self.last = {k: self.us for k in self.PERIOD}
        return self


@pytest.fixture
def d():
    dev = Device()
    dev.s.opened(T0)
    return dev


def types(measurements):
    return {m.type for m in measurements}


def test_settle_verify_stream(d):
    d.run(2.05)                                                             # 2.95 s after the open
    assert d.s.state == st.SETTLING and d.out == [] and d.s.role == st.ROLE_IN_PROGRESS
    d.run(0.1)
    assert d.s.state == st.VERIFYING and d.out == []
    d.run(1.2)
    assert d.s.state == st.STREAMING and d.s.role == st.ROLE_VERIFIED and d.s.resets == 0
    d.run(8.0)
    assert min(m.receipt for m in d.out) >= T0 + 3.0 and types(d.out) == {"I", "M", "B", "P", "S"}
    assert d.s.degradations(d.now) == []
    rates = {h.type: h.rate for h in d.s.health(d.now)}
    assert rates == pytest.approx({"I": 50.0, "M": 10.0, "B": 5.0, "P": 2.0, "S": 1.0}, rel=0.02)


def test_queued_settling_records_are_not_replayed(d):
    """Received before the settle time ended, processed long after it: still settling records."""
    lines = [(frame(f"B,{i},{900_000 + i * 200_000},700.00"), T0 + 0.9 + i * 0.2) for i in range(1, 10)]
    assert all(d.s.on_line(line, t, T0 + 10.0) is None for line, t in lines)
    assert d.s.state == st.SETTLING and d.s.health(T0 + 3.0)[2].accepted == 0


@pytest.mark.parametrize("missing, ok", [((), True), (("P",), True), (("M",), True), (("I", "M"), False), (("S",), False),
                                         (("B", "P", "M"), False), (("I", "M", "B", "P", "S"), False)])
def test_role_verification_needs_s_and_three_types(d, missing, ok):
    d.mute = set(missing)
    d.run(6.5)
    assert d.s.state == (st.STREAMING if ok else st.FAULT_ROLE)
    if not ok:
        assert d.s.role == st.ROLE_FAILED and st.FLT_ROLE in d.s.reason and d.out == []
        d.mute = set()
        d.run(5.0)
        assert d.s.state == st.FAULT_ROLE and d.out == []                   # not left by good data


def test_noise_is_a_wrong_role():
    s = st.SensorStream()
    s.opened(T0)
    for i in range(700):
        s.on_line("57600", T0 + i * 0.01, T0 + i * 0.01)
    assert s.state == st.FAULT_ROLE and s.stats.malformed_errors > 0


@pytest.mark.parametrize("when", [0.5, 2.5, 3.5, 8.0])
def test_the_self_check_failure_is_a_fault_in_every_phase(d, when):
    d.run(when)
    d.s.on_line("E,crc16_self_check_failed\r", d.now, d.now)
    n = len(d.out)
    d.run(5.0)
    assert d.s.state == st.FAULT and len(d.out) == n


@pytest.mark.parametrize("line", ["B,1,1,1024.00", "B,1,1,-1.00", "B,1,1,nan", "B,1,1,7e2", "B,1,1"])
def test_a_rejected_battery_record_refreshes_nothing(d, line):
    d.run(5.0)
    d.mute = {"B"}
    n, before = len(d.out), [h for h in d.s.health(d.now) if h.type == "B"][0]
    for _ in range(6):
        d.run(0.2)
        d.s.on_line(frame(line.replace("B,1,1", f"B,{d.seq},{d.us}")), d.now, d.now)
        d.seq += 1
    after = [h for h in d.s.health(d.now) if h.type == "B"][0]
    assert "B" not in types(d.out[n:]) and after.accepted == before.accepted and after.age > 1.0 and not after.fresh
    assert d.s.stats.malformed_errors == 6 and any("B" in r for r in d.s.degradations(d.now))


def test_a_live_stream_does_not_hide_stale_battery_data(d):
    d.run(6.0)
    d.mute = {"B"}
    d.run(0.9)
    assert not any("B records are stale" in r for r in d.s.degradations(d.now))
    d.run(0.4)
    assert d.s.state == st.STREAMING and "B records are stale" in d.s.degradations(d.now)
    assert {h.type: h.fresh for h in d.s.health(d.now)} == {"I": True, "M": True, "B": False, "P": True, "S": True}


@pytest.mark.parametrize("t_us, seq", [(900_000, 0), (100, None)])
def test_a_reset_settles_again(d, t_us, seq):
    d.run(8.0)
    n, reset = len(d.out), d.now
    d.boot(d.now - 0.002 - t_us * 1e-6 + 0.02, seq if seq is not None else d.seq, t_us)
    d.run(2.9)
    assert d.s.state == st.SETTLING and d.s.resets == 1 and len(d.out) == n
    d.run(2.0)
    assert d.s.state == st.STREAMING and min(m.receipt for m in d.out[n:]) >= reset + 3.0


def test_counter_wraps_are_not_resets():
    dev = Device()
    dev.s.opened(T0)
    dev.boot(T0, seq=2**32 - 300, t_us=2**32 - 5_000_000)
    dev.t0 = T0 + 0.9 - (2**32 - 5_000_000) * 1e-6
    dev.run(12.0)
    assert dev.s.state == st.STREAMING and dev.s.resets == 0 and dev.s.stats.micros_rollovers == 1
    assert dev.s.stats.sequence_gaps == 0


def test_a_reinitialization_pause_is_neither_a_loss_nor_a_reset(d):
    d.run(8.0)
    d.silence(1.1)
    assert d.s.state == st.STREAMING and not [h for h in d.s.health(d.now) if h.type == "B"][0].fresh
    d.run(1.0)
    assert d.s.state == st.STREAMING and d.s.resets == 0 and [h for h in d.s.health(d.now) if h.type == "B"][0].fresh


def test_silence_is_lost_and_a_return_settles_and_verifies_again(d):
    d.run(8.0)
    d.silence(2.9)
    assert d.s.state == st.STREAMING
    d.silence(0.2)
    assert d.s.state == st.LOST and d.s.role == st.ROLE_NOT_ATTEMPTED
    n, back = len(d.out), d.now
    d.run(2.9)
    assert d.s.state == st.SETTLING and len(d.out) == n
    d.run(2.0)
    assert d.s.state == st.STREAMING and min(m.receipt for m in d.out[n:]) >= back + 3.0


def test_invalid_records_do_not_keep_the_link_alive(d):
    d.run(8.0)
    for _ in range(170):
        d.us += 20_000
        d.emit("B", "B,1,2,3.00*0000")
    assert d.s.state == st.LOST


def test_a_verified_device_that_goes_silent_again_is_lost_not_foreign(d):
    d.run(8.0)
    d.silence(3.2)
    d.run(0.5)
    d.silence(6.0)
    assert d.s.state == st.LOST


def test_port_loss_and_the_single_reopen(d):
    d.run(8.0)
    d.s.port_lost(d.now, "the device disappeared")
    assert d.s.state == st.LOST and "disappeared" in d.s.reason
    d.s.opened(d.now)
    assert d.s.state == st.SETTLING


def test_battery_stamp_is_receipt_minus_half_the_window(d):
    d.run(8.0)
    b = [m for m in d.out if m.type == "B"]
    assert all(m.stamp == pytest.approx(m.receipt - 0.100) for m in b)
    assert not any(m.stamp_degraded for m in b[1:])
    assert all(m.stamp == m.receipt for m in d.out if m.type == "I")


def test_late_delivery_degrades_the_stamp(d):
    d.run(8.0)
    d.mute = {"B"}
    d.run(0.2)
    line, t = frame(d.payload("B")), d.now
    d.seq += 1
    m = d.s.on_line(line, t + 0.08, t + 0.08)                               # held back 80 ms before the reader
    assert m.stamp_degraded


def test_records_that_waited_too_long_are_dropped(d):
    d.run(8.0)
    assert d.emit("B", delay=0.9) is not None and d.emit("B", delay=1.0) is None
    assert d.emit("I", delay=0.05) is not None and d.emit("I", delay=0.1) is None and d.s.stale_drops == 2


def test_duplicate_records_are_not_measurements(d):
    d.run(8.0)
    d.mute = {"B"}
    line = frame(d.payload("B"))
    assert d.s.on_line(line, d.now, d.now) is not None and d.s.on_line(line, d.now, d.now) is None


def test_degradation_reasons(d):
    d.run(9.0)
    d.bno, d.mute = 0, {"I", "M"}
    d.run(1.2)
    text = "; ".join(d.s.degradations(d.now))
    assert "bno_ok = 0" in text and "I records are stale" in text and d.s.state == st.STREAMING
    assert not d.s.bno_ok(d.now)
    d.s.note_overflow(3, d.now)
    d.s.note_overlong(9, d.now)
    text = "; ".join(d.s.degradations(d.now))
    assert "overflowed" in text and "rejected" in text and (d.s.overflows, d.s.overlong) == (3, 9)


def test_frozen_values_are_not_detected_by_the_driver(d):
    """A constant count with rising sequence and time is a valid stream here: battery_monitor's concern (INC-5)."""
    d.run(12.0)
    assert d.s.degradations(d.now) == [] and {m.record.adc_mean for m in d.out if m.type == "B"} == {712.0}
