# IF-ROS-38 /mission/status: mission state (SW §11.4, §22). Appendix A name MissionStatus; named
# MissionStatusV2 because the legacy MissionStatus.msg (pre-V2) still has consumers.
# Producer: mission_manager. header.stamp = state time.
std_msgs/Header header

bool mission_active
string mission_id                     # empty when no mission has been requested since start
MissionType mission_type
string route_id
string map_identity
string[] state_path                   # hierarchical state, outermost first
string active_waypoint
uint32 lap                            # [count] from 1 while active
BudgetValue[] budgets_used
MissionOutcome last_outcome           # NONE until a mission has ended
