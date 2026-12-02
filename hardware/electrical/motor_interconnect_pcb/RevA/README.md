# Motor Interconnect PCB — RevA

A 2-layer, 95 × 65 mm interconnect board between the **Motor Nano** (Arduino Nano V3,
socketed in J7/J8), the **L298N** motor-driver module (J3 control, J4 outputs, J6
power), the two JGA25-371 encoder motors (J1 left, J2 right) and the 12 V bus (J5).
Its only active circuitry is the F1 0.5 A PTC on the Nano-supplied `+5V_LOGIC` rail,
plus decoupling capacitors.

**Firmware:** this board requires Motor Nano firmware **RevB** (`firmware/motor_nano/RevB`).
Motor Nano RevA firmware is **unsafe** on this board. For the compatibility matrix, the
as-designed pin map and the physical checks outstanding, see
[`firmware/README.md`](../../../../firmware/README.md).

## Contents

| Path | What it is | Rule |
|---|---|---|
| `kicad/` | Editable KiCad 10 source: project, schematic, PCB, project footprint library `BillieBot.pretty` (2 custom footprints) and `fp-lib-table` (`${KIPRJMOD}`-relative) | The **only source of truth** for the electrical design |
| `manufacturing/sent-to-JLCPCB_Gerbers_RevA.zip` | The archive actually submitted for fabrication (created 2026-08-25 13:34) | **Frozen.** Never regenerate, replace or edit |
| `manufacturing/*.g*`, `*.drl`, `*-job.gbrjob` | The nine fabrication files, extracted from that archive | Frozen; byte-identical to the archive members |
| `SHA256SUMS` | Checksums of every file above | Verify with `shasum -a 256 -c SHA256SUMS` from this directory |

The archive also contains macOS `__MACOSX/._*` resource-fork entries. They are part of the
original package and are kept as-is.

**Tool version:** KiCad **10.0.5** (Gerber/drill headers and job file). The schematic
format is 20260306 and the PCB format is 20260206.

**Fabrication provenance** (from the owner's local fabrication note):
- JLCPCB, quantity 5;
- 2 layers, 1.6 mm FR-4 (TG135), 1 oz outer copper;
- HASL (leaded), green mask with white silkscreen;
- tented vias, flying-probe electrical test.

No paste layer was produced (no stencil). The five SMD 1206 capacitors are hand-soldered.

## Validation (2026-12-01, `kicad-cli 10.0.5`, run on scratch copies)

| Check | Result |
|---|---|
| Project opens / files parse | Yes: schematic, PCB, netlist export, ERC, DRC and plotting all succeed |
| Libraries | Schematic symbols are embedded (no `sym-lib-table` needed). Custom footprints are present in `BillieBot.pretty`. Standard footprints come from the KiCad 10 stock libraries and are also embedded in the `.kicad_pcb`. No absolute paths |
| ERC | **0 errors, 0 warnings** (project ignores 4 checks: single-instance global label, 4-way junction, SPICE model, footprint filter) |
| DRC | **0 errors**; 20 `silk_edge_clearance` warnings, all on J1–J6 connector-outline silkscreen at the board edge (horizontal connectors overhang the edge); **0 unconnected items**; **0 schematic-parity issues** (PCB connectivity = schematic). Identical to the EBR-00 result |
| Archive vs. extracted files | All 9 fabrication files byte-identical to the archive members |
| Regeneration vs. archive | Gerbers (`--board-plot-params`) and Excellon drill (separate PTH/NPTH, mm, decimal) regenerated from `kicad/`. After removing creation-date and generator comments, **F.Cu, B.Cu, F.Mask, B.Mask, Edge.Cuts, PTH, NPTH and the job file match exactly** |
| F.Silkscreen | Not textually identical. Both files hold the **same 3,339 drawing primitives with identical apertures and polarity**. The only difference is *emission order*: the 332 lines that draw "REQUIRES FIRMWARE: REV B" are written at a different position, but still before the single clear-polarity block. Dark-polarity primitives commute, so the plotted artwork is identical. Probable cause: in-session object ordering at plot time versus file-load ordering. No connector, pin, polarity, test-point or orientation marking differs |
| Layer completeness | Top/bottom copper, top/bottom mask, top silkscreen, outline, PTH and NPTH drill are present. The board has no back-silkscreen content and no paste requirement |

**Not established by these files:** which physical board is installed on the robot, how
it was assembled, harness continuity, and any operation under power. The KiCad project is
the *as-designed* record. The archive is the *as-sent-for-fabrication* record. Neither is
evidence of the as-built or physically verified state.

## Known gaps

- **Optional 3D models absent.** Three Molex Micro-Fit STEP models are referenced as
  `${KIPRJMOD}/3dmodels/Molex/*.stp`. They are deliberately not imported, so the 3D
  viewer omits those connectors. Electrical design and fabrication output are unaffected.
- **Harness/cable drawings (J1–J6 to motors, L298N and 12 V bus) are not in the
  repository.** The owner treats them as reference only.
- **Not imported (repository policy):** the BOM and purchase-order PDFs, the design-chat
  paper trail, the fabricator's production files and order images, and the per-user
  `.kicad_prl`.
- Opening the project in KiCad creates local files (`*.kicad_prl`, backups). Plotting with
  the stored settings writes to `kicad/Fabrication/`. Both are git-ignored. Never commit
  regenerated Gerbers over `manufacturing/`.
- Any design change must be a new revision directory (`RevB/`, …). A fabricated
  revision is never edited.
