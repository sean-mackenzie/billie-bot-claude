# Motion envelope carried by the lease and applied by arbiter and driver (V2-SAF-016; SW §23.4,
# AN-03). Supporting type, no header. Limits are magnitudes (>= 0). The wheel-speed limit is
# independent of the body limits: when |v| + (b/2)|w| would exceed it, (v, w) are scaled together
# (curvature preserved, AN-03); the body limits are not reduced to make that unnecessary.
uint8 ENVELOPE_NONE=0       # no envelope in force: no motion is permitted
uint8 ENVELOPE_NORMAL=1
uint8 ENVELOPE_NEAR_DOG=2
uint8 ENVELOPE_MANUAL=3
uint8 ENVELOPE_ZERO=4       # proximity hold active (C13): all limits zero

uint8 envelope_id                     # [enum] ENVELOPE_*
float64 max_linear_velocity           # [m/s] body linear speed limit
float64 max_angular_velocity          # [rad/s] body angular speed limit
float64 max_wheel_speed               # [m/s] per-wheel rim speed limit
float64 max_linear_acceleration       # [m/s^2]
float64 max_angular_acceleration      # [rad/s^2]
