# /safety/shutdown_status: progress of the orderly shutdown (V2-PWR-011; SW §15.8). Producer: shutdown_coordinator.
# header.stamp = publication time. Nothing here states a physical power condition: the battery bus remains energized.
std_msgs/Header header

string instance_id                    # process instance
string supervisor_instance
uint64 shutdown_request               # [1] SafetyStatus.shutdown_request; 0: no shutdown requested
uint8 PHASE_NONE=0
uint8 PHASE_WAIT_INHIBITED=1          # authority revoked and the mission ended, or the bounded wait for it
uint8 PHASE_FLUSH_RECORDS=2
uint8 PHASE_WRITE_CLEAN_MARKER=3
uint8 PHASE_NOTIFY_OPERATOR=4
uint8 PHASE_STOP_PI=5
uint8 PHASE_STOP_JETSON=6
uint8 PHASE_ENDED=7
uint8 phase                           # [enum] PHASE_*
bool records_flushed                  # the store confirmed it
bool clean_marker_written             # the store confirmed it, after a confirmed flush only
bool operator_notified                # the gateway confirmed the notice
string[] failures                     # steps that failed, timed out or were skipped, with the reason
string notice
