# billiebot_tests

Integration tests of BillieBot.

| Content | Tier | How it runs |
|---|---|---|
| `test/` | E1 | `colcon test` (interface import checks) |
| `e2/`, `billiebot_tests/e2_harness/` | E2 mocked integration (SW §31.2; ICP INC-2; issue #104) | separate stage, below; never collected by `colcon test` |
| `scripts/run_all_mock_tests.sh` | legacy full-stack mock check (pre-V2) | kept as it was; not part of E1 or E2 |

## E2 mocked-integration tier

E2 runs the device simulators of `billiebot_sim` on Linux PTYs and real ROS processes (`host_monitor`
publishing IF-ROS-26, the installed `safety_supervisor`, `motion_arbiter`, `battery_monitor` and `shutdown_coordinator`, and the installed `motor_nano_driver` and `sensor_nano_driver`) in an isolated environment. Every result is labelled
environment **E2** and data source **MOCK**; none establishes physical behaviour, serial timing on
the targets, installed firmware or a wheel's real direction.

The harness (`billiebot_tests.e2_harness`) provides:

- `environment`: the session refuses to start unless the process is unprivileged, sees no serial
  device, has loopback as its only network path (no non-loopback interface up, no IPv4 or IPv6 route
  outside `lo`; anything unreadable fails closed), no BillieBot or local udev rule, and no file in
  the operational data directory (checked again at the end);
- non-physical execution contract: the session and every subprocess (`processes`, `ros`) run with
  `BILLIEBOT_NON_PHYSICAL=1`, which a test cannot remove, and without the operational environment
  defaults (`BILLIEBOT_SITE_CONFIG`, `BILLIEBOT_CALIBRATION_OVERRIDE`, `BILLIEBOT_HOST_ROLE`,
  `BILLIEBOT_RUNTIME_DIR`); runtime identity refuses `PHYSICAL` under it;
- non-operational inputs: every E2 configuration resolution states each operational input absent
  (`NON_OPERATIONAL_INPUTS`: `--accepted none --override none --site none --pqr none
  --firmware-identity none`), so a calibration or qualification record in its standard repository
  location can never reach an E2 result;
- `processes`: every process in its own session with logs in the run directory; stop by SIGTERM
  (SIGINT for `ros2 launch`) then SIGKILL; deadlines; cleanup whether the test passed or failed;
- `simulators`: simulators started in fresh directories, endpoints validated fail-closed
  (`billiebot_sim.isolation`), a termios client that opens only a validated endpoint;
- `drivers`: starts an installed driver through its launch file; publishes leases and authorized commands as
  a supervisor and an arbiter would; and checks every `m` line the simulator executed against what was
  published, independently of the driver's own logic. `qualified_inputs` generates run-local synthetic
  resolver inputs (calibration, firmware record, qualification record, safety timing and envelopes) for the
  positive cases. They carry the direction evidence the driver needs and authorize no operational mode;
- `drivers.HostFaults` with `e2/host_faults/sitecustomize.py`: a write that the host accepts only in part, and an executor
  that starts no callback while other threads run, and a `BaseStatus` that reaches nobody. None can be produced by a PTY or the simulators. They are
  imposed on an installed driver from outside, through its environment; no production file has a hook for them. `hold_power` stops the battery monitor between the flush of its
  record and the message about it, and `disk` can hold exactly the save that contains a request for a shutdown: the two instants at which one record has the event and the others do not;
- `chain`: the complete installed chain (two `host_monitor`, `safety_supervisor`, `motion_arbiter`, both drivers) between
  synthetic upstream producers and the two simulators. Every non-zero `m` must lie in a window in which the test permitted
  motion and be covered by a lease and a command, and after a protection began no target may exceed its limit. Every start on the wire must
  follow an acknowledged `m 0 0` of its own (`drivers.check_restarts`). The supervisor's latch record is on a memory file system during a
  test, so that a slow shared disk does not end authority; what a slow disk does to the supervisor is therefore not tested here;
- `timing`: the separate instants of a stop (lease, arbiter, wire, `OK`, auto-stop, first and second stationary sample of the
  simulator's encoder replies, the supervisor's own confirmation or that it is unavailable) and of a motion fault (onset, first
  interval, complete evidence, detection, inhibition, zero, latch), each with clock and observer (`timing.json`). `criterion …` properties
  give the literal comparison with SW §32.4 first, on unrounded values; an allowance, or that a bound lies within the uncertainty
  (INCONCLUSIVE), is shown apart and changes no result. Detection and inhibition are the instants the driver logged, not the stamp of its
  status, which is an encoder time. AN-08 values are estimates;
- `e2/synthetic_eligibility/sitecustomize.py`: the only way a mode becomes eligible in E2. It replaces the function
  `billiebot_safety.eligibility.evaluate` in the supervisor and arbiter processes of a test, from outside, through their environment. It
  is not installed, refuses to work outside the non-physical contract or for `PHYSICAL`, and asserts that the production function refused
  every mode. The snapshot, the runtime identity and the driver keep saying that nothing is authorized;
- `standstill`: whether the measurements of the driver show the standstill that a supervisor confirmed: the revocation, the logged decision, its delay and the two measurements must
  belong together. What cannot be associated is `unverifiable`, never a confirmation;
- `battery`, `owners`: the synthetic battery policy, its history and levels; the owners of the shutdown steps, which answer as a test says and shut nothing down;
- `commissioning_adapter`: a commissioning tool for the simulated Motor Nano. It decides nothing: `billiebot_common.commissioning` admits it and every line. The simulator's
  record of what it received is the audit. It refuses `PHYSICAL` and any process outside the non-physical contract, and the boundary admits only a workspace built from a clean commit;
- three kinds of evidence on qualification records (`test_e2_qualification.py`): the installed resolver's evaluation, the refusal of a permitting snapshot by every
  nonphysical node, and controls behind the synthetic eligibility. The last never shows C6;
- `ros`: a unique ROS domain per test (60-99, locked), `ROS_LOCALHOST_ONLY=1`, HOME and ROS logs in
  the run directory, an in-process probe on the same domain; IF-ROS-26 probes subscribe with
  `IF_ROS_26_SUBSCRIBER` (OD-INC2-01);
- evidence: each test records environment, data source (observed from its subjects, never
  relabelled), configuration identity (`host=sha;...` for several hosts, or why none), scenario
  identity, the run id and the raw run directory as JUnit properties and in `evidence.json`. The
  per-SVO report checks every E2 result against that raw evidence (see `tools/ci/svo_report.py`).
  `runtime_identity_artifacts` declares the runtime identities the test observed (`host=artifact`
  pairs, recorded by `evidence.identity(artifact, path)`), or why none was published
  (`NONE: <reason>` for a negative-publication test, set by `evidence.no_identity`; otherwise
  `NOT_APPLICABLE: ...`). The report requires exactly the declared artifacts: each present, well
  formed, naming its host and data source and the configuration identity declared for that host;
  none undeclared; no host twice. Several hosts need `host=sha;...` configuration identities.

`test/test_e2_harness_checks.py` (E1) tests the preflight and the contract on synthetic system
trees.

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
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp -e BILLIEBOT_NON_PHYSICAL=1 \
  -v "$PWD":/repo:ro -v /tmp/e2-out:/out -e BILLIEBOT_CONFIG_ROOT=/repo -e E2_OUTPUT_DIR=/out \
  -e PYTHONDONTWRITEBYTECODE=1 billiebot-dev:latest bash -c '
    source /opt/ros/humble/setup.bash && source /repo/billiebot_ws/install/setup.bash && cd /tmp &&
    python3 -m pytest -p no:anyio -p no:cacheprovider -o junit_family=xunit1 \
      --junit-xml=/out/junit-e2.xml /repo/billiebot_ws/src/billiebot_tests/e2'

# per-SVO evidence report over both tiers (host Python with PyYAML)
python3 tools/ci/svo_report.py --repo . --e1-build billiebot_ws/build --e2-junit /tmp/e2-out/junit-e2.xml \
  --e2-output-dir /tmp/e2-out --e2-environment /tmp/e2-out/e2-environment.json \
  --build-stamp billiebot_ws/install/billiebot_common/lib/python3.10/site-packages/billiebot_common/runtime_identity/_build_stamp.json \
  --json /tmp/svo.json --markdown /tmp/svo.md
```

The E2 stage of CI (`.github/workflows/ros-workspace.yml`, job `ros-build-test`) runs the same
command; its failure fails the job. CI runs the report with `--require-ci-identity` (image, build
stamp and repository configuration identity must be present and well formed).

The evidence map (`tools/ci/svo_evidence_map.yaml`, format 2) declares, per objective, the
environments its claim requires (`required_environments`) and those whose evidence is physical or
downstream (`outstanding_environments`); every listed case must be present (parametrized cases are
listed one by one); a test selected twice counts once; supporting evidence never counts. The report
lists package totals separately from the tests used for each objective. CI keeps E1 and E2 results in separate files and evidence
outside the checkout, and uploads it even when tests fail.
