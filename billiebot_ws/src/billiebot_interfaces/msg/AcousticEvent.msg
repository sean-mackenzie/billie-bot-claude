# IF-ROS-33 /perception/audio/events: barking-episode and loud-noise events (SW §11.4, §20.4, §20.6).
# Producer: acoustic_monitor. header.stamp = end of the audio described.
std_msgs/Header header

uint8 KIND_UNKNOWN=0
uint8 KIND_EPISODE_OPEN=1
uint8 KIND_EPISODE_UPDATE=2
uint8 KIND_EPISODE_CLOSE=3
uint8 KIND_LOUD_NOISE=4
uint8 event_kind                      # [enum] KIND_*

string episode_id                     # empty for LOUD_NOISE
uint32 part_index                     # [count] part of a split episode, from 0
builtin_interfaces/Time start
builtin_interfaces/Time end
float64 duration                      # [s] resolution about one window
uint32 positive_windows               # [count] not a number of barks
uint32 analysed_windows               # [count]
float64 peak_score                    # [1] peak class-set score; NaN for LOUD_NOISE
float64 peak_relative_level           # [dBFS]
float64 level_above_background        # [dB] LOUD_NOISE; NaN otherwise
bool contains_clipped
bool contains_overrun
bool single_window
bool unknown_end                      # closed by link or process loss

uint8 ATTRIBUTION_UNATTRIBUTED=0
uint8 ATTRIBUTION_CO_OCCURRENT_WITH_VISUAL_DOG=1
uint8 attribution                     # [enum] ATTRIBUTION_*

bool direction_valid                  # optional device direction estimate (disabled by default)
float64 direction_azimuth             # [rad] device estimate at window end; NaN unless direction_valid
