# One motion authorization condition C1..C14 (SW §23.4). Supporting type, no header.
uint8 STATE_UNKNOWN=0
uint8 STATE_SATISFIED=1
uint8 STATE_NOT_SATISFIED=2
uint8 STATE_NOT_APPLICABLE=3          # not required for the source in question

string condition_id                   # C1..C14
uint8 state                           # [enum] STATE_*
float64 evidence_age                  # [s] age of the evidence used; NaN when no evidence
string reason
