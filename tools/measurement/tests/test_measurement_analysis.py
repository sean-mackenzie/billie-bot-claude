"""Tests for tools/measurement/measurement_analysis.py.

Every dataset here is SYNTHETIC: generated with known parameters so the expected result is known in
advance. None of it is, or may be presented as, a physical measurement.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import measurement_analysis as ma  # noqa: E402

EXAMPLES = HERE.parent / "examples"


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


# ------------------------------------------------------------------ uncertainty primitives

def test_spec_bound_and_rectangular():
    # +-(0.05 % + 5 digits) at 12.600 V with 1 mV resolution: 6.3 mV + 5 mV = 11.3 mV
    b = ma.spec_bound(12.6, 0.05, 5, 0.001)
    assert b == pytest.approx(0.0113)
    assert ma.u_rect(b) == pytest.approx(0.0113 / math.sqrt(3))
    assert ma.u_quantization(0.001) == pytest.approx(0.001 / math.sqrt(12))


def test_combine_independent_and_correlated():
    assert ma.combine([3.0, 4.0]) == pytest.approx(5.0)
    # fully correlated contributions add linearly
    assert ma.combine([3.0, 4.0], [[1, 1], [1, 1]]) == pytest.approx(7.0)


def test_linear_fit_exact_line():
    x = [-2.0, -1.0, 0.0, 1.0, 2.0]
    y = [1.0 + 0.5 * v for v in x]
    f = ma.linear_fit(x, y)
    assert f.slope == pytest.approx(0.5)
    assert f.intercept == pytest.approx(1.0)
    assert f.se_slope == pytest.approx(0.0, abs=1e-12)
    assert max(abs(e) for e in f.residuals) < 1e-12


def test_linear_fit_rejects_degenerate():
    with pytest.raises(SystemExit):
        ma.linear_fit([1, 1, 1], [1, 2, 3])


# ------------------------------------------------------------------ CSV reading

def test_read_rows_skips_comments(tmp_path):
    p = write(tmp_path / "a.csv", "# SYNTHETIC\n# session: test\npoint_id,x\n\nP1,1.5\n# trailing note\nP2,2\n")
    rows = ma.read_rows(p)
    assert [r["point_id"] for r in rows] == ["P1", "P2"]
    assert ma.fnum(rows[0], "x") == 1.5
    assert ma.fnum({"x": "NA"}, "x", 7.0) == 7.0


# ------------------------------------------------------------------ manifest

def test_manifest_roundtrip_and_tamper(tmp_path, capsys):
    d = tmp_path / "session"
    (d / "scope").mkdir(parents=True)
    write(d / "readings.csv", "# SYNTHETIC\na,b\n1,2\n")
    write(d / "scope" / "cap1.csv", "# SYNTHETIC\n0,1\n")
    assert ma.main(["manifest", str(d)]) == 0
    text = (d / ma.MANIFEST_NAME).read_text()
    lines = text.splitlines()
    assert len(lines) == 2
    h, name = lines[0].split("  ", 1)
    assert name == "readings.csv"
    assert h == ma.sha256_file(d / "readings.csv")
    assert ma.main(["verify", str(d)]) == 0
    write(d / "readings.csv", "# SYNTHETIC\na,b\n1,3\n")
    write(d / "extra.txt", "x")
    assert ma.main(["verify", str(d)]) == 1
    out = capsys.readouterr().out
    assert "CHANGED  readings.csv" in out and "UNLISTED extra.txt" in out


def test_sha256_known_value(tmp_path):
    p = write(tmp_path / "abc.txt", "abc")
    assert ma.sha256_file(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


# ------------------------------------------------------------------ compare

def test_compare_rows(tmp_path):
    csv = ("# SYNTHETIC\n"
           "point_id,unit,ref_reading,ref_spec_pct,ref_spec_digits,ref_resolution,dut_reading,dut_spec_pct,dut_spec_digits,dut_resolution\n"
           "V12,V,12.600,0.05,5,0.001,12.63,0.8,3,0.01\n"
           "V5,V,5.000,0.05,5,0.001,5.20,0.8,3,0.001\n")
    res = ma.compare_rows(ma.read_rows(write(tmp_path / "c.csv", csv)))
    assert res[0]["error"] == pytest.approx(0.03)
    assert res[0]["ref_bound"] == pytest.approx(0.0113)
    assert res[0]["dut_bound"] == pytest.approx(12.63 * 0.008 + 0.03)
    assert abs(res[0]["error"]) <= res[0]["combined_bound"]
    assert abs(res[1]["error"]) > res[1]["combined_bound"]


# ------------------------------------------------------------------ ACS724

def make_acs724(tmp_path: Path, sens=0.2, off=2.5, vcc=5.0, noise=0.0, seed=1, repeats=1):
    rng = random.Random(seed)
    lines = ["# SYNTHETIC ACS724 dataset: VOUT = off + sens*I (+ gaussian noise)",
             "point_id,i_ref_A,vout_V,vcc_V,i_ref_spec_pct,i_ref_spec_digits,i_ref_resolution_A,"
             "vout_spec_pct,vout_spec_digits,vout_resolution_V"]
    for i in (-5.0, -2.5, 0.0, 2.5, 5.0):
        for _ in range(repeats):
            v = off + sens * i + rng.gauss(0, noise)
            lines.append(f"I{i:+.1f},{i},{v:.6f},{vcc},0.8,5,0.001,0.05,5,0.0001")
    return write(tmp_path / "acs.csv", "\n".join(lines) + "\n")


def test_acs724_noise_free_recovers_parameters(tmp_path):
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path)), 0.2)
    fit = a["fit"]
    assert fit.slope == pytest.approx(0.2, abs=1e-6)
    assert fit.intercept == pytest.approx(2.5, abs=1e-6)
    assert a["offset_minus_half_vcc"] == pytest.approx(0.0, abs=1e-6)
    assert a["sens_dev_pct"] == pytest.approx(0.0, abs=1e-3)
    # budget: reference gain 0.8 % / sqrt3 and VOUT gain 0.05 % / sqrt3 dominate; statistical ~0
    expected = math.sqrt((0.008 / math.sqrt(3)) ** 2 + (0.0005 / math.sqrt(3)) ** 2)
    assert a["u_sens_rel_c"] == pytest.approx(expected, rel=1e-3)


def test_acs724_ratiometric_referral(tmp_path):
    # at VCC 4.9 V the typical ratiometric model gives sens = 0.2 * (1 + 1.3*(-0.1)/5) = 0.1948
    s49 = 0.2 * (1 + 1.3 * (4.9 - 5.0) / 5.0)
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, sens=s49, off=2.45, vcc=4.9)), 0.2)
    assert a["sens_at_5V"] == pytest.approx(0.2, abs=1e-6)
    assert a["offset_at_5V"] == pytest.approx(2.5, abs=1e-6)


def test_acs724_repeatability_from_noise(tmp_path):
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, noise=0.002, repeats=40, seed=7)), 0.2)
    assert a["pooled"] == pytest.approx(0.002, rel=0.15)
    assert a["fit"].slope == pytest.approx(0.2, rel=0.01)


def test_acs724_cli_runs_and_labels_synthetic(tmp_path, capsys):
    assert ma.main(["acs724", str(make_acs724(tmp_path)), "--nominal-sens", "0.2"]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC INPUT" in out and "200.000 mV/A" in out


# ------------------------------------------------------------------ waveform

def first_order_step(tmp_path: Path, tau=1e-3, dt=1e-5, n=1000, t0=5e-3, v0=0.0, v1=12.0):
    """Pre-trigger region (t < t0) longer than the 10 % baseline window used by waveform_metrics."""
    lines = ["# SYNTHETIC first-order step", "Time(s),CH1(V)"]
    for k in range(n):
        t = k * dt
        v = v0 if t < t0 else v0 + (v1 - v0) * (1 - math.exp(-(t - t0) / tau))
        lines.append(f"{t:.6e},{v:.6f}")
    return write(tmp_path / "step.csv", "\n".join(lines) + "\n")


def second_order_step(tmp_path: Path, zeta=0.5, fn=2000.0, dt=1e-6, n=6000, t0=1e-3, v1=12.0):
    wn = 2 * math.pi * fn
    wd = wn * math.sqrt(1 - zeta * zeta)
    lines = ["# SYNTHETIC second-order step", "Time(s),CH1(V)"]
    for k in range(n):
        t = k * dt
        x = t - t0
        v = 0.0 if x < 0 else v1 * (1 - math.exp(-zeta * wn * x) * (math.cos(wd * x) + zeta / math.sqrt(1 - zeta * zeta) * math.sin(wd * x)))
        lines.append(f"{t:.6e},{v:.6f}")
    return write(tmp_path / "step2.csv", "\n".join(lines) + "\n")


def test_waveform_basic_stats(tmp_path):
    lines = ["# SYNTHETIC sine", "t,v"] + [f"{k*1e-4},{math.sin(2*math.pi*50*k*1e-4)}" for k in range(2000)]
    names, data = ma.read_numeric_table(write(tmp_path / "s.csv", "\n".join(lines)))
    m = ma.waveform_metrics(ma.column(names, data, "t"), ma.column(names, data, "v"), None)
    assert m["rms"] == pytest.approx(1 / math.sqrt(2), rel=1e-3)
    assert m["pk_pk"] == pytest.approx(2.0, rel=1e-3)
    assert m["mean"] == pytest.approx(0.0, abs=1e-3)


def test_waveform_first_order_step_metrics(tmp_path):
    tau = 1e-3
    p = first_order_step(tmp_path, tau=tau, n=3000)
    names, data = ma.read_numeric_table(p)
    m = ma.waveform_metrics(ma.column(names, data, "0"), ma.column(names, data, "1"), 0.02)
    # first-order: 10-90 % rise = tau ln 9; no overshoot; 2 % settling from 50 % = tau (ln 50 - ln 2)
    assert m["rise_10_90"] == pytest.approx(tau * math.log(9), rel=0.02)
    assert m["overshoot_pct"] == pytest.approx(0.0, abs=0.01)
    assert m["settling_time"] == pytest.approx(tau * (math.log(50) - math.log(2)), rel=0.03)
    assert m["step"] == pytest.approx(12.0, rel=1e-3)


def test_waveform_second_order_overshoot(tmp_path):
    # underdamped second order: overshoot = exp(-pi zeta / sqrt(1 - zeta^2)) = 16.30 % at zeta 0.5
    zeta = 0.5
    names, data = ma.read_numeric_table(second_order_step(tmp_path, zeta=zeta))
    m = ma.waveform_metrics(ma.column(names, data, "0"), ma.column(names, data, "1"), 0.02)
    expected = math.exp(-math.pi * zeta / math.sqrt(1 - zeta * zeta)) * 100
    assert m["overshoot_pct"] == pytest.approx(expected, abs=0.1)
    assert m["peak_abs"] == pytest.approx(12 * (1 + expected / 100), rel=1e-3)


def test_waveform_cli_gain_offset(tmp_path, capsys):
    p = first_order_step(tmp_path, n=1000)
    assert ma.main(["waveform", str(p), "--time-col", "0", "--value-col", "1", "--gain", "2", "--unit", "A"]) == 0
    assert "SYNTHETIC INPUT" in capsys.readouterr().out


# ------------------------------------------------------------------ decay / capacitance

def test_decay_and_capacitance(tmp_path):
    c_true, r_int, r_b = 1.0e-3, 10e3, 100.0
    tau_open, tau_bleed = r_int * c_true, 1 / (1 / (r_int * c_true) + 1 / (r_b * c_true))
    lines = ["# SYNTHETIC RC decay", "t,v"] + [f"{k*1e-3},{12*math.exp(-k*1e-3/tau_bleed)}" for k in range(500)]
    names, data = ma.read_numeric_table(write(tmp_path / "d.csv", "\n".join(lines)))
    tau, se, n = ma.decay_tau(ma.column(names, data, "t"), ma.column(names, data, "v"), 0.9, 0.1)
    assert tau == pytest.approx(tau_bleed, rel=1e-4)
    assert ma.capacitance_from_taus(tau_open, tau, r_b) == pytest.approx(c_true, rel=1e-3)
    with pytest.raises(SystemExit):
        ma.capacitance_from_taus(0.1, 0.2, 100.0)


# ------------------------------------------------------------------ VCD

VCD = """$comment SYNTHETIC two-channel capture $end
$timescale 1 us $end
$scope module logic $end
$var wire 1 ! ENC_A $end
$var wire 1 " ENC_B $end
$upscope $end
$enddefinitions $end
#0
0!
0"
"""


def make_vcd(tmp_path: Path, period_us=100, high_us=50, skew_us=25, cycles=20):
    body = []
    events = []
    for c in range(cycles):
        t = 10 + c * period_us
        events += [(t, "1!"), (t + high_us, "0!"), (t + skew_us, '1"'), (t + skew_us + high_us, '0"')]
    for t, e in sorted(events):
        body.append(f"#{t}\n{e}")
    return write(tmp_path / "q.vcd", VCD + "\n".join(body) + "\n")


def test_vcd_frequency_duty_skew(tmp_path):
    _, series = ma.parse_vcd(make_vcd(tmp_path).read_text())
    a, b = ma.edge_stats(series["ENC_A"]), ma.edge_stats(series["ENC_B"])
    assert a["rising"] == 20 and a["falling"] == 20
    assert a["freq"] == pytest.approx(1e4)
    assert a["duty_pct"] == pytest.approx(50.0)
    assert a["min_high"] == pytest.approx(50e-6)
    skews = [r - min(a["_rises"], key=lambda x: abs(x - r)) for r in b["_rises"]]
    assert all(s == pytest.approx(25e-6) for s in skews)


def test_vcd_cli(tmp_path, capsys):
    assert ma.main(["vcd", str(make_vcd(tmp_path)), "--ref", "ENC_A"]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC INPUT" in out and "ENC_B" in out


# ------------------------------------------------------------------ committed SYNTHETIC examples

@pytest.mark.parametrize("args", [
    ["compare", "SYNTHETIC_supply_readback.csv"],
    ["acs724", "SYNTHETIC_acs724_10A.csv", "--nominal-sens", "0.2"],
    ["waveform", "SYNTHETIC_scope_step.csv", "--time-col", "0", "--value-col", "1", "--settle-band", "0.02"],
    ["vcd", "SYNTHETIC_logic_quadrature.vcd", "--ref", "ENC_A"],
])
def test_examples_run_and_are_labelled(args, capsys):
    path = EXAMPLES / args[1]
    assert "SYNTHETIC" in path.read_text()[:400]
    assert ma.main([args[0], str(path)] + args[2:]) == 0
    assert "SYNTHETIC INPUT" in capsys.readouterr().out
