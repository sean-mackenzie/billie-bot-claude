# Deployment-profile groundwork

EBR-00 Finding #9, Option C (task T08). The project stays a single repository. This directory
records the evidence-based groundwork for the six eventual deployment profiles:

- Jetson operational;
- Raspberry Pi operational;
- Jetson commissioning;
- Raspberry Pi commissioning;
- development;
- CI/simulation.

> **Groundwork only.**
> - No profile is qualified.
> - Nothing is deployed.
> - The package and host architecture is **not** changed.
>
> A profile is qualified only after a clean-environment install, build, test and launch on its
> target, without relying on previously installed project dependencies, and with its runtime
> assets accounted for. A successful selective build alone does not qualify it. The final
> boundaries belong to the approved V2 software design.

| File | Purpose |
|---|---|
| `profiles.yaml` | For each profile: host, evidence for the host allocation, launch entry points, runtime root packages, config assets, non-rosdep externals, open points |
| `profile_closure.py` | Computes each profile's recursive in-workspace closure and external rosdep keys from `package.xml`. Matches `colcon list --packages-up-to` |
| `tests/` | Profile integrity (roots, launch files and assets exist) and the closure reference counts |

```bash
python3 tools/deployment/profile_closure.py                    # all profiles
python3 tools/deployment/profile_closure.py pi_operational --with-test
```

## Current dependency picture (2026-12-01)

| Package | Host evidence | Notes |
|---|---|---|
| `billiebot_interfaces` | both | Shared messages, services and actions |
| `billiebot_description` | Jetson (`02_base`) | URDF and the protected CAD geometry |
| `billiebot_base` | Jetson | Motor Nano and Sensor Nano drivers; needs `billiebot_common` (INC-3) |
| `billiebot_navigation` | Jetson | Nav2, SLAM and EKF configuration (exec-only Nav2 deps) |
| `billiebot_mission` | Jetson | C++ BT nodes (BehaviorTree.CPP) plus Python action servers |
| `billiebot_perception` | **both** | OAK-D detector and dog_locator run on the Jetson. Thermal and NoIR (legacy) run on the Pi. Their host libraries (depthai vs. picamera2 / Adafruit MLX90640) are not rosdep-declared |
| `billiebot_audio` | Pi | XVF3800 and YAMNet (tflite-runtime; the model is not in the repository) |
| `billiebot_cognition` | Pi | Logger and report server (FastAPI, uvicorn, jinja2, markdown, matplotlib; pip, undeclared) |
| `billiebot_bringup` | both | `jetson.launch.py` / `pi.launch.py`. **It exec-depends on every subsystem package** |
| `billiebot_sensor_tests` | bench | Depends on `billiebot_mission` **by design**: UT-BAT-02/02B start the real `mission_controller` to test the shipping SAFE logic. Its contract tests resolve the mission share directory |
| `billiebot_tests` | dev/CI | Interface smoke tests |

**Main finding.** Because `billiebot_bringup` exec-depends on all seven subsystem packages:

- `--packages-up-to` for the Pi profile pulls 10 of 13 packages, including Nav2, SLAM Toolbox,
  BehaviorTree.CPP and the mission;
- the Jetson profile pulls audio and cognition.

Without bringup, the Pi runtime closure is 4 packages (audio, cognition, interfaces,
perception).

Selective builds therefore work today, but they are not host-minimal. Fixing that requires
splitting bringup and, possibly, perception, which is a **deferred** architecture change.

## Corrections made in T08 (declarations only)

Each correction is supported by an import or a launch reference in the code. All the keys
resolve via rosdep and are installed in `billiebot-dev`.

| Package | Added | Evidence |
|---|---|---|
| `billiebot_bringup` | `rplidar_ros`, `robot_localization` (exec) | `Node(package=...)` in `01_lidar` / `03_ekf` |
| `billiebot_mission` | `sensor_msgs` (exec) | `mission_controller.py` imports `BatteryState` |
| `billiebot_perception` | `tf2_geometry_msgs` (exec) | `dog_locator.py` import |
| `billiebot_sensor_tests` | `rosbag2_py`, `rosidl_runtime_py`, `sensor_msgs_py` (exec) | `bag_reader.py`, `rate_monitor.py`, `oakd_bench_publisher.py` |

**Not changed, and why:**

- **Third-party Python libraries are not declared as rosdep keys.** These are numpy (pip-pinned
  to 1.26.4), depthai (pinned 2.32.0.0), sounddevice, pyusb, tflite-runtime, the Adafruit
  libraries, picamera2, FastAPI and uvicorn. Declaring them would make `rosdep install` pull apt
  versions next to the pip pins. Several have no rosdep key. They belong in the per-profile
  external-dependency lists, which the V2 design will finalize.
- **Possibly unused declarations are kept.** `nav2_bringup` (navigation) and
  `joint_state_publisher` (description) are not referenced by launch code. They were not
  removed, because removal is not demonstrably safe: they may be used interactively or in
  simulation.

## Deferred (explicitly out of scope)

- Splitting `billiebot_bringup` into host-specific packages.
- Splitting perception by host.
- Moving nodes between hosts.
- Relocating the mission-dependent battery benches.
- Finalizing the commissioning launch architecture.
- A version-pinned release mechanism.
- Any deployment to the Jetson or the Pi.
- A ROS build/test job in CI. The CI workflow today runs only the offline CAD, guard,
  calibration and deployment checks.
