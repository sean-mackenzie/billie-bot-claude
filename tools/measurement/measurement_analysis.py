#!/usr/bin/env python3
"""Workstation-side measurement analysis for the Campaign A procedures (PREP-A).

Small, offline helpers for CA-5 instrument readiness and the later Campaign B procedures that
reuse them. Python 3.9+ standard library only: nothing to install. Not part of any deployment
profile; no instrument control; no network access.

Subcommands (run from the repository root):

    manifest DIR                 write DIR/MANIFEST.sha256 (sha256sum format) and print its hash
    verify DIR                   check DIR against DIR/MANIFEST.sha256
    spec  --reading R --pct P --digits D --resolution Q
                                 manufacturer error bound and its rectangular standard uncertainty
    compare CSV                  device-under-test reading versus reference reading, per point
    acs724 CSV                   ACS724 transfer-function fit, offset, sensitivity, residuals,
                                 repeatability and an uncertainty budget
    waveform CSV                 waveform statistics, peak, and step metrics (rise, overshoot,
                                 settling) from an oscilloscope CSV export
    decay CSV                    exponential decay time constant (output-capacitance method)
    capacitance --tau-open T1 --tau-bleed T2 --bleed-ohms R
                                 capacitance from two decay time constants
    vcd FILE                     logic-analyser VCD export: edges, frequency, duty, pulse widths,
                                 channel-to-channel skew

Input CSV files may contain comment lines starting with '#'. They are skipped, so instrument and
session metadata can live at the top of each data sheet. Every output states its assumptions.
Results computed from SYNTHETIC files are not physical evidence.

See tools/measurement/README.md for formulas and the uncertainty treatment.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

MANIFEST_NAME = "MANIFEST.sha256"
SQRT3 = math.sqrt(3.0)

# ACS724 datasheet (Allegro ACS724-DS Rev. 25, common characteristics, VCC 4.5-5.5 V, TA 25 C):
# typical ratiometry coefficients. They are typical values, not limits; outputs that use them say so.
ACS724_SENS_RAT_COEF = 1.3
ACS724_QVO_RAT_COEF = 1.0


# --------------------------------------------------------------------------------------------
# CSV helpers
# --------------------------------------------------------------------------------------------

def read_rows(path: Path) -> List[Dict[str, str]]:
    """Read a CSV with a header row, skipping blank lines and lines starting with '#'."""
    with path.open(newline="", encoding="utf-8-sig") as fh:
        lines = [ln for ln in fh if ln.strip() and not ln.lstrip().startswith("#")]
    return [{k.strip(): (v or "").strip() for k, v in row.items() if k is not None}
            for row in csv.DictReader(lines)]


def fnum(row: Dict[str, str], key: str, default: Optional[float] = None) -> Optional[float]:
    v = row.get(key, "")
    if v == "" or v.upper() in {"NA", "N/A", "-"}:
        return default
    return float(v)


def read_numeric_table(path: Path) -> Tuple[List[str], List[List[float]]]:
    """Read a numeric CSV export (oscilloscope). Non-numeric lines before the data are treated as
    header/metadata; the last such line with the same number of fields is used as column names."""
    names: List[str] = []
    data: List[List[float]] = []
    with path.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
        for row in csv.reader(fh):
            cells = [c.strip() for c in row if c.strip() != ""]
            if not cells or cells[0].startswith("#"):
                continue
            try:
                vals = [float(c) for c in cells]
            except ValueError:
                if not data:
                    names = cells
                continue
            data.append(vals)
    if not data:
        raise SystemExit(f"{path}: no numeric rows found")
    return names, data


def column(names: Sequence[str], data: List[List[float]], sel: str) -> List[float]:
    """Select a column by zero-based index or by header name."""
    if sel.isdigit():
        idx = int(sel)
    elif sel in names:
        idx = list(names).index(sel)
    else:
        raise SystemExit(f"column {sel!r} not found; header was {list(names)}")
    return [r[idx] for r in data if len(r) > idx]


# --------------------------------------------------------------------------------------------
# Uncertainty primitives
# --------------------------------------------------------------------------------------------

def spec_bound(reading: float, pct: float, digits: float, resolution: float) -> float:
    """Manufacturer accuracy bound +-(pct % of reading + digits x resolution). A limit, not a
    standard uncertainty."""
    return abs(reading) * pct / 100.0 + digits * resolution


def u_rect(bound: float) -> float:
    """Standard uncertainty of a bound under an ASSUMED rectangular distribution (bound / sqrt 3)."""
    return bound / SQRT3


def u_quantization(resolution: float) -> float:
    """Standard uncertainty of rounding to a resolution step (step / sqrt 12)."""
    return resolution / math.sqrt(12.0)


def combine(u: Sequence[float], r: Optional[Sequence[Sequence[float]]] = None) -> float:
    """Combine standard uncertainties. Independent by default (root-sum-square). A correlation
    matrix r may be given; r[i][j] = 1 adds the two contributions linearly."""
    total = sum(x * x for x in u)
    if r is not None:
        for i in range(len(u)):
            for j in range(i + 1, len(u)):
                total += 2.0 * r[i][j] * u[i] * u[j]
    return math.sqrt(max(total, 0.0))


@dataclass
class Fit:
    intercept: float
    slope: float
    se_intercept: float
    se_slope: float
    residuals: List[float]
    n: int


def linear_fit(x: Sequence[float], y: Sequence[float]) -> Fit:
    """Ordinary least squares y = a + b x with the usual standard errors."""
    n = len(x)
    if n < 3:
        raise SystemExit("at least three points are needed for a fit")
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxx = sum((xi - mx) ** 2 for xi in x)
    if sxx == 0:
        raise SystemExit("all x values are equal; no fit possible")
    b = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / sxx
    a = my - b * mx
    res = [yi - (a + b * xi) for xi, yi in zip(x, y)]
    s2 = sum(e * e for e in res) / (n - 2)
    se_b = math.sqrt(s2 / sxx)
    se_a = math.sqrt(s2 * (1.0 / n + mx * mx / sxx))
    return Fit(a, b, se_a, se_b, res, n)


def fmt(v: Optional[float], nd: int = 6) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{v:.{nd}g}"


def table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> str:
    rows = [[str(c) for c in r] for r in rows]
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def synthetic_banner(path: Path) -> str:
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:2000].upper()
    except OSError:
        return ""
    if "SYNTHETIC" in head or "SYNTHETIC" in path.name.upper():
        return "**SYNTHETIC INPUT: these results are not physical evidence.**\n\n"
    return ""


# --------------------------------------------------------------------------------------------
# manifest / verify
# --------------------------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(root: Path) -> List[Tuple[str, str]]:
    entries = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.name != MANIFEST_NAME and not p.name.startswith("."):
            entries.append((sha256_file(p), p.relative_to(root).as_posix()))
    return entries


def cmd_manifest(args: argparse.Namespace) -> int:
    root = Path(args.dir)
    if not root.is_dir():
        raise SystemExit(f"{root} is not a directory")
    entries = build_manifest(root)
    text = "".join(f"{h}  {name}\n" for h, name in entries)
    mpath = root / MANIFEST_NAME
    mpath.write_text(text, encoding="utf-8")
    print(f"{len(entries)} files hashed; manifest written to {mpath}")
    print(f"manifest SHA-256 (cite in the evidence record): {sha256_file(mpath)}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    root = Path(args.dir)
    mpath = root / MANIFEST_NAME
    if not mpath.exists():
        raise SystemExit(f"no {MANIFEST_NAME} in {root}")
    expected = {}
    for line in mpath.read_text(encoding="utf-8").splitlines():
        if line.strip():
            h, name = line.split("  ", 1)
            expected[name] = h
    actual = dict((n, h) for h, n in build_manifest(root))
    bad = 0
    for name, h in sorted(expected.items()):
        if name not in actual:
            print(f"MISSING  {name}")
            bad += 1
        elif actual[name] != h:
            print(f"CHANGED  {name}")
            bad += 1
    for name in sorted(set(actual) - set(expected)):
        print(f"UNLISTED {name}")
        bad += 1
    print(f"manifest SHA-256: {sha256_file(mpath)}")
    print("verify: OK" if bad == 0 else f"verify: {bad} discrepancies")
    return 0 if bad == 0 else 1


# --------------------------------------------------------------------------------------------
# spec
# --------------------------------------------------------------------------------------------

def cmd_spec(args: argparse.Namespace) -> int:
    b = spec_bound(args.reading, args.pct, args.digits, args.resolution)
    print(f"reading {args.reading} ; spec +-({args.pct} % + {args.digits} digits) at resolution {args.resolution}")
    print(f"manufacturer error bound      : +-{b:.6g}")
    print(f"standard uncertainty (ASSUMED rectangular, bound/sqrt3): {u_rect(b):.6g}")
    print("The bound is valid only under the manufacturer's stated conditions (temperature, humidity,"
          " period since calibration). It is not a traceable calibration.")
    return 0


# --------------------------------------------------------------------------------------------
# compare (read-back or meter comparison)
# --------------------------------------------------------------------------------------------

def compare_rows(rows: List[Dict[str, str]]) -> List[Dict[str, Optional[float]]]:
    out = []
    for r in rows:
        dut, ref = fnum(r, "dut_reading"), fnum(r, "ref_reading")
        if dut is None or ref is None:
            continue
        rb = spec_bound(ref, fnum(r, "ref_spec_pct", 0.0), fnum(r, "ref_spec_digits", 0.0),
                        fnum(r, "ref_resolution", 0.0))
        dpct = fnum(r, "dut_spec_pct")
        db = (spec_bound(dut, dpct, fnum(r, "dut_spec_digits", 0.0), fnum(r, "dut_resolution", 0.0))
              if dpct is not None else None)
        err = dut - ref
        out.append({"point_id": r.get("point_id", ""), "unit": r.get("unit", ""), "ref": ref, "dut": dut,
                    "error": err, "ref_bound": rb, "dut_bound": db,
                    "combined_bound": (rb + db) if db is not None else None})
    return out


def cmd_compare(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    res = compare_rows(read_rows(path))
    if not res:
        raise SystemExit("no rows with both dut_reading and ref_reading")
    print(synthetic_banner(path) + f"Comparison: {path.name}\n")
    rows = []
    for e in res:
        if e["combined_bound"] is not None:
            obs = "within combined bounds" if abs(e["error"]) <= e["combined_bound"] else "EXCEEDS combined bounds"
        else:
            obs = "DUT spec not given"
        rows.append([e["point_id"], e["unit"], fmt(e["ref"]), fmt(e["dut"]), fmt(e["error"], 4),
                     fmt(e["ref_bound"], 3), fmt(e["dut_bound"], 3), obs])
    print(table(["point", "unit", "reference", "DUT", "DUT - ref", "ref bound +-", "DUT bound +-", "observation"], rows))
    print("\nBounds are manufacturer limits (linear sum when both are given: a worst-case comparison, not a"
          " statistical statement). An observation is not an acceptance decision: acceptance is the"
          " owner's, against the use the readiness record states.")
    return 0


# --------------------------------------------------------------------------------------------
# ACS724
# --------------------------------------------------------------------------------------------

def acs724_analysis(rows: List[Dict[str, str]], nominal_sens: Optional[float]) -> Dict[str, object]:
    pts = []
    for r in rows:
        i, v = fnum(r, "i_ref_A"), fnum(r, "vout_V")
        if i is None or v is None:
            continue
        pts.append({"id": r.get("point_id", ""), "i": i, "v": v, "vcc": fnum(r, "vcc_V"),
                    "i_pct": fnum(r, "i_ref_spec_pct", 0.0), "i_dig": fnum(r, "i_ref_spec_digits", 0.0),
                    "i_res": fnum(r, "i_ref_resolution_A", 0.0),
                    "v_pct": fnum(r, "vout_spec_pct", 0.0), "v_dig": fnum(r, "vout_spec_digits", 0.0),
                    "v_res": fnum(r, "vout_resolution_V", 0.0),
                    "transfer_A": fnum(r, "i_transfer_u_A", 0.0)})
    if len(pts) < 3:
        raise SystemExit("at least three points with i_ref_A and vout_V are needed")
    fit = linear_fit([p["i"] for p in pts], [p["v"] for p in pts])
    vccs = [p["vcc"] for p in pts if p["vcc"] is not None]
    vcc = statistics.fmean(vccs) if vccs else None
    # repeatability: group by setpoint id (point_id), standard deviation of vout
    groups: Dict[str, List[float]] = {}
    for p in pts:
        groups.setdefault(p["id"], []).append(p["v"])
    rep = [(k, len(v), statistics.stdev(v)) for k, v in groups.items() if len(v) >= 2]
    pooled = math.sqrt(statistics.fmean([s * s for _, _, s in rep])) if rep else None
    imax = max(abs(p["i"]) for p in pts)
    # Uncertainty budget for the sensitivity (relative) and offset (V)
    # Reference-current gain error (pct part) is common to all points -> fully correlated -> maps
    # one-to-one into the slope. Digits/resolution parts vary point to point -> treated as random;
    # their effect is already present in the residual scatter (statistical term).
    i_pct = max(p["i_pct"] for p in pts)
    v_pct = max(p["v_pct"] for p in pts)
    u_sens_rel = {
        "statistical (fit standard error)": fit.se_slope / abs(fit.slope),
        "reference-current gain bound (rectangular, correlated)": u_rect(i_pct / 100.0),
        "VOUT meter gain bound (rectangular, correlated)": u_rect(v_pct / 100.0),
    }
    transfer = max(p["transfer_A"] for p in pts)
    if transfer:
        u_sens_rel["CC set-point transfer (rectangular)"] = u_rect(transfer) / imax
    u_sens_rel_c = combine(list(u_sens_rel.values()))
    zero = [p for p in pts if abs(p["i"]) < 1e-9]
    v0 = zero[0]["v"] if zero else fit.intercept
    u_off = {
        "statistical (intercept standard error)": fit.se_intercept,
        "VOUT meter bound at offset (rectangular)": u_rect(spec_bound(v0, v_pct, max(p["v_dig"] for p in pts),
                                                                         max(p["v_res"] for p in pts))),
    }
    u_off_c = combine(list(u_off.values()))
    out: Dict[str, object] = {"fit": fit, "vcc": vcc, "rep": rep, "pooled": pooled, "imax": imax,
                              "u_sens_rel": u_sens_rel, "u_sens_rel_c": u_sens_rel_c,
                              "u_off": u_off, "u_off_c": u_off_c, "pts": pts}
    if vcc:
        out["offset_minus_half_vcc"] = fit.intercept - vcc / 2.0
        out["sens_at_5V"] = fit.slope / (1.0 + ACS724_SENS_RAT_COEF * (vcc - 5.0) / 5.0)
        out["offset_at_5V"] = fit.intercept * (5.0 / vcc) ** ACS724_QVO_RAT_COEF
    if nominal_sens:
        out["sens_dev_pct"] = (fit.slope - nominal_sens) / nominal_sens * 100.0
    return out


def cmd_acs724(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    a = acs724_analysis(read_rows(path), args.nominal_sens)
    fit: Fit = a["fit"]  # type: ignore[assignment]
    print(synthetic_banner(path) + f"ACS724 transfer function: {path.name}\n")
    print("Model: VOUT = offset + sensitivity x I_ref (ordinary least squares over all rows)\n")
    rows = [["sensitivity", f"{fit.slope*1000:.3f} mV/A", f"{fit.se_slope*1000:.3f} mV/A"],
            ["offset (VOUT at 0 A)", f"{fit.intercept*1000:.2f} mV", f"{fit.se_intercept*1000:.2f} mV"]]
    print(table(["quantity", "value", "fit standard error"], rows))
    if a.get("vcc"):
        print(f"\nMean measured VCC: {a['vcc']:.4f} V")
        print(f"Offset - VCC/2: {a['offset_minus_half_vcc']*1000:+.2f} mV")
        print(f"Sensitivity referred to 5.000 V (TYPICAL ratiometry coefficient {ACS724_SENS_RAT_COEF}, an assumption):"
              f" {a['sens_at_5V']*1000:.3f} mV/A")
    if "sens_dev_pct" in a:
        print(f"Sensitivity deviation from nominal {args.nominal_sens*1000:.0f} mV/A: {a['sens_dev_pct']:+.2f} %")
    worst = max(abs(e) for e in fit.residuals)
    print(f"\nResiduals: max |residual| {worst*1000:.2f} mV = {worst/abs(fit.slope)*1000:.1f} mA equivalent;"
          f" nonlinearity {worst/(abs(fit.slope)*a['imax'])*100:.3f} % of the characterized span +-{a['imax']:g} A")
    print(table(["point", "I_ref (A)", "VOUT (V)", "residual (mV)", "residual (mA equiv.)"],
                [[p["id"], fmt(p["i"]), fmt(p["v"]), f"{e*1000:+.2f}", f"{e/fit.slope*1000:+.1f}"]
                 for p, e in zip(a["pts"], fit.residuals)]))
    if a["rep"]:
        print("\nRepeatability (standard deviation of repeated readings at the same point):")
        print(table(["point", "n", "s (mV)", "s (mA equiv.)"],
                    [[k, n, f"{s*1000:.3f}", f"{s/abs(fit.slope)*1000:.2f}"] for k, n, s in a["rep"]]))
        print(f"Pooled: {a['pooled']*1000:.3f} mV")
    print("\nUncertainty budget, sensitivity (relative standard uncertainties):")
    print(table(["contribution", "u (%)"], [[k, f"{v*100:.3f}"] for k, v in a["u_sens_rel"].items()]))
    print(f"Combined (root-sum-square of independent groups): {a['u_sens_rel_c']*100:.3f} %;"
          f" expanded (k = 2): {2*a['u_sens_rel_c']*100:.3f} %")
    print("\nUncertainty budget, offset (standard uncertainties):")
    print(table(["contribution", "u (mV)"], [[k, f"{v*1000:.3f}"] for k, v in a["u_off"].items()]))
    print(f"Combined: {a['u_off_c']*1000:.3f} mV; expanded (k = 2): {2*a['u_off_c']*1000:.3f} mV")
    print("\nAssumptions: manufacturer bounds converted with a rectangular distribution; the percentage-of-"
          "reading part of each meter's bound is common to all points (correlated) and enters the slope"
          " directly; digit/resolution parts are treated as random and are represented by the fit's"
          " statistical term. Temperature, warm-up and supply effects are separate tests and are not"
          " included here. No acceptance threshold is applied.")
    return 0


# --------------------------------------------------------------------------------------------
# waveform
# --------------------------------------------------------------------------------------------

def waveform_metrics(t: List[float], v: List[float], band: Optional[float], edge_frac: float = 0.1) -> Dict[str, float]:
    n = len(v)
    m: Dict[str, float] = {"n": n, "dt": (t[-1] - t[0]) / (n - 1) if n > 1 else float("nan"),
                           "duration": t[-1] - t[0], "mean": statistics.fmean(v),
                           "std": statistics.pstdev(v), "min": min(v), "max": max(v),
                           "rms": math.sqrt(statistics.fmean([x * x for x in v]))}
    m["pk_pk"] = m["max"] - m["min"]
    ipk = max(range(n), key=lambda k: abs(v[k]))
    m["peak_abs"], m["t_peak_abs"] = v[ipk], t[ipk]
    if band is not None:
        w = max(1, int(n * edge_frac))
        v0, v1 = statistics.fmean(v[:w]), statistics.fmean(v[-w:])
        step = v1 - v0
        m["initial"], m["final"], m["step"] = v0, v1, step
        if step != 0:
            sgn = 1 if step > 0 else -1

            def first_cross(level: float) -> Optional[float]:
                for k in range(1, n):
                    if sgn * (v[k] - level) >= 0 and sgn * (v[k - 1] - level) < 0:
                        f = (level - v[k - 1]) / (v[k] - v[k - 1])
                        return t[k - 1] + f * (t[k] - t[k - 1])
                return None
            t10, t50, t90 = (first_cross(v0 + f * step) for f in (0.1, 0.5, 0.9))
            if t10 is not None and t90 is not None:
                m["rise_10_90"] = t90 - t10
            if t50 is not None:
                m["t50"] = t50
                ext = max(v) if sgn > 0 else min(v)
                m["overshoot_pct"] = max(0.0, sgn * (ext - v1) / abs(step) * 100.0)
                tol = band * abs(step)
                last_out = None
                for k in range(n):
                    if t[k] >= t50 and abs(v[k] - v1) > tol:
                        last_out = t[k]
                m["settling_time"] = (last_out - t50) if last_out is not None else 0.0
    return m


def cmd_waveform(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    names, data = read_numeric_table(path)
    v = [(x - args.offset) * args.gain for x in column(names, data, args.value_col)]
    if args.time_col is not None:
        t = column(names, data, args.time_col)
    elif args.dt:
        t = [k * args.dt for k in range(len(v))]
    else:
        raise SystemExit("give --time-col or --dt (sample interval in seconds)")
    m = waveform_metrics(t, v, args.settle_band, args.edge_frac)
    print(synthetic_banner(path) + f"Waveform: {path.name} (value = (raw - {args.offset}) x {args.gain} {args.unit})\n")
    keys = ["n", "dt", "duration", "mean", "std", "rms", "min", "max", "pk_pk", "peak_abs", "t_peak_abs",
            "initial", "final", "step", "t50", "rise_10_90", "overshoot_pct", "settling_time"]
    print(table(["metric", "value"], [[k, fmt(m[k])] for k in keys if k in m]))
    if args.settle_band is not None:
        print(f"\nStep metrics: initial/final = means of the first/last {args.edge_frac*100:g} % of the record (the pre-trigger part must be longer); settling band"
              f" +-{args.settle_band*100:g} % of the step, measured from the 50 % crossing. Time resolution is the"
              f" sample interval ({fmt(m['dt'])} s); events shorter than a few samples are not resolved.")
    return 0


# --------------------------------------------------------------------------------------------
# decay / capacitance
# --------------------------------------------------------------------------------------------

def decay_tau(t: List[float], v: List[float], hi: float, lo: float) -> Tuple[float, float, int]:
    v0 = max(v)
    k0 = v.index(v0)
    xs, ys = [], []
    for ti, vi in zip(t[k0:], v[k0:]):
        if lo * v0 <= vi <= hi * v0 and vi > 0:
            xs.append(ti)
            ys.append(math.log(vi))
    if len(xs) < 3:
        raise SystemExit("too few samples in the decay window; widen --hi/--lo or check the record")
    f = linear_fit(xs, ys)
    if f.slope >= 0:
        raise SystemExit("no decay found in the window")
    tau = -1.0 / f.slope
    return tau, f.se_slope * tau * tau, len(xs)


def cmd_decay(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    names, data = read_numeric_table(path)
    v = column(names, data, args.value_col)
    t = column(names, data, args.time_col) if args.time_col is not None else [k * args.dt for k in range(len(v))]
    tau, se, n = decay_tau(t, v, args.hi, args.lo)
    print(synthetic_banner(path) + f"Decay {path.name}: tau = {tau:.6g} s (fit standard error {se:.3g} s,"
          f" {n} samples between {args.lo*100:g} % and {args.hi*100:g} % of the peak)")
    print("Model: single exponential v = V0 exp(-t/tau) towards 0 V. A non-zero asymptote or a non-linear"
          " discharge path (supply internals) biases tau; inspect the residual shape before relying on it.")
    return 0


def capacitance_from_taus(tau_open: float, tau_bleed: float, bleed_ohms: float) -> float:
    """Two decays of the same capacitance C: internal discharge only (tau_open = R_int C) and with an
    added bleed resistor (1/tau_bleed = 1/(R_int C) + 1/(R_b C)). Then C = 1 / (R_b (1/tau_bleed - 1/tau_open))."""
    d = 1.0 / tau_bleed - 1.0 / tau_open
    if d <= 0:
        raise SystemExit("tau with the bleed resistor must be shorter than tau without it")
    return 1.0 / (bleed_ohms * d)


def cmd_capacitance(args: argparse.Namespace) -> int:
    c = capacitance_from_taus(args.tau_open, args.tau_bleed, args.bleed_ohms)
    print(f"C = {c:.6g} F ({c*1e6:.4g} uF)")
    if args.volts:
        print(f"Stored energy at {args.volts} V: {0.5*c*args.volts**2:.4g} J")
    print("Assumes one lumped capacitance and linear discharge paths; a provisional engineering estimate.")
    return 0


# --------------------------------------------------------------------------------------------
# VCD (PulseView / sigrok export)
# --------------------------------------------------------------------------------------------

_TS_UNITS = {"s": 1.0, "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12, "fs": 1e-15}


def parse_vcd(text: str) -> Tuple[Dict[str, str], Dict[str, List[Tuple[float, int]]]]:
    """Return (id -> name, name -> [(time_s, value)]) for single-bit signals."""
    tokens = text.split()
    ids: Dict[str, str] = {}
    scale = 1.0
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "$timescale":
            j = i + 1
            spec = ""
            while tokens[j] != "$end":
                spec += tokens[j]
                j += 1
            num = "".join(ch for ch in spec if ch.isdigit()) or "1"
            unit = "".join(ch for ch in spec if ch.isalpha())
            scale = int(num) * _TS_UNITS[unit]
            i = j
        elif tok == "$var":
            # $var wire 1 <id> <name> $end
            ids[tokens[i + 3]] = tokens[i + 4]
            i += 5
        elif tok == "$enddefinitions":
            i += 2
            break
        i += 1
    series: Dict[str, List[Tuple[float, int]]] = {n: [] for n in ids.values()}
    t = 0.0
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("#"):
            t = int(tok[1:]) * scale
        elif tok[0] in "01xXzZ" and tok[1:] in ids:
            val = 1 if tok[0] == "1" else 0 if tok[0] == "0" else -1
            name = ids[tok[1:]]
            if not series[name] or series[name][-1][1] != val:
                series[name].append((t, val))
        i += 1
    return ids, series


def edge_stats(ch: List[Tuple[float, int]]) -> Dict[str, float]:
    rises = [t for (t, v), (_, pv) in zip(ch[1:], ch[:-1]) if v == 1 and pv == 0]
    falls = [t for (t, v), (_, pv) in zip(ch[1:], ch[:-1]) if v == 0 and pv == 1]
    s: Dict[str, float] = {"rising": len(rises), "falling": len(falls)}
    if len(rises) >= 2:
        periods = [b - a for a, b in zip(rises, rises[1:])]
        s["period_mean"] = statistics.fmean(periods)
        s["period_std"] = statistics.pstdev(periods)
        s["freq"] = 1.0 / s["period_mean"]
    highs = []
    for r in rises:
        nxt = [f for f in falls if f > r]
        if nxt:
            highs.append(nxt[0] - r)
    lows = []
    for f in falls:
        nxt = [r for r in rises if r > f]
        if nxt:
            lows.append(nxt[0] - f)
    if highs:
        s["min_high"] = min(highs)
    if lows:
        s["min_low"] = min(lows)
    if highs and "period_mean" in s:
        s["duty_pct"] = statistics.fmean(highs) / s["period_mean"] * 100.0
    s["first_rise"] = rises[0] if rises else float("nan")
    s["_rises"] = rises  # type: ignore[assignment]
    return s


def cmd_vcd(args: argparse.Namespace) -> int:
    path = Path(args.file)
    _, series = parse_vcd(path.read_text(encoding="utf-8", errors="replace"))
    print(synthetic_banner(path) + f"VCD: {path.name}\n")
    stats = {n: edge_stats(ch) for n, ch in series.items()}
    print(table(["channel", "rising", "falling", "freq (Hz)", "period s.d. (s)", "duty (%)",
                 "min high (s)", "min low (s)", "first rise (s)"],
                [[n, s["rising"], s["falling"], fmt(s.get("freq")), fmt(s.get("period_std")), fmt(s.get("duty_pct"), 4),
                  fmt(s.get("min_high")), fmt(s.get("min_low")), fmt(s.get("first_rise"))] for n, s in stats.items()]))
    ref = args.ref or next(iter(stats), None)
    if ref and ref in stats and len(stats) > 1:
        rows = []
        for n, s in stats.items():
            if n == ref:
                continue
            d = []
            for r in s["_rises"]:  # type: ignore[union-attr]
                near = min(stats[ref]["_rises"], key=lambda x: abs(x - r), default=None)  # type: ignore[arg-type]
                if near is not None:
                    d.append(r - near)
            if d:
                rows.append([n, len(d), fmt(statistics.fmean(d)), fmt(max(abs(x) for x in d))])
        print(f"\nRising-edge skew relative to {ref} (nearest edge):")
        print(table(["channel", "edges", "mean skew (s)", "max |skew| (s)"], rows))
    print("\nTiming resolution is one sample period of the capture; a logic-analyser level says nothing about"
          " the analog voltage of the signal.")
    return 0


# --------------------------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("manifest"); s.add_argument("dir"); s.set_defaults(fn=cmd_manifest)
    s = sub.add_parser("verify"); s.add_argument("dir"); s.set_defaults(fn=cmd_verify)
    s = sub.add_parser("spec")
    for a in ("reading", "pct", "digits", "resolution"):
        s.add_argument(f"--{a}", type=float, required=True)
    s.set_defaults(fn=cmd_spec)
    s = sub.add_parser("compare"); s.add_argument("csv"); s.set_defaults(fn=cmd_compare)
    s = sub.add_parser("acs724"); s.add_argument("csv")
    s.add_argument("--nominal-sens", type=float, help="nominal sensitivity in V/A (0.200 for +-10 A, 0.100 for +-20 A)")
    s.set_defaults(fn=cmd_acs724)
    s = sub.add_parser("waveform"); s.add_argument("csv")
    s.add_argument("--value-col", default="1"); s.add_argument("--time-col")
    s.add_argument("--dt", type=float); s.add_argument("--offset", type=float, default=0.0)
    s.add_argument("--gain", type=float, default=1.0); s.add_argument("--unit", default="")
    s.add_argument("--settle-band", type=float, help="settling band as a fraction of the step, e.g. 0.02")
    s.add_argument("--edge-frac", type=float, default=0.1,
                   help="fraction of the record averaged for the initial and final levels (default 0.1);"
                        " the pre-trigger part of the capture must be longer than this")
    s.set_defaults(fn=cmd_waveform)
    s = sub.add_parser("decay"); s.add_argument("csv")
    s.add_argument("--value-col", default="1"); s.add_argument("--time-col"); s.add_argument("--dt", type=float)
    s.add_argument("--hi", type=float, default=0.9); s.add_argument("--lo", type=float, default=0.1)
    s.set_defaults(fn=cmd_decay)
    s = sub.add_parser("capacitance")
    s.add_argument("--tau-open", type=float, required=True); s.add_argument("--tau-bleed", type=float, required=True)
    s.add_argument("--bleed-ohms", type=float, required=True); s.add_argument("--volts", type=float)
    s.set_defaults(fn=cmd_capacitance)
    s = sub.add_parser("vcd"); s.add_argument("file"); s.add_argument("--ref", help="reference channel name")
    s.set_defaults(fn=cmd_vcd)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
