# BillieBot Motor Nano Firmware — RevB

RevB is the BillieBot motor controller firmware for the Arduino Nano V3 (ATmega328P):
a ROSArduinoBridge derivative that takes single-letter serial commands from the ROS 2
host over USB and drives two JGA25-371 quadrature encoder-motors through an L298N
module in sign-magnitude mode (two PWM channels per motor, one per direction).

> **⚠ RevB is the only Motor Nano firmware compatible with the Motor Interconnect PCB
> RevA.** RevA firmware is **not** a fallback. On PCB RevA it drives the right encoder's A
> line (D6) as a PWM output, pulls up L298N IN1 (D3), crosses the motor channels and runs
> its PID without valid feedback. **Never reflash RevA onto a Motor Nano on PCB RevA.** If
> RevB misbehaves, power down and investigate. See [`firmware/README.md`](../../README.md)
> for the compatibility matrix, the evidence and the physical checks still required before
> motor operation.

RevB keeps RevA's serial protocol, PID and watchdog. It differs from RevA in two ways:

- **Pin assignment.** It matches the Motor Interconnect PCB RevA. RevA put the left
  encoder on D2/D3 and the right on A4/A5, and split the four motor channels across
  Timer0 (D5/D6) and Timer1 (D9/D10) at two PWM frequencies. RevB puts each encoder on the
  header on its own side of the Nano, puts IN1–IN4 on D3/D9/D10/D11, and runs all four
  motor channels at a uniform 490 Hz.
- **Left encoder sign.** The left encoder count is negated (`left_enc_pos -= …`,
  `3292ff0`). It was set so that a forward-turning left wheel counts up **with the previous
  (legend-wired) J4 harness**; with the corrected harness this is unverified.

