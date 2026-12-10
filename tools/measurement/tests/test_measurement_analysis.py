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


def test_compare_missing_reference_spec_is_incomplete(tmp_path, capsys):
    csv = ("# SYNTHETIC\n"
           "point_id,unit,ref_reading,ref_spec_pct,ref_spec_digits,ref_resolution,dut_reading,dut_spec_pct,dut_spec_digits,dut_resolution\n"
           "V12,V,12.600,,5,0.001,12.63,0.8,3,0.01\n"
           "V5,V,5.000,0,0,0,5.00,,,\n")
    path = write(tmp_path / "c.csv", csv)
    res = ma.compare_rows(ma.read_rows(path))
    assert res[0]["ref_bound"] is None and res[0]["combined_bound"] is None
    assert "ref_spec_pct" in res[0]["missing"]
    assert res[1]["ref_bound"] == 0.0 and not res[1]["dut_spec_given"] and res[1]["missing"] == []
    assert ma.main(["compare", str(path)]) == 0
    out = capsys.readouterr().out
    assert "INCOMPLETE: missing ref_spec_pct" in out and "DUT spec not given" in out


# ------------------------------------------------------------------ ACS724

ACS_COLS = ("point_id,i_ref_A,vout_V,vcc_V,i_ref_spec_pct,i_ref_spec_digits,i_ref_resolution_A,"
            "vout_spec_pct,vout_spec_digits,vout_resolution_V,i_transfer_bound_A,"
            "vcc_spec_pct,vcc_spec_digits,vcc_resolution_V")
XS = (-5.0, -2.5, 0.0, 2.5, 5.0)  # xbar = 0, Sxx = 62.5, sum|c_i| = 0.24, sum|w_i| = 1.0


def make_acs724(tmp_path: Path, sens=0.2, off=2.5, vcc=5.0, noise=0.0, seed=1, repeats=1,
                i_spec=("0.8", "5", "0.001"), v_spec=("0.05", "5", "0.0001"), transfer="n/a",
                vcc_spec=("0.05", "5", "0.0001"), vcc_list=None, name="acs.csv"):
    rng = random.Random(seed)
    lines = ["# SYNTHETIC ACS724 dataset: VOUT = off + sens*I (+ gaussian noise)", ACS_COLS]
    for k, i in enumerate(XS):
        for _ in range(repeats):
            vc = vcc_list[k] if vcc_list else vcc
            v = off + sens * i + rng.gauss(0, noise)
            lines.append(",".join([f"I{i:+.1f}", str(i), f"{v:.9f}", "" if vc is None else str(vc), *i_spec,
                                   *v_spec, transfer, *vcc_spec]))
    return write(tmp_path / name, "\n".join(lines) + "\n")


def term(a, prefix):
    return next(t for t in a["terms"] if t.name.startswith(prefix))


def test_acs724_noise_free_recovers_parameters(tmp_path):
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path)), 0.2)
    fit = a["fit"]
    assert fit.slope == pytest.approx(0.2, abs=1e-9)
    assert fit.intercept == pytest.approx(2.5, abs=1e-9)
    assert a["offset_minus_half_vcc"] == pytest.approx(0.0, abs=1e-9)
    assert a["sens_dev_pct"] == pytest.approx(0.0, abs=1e-6)


def test_acs724_exact_fit_still_has_instrument_uncertainty(tmp_path):
    """An exact line has zero statistical uncertainty; the instrument terms must remain."""
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path)), 0.2)
    r3 = math.sqrt(3)
    assert term(a, "statistical").u_s == pytest.approx(0.0, abs=1e-12)
    expect_s = [0.2 * 0.008 / r3, 0.2 * 0.24 * 0.005 / r3, 0.2 * 0.0005 / r3, 0.24 * 0.0005 / r3]
    expect_v0 = [0.0, 0.2 * 1.0 * 0.005 / r3, 2.5 * 0.0005 / r3, 1.0 * 0.0005 / r3]
    assert a["complete"]
    assert a["u_s"] == pytest.approx(math.sqrt(sum(x * x for x in expect_s)), rel=1e-6)
    assert a["u_v0"] == pytest.approx(math.sqrt(sum(x * x for x in expect_v0)), rel=1e-6)
    assert a["u_s"] > 0 and a["u_v0"] > 0


def test_acs724_digit_and_resolution_terms(tmp_path):
    """Digits x resolution propagate worst case through the least-squares weights."""
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, i_spec=("0", "3", "0.01"), v_spec=("0", "2", "0.001"),
                                                    vcc_spec=("0", "0", "0"))), 0.2)
    r3 = math.sqrt(3)
    ti, tv = term(a, "reference current: digits"), term(a, "VOUT measurement: digits")
    assert ti.u_s == pytest.approx(0.2 * 0.24 * 0.03 / r3) and ti.u_v0 == pytest.approx(0.2 * 1.0 * 0.03 / r3)
    assert tv.u_s == pytest.approx(0.24 * 0.002 / r3) and tv.u_v0 == pytest.approx(1.0 * 0.002 / r3)
    assert term(a, "reference current: gain").status == ma.KNOWN_ZERO


