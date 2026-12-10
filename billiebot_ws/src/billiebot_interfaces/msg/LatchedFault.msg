# One fault held by the supervisor (SW §23.6, §23.7). Supporting type, no header.
uint8 CLASS_UNKNOWN=0
uint8 CLASS_A_LATCHING=1
uint8 CLASS_B_CONDITION=2
uint8 CLASS_C_DEGRADED=3

string code                           # for example FLT-SUP-LOSS, CND-PWR-INVALID, DEG-STORE
uint8 fault_class                     # [enum] CLASS_*
builtin_interfaces/Time time          # time the fault was raised
bool clearable                        # cause no longer present; an operator clear would be accepted
string reason
string detail                         # triggering values
