"""E1 tests of the one input contract of the command line and the launch helper (INC1-F05).

Both entry points select their inputs through resolver.select_inputs: explicit values, then the
documented environment defaults, then default files; `none` states explicit absence. All inputs
are synthetic (conftest.py)."""

from __future__ import annotations

import json
import os
import shutil

import pytest

from billiebot_common.config import pqr
from billiebot_common.config.launch_support import resolve_for_launch
from billiebot_common.config.resolver import (ENVIRONMENT, GENERATED_MARKER, GENERATOR, ResolutionError, ResolverInputs,
                                              clear_outputs, main, resolve_and_write, run, select_inputs,
                                              select_output_dir, write_outputs)

from conftest import (FIRMWARE_RUNNING, NOW, acc_rec, accepted_file, dump, override_file, pqr_doc, pqr_file, site_doc,
                      site_file)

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
    record = pqr_file(tmp_path / "pqr.yaml", pqr_doc())
    fw = dump(tmp_path / "fw.yaml", FIRMWARE_RUNNING)
    ovr = _ovr(tmp_path, 0.035)
    common = {"host_role": "pi", "accepted": str(acc), "override": str(ovr), "site": str(site), "pqr": str(record),
              "firmware_identity": str(fw)}
    assert main(["--config-root", str(full_root), "--output-dir", str(tmp_path / "cli")]
                + [x for k, v in common.items() for x in (f"--{k.replace('_', '-')}", v)]) == 0
    eff = resolve_for_launch(config_root=str(full_root), output_dir=str(tmp_path / "launch"), **common)
    cli = tmp_path / "cli" / "effective"
    for name in ("identity.json", "effective_config.yaml", "ros/motor_nano_driver.yaml", "ros/all_nodes.yaml"):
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


def _marker(directory, files=()):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / GENERATED_MARKER).write_text(json.dumps({"generator": GENERATOR, "files": list(files)}))


def test_cleanup_is_limited_to_generated_outputs(full_root, tmp_path):
    """clear_outputs refuses explicitly (INC1B-F02), removing nothing, where it used to skip silently."""
    foreign = tmp_path / "rt" / "effective"
    foreign.mkdir(parents=True)
    (foreign / "keep.txt").write_text("not generated by the resolver")
    with pytest.raises(ResolutionError, match="not generated by the resolver"):
        clear_outputs(tmp_path / "rt")
    assert (foreign / "keep.txt").exists(), "a directory without the marker is never removed"
    inside = full_root / "out" / "effective"
    _marker(inside)
    with pytest.raises(ResolutionError, match="outside the configuration root"):
        clear_outputs(full_root / "out", config_root=full_root)
    assert inside.exists(), "nothing inside the configuration root is removed"
    holding = tmp_path / "rt2" / "effective"
    kept_input = holding / "accepted.yaml"
    _marker(holding, ["accepted.yaml"])
    kept_input.write_text("x")
    with pytest.raises(ResolutionError, match="configuration input"):
        clear_outputs(tmp_path / "rt2", keep=(kept_input,))
    assert kept_input.exists(), "an input file is never removed"
    target = tmp_path / "elsewhere"
    _marker(target)
    (tmp_path / "rt3").mkdir()
    os.symlink(target, tmp_path / "rt3" / "effective")
    with pytest.raises(ResolutionError, match="symbolic link"):
        clear_outputs(tmp_path / "rt3")
    assert (target / GENERATED_MARKER).exists(), "a symlinked output directory is not followed"
    clear_outputs(tmp_path / "absent")  # nothing to remove is not an error


def test_unknown_launch_helper_input_is_refused(full_root, tmp_path):
    with pytest.raises(TypeError):
        resolve_for_launch(config_root=str(full_root), output_dir=str(tmp_path), pqr_file="x")
    assert pqr.DEFAULT_REL.endswith("physical_qualification.yaml")