def test_acs724_correlated_gain_terms(tmp_path):
    """A common gain error maps one-to-one into S; an I_ref gain leaves V0 unchanged."""
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, i_spec=("1.0", "0", "0.001"), v_spec=("0", "0", "0"),
                                                    vcc_spec=("0", "0", "0"))), 0.2)
    g = term(a, "reference current: gain")
    assert g.signed and g.u_s / 0.2 == pytest.approx(0.01 / math.sqrt(3)) and g.u_v0 == 0.0
    # with this as the only term, the current error is the same relative gain error: u(I) = |I| eps/sqrt3
    assert ma.current_uncertainty(a, 4.0, 0.0) == pytest.approx(4.0 * 0.01 / math.sqrt(3), rel=1e-9)
    assert ma.current_uncertainty(a, 0.0, 0.0) == pytest.approx(0.0, abs=1e-12)


def test_acs724_explicit_known_zero_contributions(tmp_path):
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, i_spec=("0", "0", "0"), v_spec=("0", "0", "0"),
                                                    transfer="0", vcc_spec=("0", "0", "0"))), 0.2)
    assert a["complete"] and a["missing"] == []
    assert a["u_s"] == pytest.approx(0.0, abs=1e-12) and a["u_v0"] == pytest.approx(0.0, abs=1e-12)
    assert term(a, "reference-current transfer").status == ma.KNOWN_ZERO


@pytest.mark.parametrize("kw,key", [
    ({"i_spec": ("", "5", "0.001")}, "i_ref_spec_pct"),
    ({"i_spec": ("0.8", "5", "")}, "i_ref_resolution_A"),
    ({"v_spec": ("0.05", "", "0.0001")}, "vout_spec_digits"),
    ({"transfer": ""}, "i_transfer_bound_A"),
    ({"vcc": None}, "vcc_V"),
])
def test_acs724_missing_input_makes_budget_incomplete(tmp_path, capsys, kw, key):
    path = make_acs724(tmp_path, **kw)
    a = ma.acs724_analysis(ma.read_rows(path), 0.2)
    assert not a["complete"] and key in a["missing"]
    assert a["u_s"] is None and a["u_v0"] is None
    assert ma.current_uncertainty(a, 1.0, 0.001) is None
    assert ma.main(["acs724", str(path), "--use-vout-u", "0.001"]) == 0
    out = capsys.readouterr().out
    assert "UNCERTAINTY BUDGET INCOMPLETE" in out and "Expanded" not in out and "U(I), k = 2" not in out


def test_acs724_transfer_uncertainty(tmp_path):
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, i_spec=("0", "0", "0"), v_spec=("0", "0", "0"),
                                                    transfer="0.01", vcc_spec=("0", "0", "0"))), 0.2)
    t = term(a, "reference-current transfer")
    assert t.status == ma.GIVEN
    assert t.u_s == pytest.approx(0.2 * 0.24 * 0.01 / math.sqrt(3))
    assert t.u_v0 == pytest.approx(0.2 * 1.0 * 0.01 / math.sqrt(3))


def test_acs724_vcc_variation_term(tmp_path):
    vl = [4.95, 5.05, 5.00, 4.95, 5.05]
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, vcc_list=vl, i_spec=("0", "0", "0"),
                                                    v_spec=("0", "0", "0"), vcc_spec=("0", "0", "0"))), 0.2)
    t = term(a, "VCC variation")
    mean = sum(vl) / 5
    delta = [abs((v - mean) * (2.5 / mean + 1.3 * 0.2 * x / 5)) for v, x in zip(vl, XS)]
    assert t.status == ma.GIVEN
    assert t.u_v0 == pytest.approx(sum(0.2 * d for d in delta) / math.sqrt(3), rel=1e-6)
    assert t.u_s == pytest.approx(sum(abs(x / 62.5) * d for x, d in zip(XS, delta)) / math.sqrt(3), rel=1e-6)
    const = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, name="c.csv")), 0.2)
    assert term(const, "VCC variation").status == ma.KNOWN_ZERO and term(const, "VCC variation").u_s == 0


def test_acs724_current_uncertainty_formula(tmp_path):
    """Worst-case terms add in magnitude: u_I = sqrt(u_V^2 + (u_V0 + |I| u_S)^2) / S."""
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, i_spec=("0", "0", "0"), v_spec=("0", "4", "0.0001"),
                                                    vcc_spec=("0", "0", "0"))), 0.2)
    tv = term(a, "VOUT measurement: digits")
    for i in (-5.0, 0.0, 2.5):
        expect = math.sqrt(0.002 ** 2 + (tv.u_v0 + abs(i) * tv.u_s) ** 2) / 0.2
        assert ma.current_uncertainty(a, i, 0.002) == pytest.approx(expect, rel=1e-9)
    assert ma.current_uncertainty(a, 1.0, None) is None


