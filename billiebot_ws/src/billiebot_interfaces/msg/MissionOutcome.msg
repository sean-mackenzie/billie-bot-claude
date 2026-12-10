# Mission outcome, closed set (V2-MSN-014; SW §22.9). Supporting type, no header.
uint8 NONE=0                          # no outcome recorded yet
uint8 COMPLETED_PATROL=1
uint8 COMPLETED_FOUND=2
uint8 COMPLETED_NOT_FOUND=3           # not found on this route; not a statement of absence
uint8 CANCELED_BY_OPERATOR=4
uint8 TIMEOUT=5
uint8 ABORTED_SAFETY=6
uint8 ABORTED_SYSTEM_FAILURE=7
uint8 ABORTED_NAVIGATION=8
uint8 REJECTED=9
uint8 ABORTED_RESTART=10

uint8 value                           # [enum] *
string reason                         # for example configuration expired, battery state invalid
string mission_id
