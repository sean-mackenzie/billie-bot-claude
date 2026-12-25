# BillieBot

BillieBot is an indoor, two-wheel differential-drive robot that monitors a dog named Billie. The
approved **V2 MVP** is an autonomous *observation and monitoring* robot: on operator-initiated
missions it searches a residence along fixed waypoints, finds Billie with RGB-D detection supported by
thermal and acoustic evidence, observes and classifies her basic activity, repositions only when
justified, records structured observations and events, and produces daily activity summaries. It
records no operational images or audio and does not intervene in her behaviour.

## Current status

| Area | Status |
|---|---|
| V2 engineering design | **Accepted baseline**: Revision 2 approved (PRs #61 and #62), with the Revision 2.1 administrative amendment accepted (PR #113). This is the approved *target* design, not implemented capability |
| CAD-to-ROS baseline | **Accepted** and protected: tag `billiebot-cad-ros-baseline-v1.0.0` → `96348de` |
| Engineering Baseline Refresh (EBR) | **Accepted by the owner** (2026-12-06, EBR Prompt 5B): design, backlog and documentation cleanup complete ([closeout record](docs/engineering_records/BILLIEBOT_V2_EBR_CLOSEOUT.md)); designated baseline tag: `billiebot-v2-ebr-baseline-v1.0.0` (on the PR #113 merge commit) |
| V2 software | **Not implemented.** The code in `billiebot_ws/` is the existing pre-V2 software; V2 changes are tracked as issues |
| Verification and physical qualification | **Outstanding.** No V2 subsystem is verified or qualified |
| Integration and Commissioning Plan | **Approved**: [Revision 2](docs/design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md) (2026-12-07, PR #114, issue #63). It governs execution sequencing, commissioning gates and activity authorization |
| Integration, commissioning and deployment | **Not started.** Each implementation assignment and each physical activity needs its own owner authorization under the approved plan |

## System overview

**Hardware (as built; [HW design](docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md) §2–§3).**
A Jetson Orin Nano Super hosts the Motor Nano, the Sensor Nano, the OAK-D Lite RGB-D camera and the
RPLidar A1. A Raspberry Pi 5 hosts the ReSpeaker XVF3800 microphone array and the MLX90640 thermal
camera. The Motor Nano sits on the Motor Interconnect PCB RevA and drives an L298N and two encoder
gearmotors. The Sensor Nano reads a BNO055/BMP280 IMU and the battery-voltage divider. Power comes
from a 3S LiPo through a fused, switched distribution. The NoIR camera, speaker, amplifier and treat
dispenser are excluded from V2.

**Software (target; [SW design](docs/design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md) §8–§11).**
ROS 2 Humble on both computers, organized as device drivers, state estimation and Nav2 navigation,
host-split perception, deterministic observation-level fusion into one dog-state estimate, a mission
manager, a software safety supervisor and motion arbiter, structured persistence and reporting, and
a local operator console. Configuration follows Option C+ (`temporary_override >
accepted_calibration > nominal`).

## Authoritative engineering documents

| Engineering source | Governing purpose |
|---|---|
| [Hardware and Electrical Design](docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md) | Physical and electrical design baseline |
| [System and Software Design](docs/design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md) | Target requirements, architecture, interfaces and verification criteria |
| Accepted CAD baseline and engineering assets ([`hardware/`](hardware/geometry/README.md)) | Nominal geometry and detailed physical design artifacts |
| [GitHub Issues](https://github.com/sean-mackenzie/billie-bot-claude/issues) | Current remaining work, dependencies, implementation status and verification evidence |
| [Integration and Commissioning Plan](docs/design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md) (Revision 2, approved) | Execution sequence, commissioning gates, activity authorization and procedure frameworks |
| Source code and firmware | Actual implemented behavior |
| Test and qualification records | Demonstrated performance and qualification evidence |
| [Historical bench records](docs/historical_bench_testing/README.md) | Configuration-limited historical engineering evidence |
| External legacy archive (owner-held) | Superseded historical documentation |

## Engineering backlog

[GitHub Issues](https://github.com/sean-mackenzie/billie-bot-claude/issues) is the sole authoritative
implementation and verification backlog. Required work is in the
[V2 MVP milestone](https://github.com/sean-mackenzie/billie-bot-claude/milestone/5); deferred
refinements are separate issues without a milestone. The designs define requirements; the issues
track the work. The implementation gap register in SW §35 is a frozen historical record.

## Repository structure

```text
docs/
  design/                     approved V2 designs and their figures
  engineering_records/        EBR closeout record
  historical_bench_testing/   historical bench test evidence (not V2 qualification)
  md/                         CAD-to-ROS pipeline description and generated reports; installation guide
hardware/
  electrical/                 Motor Interconnect PCB RevA: KiCad source and manufacturing files
  geometry/                   CAD-derived nominal geometry artifacts (CSV, figures, approval records)
firmware/                     Motor Nano (RevB applies to PCB RevA; RevA is historical) and Sensor Nano
billiebot_ws/src/             ROS 2 workspace (existing pre-V2 packages)
tools/
  onshape/                    CAD-to-ROS pipeline and Gazebo smoke tests
  validation/                 CAD baseline guard and policy
  calibration/                Option C+ calibration layers (groundwork)
  deployment/                 deployment-profile groundwork
  kinematics/                 differential-drive arithmetic
docker/                       billiebot-dev development image
.github/workflows/            CI: CAD guard and offline checks
CLAUDE.md, AGENTS.md          instructions for AI coding agents
```

## Development and deployment

- Development runs in the `billiebot-dev` container ([`docker/Dockerfile`](docker/Dockerfile),
  [`.devcontainer/`](.devcontainer/devcontainer.json)). Set-up of the development host and robot
  computers: [`docs/md/INSTALLATION_AND_SETUP.md`](docs/md/INSTALLATION_AND_SETUP.md). It describes the
  existing pre-V2 software, including its `mock:=true` launches, which V2 replaces with separate
  device simulators.
- CI runs offline checks only. Job `guard` (`cad-baseline-guard.yml`): the CAD guard and its
  tests, and the calibration, deployment, kinematics and CAD-pipeline suites. Job
  `ros-build-test` (`ros-workspace.yml`): builds the complete ROS workspace in the development
  image (`docker/Dockerfile`) and runs its unit and interface tests (E1), with the results as an
  evidence artifact.
- V2 uses selective deployment with six profiles: Jetson and Pi operational, Jetson and Pi
  commissioning, development, and CI/simulation (SW §30). [`tools/deployment`](tools/deployment/README.md)
  holds groundwork only. **No profile is implemented or qualified.**

## CAD protection

The accepted CAD-to-ROS baseline (`billiebot-cad-ros-baseline-v1.0.0`) is defined by
[`tools/validation/cad_baseline_policy.yaml`](tools/validation/cad_baseline_policy.yaml). It protects
eighteen operational files, and CI enforces it in mode `phase-minus-1`: the 10 Tier 1 files must stay
byte-identical; the 8 Tier 2 files may carry non-geometric software changes while their protected
geometry is unchanged (four semantic checks). A geometry change goes through the
[CAD-to-ROS pipeline](docs/md/BILLIEBOT_CAD_TO_ROS_PIPELINE.md) (§23), owner approval and a new tag
(ICP §9.5). Changing the protection mode is an owner decision that follows procedure GOV-A
([ICP §9.4](docs/design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md)); see
[`tools/validation`](tools/validation/README.md).

```bash
tools/onshape/.venv/bin/python tools/validation/cad_baseline_guard.py --base-ref origin/main
```

## Safety and commissioning

Powered commissioning, physical testing and operational qualification follow the approved
[Integration and Commissioning Plan](docs/design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md) and the physical prerequisites of HW §19.4 (DD-01),
and each physical activity needs its own owner authorization. Approval of the plan qualifies no
hardware and authorizes no activity by itself. Software
stopping does not isolate motor power. The
[Motor power isolation rule](firmware/README.md#motor-power-isolation-rule) applies to any work on
the hardware. No operational mode is authorized without an owner-accepted physical qualification
record (SW §23.9).

## Historical documentation

Superseded V1 and pre-V2 documentation was removed from the active repository in the EBR. It
remains in Git history (commit `30073c4`), and the owner keeps a verified copy outside the
repository. Routine work needs neither. [`docs/historical_bench_testing/`](docs/historical_bench_testing/README.md)
keeps the historical sensor, IMU/battery and motor bench evidence. That evidence may inform V2
calibration and verification, but it is not V2 qualification and its procedures are not V2
commissioning procedures.

## Next engineering phase

Execution under the approved [Integration and Commissioning Plan](docs/design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md) (§21): PREP-A (Campaign A
procedure preparation), then INC-1, INC-2, GOV-A and INC-3 onward, each as a separately authorized
assignment.

## License

MIT
