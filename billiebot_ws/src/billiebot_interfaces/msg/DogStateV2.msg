# IF-ROS-35 /dog/state: independent dog-state dimensions (SW §11.4, §21.4). Appendix A name
# DogState; named DogStateV2 because the legacy DogState.msg (pre-V2) still has consumers.
# Producer: dog_state_estimator (Jetson). header.stamp = time of the newest evidence used.
# No dimension is derived from another's absence. No value expresses behaviour or emotion.
std_msgs/Header header

# Observation availability
SourceAvailability[] availability     # rgbd, thermal, acoustic
bool robot_stationary
bool robot_turning

# Presence
uint8 PRESENCE_UNKNOWN=0
uint8 PRESENCE_DETECTED=1
uint8 PRESENCE_NOT_DETECTED=2         # a valid sensor looked and found nothing; not absence
uint8 presence                        # [enum] PRESENCE_*
string presence_reason
EvidenceTime presence_time

# Identity assumption
uint8 IDENTITY_ASSUMED_SINGLE_DOG=0   # the only value (V2-SYS-005)
uint8 identity_assumption             # [enum] IDENTITY_*
bool multiple_detections

# Relative position, colour optical frame
bool relative_position_valid
string relative_position_reason
string relative_position_frame
geometry_msgs/Point relative_position # [m] NaN unless valid
float64 relative_sigma_along          # [m] along the line of sight; NaN unless valid
float64 relative_sigma_across         # [m] across the line of sight; NaN unless valid
EvidenceTime relative_position_time

# Map position
bool map_position_valid
string map_position_reason
geometry_msgs/Point map_position      # [m] map frame; NaN unless valid
float64 map_position_uncertainty      # [m] NaN unless valid
string map_identity
EvidenceTime map_position_time

# Last known position: historical only, never a current position or a goal
bool last_known_available
geometry_msgs/Point last_known_position  # [m] map frame; NaN unless available
string last_known_map_identity
EvidenceTime last_known_time

# Motion state
uint8 MOTION_UNKNOWN=0
uint8 MOTION_MOVING=1
uint8 MOTION_STATIONARY=2             # no motion above threshold over a valid interval
uint8 motion_state                    # [enum] MOTION_*
string motion_reason
uint8 BASIS_NONE=0
uint8 BASIS_METRIC=1
uint8 BASIS_IMAGE_PLANE=2
uint8 motion_basis                    # [enum] BASIS_*
float64 motion_time_since_change      # [s] NaN when motion_state is UNKNOWN
EvidenceTime motion_time

# Thermal corroboration
uint8 THERMAL_NOT_EVALUABLE=0
uint8 THERMAL_CORROBORATED=1
uint8 THERMAL_NOT_CORROBORATED=2
uint8 thermal_corroboration           # [enum] THERMAL_*
string thermal_reason
EvidenceTime thermal_time

# Acoustic activity and attribution of the active or last episode
uint8 ACOUSTIC_UNAVAILABLE=0
uint8 ACOUSTIC_NONE=1
uint8 ACOUSTIC_EPISODE_ACTIVE=2
uint8 acoustic_activity               # [enum] ACOUSTIC_*
bool loud_noise_recent
EvidenceTime acoustic_time
bool attribution_available            # an episode exists to attribute
string attribution_episode_id
uint8 ATTRIBUTION_UNATTRIBUTED=0
uint8 ATTRIBUTION_CO_OCCURRENT_WITH_VISUAL_DOG=1
uint8 acoustic_attribution            # [enum] ATTRIBUTION_*

# Track
uint8 TRACK_NONE=0
uint8 TRACK_TENTATIVE=1
uint8 TRACK_CONFIRMED=2
uint8 TRACK_COASTING=3
uint8 TRACK_LOST=4
uint8 track_state                     # [enum] TRACK_*
string track_id
uint32 detections_in_window           # [count]
float64 last_raw_score                # [1] raw detector score; NaN when no detection

# Observation geometry, for the mission manager's adequacy test
bool range_valid
float64 range                         # [m] NaN unless range_valid
bool bearing_valid
float64 bearing                       # [rad] colour optical frame; NaN unless bearing_valid
bool truncated_left
bool truncated_right
bool truncated_top
bool truncated_bottom