# ------------------------------------------------------------ output-directory safety (INC1B-F02)
# Every scenario uses a synthetic root and temporary directories; nothing in the repository is touched.
def _tree(d):
    return {p.relative_to(d).as_posix(): (p.read_bytes() if p.is_file() else None)
            for p in sorted(d.rglob("*"))} if d.exists() else None


def _ok(full_root, out, **options):
    return run({"config_root": str(full_root), "output_dir": str(out), **options}, {})


def test_existing_unmarked_effective_directory_is_never_replaced(full_root, tmp_path, capsys):
    out = tmp_path / "rt"
    foreign = out / "effective"
    (foreign / "sub").mkdir(parents=True)
    (foreign / "notes.txt").write_text("owner notes")
    (foreign / "sub" / "data.bin").write_bytes(b"\x00\x01")
    before = _tree(foreign)
    with pytest.raises(ResolutionError, match="not generated by the resolver"):
        _ok(full_root, out)
    with pytest.raises(ResolutionError, match="not generated by the resolver"):
        resolve_and_write(ResolverInputs(full_root, now=NOW), out)
    assert main(["--config-root", str(full_root), "--output-dir", str(out)]) == 2
    assert "not generated by the resolver" in capsys.readouterr().err
    assert _tree(foreign) == before, "existing files unchanged"
    assert sorted(p.name for p in out.iterdir()) == ["effective"], "no temporary or renamed directory left behind"


@pytest.mark.parametrize("marker", ["generated by billiebot_common.config.resolver\n",  # 0de38ac text marker
                                    json.dumps({"generator": "other", "files": []}), "{not json"])
def test_unrecognised_marker_is_refused(full_root, tmp_path, marker):
    out = tmp_path / "rt"
    (out / "effective").mkdir(parents=True)
    (out / "effective" / GENERATED_MARKER).write_text(marker)
    (out / "effective" / "identity.json").write_text("{}")
    with pytest.raises(ResolutionError, match="no valid marker"):
        _ok(full_root, out)
    assert (out / "effective" / "identity.json").read_text() == "{}"


def test_unrelated_file_in_a_generated_directory_is_refused(full_root, tmp_path):
    out = tmp_path / "rt"
    _ok(full_root, out)
    (out / "effective" / "ros" / "mine.yaml").write_text("owner file")
    with pytest.raises(ResolutionError, match="ros/mine.yaml, which the resolver did not generate"):
        _ok(full_root, out)
    assert (out / "effective" / "ros" / "mine.yaml").read_text() == "owner file"


def test_marked_generated_outputs_are_replaced(full_root, tmp_path):
    out = tmp_path / "rt"
    _, first = _ok(full_root, out)
    old_id = json.loads((first / "identity.json").read_text())["configuration_sha256"]
    acc = accepted_file(tmp_path, {"drive.wheel_separation": acc_rec(0.321, **PAST)})
    _, second = _ok(full_root, out, accepted=str(acc))
    assert second == first and json.loads((second / "identity.json").read_text())["configuration_sha256"] != old_id
    manifest = json.loads((second / GENERATED_MARKER).read_text())
    assert manifest["generator"] == GENERATOR and "identity.json" in manifest["files"]
    assert sorted(p.name for p in out.iterdir()) == ["effective"], "no temporary or old directory remains"
    assert acc.exists()


def _inputs(full_root, d):
    """Synthetic selected inputs written into directory d."""
    site = site_file(d, site_doc(full_root))
    (site.parent / "test_site.secrets.yaml").write_text("console_passphrase: synthetic-test-value\n")
    return {"accepted": accepted_file(d, {"drive.wheel_separation": acc_rec(0.321, **PAST)}),
            "override": _ovr(d, 0.035), "site": site, "pqr": dump(d / "pqr.yaml", pqr_doc()),
            "firmware_identity": dump(d / "fw.yaml", FIRMWARE_RUNNING)}


