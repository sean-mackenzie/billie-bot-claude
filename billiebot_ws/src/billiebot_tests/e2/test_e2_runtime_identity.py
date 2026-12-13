"""E2: IF-ROS-26 /system/runtime_identity on a real ROS graph (SW §30.5; V2-DEP-004, -005; #98, #104).

host_monitor is started by its launch file, which resolves the repository configuration into the
test's run directory first. A probe in the same isolated domain subscribes with Q-LATCHED QoS after
publication (late joiner). Hosts are synthetic (e2-*); the data source is MOCK.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest
from rclpy.qos import HistoryPolicy, QoSProfile

from billiebot_interfaces.msg import DataSource, IdentityElement, InterfaceVersion, QualificationStatus, RuntimeIdentity
from billiebot_common.runtime_identity import build_info
from billiebot_common.runtime_identity.host_monitor import Q_LATCHED, TOPIC
from billiebot_tests.e2_harness.processes import wait_for
from billiebot_tests.e2_harness.ros import DomainLease, Graph

ROOT = os.environ.get("BILLIEBOT_CONFIG_ROOT", "/repo")


def launch_identity(procs, run_dir: Path, name: str, **args) -> tuple[object, Path, Path]:
    out = run_dir / f"{name}-config"
    artifact = run_dir / f"{name}-identity.json"
    argv = ["ros2", "launch", "billiebot_common", "runtime_identity.launch.py", f"config_root:={ROOT}",
            f"output_dir:={out}", f"artifact_file:={artifact}"] + [f"{k}:={v}" for k, v in args.items()]
    return procs.start(name, argv), out / "effective" / "identity.json", artifact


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
    resolved = json.loads(ident_file.read_text())
    evidence.set(configuration_identity=resolved["configuration_sha256"])
    time.sleep(1.0)                                                         # publication happened before we join
    got = graph.subscribe(RuntimeIdentity, TOPIC, Q_LATCHED)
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
    assert m.header.stamp.sec > 0


def test_two_synthetic_hosts_on_one_graph(procs, graph, run_dir, evidence):
    a, ia, fa = launch_identity(procs, run_dir, "jetson", host_id="e2-jetson", data_source="MOCK", host_role="jetson")
    b, ib, fb = launch_identity(procs, run_dir, "pi", host_id="e2-pi", data_source="MOCK", host_role="pi")
    started(a, fa)
    started(b, fb)
    ja, jb = json.loads(ia.read_text()), json.loads(ib.read_text())
    evidence.set(configuration_identity=f"e2-jetson={ja['configuration_sha256']};e2-pi={jb['configuration_sha256']}")
    # One IF-ROS-26 topic carries every host's sample. A late joiner whose history depth is 1 (the
    # publisher's Q-LATCHED depth) can lose one host's sample when both are delivered together, so the
    # probe keeps a deeper history; durability and reliability are those of Q-LATCHED (compatible).
    probe = QoSProfile(reliability=Q_LATCHED.reliability, durability=Q_LATCHED.durability,
                       history=HistoryPolicy.KEEP_LAST, depth=10)
    got = graph.subscribe(RuntimeIdentity, TOPIC, probe)
    assert graph.spin_until(lambda: {m.host for m in got} >= {"e2-jetson", "e2-pi"}, 20.0), [m.host for m in got]
    by = {m.host: m for m in got}
    assert by["e2-jetson"].shared_configuration_identity.value == by["e2-pi"].shared_configuration_identity.value
    assert by["e2-jetson"].configuration_identity.value == ja["configuration_sha256"]
    assert by["e2-pi"].configuration_identity.value == jb["configuration_sha256"]
    assert ja["configuration_sha256"] != jb["configuration_sha256"]


def test_another_domain_receives_nothing(procs, graph, run_dir, evidence):
    proc, ident_file, artifact_file = launch_identity(procs, run_dir, "host_a", host_id="e2-host-a", data_source="MOCK")
    started(proc, artifact_file)
    evidence.set(configuration_identity=json.loads(ident_file.read_text())["configuration_sha256"])
    lease = DomainLease()
    other = Graph(lease.domain)
    try:
        foreign = other.subscribe(RuntimeIdentity, TOPIC, Q_LATCHED)
        own = graph.subscribe(RuntimeIdentity, TOPIC, Q_LATCHED)
        assert graph.spin_until(lambda: own, 15.0)
        assert not other.spin_until(lambda: foreign, 3.0)
    finally:
        other.close()
        lease.release()


@pytest.mark.parametrize("args, why", [({"host_id": "e2-host-a"}, "data_source"),
                                       ({"data_source": "MOCK"}, "host_id"),
                                       ({"host_id": "e2-host-a", "data_source": "UNKNOWN"}, "data_source")])
def test_identity_is_never_published_without_explicit_host_and_data_source(procs, graph, run_dir, evidence, args, why):
    got = graph.subscribe(RuntimeIdentity, TOPIC, Q_LATCHED)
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
    subprocess.run(["ros2", "run", "billiebot_common", "resolve_config", "--output-dir", str(out)],
                   env={**env, "BILLIEBOT_CONFIG_ROOT": ROOT}, check=True, capture_output=True)
    ident = json.loads((out / "effective" / "identity.json").read_text())
    evidence.set(configuration_identity=ident["configuration_sha256"])
    expected = {}
    for name, tag, modify in (("clean", "e2-synthetic-tag", False), ("modified", None, True)):
        lib, commit = _scratch_build(run_dir, name, tag=tag, modify=modify, env=env)
        host = f"e2-{name}"
        proc = procs.start(host, ["python3", "-m", "billiebot_common.runtime_identity.host_monitor", "--ros-args",
                                  "-p", f"host_id:={host}", "-p", "data_source:=MOCK",
                                  "-p", f"effective_dir:={out / 'effective'}",
                                  "-p", f"configuration_identity:={ident['configuration_sha256']}",
                                  "-p", f"artifact_file:={run_dir / (host + '.json')}"],
                           env={"PYTHONPATH": f"{lib}:{env.get('PYTHONPATH', '')}"})
        started(proc, run_dir / f"{host}.json")
        expected[host] = (commit, tag, "modified" if modify else "clean")
    probe = QoSProfile(reliability=Q_LATCHED.reliability, durability=Q_LATCHED.durability,
                       history=HistoryPolicy.KEEP_LAST, depth=10)
    got = graph.subscribe(RuntimeIdentity, TOPIC, probe)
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
