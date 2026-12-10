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
| `acs724 CSV` | CA-5 S0-D | Least-squares transfer function, offset, sensitivity, ratiometric referral to 5 V, residuals, repeatability, uncertainty budget |
| `waveform CSV` | CA-5 S0-B, S0-E | Mean, s.d., RMS, min/max, peak; optional step metrics: 10–90 % rise, overshoot, settling time |
| `decay CSV` | CA-5 S0-B7 | Single-exponential time constant from a discharge record |
| `capacitance` | CA-5 S0-B7 | Capacitance from two time constants (internal discharge only; with a known bleed resistor) and stored energy |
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

- `compare`: `point_id, unit, ref_reading, ref_spec_pct, ref_spec_digits, ref_resolution,
  dut_reading[, dut_spec_pct, dut_spec_digits, dut_resolution]`.
- `acs724`: `point_id, i_ref_A, vout_V[, vcc_V, i_ref_spec_pct, i_ref_spec_digits,
  i_ref_resolution_A, vout_spec_pct, vout_spec_digits, vout_resolution_V, i_transfer_u_A]`.
  Repeated rows with the same `point_id` give repeatability. `i_transfer_u_A` is a bound for the
  constant-current transfer error when the reference current is read before or after, not during,
  the VOUT reading (PROC-CA-5 S0-D method B).
- `waveform`, `decay`: numeric CSV with a time column (`--time-col`, index or header name) or a
  fixed `--dt`. `--gain` and `--offset` convert probe or sensor units. Because no oscilloscope
  export format has been verified (PROC-CA-5 S0-E), the reader accepts any numeric table and takes
  the last non-numeric line before the data as the header.
- `vcd`: single-bit `$var` signals with any `$timescale`.

## Uncertainty treatment

The treatment follows ICP §12.8.5:

- A manufacturer accuracy specification is a bound, not a standard uncertainty. Converting it with
  `bound/√3` assumes a rectangular distribution; the outputs say so.
- Bounds are never root-sum-squared on their own. `compare` adds the two bounds linearly as a
  worst-case observation.
- In `acs724`, the percentage-of-reading part of each meter's bound is common to every point. It
  is correlated and maps one-to-one into the fitted sensitivity, so it is kept as its own term. The
  digit and resolution parts vary from point to point; they are treated as random and are already
  represented in the statistical (fit standard-error) term. The independent groups are then
  combined by root-sum-square, and an expanded value at k = 2 is printed.
- The ratiometric referral of an ACS724 result to VCC = 5.000 V uses the datasheet's **typical**
  coefficients (SENS_RAT_COEF 1.3, QVO_RAT_COEF 1). They are assumptions, not limits.
- None of this is a traceable calibration (ICP §12.8.4).

## Tests

```bash
python3 -m pytest -q -p no:cacheprovider tools/measurement/tests
```

The tests use only SYNTHETIC data generated with known parameters. Examples: an exact line; a
first-order step (10–90 % rise = τ ln 9; settling = τ ln 25); a second-order step (overshoot
e^(−πζ/√(1−ζ²)) = 16.3 % at ζ = 0.5); an RC decay with known C; a quadrature VCD; tampering
detection on a manifest; and the SHA-256 of `abc`. The tests are not in CI: changing CI is outside
PREP-A.
