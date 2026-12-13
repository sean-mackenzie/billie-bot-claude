"""E2: IF-ROS-26 /system/runtime_identity on a real ROS graph (SW §30.5; V2-DEP-004, -005; #98, #104).

host_monitor is started by its launch file, which resolves the repository configuration into the
test's run directory first, with every operational input stated absent (NON_OPERATIONAL_INPUTS).
A probe in the same isolated domain subscribes with the IF-ROS-26 subscriber QoS (OD-INC2-01:
reliable, transient local, keep last 10) after publication (late joiner). Hosts are synthetic
(e2-*); the data source is MOCK; every process runs under the non-physical execution contract.
"""

from __future__ import annotations

import collections
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from billiebot_interfaces.msg import DataSource, IdentityElement, InterfaceVersion, QualificationStatus, RuntimeIdentity
from billiebot_common.runtime_identity import build_info
from billiebot_common.runtime_identity.qos import IF_ROS_26_SUBSCRIBER, Q_LATCHED, TOPIC
from billiebot_tests.e2_harness.environment import NON_OPERATIONAL_INPUTS
from billiebot_tests.e2_harness.processes import wait_for
from billiebot_tests.e2_harness.ros import DomainLease, Graph

ROOT = os.environ.get("BILLIEBOT_CONFIG_ROOT", "/repo")
STAND_IN = "SYNTHETIC E2 STAND-IN - not an operational record\n"


def launch_identity(procs, run_dir: Path, name: str, root: str | Path = ROOT, **args) -> tuple[object, Path, Path]:
    out = run_dir / f"{name}-config"
    artifact = run_dir / f"{name}-identity.json"
    args = {**NON_OPERATIONAL_INPUTS, **args}
    argv = ["ros2", "launch", "billiebot_common", "runtime_identity.launch.py", f"config_root:={root}",
            f"output_dir:={out}", f"artifact_file:={artifact}"] + [f"{k}:={v}" for k, v in args.items()]
    return procs.start(name, argv), out / "effective" / "identity.json", artifact


def resolve(env: dict, out: Path, root: str | Path = ROOT, **inputs: str) -> tuple[dict, str, subprocess.CompletedProcess]:
    """resolve_config with the E2 non-operational inputs (unless overridden); (identity.json, snapshot id, process)."""
    opts = {**NON_OPERATIONAL_INPUTS, **inputs}
    argv = ["ros2", "run", "billiebot_common", "resolve_config", "--config-root", str(root), "--output-dir", str(out)]
    for k, v in opts.items():
        if v is not None:
            argv += [f"--{k.replace('_', '-')}", v]
    p = subprocess.run(argv, env=env, capture_output=True, text=True)
    if p.returncode != 0:
        return {}, "", p
    snap = next(ln.split()[1] for ln in p.stdout.splitlines() if ln.startswith("snapshot_sha256"))
    return json.loads((out / "effective" / "identity.json").read_text()), snap, p


def start_monitor(procs, run_dir: Path, name: str, effective: Path, configuration: str, snapshot: str,
                  data_source: str = "MOCK", env: dict | None = None):
    return procs.start(name, ["python3", "-m", "billiebot_common.runtime_identity.host_monitor", "--ros-args",
                              "-p", f"host_id:={name}", "-p", f"data_source:={data_source}",
                              "-p", f"effective_dir:={effective}", "-p", f"configuration_identity:={configuration}",
                              "-p", f"snapshot_identity:={snapshot}",
                              "-p", f"artifact_file:={run_dir / (name + '.json')}"], env=env)


def started(proc, artifact: Path, timeout_s: float = 45.0) -> dict:
    def ready():
        if not proc.alive():
            raise AssertionError(f"launch exited ({proc.returncode()}): {proc.output()[-3000:]}")
        return artifact.exists() and artifact.stat().st_size > 0 and json.loads(artifact.read_text())
    return wait_for(ready, timeout_s, "runtime identity artifact")


