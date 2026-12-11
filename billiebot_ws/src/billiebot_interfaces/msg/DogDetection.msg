# One dog detection in one RGB-D frame (SW §18.4, AN-13). Element of DogDetectionArray, no header.
# Box corners are normalized to the network input image (the centre crop), 0..1.
float64 x_min                         # [1] normalized
float64 y_min                         # [1] normalized
float64 x_max                         # [1] normalized
float64 y_max                         # [1] normalized
float64 score                         # [1] raw network score; not a probability (V2-COG-010)
bool truncated_left
bool truncated_right
bool truncated_top
bool truncated_bottom

uint8 POSITION_NOT_COMPUTED=0
uint8 POSITION_VALID=1
uint8 POSITION_INVALID=2
uint8 position_validity               # [enum] POSITION_*
string position_reason                # why the position is invalid or not computed
geometry_msgs/Point position          # [m] colour optical frame of the array header; NaN unless POSITION_VALID
float64 range_uncertainty             # [m] standard uncertainty along the line of sight; NaN unless valid
uint32 depth_pixels_used              # [count]
