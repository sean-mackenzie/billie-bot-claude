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
| Motor Nano **RevB** (HEAD, incl. `3292ff0`) | **Compatible as designed** (pin map agrees with the KiCad netlist and the PCB silkscreen). **Not yet physically verified** after the `3292ff0` correction | Not compatible | **Do not flash** |
| Motor Nano **RevA** | **DO NOT USE: hazardous** | Historical target (no current hardware) | **Do not flash** |
| Sensor Nano | **Do not flash** | n/a | Compatible (bench evidence only) |

"Compatible as designed" means that the firmware pin definitions, the PCB RevA schematic
netlist and the PCB silkscreen agree. It does **not** mean the installed robot is
qualified. The physical checks below are still outstanding.

## Motor Nano pin map: RevB firmware on PCB RevA (as designed)

Sources: `motor_nano/RevB/ROSArduinoBridge/motor_driver.h` and `encoder_driver.h` (HEAD);
the netlist re-exported with `kicad-cli 10.0.5` from
`hardware/electrical/motor_interconnect_pcb/RevA/kicad/` (once that directory is in the
repository; until then, the KiCad project the owner holds outside Git); and the PCB front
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

As-designed polarity, assuming L298N channel A = IN1/IN2 → OUT1/OUT2 and channel B =
IN3/IN4 → OUT3/OUT4 (standard L298N module; **the installed module is undocumented**):

- Left forward drives `OUT1` high: J1.6 (+), J1.1 (−).
- Right forward drives `OUT4` high: J2.1 (+), J2.6 (−).

The opposite connector polarity and the negated left encoder are consistent with mirrored
left/right motor mounting. That is an inference from the design, not a measurement.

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
   - J4.4/J4.2 → OUT1/OUT2 and J4.1/J4.3 → OUT3/OUT4;
   - J6.1 → L298N +5V, J6.2 → GND, J6.3 → +12V;
   - J1/J2 motor leads, encoder A/B, VCC and GND.
5. **L298N configuration:** ENA/ENB jumpers installed (RevB assumes it). The on-module
   5 V regulator-enable jumper state is also unrecorded. If it is installed, the module's
   regulator back-feeds `+5V_LOGIC` and the Nano 5 V rail (EBR-00 CD-024). Establish the
   intended state from the design record before power-up. Also unrecorded: whether the
   module has input pull-downs.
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
8. **Direction and count sign:** follow the bench procedure in `motor_nano/RevB/README.md`.
   This is a separately authorized motor test, performed under the
   [Motor power isolation rule](#motor-power-isolation-rule). With the wheels suspended as
   an additional precaution, and with low raw PWM (`o`), each wheel must turn forward and
   count up before `m` is ever used.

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

The hardware and electrical findings above feed the forthcoming V2 hardware/electrical design
document. Until that document is approved, this file is the firmware-to-board
compatibility record.