def test_late_joiner_receives_the_latched_identity(procs, graph, run_dir, evidence):
    proc, ident_file, artifact_file = launch_identity(procs, run_dir, "host_a", host_id="e2-host-a",
                                                      data_source="MOCK", deployment_profile="development")
    artifact = started(proc, artifact_file)
    evidence.identity(artifact, artifact_file)
    resolved = json.loads(ident_file.read_text())
    evidence.set(configuration_identity=resolved["configuration_sha256"])
    time.sleep(1.0)                                                         # publication happened before we join
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    assert graph.spin_until(lambda: got, 15.0), "late joiner received no latched identity"
    m = got[0]
    assert m.host == "e2-host-a" and m.data_source.value == DataSource.MOCK
    assert (m.interface_version.version, m.interface_version.definitions_sha256) == (
        InterfaceVersion.VERSION, InterfaceVersion.DEFINITIONS_SHA256)
    assert m.configuration_identity.value == resolved["configuration_sha256"]
    assert m.shared_configuration_identity.value == resolved["shared_sha256"]
    assert m.motion_configuration_identity.value == resolved["motion_relevant_sha256"]
    assert m.cad_baseline.value == resolved["shared"]["cad_baseline"]["tag"]
    for fw in (m.motor_nano_firmware, m.sensor_nano_firmware):
        assert fw.status == IdentityElement.NOT_ESTABLISHED and fw.value == "" and "MOCK" in fw.detail
    assert m.calibration_identity.status == IdentityElement.NOT_ESTABLISHED
    assert m.deployment_profile.status == IdentityElement.NOT_ESTABLISHED
    q = m.qualification
    assert q.record_status == QualificationStatus.RECORD_NOT_ESTABLISHED
    assert not q.manual_authorized and not q.mission_authorized
    assert m.repository_commit.value == artifact["elements"]["repository_commit"]["value"]
    assert artifact["execution_contract"] == "NON_PHYSICAL" and artifact["snapshot_identity"] in m.configuration_identity.detail
    assert m.header.stamp.sec > 0


def test_if_ros_26_qos_contract(procs, graph, run_dir, evidence):
    """OD-INC2-01: publisher Q-LATCHED depth 1; subscriber reliable, transient local, keep last 10.
    The live publisher, as discovered on the graph, is reliable and transient local, and a subscriber
    with the IF-ROS-26 subscriber profile is matched to it (history depth is not visible through
    discovery; it is the named profile the node is built with)."""
    assert (Q_LATCHED.depth, IF_ROS_26_SUBSCRIBER.depth) == (1, 10)
    for attr in ("reliability", "durability", "history"):
        assert getattr(Q_LATCHED, attr) == getattr(IF_ROS_26_SUBSCRIBER, attr)
    proc, ident_file, artifact_file = launch_identity(procs, run_dir, "host_q", host_id="e2-host-q", data_source="MOCK")
    evidence.identity(started(proc, artifact_file), artifact_file)
    evidence.set(configuration_identity=json.loads(ident_file.read_text())["configuration_sha256"])
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    assert graph.spin_until(lambda: got, 15.0), "no identity with the IF-ROS-26 subscriber profile"
    pubs = graph.node.get_publishers_info_by_topic(TOPIC)
    assert len(pubs) == 1, pubs
    q = pubs[0].qos_profile
    assert (q.reliability, q.durability) == (Q_LATCHED.reliability, Q_LATCHED.durability)
    subs = graph.node.get_subscriptions_info_by_topic(TOPIC)
    assert any(s.qos_profile.durability == IF_ROS_26_SUBSCRIBER.durability for s in subs), subs


@pytest.mark.parametrize("repetition", [1, 2, 3])
def test_two_synthetic_hosts_on_one_graph(procs, graph, run_dir, evidence, repetition):
    """Each repetition starts both hosts afresh on a new domain and joins late, once: no retry, no republication."""
    a, ia, fa = launch_identity(procs, run_dir, "jetson", host_id="e2-jetson", data_source="MOCK", host_role="jetson")
    b, ib, fb = launch_identity(procs, run_dir, "pi", host_id="e2-pi", data_source="MOCK", host_role="pi")
    evidence.identity(started(a, fa), fa)
    evidence.identity(started(b, fb), fb)
    ja, jb = json.loads(ia.read_text()), json.loads(ib.read_text())
    evidence.set(configuration_identity=f"e2-jetson={ja['configuration_sha256']};e2-pi={jb['configuration_sha256']}")
    time.sleep(1.0)                                                         # both published before we join
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    assert graph.spin_until(lambda: {m.host for m in got} >= {"e2-jetson", "e2-pi"}, 20.0), [m.host for m in got]
    graph.spin_until(lambda: False, 1.0)                                    # anything further would be a republication
    assert collections.Counter(m.host for m in got) == {"e2-jetson": 1, "e2-pi": 1}
    by = {m.host: m for m in got}
    assert by["e2-jetson"].shared_configuration_identity.value == by["e2-pi"].shared_configuration_identity.value
    assert by["e2-jetson"].configuration_identity.value == ja["configuration_sha256"]
    assert by["e2-pi"].configuration_identity.value == jb["configuration_sha256"]
    assert ja["configuration_sha256"] != jb["configuration_sha256"]


