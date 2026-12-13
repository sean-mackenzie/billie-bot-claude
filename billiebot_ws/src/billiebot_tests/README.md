# billiebot_tests

Integration tests of BillieBot.

| Content | Tier | How it runs |
|---|---|---|
| `test/` | E1 | `colcon test` (interface import checks) |
| `e2/`, `billiebot_tests/e2_harness/` | E2 mocked integration (SW §31.2; ICP INC-2; issue #104) | separate stage, below; never collected by `colcon test` |
| `scripts/run_all_mock_tests.sh` | legacy full-stack mock check (pre-V2) | kept as it was; not part of E1 or E2 |

## E2 mocked-integration tier

E2 runs the device simulators of `billiebot_sim` on Linux PTYs and real ROS processes (for now:
`host_monitor` publishing IF-ROS-26) in an isolated environment. Every result is labelled
environment **E2** and data source **MOCK**; none establishes physical behaviour, serial timing on
the targets, or anything about a production driver (drivers are INC-3).

The harness (`billiebot_tests.e2_harness`) provides:

- `environment`: the session refuses to start unless the process is unprivileged, sees no serial
  device, has no network route, no BillieBot or local udev rule, and no file in the operational data
  directory (checked again at the end);
- `processes`: every process in its own session with logs in the run directory; stop by SIGTERM
  (SIGINT for `ros2 launch`) then SIGKILL; deadlines; cleanup whether the test passed or failed;
- `simulators`: simulators started in fresh directories, endpoints validated fail-closed
  (`billiebot_sim.isolation`), a termios client that opens only a validated endpoint;
- `ros`: a unique ROS domain per test (60-99, locked), `ROS_LOCALHOST_ONLY=1`, HOME and ROS logs in
  the run directory, an in-process probe on the same domain;
- evidence: each test records environment, data source, configuration identity (or why none),
  scenario identity and the raw run directory as JUnit properties and in `evidence.json`.

It depends on no bring-up package and no device SDK, and launches no legacy mock stack.

### Running E1 and E2 locally (development container)

```bash
# build once (outputs outside the checkout are fine too: --build-base/--install-base)
docker run --rm -v "$PWD":/repo -w /repo/billiebot_ws billiebot-dev:latest \
  bash -c 'source /opt/ros/humble/setup.bash && colcon build'

# E1: every package's unit and interface tests
docker run --rm -v "$PWD":/repo -e BILLIEBOT_CONFIG_ROOT=/repo -w /repo/billiebot_ws billiebot-dev:latest \
  bash -c 'source /opt/ros/humble/setup.bash && source install/setup.bash && colcon test && colcon test-result --verbose'

# E2: read-only checkout, no network, non-root, fresh output directory
mkdir -p /tmp/e2-out
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD":/repo:ro -v /tmp/e2-out:/out -e BILLIEBOT_CONFIG_ROOT=/repo -e E2_OUTPUT_DIR=/out \
  -e PYTHONDONTWRITEBYTECODE=1 billiebot-dev:latest bash -c '
    source /opt/ros/humble/setup.bash && source /repo/billiebot_ws/install/setup.bash && cd /tmp &&
    python3 -m pytest -p no:anyio -p no:cacheprovider -o junit_family=xunit1 \
      --junit-xml=/out/junit-e2.xml /repo/billiebot_ws/src/billiebot_tests/e2'

# per-SVO evidence report over both tiers (host Python with PyYAML)
python3 tools/ci/svo_report.py --repo . --e1-build billiebot_ws/build --e2-junit /tmp/e2-out/junit-e2.xml \
  --e2-environment /tmp/e2-out/e2-environment.json \
  --build-stamp billiebot_ws/install/billiebot_common/lib/python3.10/site-packages/billiebot_common/runtime_identity/_build_stamp.json \
  --json /tmp/svo.json --markdown /tmp/svo.md
```

The E2 stage of CI (`.github/workflows/ros-workspace.yml`, job `ros-build-test`) runs the same
command; its failure fails the job. CI keeps E1 and E2 results in separate files and evidence
outside the checkout, and uploads it even when tests fail.