@pytest.mark.parametrize("name", ["accepted", "override", "site", "pqr", "firmware_identity"])
def test_selected_input_inside_the_replacement_directory_is_preserved(full_root, tmp_path, name):
    """Regression of INC1B-F02: at 0de38ac a successful resolution renamed and deleted an `effective`
    directory holding the firmware identity (it was not among the protected inputs)."""
    out = tmp_path / "rt"
    _ok(full_root, out)
    paths = _inputs(full_root, out / "effective")
    secrets = paths["site"].parent / "test_site.secrets.yaml"
    before = {k: p.read_bytes() for k, p in paths.items()}
    secrets_before = secrets.read_bytes()
    with pytest.raises(ResolutionError, match="not replaced or removed"):
        _ok(full_root, out, **{name: str(paths[name])})
    assert {k: p.read_bytes() for k, p in paths.items()} == before, "inputs preserved in place"
    assert secrets.read_bytes() == secrets_before
    assert sorted(p.name for p in out.iterdir()) == ["effective"]


@pytest.mark.parametrize("name", ["accepted", "pqr", "firmware_identity"])
def test_input_hard_linked_as_a_generated_file_is_preserved(full_root, tmp_path, name):
    """Identity, not name: an input linked into the directory under a listed output name is protected."""
    out = tmp_path / "rt"
    _ok(full_root, out)
    paths = _inputs(full_root, tmp_path / "in")
    (out / "effective" / "nav2_overlay.yaml").unlink(missing_ok=True)
    (out / "effective" / "description_args.yaml").unlink()
    os.link(paths[name], out / "effective" / "description_args.yaml")
    before = paths[name].read_bytes()
    with pytest.raises(ResolutionError, match="configuration input"):
        _ok(full_root, out, **{name: str(paths[name])})
    assert paths[name].read_bytes() == before and (out / "effective" / "description_args.yaml").exists()


def test_site_secrets_beside_the_site_file_are_protected(full_root, tmp_path):
    out = tmp_path / "rt"
    _ok(full_root, out)
    site = site_file(out / "effective", site_doc(full_root))
    secrets = site.parent / "test_site.secrets.yaml"
    secrets.write_text("console_passphrase: synthetic-test-value\n")
    with pytest.raises(ResolutionError):
        _ok(full_root, out, site=str(site), host_role="rover")  # selection fails; cleanup must keep both
    assert site.exists() and secrets.exists()


def _copy_generated_into(full_root, tmp_path, rel="rt"):
    """A resolver-generated (marked) directory placed inside the configuration root."""
    _ok(full_root, tmp_path / "gen")
    dest = full_root / rel / "effective"
    shutil.copytree(tmp_path / "gen" / "effective", dest)
    return dest


@pytest.mark.parametrize("bad", [None, "host_role", "firmware_identity", "accepted"])
def test_output_inside_the_configuration_root_is_refused(full_root, tmp_path, bad):
    """Regression of INC1B-F02: at 0de38ac a failure in input selection cleared the output directory
    without the configuration-root protection, deleting a marked directory inside the root."""
    inside = _copy_generated_into(full_root, tmp_path)
    before = _tree(full_root)
    options = {"config_root": str(full_root), "output_dir": str(full_root / "rt")}
    if bad:
        options[bad] = {"host_role": "rover", "firmware_identity": str(tmp_path / "missing.yaml"),
                        "accepted": str(tmp_path / "missing.yaml")}[bad]
    with pytest.raises(ResolutionError):
        run(options, {})
    assert _tree(full_root) == before, "repository unchanged"
    assert (inside / "identity.json").exists()


@pytest.mark.parametrize("bad", ["host_role", "firmware_identity", "unknown"])
def test_failed_input_selection_preserves_an_input_in_the_output_directory(full_root, tmp_path, bad):
    """Regression of INC1B-F02: at 0de38ac a selection failure cleared `effective` with no input
    protection, deleting the selected accepted calibration and PQR held there."""
    out = tmp_path / "rt"
    _ok(full_root, out)
    paths = _inputs(full_root, out / "effective")
    options = {"config_root": str(full_root), "output_dir": str(out), "accepted": str(paths["accepted"]),
               "pqr": str(paths["pqr"])}
    options.update({"host_role": {"host_role": "rover"}, "unknown": {"pqr_file": "x"},
                    "firmware_identity": {"firmware_identity": str(tmp_path / "missing.yaml")}}[bad])
    with pytest.raises(ResolutionError) as exc:
        run(options, {})
    assert "stale outputs preserved" in str(exc.value)
    assert paths["accepted"].exists() and paths["pqr"].exists()


