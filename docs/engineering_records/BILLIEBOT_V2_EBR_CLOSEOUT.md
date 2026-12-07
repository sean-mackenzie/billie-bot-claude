# BillieBot V2 — Engineering Baseline Refresh (EBR) closeout record

| Field | Value |
|---|---|
| Status | **Accepted by the owner on 2026-12-06** (EBR Prompt 5B), following independent review of PR #113: the Prompt 5 documentation cleanup and both Revision 2.1 administrative amendments. The remaining mechanical closeout actions authorized by Prompt 5B are listed in §10 |
| Date | 2026-12-06 |
| Accepted pre-Prompt-5 baseline | `main` at `30073c499be9de9e97968353f82c0afc49ae8648` (merge of PR #62) |
| Next engineering phase | **#63 — V2 Integration and Commissioning Plan** |

## 1. EBR purpose

The Engineering Baseline Refresh replaced an accumulated V1-era design, plan and issue set with one
approved V2 engineering baseline: an approved hardware design, an approved system and software
design, a protected CAD-to-ROS geometry baseline and a single engineering backlog in GitHub Issues.
It established what BillieBot V2 must be and what remains to be done. It did not implement, verify,
qualify, deploy or commission V2.

## 2. Completed assignments

| Assignment | Status |
|---|---|
| EBR-00 baseline audit; Prompts 1 and 1B (repository corrective actions, PRs #59, #60) | Completed and accepted |
| Prompts 2, 2B, 2C (Hardware and Electrical Design, PR #61) | Completed and accepted |
| Prompts 3, 3B, 3C (System and Software Design and hardware errata, PR #62) | Completed and accepted |
| Prompts 4 and 4B (GitHub Issues backlog refresh and review corrections) | Completed and accepted |
| Prompt 5 (documentation cleanup and closeout preparation, PR #113) | Completed; accepted by the owner (Prompt 5B, 2026-12-06) |
| Prompt 5B (formal acceptance, merge and closeout) | Authorized; closeout actions in §10 |

## 3. Accepted substantive engineering baseline

| Item | Identity |
|---|---|
| [Hardware and Electrical Design](../design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md) | Revision 2 — Approved (Revision 1 approved 2026-12-05, PR #61; Revision 2 errata approved 2026-12-06, PR #62) |
| [System and Software Design](../design/BILLIEBOT_V2_SYSTEM_SOFTWARE_DESIGN.md) | Revision 2 — Approved (2026-12-06, PR #62) |
| Administrative amendments | **Revision 2.1 — Accepted administrative amendment to approved Revision 2 engineering baseline**, both documents (prepared in Prompt 5; accepted 2026-12-06, Prompt 5B, PR #113): references to removed or relocated documents, the SW §35 freeze and §35.4 historical notice, document-control metadata. No substantive change |
| CAD-to-ROS baseline | PR #58 (`96348de`) |

## 4. Engineering authority hierarchy

| Engineering source | Governing purpose |
|---|---|
| Approved V2 Hardware and Electrical Design | Physical and electrical design baseline |
| Approved V2 System and Software Design | Target requirements, architecture, interfaces and verification criteria |
| Accepted CAD baseline and engineering assets | Nominal geometry and detailed physical design artifacts |
| GitHub Issues | Current remaining work, dependencies, implementation status and verification evidence |
| Future Integration and Commissioning Plan (#63) | Authorized execution sequence, procedures and commissioning gates |
| Source code and firmware | Actual implemented behavior |
| Test and qualification records | Demonstrated performance and qualification evidence |
| Historical bench records ([`docs/historical_bench_testing/`](../historical_bench_testing/README.md)) | Configuration-limited historical engineering evidence |
| External legacy archive | Superseded historical documentation |

A design requirement is not evidence that it has been implemented or verified.

## 5. Engineering backlog (point-in-time record)

GitHub Issues is the sole authoritative active implementation and verification backlog
([issues](https://github.com/sean-mackenzie/billie-bot-claude/issues); milestone *V2 MVP*). The
figures below record the accepted Prompt 4B state; they are not maintained and do not track status.

| Engineering input | Coverage at Prompt 4B |
|---|---:|
| V2 requirements; software verification objectives | 228/228; 228/228 |
| Prescribed requirement–environment pairs | 374/374 |
| Open implementation gaps with unique primary issue ownership | 114/114 (IG-070, IG-071 closed by owner decision) |
| Hardware verification obligations; software characterization obligations | 29/29; 17/17 |
| Hardware–software findings; deferred refinements | 24/24; 9/9 |
| Matrix-prescribed physical verification owners | 43/43 (plus SVO-NAV-013 physical confirmation, SW §32.6) |

Issues: 83 total, 62 open, 21 closed; 55 required V2 MVP issues, 5 deferred refinements (#107–#111),
2 EBR closeout issues (#56, #112). SW §35 is frozen as the historical gap register at baseline
approval; it is not synchronized with the issues.

## 6. CAD baseline

| Item | Value |
|---|---|
| Protected tag | `billiebot-cad-ros-baseline-v1.0.0` (annotated, tag object `8b01361975231bbe02eddc7615b4ec06aefdc3ca`) |
| Commit | `96348de285a8f4d65502acbede5bbe376d88e2a6` |
| Policy | [`tools/validation/cad_baseline_policy.yaml`](../../tools/validation/cad_baseline_policy.yaml), enforced mode `ebr-strict` |
| Protected files | 18 (10 Tier 1, 8 Tier 2), byte-identical to the anchor |
| Guard | `cad_baseline_guard.py --mode ebr-strict --base-ref origin/main`: **PASS** in Prompt 5 and on the final Prompt 5B branch; CI `guard` is required on `main` |

Changing the mode (for example to `phase-minus-1`) is a separate owner decision tied to integration
planning.

## 7. Documentation dispositions

- **Removed from the active repository** (superseded V1 and pre-V2 documents): V1 system design,
  MBSE decomposition, discrepancy resolution plan, bring-up ladder analysis, verification and
  bring-up guide, Foxglove guide, measurement list, two signal catalog reviews, two sensor
  specification sheets, the geometry and sensor reference spreadsheet, and the Pre-Hardware
  Integration Plan Rev 2. Each remains in Git history; commit-pinned references, for example
  [`BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md`](https://github.com/sean-mackenzie/billie-bot-claude/blob/30073c499be9de9e97968353f82c0afc49ae8648/BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md) and [`BillieBot_System_Design.md`](https://github.com/sean-mackenzie/billie-bot-claude/blob/30073c499be9de9e97968353f82c0afc49ae8648/docs/md/BillieBot_System_Design.md),
  resolve them at `30073c4`.
- **External archive:** before removal, each file was copied to the owner's archive
  (`BillieBot_Legacy_Documentation/` in the owner's BillieBot project directory, outside the
  repository) and verified by SHA-256 against the Git blob; the archive holds its own manifest. It is
  an owner-side preservation mechanism, not a runtime or implementation dependency. Verification:
  17 files, 1,068,303 bytes; SHA-256 of every file equal to the manifest and to the Git blob at
  `30073c4`, checked in Prompt 5 before removal and again in Prompt 5B before acceptance.
- **Historical bench evidence** retained in [`docs/historical_bench_testing/`](../historical_bench_testing/README.md):
  the sensor and IMU/battery bench plans and the sensor bench results (moved unchanged), and a
  verbatim excerpt of the 2026-08-25 motor drive observations, with provenance and binding
  limitations.
- **Retained current documents:** the two designs and figures; the CAD-to-ROS pipeline description
  and its generated validation and change reports (`docs/md/`); the installation and setup guide
  (supporting, labelled as describing pre-V2 software); hardware, PCB, firmware, tool and package
  READMEs.
- **Reference reconciliation:** references from retained documents to removed documents became
  commit-pinned historical references; bench-record references were redirected. Code comments,
  generated reports, protected files and test fixtures that name removed documents were left
  unchanged (historical attribution; changing them is outside a documentation assignment). No tool,
  script or CI job reads a removed document.
- **Gap register:** SW §35 carries a frozen-register notice; §35.4 is marked historical.
- **Accepted nonblocking exceptions.** (N1) Residual historical references in code comments, a
  protected configuration comment, generated CAD reports, pipeline output text and test fixtures are
  left unchanged as historical attribution. (N2) `docs/md/INSTALLATION_AND_SETUP.md` continues to
  describe the pre-V2 software and is retained as labelled supporting documentation; it is updated
  alongside future implementation.

## 8. Engineering limitations

- The approved V2 design is not completed implementation. Hardware characterization, verification
  and physical qualification remain outstanding.
- Historical bench results do not establish V2 qualification.
- No hardware deployment or physical commissioning occurred as part of the EBR closeout.
- All approved physical prerequisites (HW §19.4, DD-01) and outstanding engineering obligations
  remain binding.

## 9. Outstanding work and next phase

Outstanding work is tracked in [GitHub Issues](https://github.com/sean-mackenzie/billie-bot-claude/issues).
The next engineering assignment is the V2 Integration and Commissioning Plan (#63).

## 10. Acceptance status and closeout actions

The owner accepted the Prompt 5 documentation changes and both Revision 2.1 administrative
amendments on 2026-12-06 (EBR Prompt 5B). This acceptance concerns the engineering design and
documentation baseline only; it is not acceptance of implementation, verification, physical
qualification or operational readiness.

Prompt 5B authorizes, after its integrity checks, the following mechanical closeout actions. Their
results (merge commit, issue closures, tag identity) are recorded in PR #113, the issue disposition
comments and the tag annotation, not in this file:

1. merge PR #113 into `main` with a merge commit;
2. add administrative references to #63, #44 and #69;
3. close #56 and #112 as completed with their evidence, and close the *V2 EBR Closeout* milestone;
4. create and publish the annotated tag `billiebot-v2-ebr-baseline-v1.0.0` on the PR #113 merge
   commit. The tag identifies repository content; it does not capture GitHub Issues metadata.
