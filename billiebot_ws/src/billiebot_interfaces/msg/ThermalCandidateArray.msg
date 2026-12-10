# IF-ROS-32 /perception/thermal/candidates: all candidates of one thermal frame (SW §11.4, §19.3).
# Producer: thermal_camera. header.stamp = frame mid-time (midpoint of the two sub-page reads);
# header.frame_id = thermal optical frame. An invalid frame carries no candidates.
std_msgs/Header header

float64 time_half_spread              # [s] half the interval between the two sub-page reads
bool frame_valid
string invalid_reason
float64 background_temperature        # [degC] robust frame statistic; NaN when the frame is invalid
ThermalCandidate[] candidates
