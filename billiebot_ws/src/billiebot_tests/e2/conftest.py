"""E2 mocked-integration tier: fixtures (SW §31.2 E2; ICP §8.4; issue #104).

Run inside the development container with the workspace built and sourced, and NO network:

    docker run --rm --network none -v "$PWD":/repo:ro -v "$OUT":/out \
      -e BILLIEBOT_CONFIG_ROOT=/repo -e E2_OUTPUT_DIR=/out -e PYTHONDONTWRITEBYTECODE=1 billiebot-dev:latest \
      bash -c 'source /opt/ros/humble/setup.bash && source <install>/setup.bash && \
               python3 -m pytest -p no:anyio -p no:cacheprovider --junit-xml=/out/junit-e2.xml \
               /repo/billiebot_ws/src/billiebot_tests/e2'

The session refuses to start unless the environment is non-physical (environment.py). Each test
gets: its own run directory (under $E2_OUTPUT_DIR/runs when set, so that raw evidence is kept),
a unique ROS domain, loopback-only DDS, HOME and ROS_LOG_DIR inside the run directory, a process
group that is stopped (SIGTERM, then SIGKILL) after the test whether it passed or failed, and
evidence properties written into the JUnit report and into the run directory's evidence.json
(environment E2, data source, scenario and configuration identity, raw reference, run id).

Data source: the evidence carries the data source OBSERVED on the test subject (a simulator's
scenario identity, a published runtime identity artifact); the harness label MOCK is used only when the
test has no such subject, and says so (data_source_basis). A subject labelled PHYSICAL, or two subjects
with different labels, fail the test: E2 never relabels data. Every subprocess runs under the
non-physical execution contract (environment.contract_env), and so does this process.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from billiebot_common.runtime_identity.collector import NON_PHYSICAL_ENV

from billiebot_tests.e2_harness import environment
from billiebot_tests.e2_harness.processes import ProcessGroup
from billiebot_tests.e2_harness.ros import DomainLease, Graph, ros_env

NO_CONFIGURATION = "NOT_APPLICABLE: this test resolves no configuration"
NO_RUNTIME_IDENTITY = "NOT_APPLICABLE: this test observes no runtime identity publication"


def _output_dir() -> Path | None:
    v = os.environ.get("E2_OUTPUT_DIR")
    return Path(v) if v else None


@pytest.fixture(scope="session", autouse=True)
def non_physical_environment():
    before = environment.require_non_physical()
    os.environ[NON_PHYSICAL_ENV] = "1"           # this process too (the in-process probe)
    for k in environment.OPERATIONAL_ENV:
        os.environ.pop(k, None)
    out = _output_dir()
    if out is not None:
        (out / "runs").mkdir(parents=True, exist_ok=True)
        (out / "e2-environment.json").write_text(json.dumps(
            {"checks": before, "platform": environment.platform_identity(),
             "run_id": os.environ.get("E2_RUN_ID", ""),
             "execution_contract": {"variable": NON_PHYSICAL_ENV, "value": "1",
                                    "non_operational_inputs": environment.NON_OPERATIONAL_INPUTS,
                                    "operational_environment_removed": list(environment.OPERATIONAL_ENV)}},
            indent=2, sort_keys=True))
    yield before
    assert environment.record_store_files() == [], "files appeared in the operational data directory during E2"


@pytest.fixture
def run_dir(request, tmp_path) -> Path:
    out = _output_dir()
    if out is None:
        return tmp_path
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", request.node.nodeid.split("/")[-1])[:120]
    d = out / "runs" / name
    d.mkdir(mode=0o700)
    return d


@pytest.fixture
def domain():
    lease = DomainLease()
    yield lease.domain
    lease.release()


@pytest.fixture
def env(run_dir, domain) -> dict[str, str]:
    return ros_env(dict(os.environ), run_dir, domain)


class Evidence:
    def __init__(self, record_property, run_dir: Path):
        self._rp, self.run_dir = record_property, run_dir
        self.props: dict[str, str] = {}
        self._observed: dict[str, str] = {}
        self._artifacts: dict[str, str] = {}
        self.set(environment="E2", data_source=environment.DATA_SOURCE,
                 data_source_basis="harness label (the test observes no labelled subject)",
                 configuration_identity=NO_CONFIGURATION, raw_ref=self._ref(run_dir),
                 run_id=os.environ.get("E2_RUN_ID") or "local", runtime_identity_artifacts=NO_RUNTIME_IDENTITY)

    @staticmethod
    def _ref(p: Path) -> str:
        out = _output_dir()
        try:
            return str(Path(p).relative_to(out)) if out else str(p)
        except ValueError:
            return str(p)

    def set(self, **kw) -> None:
        self.props.update({k: str(v) for k, v in kw.items()})

    def observe_data_source(self, value: str, subject: str) -> None:
        """The data source a test subject actually carries; never relabelled."""
        if value not in environment.LABELS:
            raise AssertionError(f"{subject} carries data source {value!r}; E2 evidence is never relabelled")
        self._observed[subject] = value
        if len(set(self._observed.values())) > 1:
            raise AssertionError(f"test subjects carry different data sources: {self._observed}")
        self.set(data_source=value, data_source_basis="observed: " + "; ".join(sorted(self._observed)))

    def identity(self, artifact: dict, path: Path) -> None:
        """Observe a published runtime identity: its host's data source, and its artifact (path in the run
        directory), which the per-SVO report then requires to exist and to agree (INC2B-F01)."""
        host = artifact["host"]
        if host in self._artifacts:
            raise AssertionError(f"runtime identity of host {host} observed twice")
        self.observe_data_source(artifact["data_source"], f"runtime identity of {host}")
        self._artifacts[host] = str(Path(path).relative_to(self.run_dir))
        self.set(runtime_identity_artifacts=";".join(f"{h}={p}" for h, p in sorted(self._artifacts.items())))

    def no_identity(self, reason: str) -> None:
        """State that this test resolves configuration but intentionally publishes no runtime identity."""
        if self._artifacts:
            raise AssertionError("runtime identities were observed; they cannot also be declared absent")
        self.set(runtime_identity_artifacts=f"NONE: {reason}")

    def scenario(self, sim) -> None:
        sc = sim.scenario
        self.observe_data_source(sc["data_source"], f"scenario {sc['scenario_id']}")
        prev = self.props.get("scenario_id")
        ids = sc["scenario_id"] if not prev else f"{prev};{sc['scenario_id']}"
        shas = sc["scenario_sha256"] if not prev else f"{self.props['scenario_sha256']};{sc['scenario_sha256']}"
        self.set(scenario_id=ids, scenario_sha256=shas, scenario_seed=sc["seed"])

    def flush(self) -> None:
        for k, v in sorted(self.props.items()):
            self._rp(k, v)
        (self.run_dir / "evidence.json").write_text(json.dumps(self.props, indent=2, sort_keys=True))


@pytest.fixture
def evidence(record_property, run_dir):
    ev = Evidence(record_property, run_dir)
    yield ev
    ev.flush()


@pytest.fixture
def procs(run_dir, env):
    group = ProcessGroup(run_dir, env)
    yield group
    report = group.close()
    (run_dir / "cleanup.json").write_text(json.dumps(report, indent=2))
    for p in group.processes:
        assert not p.alive(), f"process {p.name} survived cleanup"


@pytest.fixture
def graph(domain):
    g = Graph(domain)
    yield g
    g.close()
