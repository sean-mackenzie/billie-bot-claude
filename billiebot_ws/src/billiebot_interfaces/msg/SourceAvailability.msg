# Observation availability of one source (SW §21.4). Supporting type, no header.
string SOURCE_RGBD="rgbd"
string SOURCE_THERMAL="thermal"
string SOURCE_ACOUSTIC="acoustic"

uint8 STATE_UNAVAILABLE=0
uint8 STATE_VALID=1
uint8 STATE_DEGRADED=2
uint8 STATE_STALE=3
uint8 STATE_TIME_INVALID=4

string source                         # one of the SOURCE_* constants
uint8 state                           # [enum] STATE_*
string reason
EvidenceTime evidence_time
