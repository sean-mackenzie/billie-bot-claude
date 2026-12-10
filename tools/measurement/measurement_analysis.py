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
                                 repeatability, parameter uncertainty budget (reported as
                                 INCOMPLETE when an input is missing) and, with --use-vout-u,
                                 the uncertainty of a later current measurement
    waveform CSV                 waveform statistics, peak, and step metrics (rise, overshoot,
                                 settling) from an oscilloscope CSV export
    decay CSV                    exponential decay time constant with a single-exponential
                                 model check (output-capacitance method)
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
# Specification fields: known value, known zero, not applicable, or MISSING
# --------------------------------------------------------------------------------------------
# A blank cell is MISSING (unknown): it is never replaced by zero. "0" is a known zero
# contribution. "n/a" declares the contribution not applicable (for example no transfer step in
# method A); it contributes nothing and is reported as declared.

GIVEN, KNOWN_ZERO, NOT_APPLICABLE, MISSING = "given", "known zero", "declared n/a", "MISSING"


def sfield(row: Dict[str, str], key: str) -> Tuple[Optional[float], str]:
    v = row.get(key, "").strip()
    if v == "" or v == "-":
        return None, MISSING
    if v.lower() in {"n/a", "na", "not applicable"}:
        return 0.0, NOT_APPLICABLE
    x = float(v)
    return x, (KNOWN_ZERO if x == 0 else GIVEN)


def spec_parts(row: Dict[str, str], pct_key: str, dig_key: str, res_key: str,
               reading: float) -> Tuple[Optional[float], Optional[float], List[str]]:
    """Split a +-(pct % of reading + digits x resolution) specification into its gain part
    (pct % of |reading|) and its digit part (digits x resolution). Returns (gain, digit, missing
    keys). The digit part already covers display resolution: no separate quantization term is
    added (it would be counted twice)."""
    missing = []
    pct, ps = sfield(row, pct_key)
    dig, ds = sfield(row, dig_key)
    res, rs = sfield(row, res_key)
    if ps == MISSING:
        missing.append(pct_key)
    if ds == MISSING:
        missing.append(dig_key)
    if dig not in (None, 0.0) and rs == MISSING:
        missing.append(res_key)
    gain = abs(reading) * pct / 100.0 if pct is not None else None
    digit = (dig * res if dig else 0.0) if (dig is not None and (dig == 0.0 or res is not None)) else None
    return gain, digit, missing


# --------------------------------------------------------------------------------------------
# compare (read-back or meter comparison)
# --------------------------------------------------------------------------------------------

def compare_rows(rows: List[Dict[str, str]]) -> List[Dict[str, object]]:
    out = []
    for r in rows:
        dut, ref = fnum(r, "dut_reading"), fnum(r, "ref_reading")
        if dut is None or ref is None:
            continue
        rg, rd, rmiss = spec_parts(r, "ref_spec_pct", "ref_spec_digits", "ref_resolution", ref)
        rb = rg + rd if not rmiss else None
        dkeys = ("dut_spec_pct", "dut_spec_digits", "dut_resolution")
        if all(r.get(k, "").strip() == "" for k in dkeys):
            db, dmiss, dut_given = None, [], False
        else:
            dg, dd, dmiss = spec_parts(r, *dkeys, dut)
            db, dut_given = (dg + dd if not dmiss else None), True
        out.append({"point_id": r.get("point_id", ""), "unit": r.get("unit", ""), "ref": ref, "dut": dut,
                    "error": dut - ref, "ref_bound": rb, "dut_bound": db, "dut_spec_given": dut_given,
                    "missing": rmiss + dmiss,
                    "combined_bound": (rb + db) if (rb is not None and db is not None) else None})
    return out


