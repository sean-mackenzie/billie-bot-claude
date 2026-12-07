# Motor drive bench observations (2026-08-25) — historical excerpt

> **Historical evidence — not V2 qualification.** This page reproduces, without change, §5.1
> "Motor Nano drive interface — interpretation of the bench observations" of
> `BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md`, which was removed from the repository in EBR
> Prompt 5 and preserved outside it. Original:
> [`BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md` at `30073c4`](https://github.com/sean-mackenzie/billie-bot-claude/blob/30073c499be9de9e97968353f82c0afc49ae8648/BILLIEBOT_PRE_HARDWARE_INTEGRATION_PLAN_REV2.md)
> (lines 1876–1897, inside its Appendix R1, the Revision 1 audit of 2026-11-26).
>
> | Attribute | Status |
> |---|---|
> | Test date | 2026-08-25 (HW §8.3, §21 EV-04) |
> | Firmware | `d3224f0`, pre-`3292ff0` pin mapping |
> | Hardware | Motor Nano with the **previous** J4 harness, wired from the erroneous silkscreen legend (HW §9.5) |
> | Software | Raw serial commands `o`, `e`; host software identity not established |
> | Set-up | Bench, wheels turned or driven freely; not integrated robot operation |
>
> **Limitations (binding):** these observations do not qualify the corrected J4 harness, the
> installed firmware (unverified, VO-01) or any motor direction or encoder sign (VO-06). The
> ≈1970-count reading is a hint, not a measurement; the historical 2,000 counts per revolution is
> unverified for V2 (VO-07). The recommendations below were written for the superseded Phase −1
> plan and are not V2 instructions; the V2 treatment is HW §8.3, §10 and §19.4 and SW §13.
> Current work: issues #45, #52, #64 and #65.

---

### 5.1 Motor Nano drive interface — interpretation of the bench observations

**Firmware under test (pre-`3292ff0`, i.e. `d3224f0`):** `LEFT_FWD=D10, LEFT_BACK=D11, RIGHT_FWD=D3, RIGHT_BACK=D9`. Left encoder ISR `left_enc_pos += …`. `o`/`m` call `setMotorSpeeds(arg1, arg2)` = `(left, right)` (`ROSArduinoBridge.ino:218-219, 227`). `e` prints `left right` (`:199-202`).

| Stimulus | Pins driven (pre-fix) | Observed | Deduction |
|---|---|---|---|
| `o 100 0` | D10 = 100 | Right wheel **backward** | D10 drives the physical **right** motor, in the backward sense |
| `o -100 0` | D11 = 100 | Right wheel forward | D11 = right forward |
| `o 0 100` | D3 = 100 | Left wheel forward | D3 = left forward |
| `o 0 -100` | D9 = 100 | Left wheel backward | D9 = left backward |
| Left wheel turned forward by hand | — | `-1969 0` | Encoder **channel** correct (field 1 = left); **polarity inverted** |
| Right wheel turned forward by hand | — | `0 1970` | Right channel and polarity correct |

**Conclusions (verified by SA against your observations; the post-fix behaviour still needs hardware confirmation):**
- **Motor channel assignment was swapped.** The left motor is on L298N channel A (D3/D9 → IN1/IN2 → OUT1/OUT2); the right motor is on channel B (D10/D11 → IN3/IN4 → OUT3/OUT4).
- **Motor polarity:** the right motor's forward direction is IN4 (D11), not IN3. The observations can't tell "channel swap plus polarity" apart from any other D-pin→IN-pin routing. Only the *behavioural* mapping is established; the IN-pin labels in the HEAD comments are inferred.
- **HEAD `3292ff0` implements exactly the required mapping:** `motor_driver.h:6-12` → `RIGHT_FWD 11, RIGHT_BACK 10, LEFT_FWD 3, LEFT_BACK 9`, and `encoder_driver.ino:42` → `left_enc_pos -= …`. Applying the observation table to HEAD gives: arg1 → left, arg2 → right, positive = forward, forward rotation = positive counts on both wheels. **The desired interface contract is met in source.**
- **Where encoder polarity correction belongs: firmware (as done), not ROS.** The PID closes inside the Nano on raw counts (`diff_controller.h:74-75`). With the old firmware the left loop had **positive feedback**: a positive `m` drove the left motor backward from the left loop's point of view, the counts went negative, error grew, and output saturated at ±255. ROS sign parameters cannot fix that. Firmware is preferable to a harness rewire (A/B swap) because the PCB is fixed, and the correction is versioned and reviewable. **Recommended refinement:** replace the bare `-=` with named constants (`LEFT_ENC_DIR -1`, `RIGHT_ENC_DIR +1`, `LEFT/RIGHT_MOTOR_INVERT`) in one header, with a comment citing the bench test, so a future rewire is a single obvious edit.
- **ROS sign parameters (`base_driver.yaml:20-23`, all +1.0) are now a source of ambiguity.** With HEAD firmware they must all stay +1. `MEASURE_ME.md:53-63` still tells operators to flip them. Flipping a motor sign without the matching encoder sign gives command/odometry disagreement; flipping both re-defines "forward" behind the firmware's back. **Recommendation:** treat firmware as the sole owner of polarity. Keep the parameters only for odometry, reject `motor_sign != encoder_sign` at startup, and document that values ≠ +1 are diagnostics-only.
- **Host and firmware command semantics agree:** `base_bridge` sends `m {left_cpl} {right_cpl}` (`base_bridge.py:282-285`). No host change is needed for the mapping fix.
- **Hint, not measurement:** ≈1970 counts for a "manual forward rotation" matches the `MEASURE_ME` alternative of 1974.7 ticks/rev if exactly one wheel revolution was made. `encoder_ticks_per_rev: 2000.0` should be replaced by a marked-rotation measurement (stationary, BB-INT-03a).

