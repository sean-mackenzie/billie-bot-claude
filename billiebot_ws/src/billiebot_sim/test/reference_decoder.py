"""Test-only reference decoder of the Sensor Nano stream, independent of the production decoder.

Written from the frame description of firmware/sensor_nano/sensor_nano.ino (beginRecord, emitRecord and
the five sample functions). It shares no code with billiebot_base.sensor_protocol nor with the
simulator's emitter: bit-serial CRC over shift-register taps, positional columns, plain counters.
Used by the simulator's E1 tests and, loaded from this file, by the E2 transport tests.
"""

from types import SimpleNamespace

COLUMNS = {
    "I": "seq t_us qw qx qy qz gx gy gz ax ay az cal_sys cal_gyr cal_acc cal_mag",
    "M": "seq t_us mx my mz",
    "B": "seq t_us adc_mean",
    "P": "seq t_us pressure_pa temperature_c",
    "S": "seq t_us bno_ok bmp_ok fusion_mode i2c_errors imu_read_errors bmp_errors reinits imu_records_dropped",
}
REAL = set("qw qx qy qz gx gy gz ax ay az mx my mz adc_mean pressure_pa temperature_c".split())


def reference_crc(data: bytes) -> int:
    """Bit-serial CRC-16/CCITT-FALSE: x^16 + x^12 + x^5 + 1, register preset to ones, MSB first."""
    reg = 0xFFFF
    for byte in data:
        for i in range(7, -1, -1):
            feedback = ((byte >> i) & 1) ^ (reg >> 15)
            reg = ((reg << 1) & 0xFFFF) ^ (0x1021 if feedback else 0)
    return reg


def decode(raw: bytes):
    """(records as (type, fields), rejected lines as (cause, bytes), counters)."""
    records, errors = [], []
    c = SimpleNamespace(crc_errors=0, sequence_gaps=0, records_missed=0, stream_restarts=0, micros_rollovers=0)
    previous = None
    for line in raw.split(b"\n")[:-1]:
        body, star, crc = line[:-5], line[-5:-4], line[-4:]
        try:
            if star != b"*" or b"*" in body:
                raise ValueError("frame")
            if crc != b"%04X" % reference_crc(body):
                c.crc_errors += 1
                errors.append(("crc", line))
                continue
            kind, *cells = body.decode("ascii").split(",")
            names = COLUMNS[kind].split()
            if len(cells) != len(names):
                raise ValueError("columns")
            r = SimpleNamespace(**{n: float(v) if n in REAL else int(v) for n, v in zip(names, cells)})
        except (ValueError, KeyError):
            errors.append(("malformed", line))
            continue
        if previous is not None:
            step = (r.seq - previous.seq) % 2**32
            if step >= 2**31:
                c.stream_restarts += 1
            else:
                c.micros_rollovers += r.t_us < previous.t_us
                if step > 1:
                    c.sequence_gaps += 1
                    c.records_missed += step - 1
        previous = r
        records.append((kind, r))
    return records, errors, c
