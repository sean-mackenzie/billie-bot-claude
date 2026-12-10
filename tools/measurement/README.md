# Measurement analysis helpers (PREP-A)

`measurement_analysis.py` is a small offline script used with the Campaign A procedures in
[`docs/procedures/`](../../docs/procedures/README.md). It analyses files the owner has already
recorded. It is not an instrument-control program, not a framework and not part of any
deployment profile ([`tools/deployment`](../deployment/README.md) lists ROS packages only).

- Python 3.9 or later, **standard library only**. Nothing is installed. It runs with the system
  `python3` on the MacBook or with any Python on the Dell; copying the single file is enough.
- No network access, no instrument drivers, no writes except `manifest` (one file in the named
  directory).
- Results computed from the `examples/SYNTHETIC_*` files are **not evidence**. Every output from an
  input whose first lines or file name contain `SYNTHETIC` begins with a warning.
- The script reports numbers and states its assumptions. It applies **no acceptance thresholds**:
  dispositions are made in the procedure data sheets and accepted by the owner (ICP §18).

## Subcommands

| Subcommand | Used in | What it does |
|---|---|---|
| `manifest DIR` | every session (ICP §18.4) | Writes `DIR/MANIFEST.sha256` (relative paths, the format `shasum -a 256 -c` and `sha256sum -c` verify) and prints the manifest's own SHA-256 for the evidence record |
| `verify DIR` | evidence review | Reports missing, changed and unlisted files against the manifest |
| `spec` | CA-5 S0-C | Manufacturer bound ±(% of reading + digits × resolution) and its rectangular standard uncertainty |
| `compare CSV` | CA-5 S0-B2, S0-C | Device reading against reference reading per point, with both manufacturer bounds |
| `acs724 CSV` | CA-5 S0-D | Least-squares transfer function, offset, sensitivity, residuals, repeatability; parameter uncertainty budget (reported as INCOMPLETE if an input is missing); ratiometric referral to 5 V; with `--use-vout-u`, the uncertainty of a later current measurement |
| `waveform CSV` | CA-5 S0-B, S0-E | Mean, s.d., RMS, min/max, peak; optional step metrics: 10–90 % rise, overshoot, settling time |
| `decay CSV` | CA-5 S0-B8 | Single-exponential time constant from a discharge record, with a model check (exit code 3 when the record is not one exponential) |
| `capacitance` | CA-5 S0-B8 | Capacitance from two time constants (internal discharge only; with a known bleed resistor), stored energy, and u(C) when the input uncertainties are given |
| `vcd FILE` | CA-5 S0-F | Logic-analyser VCD (PulseView export): edge counts, frequency, period scatter, duty, minimum pulse widths, skew between channels |

Run from the repository root, for example:

```bash
python3 tools/measurement/measurement_analysis.py acs724 tools/measurement/examples/SYNTHETIC_acs724_10A.csv --nominal-sens 0.2
python3 tools/measurement/measurement_analysis.py manifest /path/to/raw/2027-01-15_CA-5_S0
```

## Input formats

Comment lines starting with `#` are ignored, so the metadata block of each data sheet (session,
instrument identity, range, operator) stays in the same file. The CSV templates in
[`docs/procedures/templates/`](../../docs/procedures/templates/) use these column names.

- **Blank, zero and n/a are different.** A blank specification cell is **MISSING** (unknown) and
  is never replaced by zero: the result is reported as incomplete. Write `0` for a contribution
  known to be zero and `n/a` for one declared not applicable (for example the transfer term in
  method A). The output lists the status of every term.
- `compare`: `point_id, unit, ref_reading, ref_spec_pct, ref_spec_digits, ref_resolution,
  dut_reading[, dut_spec_pct, dut_spec_digits, dut_resolution]`. A blank DUT specification (all
  three cells) means characterization only.
- `acs724`: `point_id, i_ref_A, vout_V, vcc_V, i_ref_spec_pct, i_ref_spec_digits,
  i_ref_resolution_A, vout_spec_pct, vout_spec_digits, vout_resolution_V, i_transfer_bound_A,
  vcc_spec_pct, vcc_spec_digits, vcc_resolution_V`. All are required for a complete budget.
  Repeated rows with the same `point_id` give repeatability. `i_transfer_bound_A` is the bound of
  the transfer error when the reference current is read before or after, not during, the VOUT
  reading (PROC-CA-5 S0-D method B); `n/a` in method A.
- `waveform`, `decay`: numeric CSV with a time column (`--time-col`, index or header name) or a
  fixed `--dt`. `--gain` and `--offset` convert probe or sensor units. Because no oscilloscope
  export format has been verified (PROC-CA-5 S0-E), the reader accepts any numeric table and takes
  the last non-numeric line before the data as the header.
- `vcd`: single-bit `$var` signals with any `$timescale`.

## Uncertainty treatment

