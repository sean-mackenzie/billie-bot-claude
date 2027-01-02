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
uint8 FOREIGN_GOAL_UNKNOWN=0          # not observed: never evidence that there is none
uint8 FOREIGN_GOAL_NONE=1             # the navigation action servers hold no goal the mission manager did not send
uint8 FOREIGN_GOAL_ACTIVE=2
uint8 foreign_goal                    # [enum] FOREIGN_GOAL_*
string foreign_goal_id                # identifier of the goal; empty unless ACTIVE

uint64 supervisor_epoch               # [seq] SafetyStatus.epoch the answer below belongs to
uint64 cancellation_request           # [seq] StopEvidence.cancellation_request that is answered; 0: none
uint8 CANCEL_NONE=0                   # no answer
uint8 CANCEL_CONFIRMED=1              # the action servers report the goals ended
uint8 CANCEL_REFUSED=2
uint8 cancellation_result             # [enum] CANCEL_*
MissionOutcome last_outcome           # NONE until a mission has ended
