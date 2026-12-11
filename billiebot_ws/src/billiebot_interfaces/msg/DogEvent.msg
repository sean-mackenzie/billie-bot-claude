# IF-ROS-36 /dog/events: discrete dog-state events (SW §11.4, §21.8).
# Producer: dog_state_estimator. header.stamp = evidence time.
std_msgs/Header header

uint8 KIND_UNKNOWN=0
uint8 KIND_DOG_DETECTED=1
uint8 KIND_DOG_LOST=2
uint8 KIND_MOTION_CHANGED=3
uint8 KIND_MULTIPLE_DETECTIONS_SET=4
uint8 KIND_MULTIPLE_DETECTIONS_CLEARED=5
uint8 KIND_EPISODE_ATTRIBUTION=6
uint8 event_kind                      # [enum] KIND_*

string track_id
string episode_id
string reason
string state_snapshot_ref             # record identifier of the state sample, when one exists
uint8 previous_motion_state           # [enum] DogStateV2 MOTION_*; MOTION_CHANGED only
uint8 new_motion_state                # [enum] DogStateV2 MOTION_*; MOTION_CHANGED only
uint8 motion_basis                    # [enum] DogStateV2 BASIS_*
float64 range                         # [m] NaN when not valid
float64 raw_score                     # [1] DOG_DETECTED; NaN otherwise
uint8 attribution                     # [enum] DogStateV2 ATTRIBUTION_*; EPISODE_ATTRIBUTION only
