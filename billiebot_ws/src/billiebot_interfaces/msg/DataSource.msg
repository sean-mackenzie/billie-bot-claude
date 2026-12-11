# Data source of a status, record or result (V2-SIM-001; SW §31.3). Supporting type, no header.
# UNKNOWN is the default of a default-constructed message and never claims a physical source.
uint8 UNKNOWN=0
uint8 PHYSICAL=1
uint8 SIMULATED=2
uint8 MOCK=3
uint8 REPLAY=4

uint8 value  # [enum] *
