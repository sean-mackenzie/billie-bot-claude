# BillieBot firmware — compatibility and safety

> **⚠ DO NOT flash `motor_nano/RevA` onto a Motor Nano fitted to the Motor Interconnect
> PCB RevA.** RevA firmware is **not** a fallback for that board. It drives a right-encoder
> signal line as a PWM output, puts a pull-up on L298N `IN1`, crosses the two motor
> channels and runs its PID on the wrong (or no) encoder feedback. See
> [Why RevA is unsafe on PCB RevA](#why-reva-firmware-is-unsafe-on-pcb-reva).

This directory holds the source of the two Arduino Nano V3 (ATmega328P) firmwares used on
BillieBot V2. The board revision and the firmware revision are named independently:
**PCB "RevA" requires firmware "RevB".**

| Directory | Runs on | Status |
|---|---|---|
| `motor_nano/RevB/ROSArduinoBridge/` | Motor Nano on Motor Interconnect PCB RevA | **Active.** Pin map matches the PCB RevA design (see below) |
| `motor_nano/RevA/ROSArduinoBridge/` | Pre-PCB hand-wired Motor Nano (historical V1-era wiring) | **Historical only.** Incompatible with PCB RevA |
| `sensor_nano/sensor_nano.ino` | Sensor Nano (hand-built board: BNO055/BMP280 on A4/A5, battery divider on A0) | Active. Different protocol (115200 baud); never flash onto the Motor Nano, and never flash a Motor Nano sketch onto the Sensor Nano |

## Compatibility matrix

| Firmware | Motor Interconnect PCB RevA | Pre-PCB hand wiring (RevA-era) | Sensor Nano board |
|---|---|---|---|
| Motor Nano **RevB** (HEAD, incl. `3292ff0`) | **Compatible as designed** (MCU pin map agrees with the KiCad netlist; RevB is the applicable firmware family). **Not yet physically verified** after the `3292ff0` correction, and its motor direction behaviour is **not requalified** with the corrected J4 harness ([J4 output legend](#j4-output-legend-and-harness-correction)) | Not compatible | **Do not flash** |
| Motor Nano **RevA** | **DO NOT USE: hazardous** | Historical target (no current hardware) | **Do not flash** |
| Sensor Nano | **Do not flash** | n/a | Compatible (bench evidence only) |

"Compatible as designed" means that the firmware pin definitions agree with the PCB RevA
schematic netlist (the copper connectivity), and with the silkscreen at the Nano sockets
J7/J8. One silkscreen legend is wrong: the **J4 output legend** next to the L298N output
connector does not match the copper (see
[J4 output legend and harness correction](#j4-output-legend-and-harness-correction)). The rest
of the silkscreen is not implicated. "Compatible as designed" does **not** mean the installed
robot is qualified. The physical checks below are still outstanding.

## Motor Nano pin map: RevB firmware on PCB RevA (as designed)

Sources: `motor_nano/RevB/ROSArduinoBridge/motor_driver.h` and `encoder_driver.h` (HEAD);
the netlist re-exported with `kicad-cli 10.0.5` from
`hardware/electrical/motor_interconnect_pcb/RevA/kicad/` (KiCad source in the repository); and the PCB front
silkscreen. The silkscreen labels every J7/J8 socket position with its Nano pin name, and
"MOTOR NANO / USB ^ JETSON" marks socket pin 1 as the USB end. That confirms the header
orientation assumed below. The board also carries "REQUIRES FIRMWARE: REV B".

| Net | Nano pin | PCB socket | PCB connector / test point | RevB firmware role |
|---|---|---|---|---|
| `IN1` | D3 (Timer2 OC2B, 490 Hz) | J8.10 | J3.1 → L298N IN1; TP8 | `LEFT_MOTOR_FORWARD` |
| `IN2` | D9 (Timer1 OC1A, 490 Hz) | J8.4 | J3.2 → L298N IN2; TP9 | `LEFT_MOTOR_BACKWARD` |
| `IN3` | D10 (Timer1 OC1B, 490 Hz) | J8.3 | J3.3 → L298N IN3; TP10 | `RIGHT_MOTOR_BACKWARD` |
| `IN4` | D11 (Timer2 OC2A, 490 Hz) | J8.2 | J3.4 → L298N IN4; TP11 | `RIGHT_MOTOR_FORWARD` |
| `OUT1` / `OUT2` (L298N channel A) | — | — | J4.4 / J4.2 → **J1 LEFT MOTOR** pins 6 / 1 | Left motor |
| `OUT3` / `OUT4` (L298N channel B) | — | — | J4.1 / J4.3 → **J2 RIGHT MOTOR** pins 6 / 1 | Right motor |
| `ENC_L_A` / `ENC_L_B` | A4 / A5 (PC4 / PC5, `PCINT1_vect`) | J7.8 / J7.9 | J1.3 / J1.4; TP4 / TP5 | Left encoder; **count negated in firmware** |
| `ENC_R_A` / `ENC_R_B` | D6 / D7 (PD6 / PD7, `PCINT2_vect`) | J8.7 / J8.6 | J2.3 / J2.4; TP6 / TP7 | Right encoder |
| `NANO_5V_RAW` → F1 (RXEF050 PTC) → `+5V_LOGIC` | Nano 5V | J7.12 | J6.1 (L298N +5V), J1.5 / J2.5 (encoder VCC), TP2 | — |
| `+12V` | — | — | J5.1 → J6.3 (L298N +12V); C5 470 µF, C6 100 nF; TP1 | — |
| `GND` | Nano GND | J7.14, J8.12 | J5.2, J6.2, J1.2, J2.2; TP3 | — |
| Not routed | D2, D4, D5, D8, D12, D13, A0–A3, A6, A7, D0/D1, RST, AREF, 3V3, VIN | — | — | D12/D13 "enable" writes are vestigial. **A0 is unconnected**, so a Motor Nano analog read of A0 is not battery voltage |

The firmware role names (`LEFT_MOTOR_FORWARD`, `RIGHT_MOTOR_BACKWARD`, …) are **symbolic
identifiers in the source**. They fix which L298N input each pin drives, not which way a wheel
turns. With the corrected J4 harness, the physical wheel direction each produces is **not yet
verified**; "Left motor" / "Right motor" follow the PCB connector labels, and wheel identity is
also still to be confirmed physically.

### J4 output legend and harness correction

- **The J4 silkscreen output legend is erroneous** (a known artwork defect of PCB RevA). Its
  rows are inverted relative to the pads. Build and check the J4 harness from the KiCad copper
  connectivity and the connector's circuit numbers: J4.1 = `OUT3`, J4.2 = `OUT2`,
  J4.3 = `OUT4`, J4.4 = `OUT1`. Never wire J4 from the legend.
- The V2 J4 harness was first wired from the legend. **The owner has since rewired it to match
  the copper** (Molex circuit colours: brown J4.1 → OUT3, yellow J4.2 → OUT2, white J4.3 → OUT4,
  green J4.4 → OUT1). Its continuity is not yet recorded.
- **The previous motor-direction results were obtained with the earlier (legend-wired)
  harness**, which reversed each motor's output pair. RevB's direction constants and the left
  encoder negation (`3292ff0`) were set against that wiring. If nothing else changed, the
  correction reverses both motors' rotation for a given command, so RevB "forward" may now turn
  the wheels backward while the encoder signs are unchanged. That would make closed-loop `m`
  commands a positive-feedback runaway.
- No polarity convention is established for the corrected harness. The PCB nets fix which motor
  pin goes high (IN1 high → `OUT1` → J1.6; IN4 high → `OUT4` → J2.1), but which way the wheel
  then turns depends on the motor and its cable. **Motor direction and encoder feedback must be
  re-verified before any closed-loop operation** (check 8). Do not reverse encoder signs or
  direction constants merely because the J4 wires were corrected. Firmware changes, if the
  results require them, are a separately authorized step.
- The [Motor power isolation rule](#motor-power-isolation-rule) applies unchanged, and RevA
  firmware remains incompatible with PCB RevA.

See `docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md` §8.3 and §9.5 (accepted Revision 2 baseline with the Revision 2.1 administrative amendment; the
analysis was first approved in Revision 1).

## Why RevA firmware is unsafe on PCB RevA

RevA (`motor_nano/RevA/ROSArduinoBridge/motor_driver.h`, `encoder_driver.h`,
`ROSArduinoBridge.ino` `setup()`/`loop()`) defines L fwd D10 / L back D6 / R fwd D9 /
R back D5, left encoder D2/D3, right encoder A4/A5. On the PCB RevA nets that means:

| RevA behaviour | PCB RevA net on that pin | Consequence |
|---|---|---|
| `analogWrite(6, …)` as `LEFT_MOTOR_BACKWARD`. The idle auto-stop calls `setMotorSpeeds(0, 0)` on every loop pass once no command has arrived (from ~1 s after boot), and `analogWrite` makes D6 an output, driven LOW at idle and PWM-high on a left-reverse command | D6 = `ENC_R_A` (right encoder output, J2.3) | The Nano output fights the encoder's output stage: electrical contention on a sensor line. Its severity depends on the encoder output type, which is unverified |
| `setup()` makes D3 an input with the internal pull-up (left encoder B) | D3 = `IN1` | L298N IN1 is pulled weakly high (~20–50 kΩ) while IN2 (D9) is driven LOW at idle. With ENA jumpered, that can command the **left motor forward with no command sent**, depending on the undocumented module input circuitry |
| `analogWrite(9, …)` as `RIGHT_MOTOR_FORWARD` | D9 = `IN2` (channel A = **left** motor, reverse) | A right-forward command drives the left motor backward |
| `analogWrite(10, …)` as `LEFT_MOTOR_FORWARD` | D10 = `IN3` (channel B = **right** motor, reverse) | A left-forward command drives the right motor |
| `analogWrite(5, …)` as `RIGHT_MOTOR_BACKWARD` | D5 (J8.8) not routed to any L298N input | The right-reverse command reaches no motor input |
| D11 never configured (it stays a high-impedance input after reset) | D11 = `IN4` (J8.2 → J3.4) | Nothing drives IN4. The PCB has no pull-down on it, so its logic state depends on the installed module's input circuitry, which is undocumented |
| Left encoder read on D2/D3 | D2 not routed; D3 = `IN1` | The left PID loop has no wheel feedback. Under `m` its output winds up to `MAX_PWM` (255) on D10, so the **right motor runs at full PWM** |
| Right encoder read on A4/A5 | A4/A5 = **left** wheel encoder | The right PID loop actuates the left motor (via IN2) and reads the left encoder. Its feedback sign depends on the as-built encoder phasing, which is unverified, so a positive-feedback runaway cannot be excluded |

Bottom line: under RevA, `o`/`m` commands move the wrong wheel in the wrong direction. The
closed-loop `m` path can saturate a motor at full PWM. Idle may not be motionless.
**RevA is never a fallback on PCB RevA.** If RevB misbehaves, power down and investigate.
Do not reflash RevA.

## Physical verification still required before motor operation

None of the following is established by the digital records. Record each result before
the first powered rotation:

1. **Board identity:** the installed board is Motor Interconnect PCB RevA (silkscreen
   "BILLIEBOT MOTOR INTERCONNECT REV A" / "REQUIRES FIRMWARE: REV B").
2. **Installed firmware identity:** the Motor Nano has no identity command, and what is
   currently flashed is unrecorded. Confirm that RevB from a recorded commit is installed.
   Flashing is a separately authorized, recorded step.
3. **Nano seating:** the Nano sits in J7/J8 with USB toward "USB ^ JETSON", offset by no
   pin and not reversed (otherwise 5V/GND land on signal pins).
4. **Harness continuity and order:**
   - J3.1–4 → L298N IN1–IN4;
   - J4.4/J4.2 → OUT1/OUT2 and J4.1/J4.3 → OUT3/OUT4 (KiCad copper; do **not** use the J4
     silkscreen legend). The V2 harness has been rewired to this mapping by the owner;
     continuity is still to be recorded;
   - J6.1 → L298N +5V, J6.2 → GND, J6.3 → +12V;
   - J1/J2 motor leads, encoder A/B, VCC and GND.
5. **L298N configuration:** ENA/ENB jumpers installed (RevB assumes it) and the on-module
   5 V regulator-enable jumper (5V_Enable) **removed**: this is the owner-confirmed V2
   configuration; confirm it at inspection. If 5V_Enable were installed, the module's
   regulator would back-feed `+5V_LOGIC` and the Nano 5 V rail (EBR-00 CD-024). The module's
   reference schematic (Handson Technology MDU-1049) shows no input pull-downs.
6. **Power-up and reset states:** the PCB has no pull-downs on IN1–IN4 (EBR-00 CD-023).
   Whenever VMOT is present but RevB `setup()` is not running, the Nano does not drive the
   L298N inputs:
   - Nano unplugged or unpowered;
   - reset or bootloader running;
   - USB enumerating;
   - firmware being installed.
   Motor power must stay isolated in all of these conditions. See
   [Motor power isolation rule](#motor-power-isolation-rule).
7. **Encoder output type** (open-collector or push-pull) and correct pull-up behaviour.
8. **Wheel identity, direction and count sign:** a future, separately authorized motor test
   (outline in `motor_nano/RevB/README.md`). It is performed only under the
   [Motor power isolation rule](#motor-power-isolation-rule) and after the electrical safety
   prerequisites in the hardware design document (§19.4: a suitable independent motor-power
   isolation method, power-protection suitability) are established. Nothing in this file
   authorizes running the motors now. Using low raw PWM (`o`), with the wheels suspended as an
   additional precaution, the test establishes wheel identity, the physical direction produced
   by each command sign, encoder identity and the encoder feedback sign, before `m` is ever
   used. Earlier direction results were obtained with the previous (legend-wired) J4 harness
   and do not qualify the corrected harness.

## Motor power isolation rule

This rule applies to every Motor Nano firmware and every board revision. The other firmware
READMEs and `docs/md/INSTALLATION_AND_SETUP.md` refer to it.

1. **Motor power (VMOT, the 12 V feed to J5/J6 and the L298N) must be electrically isolated**
   during any unverified startup, reset, bootloader execution, USB enumeration or firmware
   installation. The Nano does not drive the L298N inputs in those states. Isolation means
   the 12 V motor supply is disconnected, not just that no command is sent.
2. **Suspending the wheels** (robot on blocks) is an *additional* precaution during an
   explicitly authorized motor test. It is **not** a substitute for electrical isolation.
3. **Motor power may be applied only after** two things are established and recorded under
   the applicable commissioning procedure:
   - the hardware configuration (checks 1–7 above);
   - the safe electrical states: verified RevB running, inputs driven LOW, auto-stop active.
4. **The RevB pin-map compatibility finding is not physical qualification.** Agreement
   between the firmware and the schematic does not show that the installed hardware is
   safe to energize.
5. **Connectors are not switches.** Connect or disconnect J5, J6 or any other motor-power
   connection only after the circuit has been de-energized (master switch open or battery
   disconnected) and its safe state established. A stationary motor does not show that its
   supply is off or carrying no current. Consider stored energy (PCB C5 470 µF and the
   module's 220 µF bulk capacitor) and alternate paths: a back-driven motor feeds the L298N
   supply through the module's flyback diodes, and `+5V_LOGIC` (J6.1, encoder supplies) stays
   live from the Motor Nano's USB power. The Micro-Fit connectors are not load-break,
   isolation-switching or emergency-stop devices. Never unplug one in response to a hazard.
6. **The master switch is not an emergency stop.** It removes all battery power, including
   the computers; it is not a qualified, independent emergency-stop mechanism. Because it
   energizes the computers and the motor branch together, the as-built robot has no way to
   apply motor power after RevB has started. A suitable independent motor-power isolation
   method must therefore be established before powered motor commissioning (hardware design
   document §19.4, DD-01).

The hardware and electrical findings above are incorporated in the approved V2 hardware and
electrical design (`docs/design/BILLIEBOT_V2_HARDWARE_ELECTRICAL_DESIGN.md`, first approved as
Revision 1; current baseline Revision 2 with the Revision 2.1 administrative amendment). That
document is the authoritative hardware description; this file remains the firmware-to-board
compatibility record and the home of the Motor power isolation rule. Approval of the design
document is not physical verification or commissioning approval: the checks above remain
outstanding.
