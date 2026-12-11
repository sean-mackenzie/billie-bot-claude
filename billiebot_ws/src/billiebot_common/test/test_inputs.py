"""E1 tests of the one input contract of the command line and the launch helper (INC1-F05).

Both entry points select their inputs through resolver.select_inputs: explicit values, then the
documented environment defaults, then default files; `none` states explicit absence. All inputs
are synthetic (conftest.py)."""

from __future__ import annotations

import os

import pytest

from billiebot_common.config import pqr
from billiebot_common.config.launch_support import resolve_for_launch
from billiebot_common.config.resolver import (ENVIRONMENT, GENERATED_MARKER, ResolutionError, clear_outputs, main, run,
                                              select_inputs, select_output_dir)

from conftest import FIRMWARE_RUNNING, acc_rec, accepted_file, dump, override_file, pqr_doc, site_doc, site_file

PAST = {"measured_utc": "2026-01-05T10:00:00Z", "accepted_utc": "2026-01-06T10:00:00Z"}


@pytest.fixture(autouse=True)
def _no_environment_defaults(monkeypatch):
    for var in ENVIRONMENT.values():
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)


def _ovr(directory, value, name="local.calibration-override.yaml"):
    return override_file(directory, {"drive.wheel_radius": {
        "value": value, "unit": "m", "reason": "synthetic test", "author": "test",
        "created_utc": "2026-01-01T00:00:00Z", "expires_utc": "2099-01-01T00:00:00Z"}}, name=name)


def test_cli_and_launch_helper_resolve_equivalent_inputs_identically(full_root, tmp_path):
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321, **PAST)})
    site = site_file(tmp_path, site_doc(full_root))
    record = dump(tmp_path / "pqr.yaml", pqr_doc())
    fw = dump(tmp_path / "fw.yaml", FIRMWARE_RUNNING)
    ovr = _ovr(tmp_path, 0.035)
    common = {"host_role": "pi", "accepted": str(acc), "override": str(ovr), "site": str(site), "pqr": str(record),
              "firmware_identity": str(fw)}
    assert main(["--config-root", str(full_root), "--output-dir", str(tmp_path / "cli")]
                + [x for k, v in common.items() for x in (f"--{k.replace('_', '-')}", v)]) == 0
    eff = resolve_for_launch(config_root=str(full_root), output_dir=str(tmp_path / "launch"), **common)
    cli = tmp_path / "cli" / "effective"
    for name in ("identity.json", "effective_config.yaml", "ros/base_bridge.yaml", "ros/all_nodes.yaml"):
        assert (cli / name).read_bytes() == (eff / name).read_bytes(), name
    text = (cli / "identity.json").read_text()
    assert '"firmware_identity": "PROVIDED"' in text and '"host_role": "pi"' in text


def test_explicit_values_win_over_environment_defaults(full_root, tmp_path):
    env_site, arg_site = site_file(tmp_path / "e", site_doc(full_root)), site_file(tmp_path / "a", site_doc(full_root))
    env_ovr, arg_ovr = _ovr(tmp_path / "e", 0.035), _ovr(tmp_path / "a", 0.036)
    env = {"BILLIEBOT_CONFIG_ROOT": str(tmp_path / "not-a-root"), "BILLIEBOT_HOST_ROLE": "jetson",
           "BILLIEBOT_CALIBRATION_OVERRIDE": str(env_ovr), "BILLIEBOT_SITE_CONFIG": str(env_site),
           "BILLIEBOT_RUNTIME_DIR": str(tmp_path / "env-rt")}
    explicit = {"config_root": str(full_root), "host_role": "pi", "override": str(arg_ovr), "site": str(arg_site),
                "output_dir": str(tmp_path / "arg-rt")}
    inp = select_inputs(explicit, env)
    assert (inp.config_root, inp.host_role, inp.override, inp.site) == (full_root.resolve(), "pi", arg_ovr, arg_site)
    assert select_output_dir(explicit, env) == tmp_path / "arg-rt"
    # the environment defaults apply when nothing explicit is given; empty means "not given"
    env["BILLIEBOT_CONFIG_ROOT"] = str(full_root)
    inp = select_inputs({"host_role": "", "override": None}, env)
    assert (inp.host_role, inp.override, inp.site) == ("jetson", env_ovr, env_site)
    assert select_output_dir({}, env) == tmp_path / "env-rt"
    # `none` states explicit absence, even against an environment default
    inp = select_inputs({"override": "none", "site": "none"}, env)
    assert inp.override is None and inp.site is None
    # the launch helper applies the same precedence
    eff = resolve_for_launch(env=env, host_role="pi", override="none", output_dir=str(tmp_path / "l"))
    assert '"host_role": "pi"' in (eff / "identity.json").read_text()
    assert '"override": {\n      "status": "ABSENT"' in (eff / "identity.json").read_text()