def test_environment_named_inputs_are_protected_on_selection_failure(full_root, tmp_path):
    out = tmp_path / "rt"
    _ok(full_root, out)
    ovr = _ovr(out / "effective", 0.035)
    env = {"BILLIEBOT_CONFIG_ROOT": str(full_root), "BILLIEBOT_RUNTIME_DIR": str(out),
           "BILLIEBOT_CALIBRATION_OVERRIDE": str(ovr), "BILLIEBOT_HOST_ROLE": "rover"}
    with pytest.raises(ResolutionError):
        run({}, env)
    assert ovr.exists()


def test_symbolic_link_and_normalized_aliases_are_refused(full_root, tmp_path):
    before = _tree(full_root)
    # 1. output directory named through `..` or a symbolic link into the configuration root
    os.symlink(full_root, tmp_path / "alias")
    for out in (tmp_path / "alias" / "rt", full_root / "x" / ".." / "rt", tmp_path / "alias"):
        with pytest.raises(ResolutionError, match="outside the configuration root"):
            _ok(full_root, out)
    # 2. the configuration root reached through a symbolic link inside a generated directory
    out = tmp_path / "rt"
    _ok(full_root, out)
    os.symlink(full_root, out / "effective" / "ros" / "link")
    with pytest.raises(ResolutionError, match="symbolic link"):
        _ok(full_root, out)
    (out / "effective" / "ros" / "link").unlink()
    # 3. an input named through an alias of the output directory
    os.symlink(out, tmp_path / "out-alias")
    acc = accepted_file(out / "effective", {"drive.wheel_separation": acc_rec(0.321, **PAST)})
    with pytest.raises(ResolutionError, match="not replaced or removed"):
        _ok(full_root, out, accepted=str(tmp_path / "out-alias" / "effective" / "accepted.yaml"))
    with pytest.raises(ResolutionError, match="not replaced or removed"):
        _ok(full_root, tmp_path / "out-alias", accepted=str(acc))
    assert acc.exists()
    # 4. the output directory is itself a symbolic link to a marked directory
    target = tmp_path / "elsewhere" / "effective"
    shutil.copytree(out / "effective", target, ignore=shutil.ignore_patterns("accepted.yaml"))
    (tmp_path / "rt4").mkdir()
    os.symlink(target, tmp_path / "rt4" / "effective")
    with pytest.raises(ResolutionError, match="symbolic link"):
        _ok(full_root, tmp_path / "rt4", host_role="rover")
    assert (target / "identity.json").exists()
    assert _tree(full_root) == before


def test_ordinary_failure_removes_previously_generated_outputs(full_root, tmp_path):
    out = tmp_path / "rt"
    acc_dir = tmp_path / "in"
    _ok(full_root, out)
    bad = accepted_file(acc_dir, {"drive.wheel_separation": acc_rec(float("nan"), **PAST)})
    with pytest.raises(ResolutionError) as exc:
        _ok(full_root, out, accepted=str(bad))
    assert "stale outputs preserved" not in str(exc.value)
    assert not (out / "effective").exists() and list(out.iterdir()) == []
    assert bad.exists()


def test_write_outputs_alone_refuses_an_unmarked_directory(full_root, tmp_path):
    from billiebot_common.config.resolver import resolve_configuration
    out = tmp_path / "rt"
    (out / "effective").mkdir(parents=True)
    (out / "effective" / "keep.txt").write_text("x")
    with pytest.raises(ResolutionError, match="not generated by the resolver"):
        write_outputs(resolve_configuration(ResolverInputs(full_root, now=NOW)), out)
    assert (out / "effective" / "keep.txt").read_text() == "x"
    assert sorted(p.name for p in out.iterdir()) == ["effective"]