def cmd_compare(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    res = compare_rows(read_rows(path))
    if not res:
        raise SystemExit("no rows with both dut_reading and ref_reading")
    print(synthetic_banner(path) + f"Comparison: {path.name}\n")
    rows = []
    for e in res:
        if e["missing"]:
            obs = "INCOMPLETE: missing " + ", ".join(e["missing"])  # type: ignore[arg-type]
        elif e["combined_bound"] is not None:
            obs = "within combined bounds" if abs(e["error"]) <= e["combined_bound"] else "EXCEEDS combined bounds"
        elif not e["dut_spec_given"]:
            obs = "DUT spec not given: characterization only, no judgement against the DUT"
        else:
            obs = "INCOMPLETE"
        rows.append([e["point_id"], e["unit"], fmt(e["ref"]), fmt(e["dut"]), fmt(e["error"], 4),
                     fmt(e["ref_bound"], 3), fmt(e["dut_bound"], 3), obs])
    print(table(["point", "unit", "reference", "DUT", "DUT - ref", "ref bound +-", "DUT bound +-", "observation"], rows))
    print("\nBounds are manufacturer limits (linear sum when both are given: a worst-case comparison, not a"
          " statistical statement). A blank specification cell is MISSING and is never taken as zero; write 0"
          " for a known zero and n/a for a declared non-applicable term. An observation is not an acceptance"
          " decision: acceptance is the owner's, against the use the readiness record states.")
    return 0


# --------------------------------------------------------------------------------------------
# ACS724
# --------------------------------------------------------------------------------------------
# Measurement model during characterization: VOUT_i = V0 + S * I_true,i (at the session's VCC).
# Least squares on the recorded (I_ref,i, VOUT_i) gives S and V0. Each instrument contribution is
# propagated to S and V0 through the least-squares weights:
#   slope     S  = sum c_i VOUT_i,  c_i = (x_i - xbar)/Sxx
#   intercept V0 = sum w_i VOUT_i,  w_i = 1/n - xbar c_i
# An error e_i in I_ref changes VOUT by -S e_i in the model, an error e_i in VOUT by e_i.
#  - percentage-of-reading (gain) part, one range: one common relative error eps, propagated
#    exactly (I_ref gain: dS = S eps, dV0 = 0; VOUT gain: dS = S eps, dV0 = V0 eps).
#  - digit part, transfer bound, VCC variation: per-point errors whose sign pattern is unknown;
#    propagated WORST CASE (sum |c_i| e_i, sum |w_i| e_i). Conservative by construction.
# Each bound is converted to a standard uncertainty with an ASSUMED rectangular distribution
# (bound/sqrt3). The fit's statistical term (residual scatter) is kept separate; it partly overlaps
# the random part of the meter specifications, a conservative double count that is stated.

@dataclass
class Term:
    name: str
    status: str                  # GIVEN / KNOWN_ZERO / NOT_APPLICABLE / MISSING
    u_s: Optional[float] = None  # standard uncertainty contributed to S (V/A)
    u_v0: Optional[float] = None  # standard uncertainty contributed to V0 (V)
    signed: bool = False         # True: u_s and u_v0 come from one common error (signs known)
    basis: str = ""


def _status(statuses: Sequence[str]) -> str:
    if MISSING in statuses:
        return MISSING
    if all(s == NOT_APPLICABLE for s in statuses):
        return NOT_APPLICABLE
    if all(s in (KNOWN_ZERO, NOT_APPLICABLE) for s in statuses):
        return KNOWN_ZERO
    return GIVEN


def acs724_analysis(rows: List[Dict[str, str]], nominal_sens: Optional[float]) -> Dict[str, object]:
    pts = []
    for r in rows:
        i, v = fnum(r, "i_ref_A"), fnum(r, "vout_V")
        if i is None or v is None:
            continue
        pts.append({"id": r.get("point_id", ""), "i": i, "v": v, "row": r})
    if len(pts) < 3:
        raise SystemExit("at least three points with i_ref_A and vout_V are needed")
    x = [p["i"] for p in pts]
    y = [p["v"] for p in pts]
    fit = linear_fit(x, y)
    S, V0, n = fit.slope, fit.intercept, len(pts)
    xbar = statistics.fmean(x)
    sxx = sum((xi - xbar) ** 2 for xi in x)
    c = [(xi - xbar) / sxx for xi in x]
    w = [1.0 / n - xbar * ci for ci in c]
    s2 = sum(e * e for e in fit.residuals) / (n - 2)
    cov_stat = -xbar * s2 / sxx

    terms: List[Term] = [Term("statistical (fit standard errors, type A)", GIVEN, fit.se_slope, fit.se_intercept,
                              basis="residual scatter; covariance used in the current table")]
    missing: List[str] = []

    def worst(errs: Sequence[float], scale_x: bool) -> Tuple[float, float]:
        k = abs(S) if scale_x else 1.0
        return (k * sum(abs(ci) * e for ci, e in zip(c, errs)) / SQRT3,
                k * sum(abs(wi) * e for wi, e in zip(w, errs)) / SQRT3)

    for label, pre, unit_res, is_x in (("reference current", "i_ref", "i_ref_resolution_A", True),
                                       ("VOUT measurement", "vout", "vout_resolution_V", False)):
        gains, digs, sts_g, sts_d, pcts = [], [], [], [], []
        for p in pts:
            reading = p["i"] if is_x else p["v"]
            g, d, miss = spec_parts(p["row"], f"{pre}_spec_pct", f"{pre}_spec_digits", unit_res, reading)
            missing += [m for m in miss if m not in missing]
            gains.append(g)
            digs.append(d)
            pcts.append(sfield(p["row"], f"{pre}_spec_pct"))
            sts_g.append(pcts[-1][1])
            sts_d.append(sfield(p["row"], f"{pre}_spec_digits")[1])
        st_g, st_d = _status(sts_g), _status(sts_d)
        if st_g == MISSING:
            terms.append(Term(f"{label}: gain (% of reading)", MISSING))
        else:
            pvals = {pv for pv, _ in pcts}
            if len(pvals) == 1:
                eps = pvals.pop() / 100.0
                terms.append(Term(f"{label}: gain (% of reading)", st_g, abs(S) * eps / SQRT3,
                                  (0.0 if is_x else abs(V0) * eps / SQRT3), signed=True,
                                  basis="one common gain error, exact propagation, rectangular"))
            else:
                us, uv = worst([g or 0.0 for g in gains], is_x)
                terms.append(Term(f"{label}: gain (% of reading)", st_g, us, uv,
                                  basis="percentage differs between rows (ranges?): worst case, rectangular"))
        if st_d == MISSING or any(d is None for d in digs):
            terms.append(Term(f"{label}: digits x resolution", MISSING))
        else:
            us, uv = worst(digs, is_x)  # type: ignore[arg-type]
            terms.append(Term(f"{label}: digits x resolution", st_d, us, uv,
                              basis="per-point, sign pattern unknown: worst case, rectangular"))

    tr = [sfield(p["row"], "i_transfer_bound_A") for p in pts]
    st_t = _status([s for _, s in tr])
    if st_t == MISSING:
        terms.append(Term("reference-current transfer (method B)", MISSING))
        missing.append("i_transfer_bound_A")
    else:
        us, uv = worst([v or 0.0 for v, _ in tr], True)
        terms.append(Term("reference-current transfer (method B)", st_t, us, uv,
                          basis="per-point bound, worst case, rectangular"))

    vcc_f = [sfield(p["row"], "vcc_V") for p in pts]
    out: Dict[str, object] = {}
    if any(s == MISSING for _, s in vcc_f):
        terms.append(Term("VCC variation between points", MISSING))
        missing.append("vcc_V")
        vcc = None
    else:
        vccs = [v for v, _ in vcc_f]
        vcc = statistics.fmean(vccs)  # type: ignore[arg-type]
        # effect of each point's VCC deviation, from the TYPICAL ratiometry coefficients
        delta = [abs((vi - vcc) * (ACS724_QVO_RAT_COEF * V0 / vcc + ACS724_SENS_RAT_COEF * S * xi / 5.0))
                 for vi, xi in zip(vccs, x)]  # type: ignore[operator]
        us, uv = worst(delta, False)
        st = KNOWN_ZERO if max(vccs) == min(vccs) else GIVEN  # type: ignore[type-var]
        terms.append(Term("VCC variation between points", st, us, uv,
                          basis="per-point effect from TYPICAL ratiometry coefficients, worst case, rectangular"))
        out["vcc_spread"] = max(vccs) - min(vccs)  # type: ignore[type-var,operator]

    complete = all(t.status != MISSING for t in terms)
    u_s = combine([t.u_s for t in terms]) if complete else None  # type: ignore[misc]
    u_v0 = combine([t.u_v0 for t in terms]) if complete else None  # type: ignore[misc]

    groups: Dict[str, List[float]] = {}
    for p in pts:
        groups.setdefault(p["id"], []).append(p["v"])
    rep = [(k, len(v), statistics.stdev(v)) for k, v in groups.items() if len(v) >= 2]
    pooled = math.sqrt(statistics.fmean([s * s for _, _, s in rep])) if rep else None
    out.update({"fit": fit, "vcc": vcc, "rep": rep, "pooled": pooled, "imax": max(abs(xi) for xi in x),
                "terms": terms, "complete": complete, "missing": missing, "u_s": u_s, "u_v0": u_v0,
                "cov_stat": cov_stat, "pts": pts})
    if vcc:
        out["offset_minus_half_vcc"] = V0 - vcc / 2.0
        k_s = 1.0 + ACS724_SENS_RAT_COEF * (vcc - 5.0) / 5.0
        out["sens_at_5V"] = S / k_s
        out["offset_at_5V"] = V0 * (5.0 / vcc) ** ACS724_QVO_RAT_COEF
        # referral terms: the whole correction is carried as a bound (coefficients are typical only),
        # plus the VCC meter's bound. Both rectangular.
        ref_terms = [("typical ratiometry coefficient (full correction as bound)", GIVEN,
                      abs(out["sens_at_5V"] - S) / SQRT3, abs(out["offset_at_5V"] - V0) / SQRT3)]
        g, d, miss = spec_parts(pts[0]["row"], "vcc_spec_pct", "vcc_spec_digits", "vcc_resolution_V", vcc)
        if miss:
            ref_terms.append(("VCC measurement", MISSING, None, None))
        else:
            b = g + d  # type: ignore[operator]
            ref_terms.append(("VCC measurement", GIVEN if b else KNOWN_ZERO,
                              abs(S * ACS724_SENS_RAT_COEF / 5.0 / k_s ** 2) * b / SQRT3, abs(V0 / vcc) * b / SQRT3))
        out["referral_terms"] = ref_terms
    if nominal_sens:
        out["sens_dev_pct"] = (S - nominal_sens) / nominal_sens * 100.0
    return out


def current_uncertainty(a: Dict[str, object], current: float, u_vout_use: Optional[float]) -> Optional[float]:
    """Standard uncertainty of a later current measurement I = (VOUT - V0)/S at the session's VCC.

    u_I^2 = [u_V^2 + stat(V0,S,cov) + sum_k term_k^2] / S^2, where for each instrument term k the
    effect on I is -(dV0_k + I dS_k)/S: signed (common-error) terms combine with their signs,
    worst-case terms add in magnitude. u_V is the standard uncertainty of the VOUT measurement in
    the later use (another instrument, range and bandwidth). Returns None when the parameter budget
    is incomplete or u_V is not given."""
    if not a["complete"] or u_vout_use is None:
        return None
    fit: Fit = a["fit"]  # type: ignore[assignment]
    S, I = fit.slope, current
    var = u_vout_use ** 2
    for t in a["terms"]:  # type: ignore[union-attr]
        if t.name.startswith("statistical"):
            var += fit.se_intercept ** 2 + I * I * fit.se_slope ** 2 + 2 * I * a["cov_stat"]  # type: ignore[operator]
        elif t.signed:
            var += (t.u_v0 + I * t.u_s) ** 2
        else:
            var += (t.u_v0 + abs(I) * t.u_s) ** 2
    return math.sqrt(max(var, 0.0)) / abs(S)


def cmd_acs724(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    a = acs724_analysis(read_rows(path), args.nominal_sens)
    fit: Fit = a["fit"]  # type: ignore[assignment]
    print(synthetic_banner(path) + f"ACS724 transfer function: {path.name}\n")
    print("Model: VOUT = V0 + S x I_ref (ordinary least squares over all rows, at the session's VCC)\n")
    print(table(["quantity", "value", "fit standard error (statistical only)"],
                [["sensitivity S", f"{fit.slope*1000:.3f} mV/A", f"{fit.se_slope*1000:.3f} mV/A"],
                 ["offset V0 (VOUT at 0 A)", f"{fit.intercept*1000:.2f} mV", f"{fit.se_intercept*1000:.2f} mV"]]))
    if a.get("vcc"):
        print(f"\nMean measured VCC: {a['vcc']:.4f} V (spread between points {a['vcc_spread']*1000:.1f} mV)")
        print(f"V0 - VCC/2: {a['offset_minus_half_vcc']*1000:+.2f} mV")
    if "sens_dev_pct" in a:
        print(f"Sensitivity deviation from nominal {args.nominal_sens*1000:.0f} mV/A: {a['sens_dev_pct']:+.2f} %")
    worst = max(abs(e) for e in fit.residuals)
    print(f"\nResiduals: max |residual| {worst*1000:.2f} mV = {worst/abs(fit.slope)*1000:.1f} mA equivalent;"
          f" validated span (largest |I_ref|): +-{a['imax']:g} A")
    print(table(["point", "I_ref (A)", "VOUT (V)", "residual (mV)", "residual (mA equiv.)"],
                [[p["id"], fmt(p["i"]), fmt(p["v"]), f"{e*1000:+.2f}", f"{e/fit.slope*1000:+.1f}"]
                 for p, e in zip(a["pts"], fit.residuals)]))
    if a["rep"]:
        print("\nRepeatability (standard deviation of repeated readings at the same point):")
        print(table(["point", "n", "s (mV)", "s (mA equiv.)"],
                    [[k, n, f"{s*1000:.3f}", f"{s/abs(fit.slope)*1000:.2f}"] for k, n, s in a["rep"]]))
        print(f"Pooled: {a['pooled']*1000:.3f} mV")
    print("\nParameter uncertainty budget (standard uncertainties; bounds converted with an ASSUMED rectangular"
          " distribution):")
    print(table(["contribution", "status", "u(S) (mV/A)", "u(V0) (mV)", "basis"],
                [[t.name, t.status, "-" if t.u_s is None else f"{t.u_s*1000:.4f}",
                  "-" if t.u_v0 is None else f"{t.u_v0*1000:.4f}", t.basis] for t in a["terms"]]))
    if a["complete"]:
        print(f"Combined (root-sum-square across the listed contributions, treated as independent of each other):"
              f" u(S) = {a['u_s']*1000:.4f} mV/A ({a['u_s']/abs(fit.slope)*100:.3f} %); u(V0) = {a['u_v0']*1000:.3f} mV")
        print(f"Expanded, coverage factor k = 2 (a reporting convention): U(S) = {2*a['u_s']*1000:.4f} mV/A;"
              f" U(V0) = {2*a['u_v0']*1000:.3f} mV. k = 2 corresponds to about 95 % only if the combined"
              " distribution is near normal, which is not established when rectangular terms dominate.")
    else:
        print("**UNCERTAINTY BUDGET INCOMPLETE** - missing input: " + ", ".join(a["missing"]) +  # type: ignore[arg-type]
              ". No combined or expanded uncertainty is reported. Fill the cells (0 for a known zero,"
              " n/a for a declared non-applicable term) and re-run.")
    if "referral_terms" in a:
        rt = a["referral_terms"]
        print(f"\nReferred to VCC = 5.000 V with the TYPICAL ratiometry coefficients (SENS_RAT_COEF"
              f" {ACS724_SENS_RAT_COEF}, QVO_RAT_COEF {ACS724_QVO_RAT_COEF}; typical values, not limits):"
              f" S(5 V) = {a['sens_at_5V']*1000:.3f} mV/A; V0(5 V) = {a['offset_at_5V']*1000:.2f} mV")
        print(table(["additional referral term", "status", "u(S) (mV/A)", "u(V0) (mV)"],
                    [[nm, st, "-" if us is None else f"{us*1000:.4f}", "-" if uv is None else f"{uv*1000:.4f}"]
                     for nm, st, us, uv in rt]))
        if a["complete"] and all(st != MISSING for _, st, _, _ in rt):
            us5 = math.sqrt(a["u_s"] ** 2 + sum(us ** 2 for _, _, us, _ in rt))
            uv5 = math.sqrt(a["u_v0"] ** 2 + sum(uv ** 2 for _, _, _, uv in rt))
            print(f"Referred values: u(S) = {us5*1000:.4f} mV/A; u(V0) = {uv5*1000:.3f} mV. Prefer operating"
                  " near the characterization VCC: the referral is only as good as the typical coefficients.")
        else:
            print("Referred-value uncertainty: INCOMPLETE (see MISSING terms above).")
    print("\nUncertainty of a later current measurement I = (VOUT - V0)/S at the characterization VCC:")
    imax = a["imax"]
    currents = [-imax, -imax / 2, 0.0, imax / 2, imax]
    if not a["complete"]:
        print("not computed: the parameter budget is incomplete.")
    elif args.use_vout_u is None:
        print("not computed: give --use-vout-u (standard uncertainty in V of the VOUT measurement in the later"
              " use: instrument, range, noise at the bandwidth used). Without it no current uncertainty is stated.")
    else:
        print(table(["I (A)", "u(I) (mA)", "U(I), k = 2 (mA)"],
                    [[fmt(I, 4), f"{current_uncertainty(a, I, args.use_vout_u)*1000:.2f}",
                      f"{2*current_uncertainty(a, I, args.use_vout_u)*1000:.2f}"] for I in currents]))
        print("Instrument terms of V0 and S enter with their common-error signs where the error is one common gain;"
              " worst-case terms enter in magnitude. No credit is taken for re-using the same meter and range.")
    print("\nNOT in this budget (the activity procedure adds them): offset drift since the last zero check and"
          " warm-up (D4); VCC difference between characterization and use (D5); temperature; noise of a single"
          " sample at the bandwidth used (D6); lifetime drift; currents outside the validated span. Results"
          " apply only inside the validated span. No acceptance threshold is applied.")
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


def decay_model_check(t: List[float], v: List[float], hi: float, lo: float) -> Tuple[float, float, float]:
    """Single-exponential model check: tau fitted separately on the upper part (hi..mid) and the lower
    part (mid..lo) of the decay window, mid = geometric mean of hi and lo. Returns (tau_upper,
    tau_lower, ratio). A ratio far from 1 means the record is not one exponential (non-zero
    asymptote, non-linear discharge path, several capacitances)."""
    mid = math.sqrt(hi * lo)
    tu, _, _ = decay_tau(t, v, hi, mid)
    tl, _, _ = decay_tau(t, v, mid, lo)
    return tu, tl, tl / tu


def cmd_decay(args: argparse.Namespace) -> int:
    path = Path(args.csv)
    names, data = read_numeric_table(path)
    v = column(names, data, args.value_col)
    t = column(names, data, args.time_col) if args.time_col is not None else [k * args.dt for k in range(len(v))]
    tau, se, n = decay_tau(t, v, args.hi, args.lo)
    print(synthetic_banner(path) + f"Decay {path.name}: tau = {tau:.6g} s (fit standard error {se:.3g} s,"
          f" {n} samples between {args.lo*100:g} % and {args.hi*100:g} % of the peak)")
    tu, tl, ratio = decay_model_check(t, v, args.hi, args.lo)
    ok = abs(ratio - 1.0) <= args.model_tol
    print(f"Model check: tau(upper half of the window) = {tu:.6g} s, tau(lower half) = {tl:.6g} s,"
          f" ratio {ratio:.3f}; tolerance +-{args.model_tol*100:g} % [PE].")
    print("Single-exponential model: SUPPORTED within the tolerance." if ok else
          "Single-exponential model: NOT SUPPORTED. A capacitance computed from this record is INCONCLUSIVE.")
    print("Model: v = V0 exp(-t/tau) towards 0 V. The inferred capacitance is model-dependent; the model check"
          " does not prove the model, it only detects a clear departure from it.")
    return 0 if ok else 3


def capacitance_from_taus(tau_open: float, tau_bleed: float, bleed_ohms: float) -> float:
    """Two decays of the same capacitance C: internal discharge only (tau_open = R_int C) and with an
    added bleed resistor (1/tau_bleed = 1/(R_int C) + 1/(R_b C)). Then C = 1 / (R_b (1/tau_bleed - 1/tau_open))."""
    d = 1.0 / tau_bleed - 1.0 / tau_open
    if d <= 0:
        raise SystemExit("tau with the bleed resistor must be shorter than tau without it")
    return 1.0 / (bleed_ohms * d)


def capacitance_uncertainty(tau_open: float, tau_bleed: float, r: float, u_open: float, u_bleed: float,
                            u_r: float) -> float:
    """Standard uncertainty of C = 1/(R d), d = 1/tau_bleed - 1/tau_open, inputs independent:
    dC/dR = -C/R, dC/dtau_bleed = C/(d tau_bleed^2), dC/dtau_open = -C/(d tau_open^2)."""
    c = capacitance_from_taus(tau_open, tau_bleed, r)
    d = 1.0 / tau_bleed - 1.0 / tau_open
    return math.sqrt((c * u_r / r) ** 2 + (c * u_bleed / (d * tau_bleed ** 2)) ** 2
                     + (c * u_open / (d * tau_open ** 2)) ** 2)


def cmd_capacitance(args: argparse.Namespace) -> int:
    c = capacitance_from_taus(args.tau_open, args.tau_bleed, args.bleed_ohms)
    print(f"C = {c:.6g} F ({c*1e6:.4g} uF)")
    need = {"--tau-open-u": args.tau_open_u, "--tau-bleed-u": args.tau_bleed_u, "--bleed-ohms-u": args.bleed_ohms_u}
    miss = [k for k, v in need.items() if v is None]
    if miss:
        uc = None
        print("Uncertainty: NOT EVALUATED - missing " + ", ".join(miss) + " (standard uncertainties; 0 only if"
              " known to be zero).")
    else:
        uc = capacitance_uncertainty(args.tau_open, args.tau_bleed, args.bleed_ohms,
                                     args.tau_open_u, args.tau_bleed_u, args.bleed_ohms_u)
        print(f"u(C) = {uc*1e6:.4g} uF (inputs independent); U(C), k = 2: {2*uc*1e6:.4g} uF")
    if args.volts:
        e = 0.5 * c * args.volts ** 2
        print(f"Stored energy at {args.volts} V: {e:.4g} J" +
              (f" (u = {e*uc/c:.2g} J from u(C) only)" if uc is not None else ""))
    print("Assumes one lumped capacitance and linear discharge paths, confirmed only as far as the decay model"
          " check (decay subcommand) supports it; otherwise the value is inconclusive.")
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
    s.add_argument("--use-vout-u", type=float,
                   help="standard uncertainty (V) of the VOUT measurement in the later use; enables the current table")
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
    s.add_argument("--model-tol", type=float, default=0.1,
                   help="allowed relative difference of the two half-window time constants (default 0.1, [PE])")
    s.set_defaults(fn=cmd_decay)
    s = sub.add_parser("capacitance")
    s.add_argument("--tau-open", type=float, required=True); s.add_argument("--tau-bleed", type=float, required=True)
    s.add_argument("--bleed-ohms", type=float, required=True); s.add_argument("--volts", type=float)
    s.add_argument("--tau-open-u", type=float); s.add_argument("--tau-bleed-u", type=float)
    s.add_argument("--bleed-ohms-u", type=float)
    s.set_defaults(fn=cmd_capacitance)
    s = sub.add_parser("vcd"); s.add_argument("file"); s.add_argument("--ref", help="reference channel name")
    s.set_defaults(fn=cmd_vcd)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
