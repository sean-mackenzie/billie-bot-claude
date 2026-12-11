# Device role verification result (SW §12.2). Supporting type, no header.
uint8 NOT_ATTEMPTED=0
uint8 IN_PROGRESS=1
uint8 VERIFIED=2
uint8 FAILED=3

uint8 value                           # [enum] *
string reason                         # why the role is not verified; empty when VERIFIED