def test_another_domain_receives_nothing(procs, graph, run_dir, evidence):
    proc, ident_file, artifact_file = launch_identity(procs, run_dir, "host_a", host_id="e2-host-a", data_source="MOCK")
    evidence.identity(started(proc, artifact_file), artifact_file)
    evidence.set(configuration_identity=json.loads(ident_file.read_text())["configuration_sha256"])
    lease = DomainLease()
    other = Graph(lease.domain)
    try:
        foreign = other.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
        own = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
        assert graph.spin_until(lambda: own, 15.0)
        assert not other.spin_until(lambda: foreign, 3.0)
    finally:
        other.close()
        lease.release()


@pytest.mark.parametrize("args, why", [({"host_id": "e2-host-a"}, "data_source"),
                                       ({"data_source": "MOCK"}, "host_id"),
                                       ({"host_id": "e2-host-a", "data_source": "UNKNOWN"}, "data_source")])
def test_identity_is_never_published_without_explicit_host_and_data_source(procs, graph, run_dir, evidence, args, why):
    evidence.no_identity("negative publication: no explicit host or data source, so nothing may be published")
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    proc, _, artifact_file = launch_identity(procs, run_dir, "bad", **args)
    rc = proc.wait(60)
    assert rc != 0 and why in proc.output()
    assert not graph.spin_until(lambda: got, 2.0) and not artifact_file.exists()


