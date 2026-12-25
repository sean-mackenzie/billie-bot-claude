# BillieBot — instructions for AI coding agents

These instructions apply to every coding agent working in this repository (Claude Code, Codex and
others; `AGENTS.md` points here). Keep them short; the sources below hold the engineering content.

## Sources of truth

| Engineering source | Governing purpose |
|---|---|
| [Hardware and Electrical Design](docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md) | Physical and electrical design baseline |
| [System and Software Design](docs/design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md) | Target requirements, architecture, interfaces and verification criteria |
| Accepted CAD baseline and engineering assets (`hardware/`, tag `billiebot-cad-ros-baseline-v1.0.0`) | Nominal geometry and detailed physical design artifacts |
| [GitHub Issues](https://github.com/sean-mackenzie/billie-bot-claude/issues) | Current remaining work, dependencies, implementation status and verification evidence |
| [Integration and Commissioning Plan](docs/design/BILLIEBOT_V2_INTEGRATION_COMMISSIONING_PLAN.md) (Revision 2, approved) | Execution sequencing, commissioning gates, activity authorization and procedure frameworks |
| Source code and firmware | Actual implemented behavior |
| Test and qualification records | Demonstrated performance and qualification evidence |
| Historical bench records (`docs/historical_bench_testing/`) | Configuration-limited historical engineering evidence |
| External legacy archive (owner-held, outside the repository) | Superseded historical documentation — never needed for V2 work |

- The designs describe the **target**. Most of V2 is not implemented. A requirement in a design is not
  evidence that it is implemented or verified; read the code for what exists.
- Do not change the designs' requirements, decisions, analyses or verification criteria. A conflict
  or deficiency you find is reported to the owner, not fixed silently.
- Removed V1 documents (V1 system design, MBSE, bring-up ladder, `MEASURE_ME.md`, the Pre-Hardware
  Integration Plan Rev 2) are not authoritative. They exist only in Git history (commit `30073c4`).

## Backlog and issue work

- GitHub Issues (milestone *V2 MVP*) is the only active backlog. Do not create another tracker,
  register or progress table in the repository. SW §35 is a frozen historical register: do not
  update it.
- Work on one explicitly authorized engineering assignment at a time; each Claude Code
  implementation assignment needs its own owner authorization. Follow the assignment order and
  increments of the approved Integration and Commissioning Plan (ICP §6.4, §21). An assignment may
  encompass multiple related GitHub Issues when justified by engineering dependencies and the ICP. Submit changes through a pull request for owner acceptance.
  Merge only when explicitly authorized by the owner. Grouped issues keep their own acceptance
  criteria and verification evidence; they are not interchangeable.
- Each issue names its requirements (`V2-…`), verification objectives (`SVO-…`), hardware obligations
  (`VO-…`) and environments (E1–E7). Implement to the design sections it cites.
- An issue is complete only with evidence: the commit, the tests run, the verification environment
  of each result, and the configuration identity (SW §31.3, §32). Do not close issues, change labels,
  milestones or dependencies unless the owner asks.
- Deferred refinements (#107–#111, SW §36.9) are not MVP work unless the owner promotes one.

## Configuration, calibration and CAD protection

- Option C+ precedence: `temporary_override > accepted_calibration > nominal` (SW §26,
  [`tools/calibration`](tools/calibration/README.md)). Nominal CAD values are never calibrated values.
  Accepted calibration is a reviewed record; temporary overrides stay outside the repository.
- 18 operational files are protected by [`tools/validation/`](tools/validation/README.md) in mode
  `phase-minus-1`:
  - Tier 1 (10 files) is byte-protected. Do not edit it.
  - Tier 2 (8 files) may receive non-geometric software edits that an authorized assignment calls
    for, while `T2-BASE`, `T2-NAV`, `T2-URDF` and `T2-LAUNCH` pass. Do not change its protected
    geometry fields, and do not move or remove a file; measured values never go into these files.
- Do not make a geometry revision (ICP §9.5), change the policy, its mode (procedure GOV-A, ICP §9.4)
  or the CAD tag, or regenerate CAD artifacts, without explicit owner authorization. Before any PR, run:

  ```bash
  tools/onshape/.venv/bin/python tools/validation/cad_baseline_guard.py --base-ref origin/main
  ```

## Physical work boundaries

- Never energize hardware, flash firmware, drive motors, deploy to the Jetson or Pi, or run a
  commissioning step unless the owner authorizes that specific activity, separately from any
  implementation assignment. Commissioning follows the approved Integration and Commissioning Plan
  (campaigns, ladder ICP §12.2, hold points ICP §7.5) and the prerequisites of HW §19.4 (DD-01).
  Approval of the ICP qualifies no hardware and authorizes no activity by itself.
- Software stopping is not motor-power isolation; there is no motor-power feedback; the master switch
  is not a qualified emergency stop. Follow the
  [Motor power isolation rule](firmware/README.md#motor-power-isolation-rule).
- No operational mode is authorized without an owner-accepted physical qualification record
  (SW §23.9). Historical bench results never count as V2 qualification.
- E1–E4 results (offline, mocked, Gazebo, replay) cannot establish physical behaviour (SW §31.2).

## Repository and deployment integrity

- Six deployment profiles are target deliverables ([`tools/deployment`](tools/deployment/README.md));
  none is qualified. Change manifests, package boundaries or CI only within an issue that calls for it.
- Never commit credentials, tokens, passphrases or private keys. The residential map, site network
  configuration and local paths are accepted in this repository (owner decision OQ-04).
- Do not rewrite history or force-push. Do not delete untracked owner files.

## Development environment

- ROS 2 Humble runs in the `billiebot-dev` container ([`docker/Dockerfile`](docker/Dockerfile)); the
  development host is an arm64 Mac. Setup: [`docs/md/INSTALLATION_AND_SETUP.md`](docs/md/INSTALLATION_AND_SETUP.md)
  (describes the existing, pre-V2 software).
- For large ROS byte payloads in rclpy, assign `array.array('B', …)` to `msg.data`, not `bytes`.