The treatment follows ICP §12.8.5. It is deliberately simple and conservative.

- A manufacturer accuracy specification ±(% of reading + digits × resolution) is a **bound**, not
  a standard uncertainty. It is converted with `bound/√3`, which **assumes** a rectangular
  distribution; the outputs say so. The digit part already covers the display resolution, so no
  separate quantization term is added (that would count it twice). If a specification has no
  digit term, enter `0.5` digits to account for rounding to the display resolution.
- Bounds are never root-sum-squared on their own. `compare` adds the two bounds linearly as a
  worst-case observation.
- **ACS724 parameters.** Characterization model: `VOUT = V0 + S·I` at the session's VCC, fitted by
  least squares. Each contribution is propagated to S and V0 through the least-squares weights
  (`c_i = (x_i − x̄)/Sxx` for S, `w_i = 1/n − x̄·c_i` for V0):
  - **statistical**: the fit's standard errors (type A, from the residual scatter). Small residuals
    do **not** show that the instrument errors are small: a systematic meter error moves every
    point consistently and leaves no residual;
  - **gain part** (% of reading) of the reference-current meter and of the VOUT meter: one common
    error on one range, propagated **exactly** (reference gain: dS = S·ε, dV0 = 0; VOUT gain:
    dS = S·ε, dV0 = V0·ε). If the percentage differs between rows (several ranges), it is
    propagated worst case instead;
  - **digit part** of each meter, the **transfer bound** (method B) and the **VCC variation**
    between points: per-point errors with an unknown sign pattern, propagated **worst case**
    (Σ|c_i|·e_i, Σ|w_i|·e_i). This is conservative;
  - the contributions are then combined by root-sum-square, treating different contributions as
    independent of each other. The statistical term partly overlaps the random part of the
    specifications; keeping both is a stated, conservative double count;
  - if any required input is MISSING, **no combined or expanded value is printed**: the budget is
    reported as INCOMPLETE.
- **VCC.** The fit is at the session's VCC. When VCC differs between points, the effect of each
  point's deviation is bounded with the datasheet's **typical** ratiometry coefficients
  (SENS_RAT_COEF 1.3, QVO_RAT_COEF 1) and propagated worst case; the fit is **not** corrected with
  the mean VCC. The referral of S and V0 to 5.000 V is reported separately, and the **whole**
  referral correction is carried as a bound because the coefficients are typical values, not
  limits, together with the VCC meter's bound. Operating near the characterization VCC avoids
  relying on the referral.
- **Parameter uncertainty is not measurement uncertainty.** A later current measurement
  `I = (VOUT − V0)/S` has `u_I² = [u_V² + u_stat(V0, S, cov)² + Σ_k (dV0_k + I·dS_k)²] / S²`, where
  `u_V` is the standard uncertainty of the VOUT measurement in that later use (`--use-vout-u`),
  the statistical part uses the fit covariance, common-gain terms enter with their signs and
  worst-case terms in magnitude (`dV0_k + |I|·dS_k`). For fully independent terms this reduces to
  `u_I² = (u_V² + u_V0²)/S² + I²·u_S²/S²`. No credit is taken for reusing the same meter and range.
  Offset drift since the last zero check, VCC differences between characterization and use,
  temperature, single-sample noise at the bandwidth used and lifetime drift are **not** in this
  budget; the activity procedure adds them.
- **Expanded uncertainty** uses a coverage factor k = 2 as a reporting convention. It corresponds
  to about 95 % only if the combined distribution is near normal, which is not established when
  rectangular terms dominate or when few points are used.
- **Capacitance** from two decays is model-dependent. `decay` compares the time constants of the
  upper and lower halves of the window; a difference beyond `--model-tol` (default 10 %, [PE])
  marks the single-exponential model as not supported and any capacitance as inconclusive.
  `capacitance` reports u(C) only when the standard uncertainties of both time constants and of
  the bleed resistance are given.
- None of this is a traceable calibration (ICP §12.8.4).

## Tests

```bash
python3 -m pytest -q -p no:cacheprovider tools/measurement/tests
```

The tests use only SYNTHETIC data generated with known parameters. They include regression tests
for the uncertainty handling: a missing reference or VOUT specification, a missing transfer bound
or VCC (budget reported incomplete); an exact line that still carries instrument uncertainty;
explicit known zeros; digit terms and common-gain terms against analytic values; the transfer
term; VCC variation; the current-uncertainty formula. Other examples: an exact line; a
first-order step (10–90 % rise = τ ln 9; settling = τ ln 25); a second-order step (overshoot
e^(−πζ/√(1−ζ²)) = 16.3 % at ζ = 0.5); an RC decay with known C; a quadrature VCD; tampering
detection on a manifest; the SHA-256 of `abc`; a two-capacitance decay that fails the model check;
and u(C) against numerical derivatives. The tests are not in CI: changing CI is outside
PREP-A.