**Verification status.** As designed, the RevB pin map agrees with the PCB RevA KiCad
netlist and with the silkscreen at the Nano sockets; RevB is the applicable firmware family
for PCB RevA. The **J4 output silkscreen legend is erroneous**: the V2 J4 harness was first
wired from it and has since been rewired by the owner to match the copper (see
[`firmware/README.md`](../../README.md#j4-output-legend-and-harness-correction)). Commit
`3292ff0` (2026-11-25) corrected the motor/encoder mapping after bench observations of the
pre-fix build, made with the **previous** J4 wiring. **No post-correction physical test is
recorded**, and RevB's direction behaviour has **not been requalified with the corrected
harness**. Motor direction, encoder sign, harness continuity and the installed firmware are
still to be verified on the robot.

## Pin assignment

Verified against `motor_driver.h` / `encoder_driver.h` and the PCB RevA netlist (as
designed; not physically verified).

| Signal | Nano pin | Port bit | PCB RevA path | Notes |
|---|---|---|---|---|
| IN1 — left channel, firmware name `LEFT_MOTOR_FORWARD` | D3 | — | J8.10 → J3.1 → L298N IN1 (channel A, ENA) | Timer2 (OC2B), 490 Hz |
| IN2 — left channel, firmware name `LEFT_MOTOR_BACKWARD` | D9 | — | J8.4 → J3.2 → L298N IN2 (channel A, ENA) | Timer1 (OC1A), 490 Hz |
| IN3 — right channel, firmware name `RIGHT_MOTOR_BACKWARD` | D10 | — | J8.3 → J3.3 → L298N IN3 (channel B, ENB) | Timer1 (OC1B), 490 Hz |
| IN4 — right channel, firmware name `RIGHT_MOTOR_FORWARD` | D11 | — | J8.2 → J3.4 → L298N IN4 (channel B, ENB) | Timer2 (OC2A), 490 Hz |
| Right encoder A | D6 | PD6 | J8.7 → J2.3 | `PCINT2_vect` |
| Right encoder B | D7 | PD7 | J8.6 → J2.4 | `PCINT2_vect` |
| Left encoder A | A4 | PC4 | J7.8 → J1.3 | `PCINT1_vect`; count negated |
| Left encoder B | A5 | PC5 | J7.9 → J1.4 | `PCINT1_vect`; count negated |

The **left** encoder-motor is the L298N's channel A (OUT1/OUT2 → J4.4/J4.2 → J1 LEFT MOTOR).
The **right** is channel B (OUT3/OUT4 → J4.1/J4.3 → J2 RIGHT MOTOR). Note that A4/A5 keep
the pins they had in RevA but now serve the **left** encoder: the two encoders swapped
ports, left moving PORTD → PORTC and right PORTC → PORTD.

Pin defines live in `ROSArduinoBridge/motor_driver.h` and `ROSArduinoBridge/encoder_driver.h`.

## Why these four PWM pins

D3/D9/D10/D11 is the only ascending four-pin set that gives every motor channel the same
frequency while leaving Timer0 alone:

- **Uniform 490 Hz.** D9/D10 are Timer1 and D3/D11 are Timer2; under the Arduino core
  both timers run 8-bit phase-correct PWM with a /64 prescaler, so 16 MHz / (64 × 510) ≈
  490 Hz on all four. D5/D6 would have been Timer0 fast PWM at ~980 Hz.
- **One Timer1 channel + one Timer2 channel per motor.** Forward matches reverse *and*
  left matches right. This matters because `Kp/Kd/Ki/Ko` in `diff_controller.h` are
  globals shared by both wheels — any per-wheel PWM asymmetry would be tracked unequally
  by a single gain set, and low-duty creep speed is exactly where that shows up.
- **Timer0 untouched.** `millis()`, `micros()`, and `delay()` keep their timebase, which
  the PID loop interval and the auto-stop watchdog both depend on.

## Encoder constraints — what is and isn't safe to move

Encoders are read with **pin-change interrupts**, not external interrupts; the firmware
never calls `attachInterrupt()`. Two constraints follow from how the ISRs decode, and
breaking either one silently produces garbage counts:

1. **Each encoder's A and B must be an adjacent bit pair inside one port, A on the lower
   bit.** The ISRs gather both channels in a single masked read —
   `(PINC & (3 << 4)) >> 4` for the left, `(PIND & (3 << 6)) >> 6` for the right — and
   feed the 2-bit result into the `ENC_STATES` quadrature lookup. Scattered pins cannot
   work without restructuring the decode.
2. **The two encoders must live in different ports.** There is one ISR per pin-change
   bank: `PCINT1_vect` covers PORTC and `PCINT2_vect` covers PORTD. Two encoders in one
   bank would land in the same ISR with no way to tell them apart. Do not merge, add, or
   remove ISRs.

Within those rules the only remaining PORTC pair is A0–A3 and the only remaining PORTD
pair is D4/D5 (D0/D1 are the USB serial pins). `PCMSK` bit numbering coincides with port
bit numbering in all three banks, which is why `PCMSK2 |= (1 << PD6)` is correct — these
are not to be "corrected" to `PCINT22`-style names. Internal pull-ups stay enabled on
all four encoder pins in `setup()`. The encoders are assumed to be open-collector and to
depend on them; the actual encoder output type has not been verified (Rev2 F-47).

## Vestigial enable pins (D12/D13)

`motor_driver.h` still defines `RIGHT_MOTOR_ENABLE 12` and `LEFT_MOTOR_ENABLE 13`, and
`initMotorController()` writes both HIGH. **Neither does anything in this build.** The
function never calls `pinMode(..., OUTPUT)` first, so writing HIGH to an input pin only
enables the internal pull-up — no drive strength reaches the L298N. It doesn't matter,
because this build assumes the L298N module's **ENA and ENB jumpers are installed**,
holding both channels permanently enabled. D12 and D13 are therefore free for other use.
This is deliberately left as-is rather than "fixed": making the enables real would mean
either removing the jumpers or fighting them.

## Caveat: `servoPins {3, 4}`

`USE_SERVOS` is undefined and must stay that way. If it is ever enabled, note that
`servos.h` declares `byte servoPins[N_SERVOS] = { 3, 4 }` — **pin 3 is now IN1**, the
left motor's forward channel. Attaching a `Servo` object to D3 takes over Timer2 and
would break motor PWM. Change `servoPins` before enabling servos; nothing about it has
been changed here.

## Bench bringup

Physical verification of RevB on PCB RevA is still outstanding. Complete the checks in
[`firmware/README.md`](../../README.md#physical-verification-still-required-before-motor-operation)
first: board and firmware identity, Nano seating, harness order, L298N jumpers and
power-up states. Motor operation is a separately authorized physical activity. Follow the
[Motor power isolation rule](../../README.md#motor-power-isolation-rule):

- keep motor power isolated while flashing, resetting and USB-enumerating;
- apply it only after verified RevB is running and the hardware configuration is recorded;
- connect or disconnect J5/J6 only with the circuit de-energized and its safe state
  established; they are not switches or emergency stops. With the as-built hardware, motor
  power cannot be applied after RevB starts without an independent isolation method, which
  is not yet established (hardware design document §19.4, DD-01).

The pin-map match with the PCB is not physical qualification.

The steps below outline a **future, separately authorized** test. They do not authorize
running the motors now, and they do not supersede the electrical safety prerequisites in
the hardware design document (§19.4). The test verifies wheel identity, physical direction
and encoder sign **before** `m` is ever sent. Open a serial terminal at
57600 baud with a carriage-return line ending. As an additional precaution (not a
substitute for the isolation rule), put the robot on blocks with the wheels off the
ground. Then:

1. `r` — reset both encoder counts to zero (also resets the PID state).
2. `o 100 100` — drive both motors at raw PWM 100. `o` sets `moving = 0`, which bypasses
   the PID entirely, so an inverted encoder cannot run away here. The 500 ms
   `AUTO_STOP_INTERVAL` means you must re-send `o` to keep the wheels turning.
3. `e` — read the counts (left first, then right). Record, for each wheel, which wheel
   moved, its physical direction of rotation and the sign of its count change.

Proceed to `m` only once each wheel is shown to turn in the intended physical direction
for the command sign and to count with the matching sign (negative feedback). The firmware
names (`LEFT_MOTOR_FORWARD`, …) are symbolic and do not establish physical direction. The firmware PID
closes on raw encoder counts and requires `sign(PWM output) == sign(encoder delta)`; run
`m` against an inverted encoder and the loop is in positive feedback — the error grows
with every correction and the motor pins at `MAX_PWM` almost immediately.

If a wheel turns the wrong way, or turns forward but counts down, **stop and record it as a
nonconformance. Do not rewire ad hoc, and do not reflash RevA.** The J4 harness must follow
the KiCad copper (J4.1 OUT3, J4.2 OUT2, J4.3 OUT4, J4.4 OUT1), never the J4 silkscreen legend.
The PCB nets fix which motor pin RevB drives high (forward: IN1 → `OUT1` → J1.6 for the left
motor; IN4 → `OUT4` → J2.1 for the right), but **no direction convention is established for
the corrected harness**: the `3292ff0` constants and the left-encoder negation were set
against the previous, legend-wired J4 harness. If nothing else changed, the correction is
expected to reverse both wheels for a given command, which this check would show as a wheel
turning backward on `o 100 100`. Do not reverse encoder signs or direction constants merely
because the J4 wiring was corrected: determine them from this test. Rev2 proposed (AD-04)
that polarity is owned by firmware constants rather than harness rewiring. Any firmware
change is a separately authorized change.

The ROS-layer signs in `billiebot_ws/src/billiebot_base/config/base_driver.yaml`
(`left_motor_sign`, `right_motor_sign`, `left_encoder_sign`, `right_encoder_sign`) correct
odometry and command direction *as ROS sees them*. They cannot fix this, because the PID
loop closes inside the Nano on counts ROS never touches.

## Serial command reference

Commands are single letters terminated by a carriage return, at **57600 baud**. Full
list in `ROSArduinoBridge/commands.h`; the ones that matter here:

| Command | Effect |
|---|---|
| `e` | Print current encoder counts: left, then right |
| `r` | Reset both encoder counts to 0 and reset the PID |
| `o <pwm_l> <pwm_r>` | Raw PWM, −255…255. Bypasses the PID (`moving = 0`) |
| `m <cpl_l> <cpl_r>` | Closed-loop speed in counts per PID frame (`PID_RATE` 30 Hz; the integer `PID_INTERVAL` = 1000 / 30 = 33 ms, so the effective frame rate is ≈ 30.3 Hz) |
| `u <Kp>:<Kd>:<Ki>:<Ko>` | Update PID gains (note the order: P, D, I, O) |

Motors auto-stop **500 ms** after the last motor command — BillieBot's watchdog value,
lowered from the upstream 2000 ms so the base halts promptly if the serial heartbeat
from the host drops. Keep sending commands to keep moving.

## Free pins after RevB

D2, D4, D5, D8, D12, D13, A0–A3, A6, A7. None of these is routed on PCB RevA, so using
any of them needs a board change. In particular **A0 is not connected to the battery
divider** on the Motor Nano; the divider is on the Sensor Nano.

**A4/A5 are now committed to the left encoder, so the Nano's hardware I2C is spent.**
Any I2C peripheral (an IMU, for instance) needs either a software I2C implementation on
free pins or a different board — see the encoder constraints above before assuming the
encoder can simply be moved off A4/A5.

---

The original upstream ROSArduinoBridge documentation is preserved in
`firmware/motor_nano/RevA/README.md`. It is not repeated here: its pin tables describe
the upstream wiring, not RevB, and the RevA firmware it accompanies must not be flashed
onto PCB RevA.