def test_default_accepted_calibration_and_pqr_selection(full_root, tmp_path):
    cal = full_root / "hardware" / "calibration"
    default_acc = accepted_file(cal, {"drive.wheel_separation": acc_rec(0.321, **PAST)}).rename(cal / "accepted_calibration.yaml")
    default_pqr = dump(cal / "physical_qualification.yaml", pqr_doc())
    inp = select_inputs({"config_root": str(full_root)}, {})
    assert (inp.accepted, inp.pqr) == (default_acc, default_pqr) and not inp.use_default_paths
    other = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.322, **PAST)})
    inp = select_inputs({"config_root": str(full_root), "accepted": str(other), "pqr": "none"}, {})
    assert (inp.accepted, inp.pqr) == (other, None)
    inp = select_inputs({"config_root": str(full_root), "accepted": "none"}, {})
    assert inp.accepted is None
    # the command line and the launch helper make the same default selection
    assert main(["--config-root", str(full_root), "--output-dir", str(tmp_path / "cli")]) == 0
    eff = resolve_for_launch(config_root=str(full_root), output_dir=str(tmp_path / "launch"))
    assert (tmp_path / "cli/effective/identity.json").read_bytes() == (eff / "identity.json").read_bytes()
    assert '"status": "PRESENT"' in (eff / "identity.json").read_text()


def test_firmware_identity_inputs(full_root, tmp_path):
    base = {"config_root": str(full_root)}
    assert select_inputs({**base}, {}).firmware_identity is None
    assert select_inputs({**base, "firmware_identity": "none"}, {}).firmware_identity is None
    fw = dump(tmp_path / "fw.yaml", {"motor_nano": FIRMWARE_RUNNING["motor_nano"], "sensor_nano": None})
    assert select_inputs({**base, "firmware_identity": str(fw)}, {}).firmware_identity == \
        {"motor_nano": FIRMWARE_RUNNING["motor_nano"], "sensor_nano": None}
    for bad, fragment in ((tmp_path / "missing.yaml", "firmware identity"),
                          (dump(tmp_path / "b1.yaml", {"motor_nano": {"source_commit": "XYZ", "build": "b"},
                                                       "sensor_nano": None}), "source_commit"),
                          (dump(tmp_path / "b2.yaml", {"motor_nano": None}), "sensor_nano"),
                          (dump(tmp_path / "b3.yaml", {**FIRMWARE_RUNNING, "extra": 1}), "extra")):
        with pytest.raises(ResolutionError) as exc:
            select_inputs({**base, "firmware_identity": str(bad)}, {})
        assert fragment in str(exc.value), (bad.name, str(exc.value))
        assert str(tmp_path) not in str(exc.value), "no machine path in the message"


@pytest.mark.parametrize("bad", ["firmware_identity", "host_role", "site", "accepted", "config_root", "unknown"])
def test_input_failures_before_resolution_remove_stale_outputs(full_root, tmp_path, bad):
    out = tmp_path / "rt"
    base = {"config_root": str(full_root), "output_dir": str(out)}
    run(base, {})
    assert (out / "effective" / "identity.json").exists()
    change = {"firmware_identity": str(tmp_path / "missing.yaml"), "host_role": "rover",
              "site": str(tmp_path / "missing-site.yaml"), "accepted": str(tmp_path / "missing-acc.yaml"),
              "config_root": str(tmp_path)}.get(bad)
    options = {**base, bad: change} if bad != "unknown" else {**base, "pqr_file": "x"}
    with pytest.raises(ResolutionError):
        run(options, {})
    assert not (out / "effective").exists(), "no usable stale output after a failure"


def test_cli_failure_exit_status_and_cleanup(full_root, tmp_path, capsys):
    out = tmp_path / "rt"
    assert main(["--config-root", str(full_root), "--output-dir", str(out)]) == 0
    assert main(["--config-root", str(full_root), "--output-dir", str(out), "--firmware-identity",
                 str(tmp_path / "missing.yaml")]) == 2
    assert "FLT-CFG" in capsys.readouterr().err and not (out / "effective").exists()


def test_cleanup_is_limited_to_generated_outputs(full_root, tmp_path):
    foreign = tmp_path / "rt" / "effective"
    foreign.mkdir(parents=True)
    (foreign / "keep.txt").write_text("not generated by the resolver")
    clear_outputs(tmp_path / "rt")
    assert (foreign / "keep.txt").exists(), "a directory without the marker is never removed"
    inside = full_root / "out" / "effective"
    inside.mkdir(parents=True)
    (inside / GENERATED_MARKER).write_text("")
    clear_outputs(full_root / "out", config_root=full_root)
    assert inside.exists(), "nothing inside the configuration root is removed"
    holding = tmp_path / "rt2" / "effective"
    holding.mkdir(parents=True)
    (holding / GENERATED_MARKER).write_text("")
    kept_input = holding / "accepted.yaml"
    kept_input.write_text("x")
    clear_outputs(tmp_path / "rt2", keep=(kept_input,))
    assert kept_input.exists(), "an input file is never removed"
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / GENERATED_MARKER).write_text("")
    (tmp_path / "rt3").mkdir()
    os.symlink(target, tmp_path / "rt3" / "effective")
    clear_outputs(tmp_path / "rt3")
    assert (target / GENERATED_MARKER).exists(), "a symlinked output directory is not followed"


def test_unknown_launch_helper_input_is_refused(full_root, tmp_path):
    with pytest.raises(TypeError):
        resolve_for_launch(config_root=str(full_root), output_dir=str(tmp_path), pqr_file="x")
    assert pqr.DEFAULT_REL.endswith("physical_qualification.yaml")
