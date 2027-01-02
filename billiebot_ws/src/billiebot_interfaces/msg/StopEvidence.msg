# What is known about the latest loss of motion authority, item by item (SW §23.5 "Distinct states reported
# after any stop"; V2-SAF-011, -012). Supporting type, no header. No item implies another, none is motor-power
# isolation, and none measures braking or physical cessation of the robot.
bool authorization_revoked            # false: authority has not been lost since the supervisor started
builtin_interfaces/Time revoked_at    # meaningful only when authorization_revoked
string cause
# Every cause of this loss of authority, in the order recognized, also one recognized shortly after it (OD-INC5-04).
string[] cause_codes                  # FLT-* or CND-*
uint8 CLASS_UNKNOWN=0
uint8 CLASS_A_LATCHING=1
uint8 CLASS_B_CONDITION=2
uint8 CLASS_RELEASED=3                # ended by request
uint8 loss_class                      # [enum] CLASS_*; class A if any cause is class A
MissionOutcome required_outcome       # outcome the mission manager owes a mission that was active; NONE when none was

uint8 ZERO_NOT_ISSUED=0
uint8 ZERO_ISSUED=1                   # written by the driver
uint8 ZERO_EXECUTED=2                 # some zero was executed after every other command
uint8 ZERO_ACKNOWLEDGED=3             # an `OK` attributable to the zero (a parse acknowledgement)
uint8 zero_command                    # [enum] ZERO_*

uint8 NAVIGATION_CANCEL_UNKNOWN=0     # no request was made, or nothing is known
uint8 NAVIGATION_CANCEL_NOT_APPLICABLE=1
uint8 NAVIGATION_CANCEL_CONFIRMED=2
uint8 NAVIGATION_CANCEL_REQUESTED=3   # requested of the mission manager, no answer yet
uint8 NAVIGATION_CANCEL_REFUSED=4
uint8 NAVIGATION_CANCEL_NOT_CONFIRMED=5   # no answer within the confirmation time
uint8 navigation_cancellation         # [enum] NAVIGATION_CANCEL_*
uint64 cancellation_request           # [seq] identifies the request within the epoch; 0: none

uint8 CESSATION_NOT_EVALUATED=0
uint8 CESSATION_PENDING=1
uint8 CESSATION_CONFIRMED=2           # both wheels measured below the motion threshold (encoders)
uint8 CESSATION_NOT_CONFIRMED=3       # measured motion continues beyond the confirmation time
uint8 CESSATION_CONFIRMATION_UNAVAILABLE=4   # no valid encoder measurement: never reported as zero speed
uint8 measured_cessation              # [enum] CESSATION_*
float64 cessation_delay               # [s] from the revocation to the confirming measurement; NaN unless CONFIRMED
