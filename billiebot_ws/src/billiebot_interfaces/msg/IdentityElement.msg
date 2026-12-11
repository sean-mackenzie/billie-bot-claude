# One runtime identity element (SW §30.5; V2-DEP-005). Supporting type, no header.
# The default is NOT_ESTABLISHED: an element without a source is never fabricated.
uint8 NOT_ESTABLISHED=0
uint8 ESTABLISHED=1
uint8 NOT_APPLICABLE=2

uint8 status                          # [enum] *
string value                          # value when ESTABLISHED; empty otherwise
string source                         # where the value was read from
string detail                         # why it is not established, or qualifying information