def test_acs724_ratiometric_referral(tmp_path):
    # at VCC 4.9 V the typical ratiometric model gives sens = 0.2 * (1 + 1.3*(-0.1)/5) = 0.1948
    s49 = 0.2 * (1 + 1.3 * (4.9 - 5.0) / 5.0)
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, sens=s49, off=2.45, vcc=4.9)), 0.2)
    assert a["sens_at_5V"] == pytest.approx(0.2, abs=1e-9)
    assert a["offset_at_5V"] == pytest.approx(2.5, abs=1e-9)
    coef = a["referral_terms"][0]
    assert coef[2] == pytest.approx(abs(0.2 - s49) / math.sqrt(3))  # whole correction carried as a bound
    missing = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, vcc=4.9, vcc_spec=("", "", ""), name="m.csv")), 0.2)
    assert missing["referral_terms"][1][1] == ma.MISSING


def test_acs724_repeatability_from_noise(tmp_path):
    a = ma.acs724_analysis(ma.read_rows(make_acs724(tmp_path, noise=0.002, repeats=40, seed=7)), 0.2)
    assert a["pooled"] == pytest.approx(0.002, rel=0.15)
    assert a["fit"].slope == pytest.approx(0.2, rel=0.01)


def test_acs724_cli_runs_and_labels_synthetic(tmp_path, capsys):
    assert ma.main(["acs724", str(make_acs724(tmp_path)), "--nominal-sens", "0.2", "--use-vout-u", "0.001"]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC INPUT" in out and "200.000 mV/A" in out and "U(I), k = 2" in out
    assert "INCOMPLETE" not in out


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


def test_decay_model_check(tmp_path, capsys):
    one = ["# SYNTHETIC single RC decay", "t,v"] + [f"{k*1e-3},{12*math.exp(-k*1e-3/0.05)}" for k in range(500)]
    two = ["# SYNTHETIC two-capacitance decay", "t,v"] + [
        f"{k*1e-3},{6*math.exp(-k*1e-3/0.01) + 6*math.exp(-k*1e-3/0.2)}" for k in range(2000)]
    p1, p2 = write(tmp_path / "one.csv", "\n".join(one)), write(tmp_path / "two.csv", "\n".join(two))
    n1, d1 = ma.read_numeric_table(p1)
    assert ma.decay_model_check(ma.column(n1, d1, "t"), ma.column(n1, d1, "v"), 0.9, 0.1)[2] == pytest.approx(1.0, abs=1e-3)
    assert ma.main(["decay", str(p1), "--time-col", "t", "--value-col", "v"]) == 0
    assert ma.main(["decay", str(p2), "--time-col", "t", "--value-col", "v"]) == 3
    assert "NOT SUPPORTED" in capsys.readouterr().out


def test_capacitance_uncertainty(tmp_path, capsys):
    to, tb, r, uo, ub, ur = 10.0, 0.0909, 100.0, 0.5, 0.002, 1.0
    u = ma.capacitance_uncertainty(to, tb, r, uo, ub, ur)
    h = 1e-7
    def dc(f):
        return (f(h) - f(-h)) / (2 * h)
    d_o = dc(lambda e: ma.capacitance_from_taus(to + e, tb, r))
    d_b = dc(lambda e: ma.capacitance_from_taus(to, tb + e, r))
    d_r = dc(lambda e: ma.capacitance_from_taus(to, tb, r + e))
    assert u == pytest.approx(math.sqrt((d_o * uo) ** 2 + (d_b * ub) ** 2 + (d_r * ur) ** 2), rel=1e-5)
    assert ma.main(["capacitance", "--tau-open", "10", "--tau-bleed", "0.0909", "--bleed-ohms", "100"]) == 0
    assert "NOT EVALUATED" in capsys.readouterr().out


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
    ["acs724", "SYNTHETIC_acs724_10A.csv", "--nominal-sens", "0.2", "--use-vout-u", "0.0012"],
    ["waveform", "SYNTHETIC_scope_step.csv", "--time-col", "0", "--value-col", "1", "--settle-band", "0.02"],
    ["vcd", "SYNTHETIC_logic_quadrature.vcd", "--ref", "ENC_A"],
])
def test_examples_run_and_are_labelled(args, capsys):
    path = EXAMPLES / args[1]
    assert "SYNTHETIC" in path.read_text()[:400]
    assert ma.main([args[0], str(path)] + args[2:]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC INPUT" in out
    if args[0] == "acs724":
        assert "INCOMPLETE" not in out