def test_installed_build_identity_is_the_build_stamp(evidence):
    stamp = build_info.load()
    assert stamp is not None, "the installed billiebot_common carries no build stamp (non-symlink build required)"
    src = Path(ROOT) / "billiebot_ws/src/billiebot_common/billiebot_common/runtime_identity" / build_info.STAMP_FILE
    assert not src.exists(), "a build stamp was written into the source tree"
    head = subprocess.run(["git", "-c", f"safe.directory={ROOT}", "-C", ROOT, "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()
    assert stamp["repository_commit"]["value"] == head
    expected = os.environ.get("E2_EXPECT_BUILD_COMMIT")
    if expected:
        assert stamp["repository_commit"]["value"] == expected
    evidence.set(build_commit=head, build_tree=stamp["source_tree_state"]["value"])


def _scratch_build(run_dir: Path, name: str, *, tag: str | None, modify: bool, env: dict) -> tuple[Path, str]:
    """A throw-away git repository holding a copy of billiebot_common, built with its own setup.py
    build_py (which writes the build stamp) into run_dir/<name>-lib. The repository checkout is untouched."""
    import shutil
    repo = run_dir / f"{name}-repo"
    shutil.copytree(Path(ROOT) / "billiebot_ws/src/billiebot_common", repo / "billiebot_common",
                    ignore=shutil.ignore_patterns("__pycache__", "build", "*.egg-info", ".pytest_cache"))
    g = {**env, "GIT_AUTHOR_NAME": "e2", "GIT_AUTHOR_EMAIL": "e2@example.invalid", "GIT_COMMITTER_NAME": "e2",
         "GIT_COMMITTER_EMAIL": "e2@example.invalid"}

    def git(*args):
        return subprocess.run(["git", "-c", "init.defaultBranch=main", "-C", str(repo), *args], env=g, check=True,
                              capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "synthetic E2 build source")
    if tag:
        git("tag", tag)
    if modify:
        with open(repo / "billiebot_common" / "README.md", "a") as fh:
            fh.write("\nSYNTHETIC E2 MODIFICATION\n")
    lib = run_dir / f"{name}-lib"
    subprocess.run(["python3", "setup.py", "-q", "build_py", "--build-lib", str(lib)], cwd=repo / "billiebot_common",
                   env=env, check=True, capture_output=True)
    return lib, git("rev-parse", "HEAD")


def test_a_build_from_a_modified_tree_is_flagged_in_the_published_identity(procs, graph, run_dir, env, evidence):
    out = run_dir / "config"
    ident, snap, p = resolve(env, out)
    assert p.returncode == 0, p.stderr
    expected, labels = {}, []
    for name, tag, modify in (("clean", "e2-synthetic-tag", False), ("modified", None, True)):
        lib, commit = _scratch_build(run_dir, name, tag=tag, modify=modify, env=env)
        host = f"e2-{name}"
        proc = procs.start(host, ["python3", "-m", "billiebot_common.runtime_identity.host_monitor", "--ros-args",
                                  "-p", f"host_id:={host}", "-p", "data_source:=MOCK",
                                  "-p", f"effective_dir:={out / 'effective'}",
                                  "-p", f"configuration_identity:={ident['configuration_sha256']}",
                                  "-p", f"snapshot_identity:={snap}",
                                  "-p", f"artifact_file:={run_dir / (host + '.json')}"],
                           env={"PYTHONPATH": f"{lib}:{env.get('PYTHONPATH', '')}"})
        evidence.identity(started(proc, run_dir / f"{host}.json"), run_dir / f"{host}.json")
        expected[host] = (commit, tag, "modified" if modify else "clean")
        labels.append(f"{host}={ident['configuration_sha256']}")
    evidence.set(configuration_identity=";".join(labels))           # several hosts: one identity per host
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    assert graph.spin_until(lambda: {m.host for m in got} >= set(expected), 20.0), [m.host for m in got]
    by = {m.host: m for m in got}
    for host, (commit, tag, tree) in expected.items():
        m = by[host]
        assert m.repository_commit.value == commit and m.source_tree_state.value == tree
        assert m.source_tree_state.status == IdentityElement.ESTABLISHED
        if tag:
            assert m.repository_tag.status == IdentityElement.ESTABLISHED and m.repository_tag.value == tag
        else:
            assert m.repository_tag.status == IdentityElement.NOT_APPLICABLE and "untagged" in m.repository_tag.detail


# ------------------------------------------------- INC2-F02 / INC2-F03 negative demonstrations
def _refused(proc, graph, got, artifact: Path, why: str) -> None:
    rc = proc.wait(60)
    assert rc != 0, proc.output()[-2000:]
    assert why in proc.output(), proc.output()[-2000:]
    assert not graph.spin_until(lambda: got, 3.0), "an identity was published"
    assert not artifact.exists()


def test_physical_identity_is_refused_under_the_non_physical_contract(procs, graph, run_dir, env, evidence):
    """The E2 contract forbids PHYSICAL: neither the launch nor the node publishes one."""
    evidence.no_identity("negative publication: PHYSICAL is refused under the non-physical execution contract")
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    proc, _, artifact = launch_identity(procs, run_dir, "physical", host_id="e2-physical", data_source="PHYSICAL")
    _refused(proc, graph, got, artifact, "non-physical execution contract")
    ident, snap, p = resolve(env, run_dir / "cfg")
    assert p.returncode == 0, p.stderr
    evidence.set(configuration_identity=ident["configuration_sha256"])
    node = start_monitor(procs, run_dir, "e2-physical-node", run_dir / "cfg" / "effective", ident["configuration_sha256"],
                         snap, data_source="PHYSICAL", env={"BILLIEBOT_NON_PHYSICAL": ""})  # the group re-applies it
    _refused(node, graph, got, run_dir / "e2-physical-node.json", "non-physical execution contract")


def test_mismatched_or_modified_snapshot_publishes_nothing(procs, graph, run_dir, env, evidence):
    """A snapshot replaced by another with the SAME configuration identity but different status, or
    modified in its status only, is refused; the launch's own snapshot is published (control)."""
    ia, snap_a, pa = resolve(env, run_dir / "a")
    assert pa.returncode == 0, pa.stderr
    record = run_dir / "synthetic-firmware-record.yaml"                 # SYNTHETIC, not a deployment record
    record.write_text("# SYNTHETIC E2 fixture - not a firmware deployment record\n"
                      "motor_nano: {source_commit: abc1234, build: synthetic-e2}\nsensor_nano: null\n")
    ib, snap_b, pb = resolve(env, run_dir / "b", firmware_identity=str(record))
    assert pb.returncode == 0, pb.stderr
    cfg = ia["configuration_sha256"]
    evidence.set(configuration_identity=cfg)
    assert ib["configuration_sha256"] == cfg and snap_b != snap_a                  # same identity, other status
    assert ib["status"]["firmware_identity"] == "PROVIDED"
    tampered = run_dir / "c" / "effective"
    shutil.copytree(run_dir / "a" / "effective", tampered)
    doc = json.loads((tampered / "identity.json").read_text())
    doc["status"]["firmware_identity"] = "PROVIDED"                                # status only: hashes still match
    doc["status"]["firmware_identity_record"] = {"motor_nano": {"source_commit": "abc1234", "build": "synthetic"},
                                                 "sensor_nano": None}
    (tampered / "identity.json").write_text(json.dumps(doc))
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    for name, eff in (("e2-replaced", run_dir / "b" / "effective"), ("e2-tampered", tampered)):
        proc = start_monitor(procs, run_dir, name, eff, cfg, snap_a)
        _refused(proc, graph, got, run_dir / f"{name}.json", "snapshot identity differs")
    control = start_monitor(procs, run_dir, "e2-control", run_dir / "a" / "effective", cfg, snap_a)
    evidence.identity(started(control, run_dir / "e2-control.json"), run_dir / "e2-control.json")  # control only
    assert graph.spin_until(lambda: got, 15.0) and {m.host for m in got} == {"e2-control"}


def _stand_in_root(run_dir: Path) -> Path:
    """A configuration root that IS the repository (symbolic links) except that standard-location
    accepted-calibration and PQR files exist: synthetic stand-ins, never real records."""
    root = run_dir / "stand-in-root"
    root.mkdir()
    for p in Path(ROOT).iterdir():
        if p.name != "hardware":
            (root / p.name).symlink_to(p)
    (root / "hardware").mkdir()
    for p in (Path(ROOT) / "hardware").iterdir():
        if p.name != "calibration":
            (root / "hardware" / p.name).symlink_to(p)
    cal = root / "hardware" / "calibration"
    cal.mkdir()
    real = Path(ROOT) / "hardware" / "calibration"
    for p in (real.iterdir() if real.is_dir() else ()):
        (cal / p.name).symlink_to(p)
    for name in ("accepted_calibration.yaml", "physical_qualification.yaml"):
        assert not (cal / name).exists(), f"{name} exists in the repository; this test assumes it does not"
        (cal / name).write_text(STAND_IN)
    return root


def test_operational_records_in_standard_locations_cannot_contaminate_e2(procs, graph, run_dir, env, evidence):
    root = _stand_in_root(run_dir)
    # Control: without the explicit absences, the stand-ins ARE discovered (here: refused as invalid).
    _, _, p = resolve(env, run_dir / "control", root=root, accepted=None, pqr=None)
    assert p.returncode != 0 and "accepted" in p.stderr.lower(), p.stdout + p.stderr
    pqr_only = Path(root / "hardware/calibration/accepted_calibration.yaml")
    pqr_only.unlink()
    found, _, p = resolve(env, run_dir / "control-pqr", root=root, pqr=None)
    assert p.returncode == 0 and found["status"]["qualification"]["record_status"] == "RECORD_INVALID"
    pqr_only.write_text(STAND_IN)
    # E2: the same root, the default E2 inputs - nothing operational is selected.
    reference, _, p = resolve(env, run_dir / "reference")
    assert p.returncode == 0, p.stderr
    proc, ident_file, artifact_file = launch_identity(procs, run_dir, "standin", root=root, host_id="e2-stand-in",
                                                      data_source="MOCK")
    artifact = started(proc, artifact_file)
    evidence.identity(artifact, artifact_file)
    ident = json.loads(ident_file.read_text())
    evidence.set(configuration_identity=ident["configuration_sha256"])
    assert ident["configuration_sha256"] == reference["configuration_sha256"]
    assert ident["shared"]["accepted_calibration"]["status"] != "PRESENT"
    q = ident["status"]["qualification"]
    assert q["record_status"] == "RECORD_NOT_ESTABLISHED" and not q["manual_authorized"] and not q["mission_authorized"]
    assert artifact["elements"]["calibration_identity"]["status"] == "NOT_ESTABLISHED"
    got = graph.subscribe(RuntimeIdentity, TOPIC, IF_ROS_26_SUBSCRIBER)
    assert graph.spin_until(lambda: got, 15.0)
    assert got[0].qualification.record_status == QualificationStatus.RECORD_NOT_ESTABLISHED
