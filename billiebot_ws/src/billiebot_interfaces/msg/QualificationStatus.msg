# Physical qualification record (PQR) status as loaded and matched by the resolver (SW §23.9,
# §26.4; IF-FILE-04). Supporting type, no header. Software never sets a PQR field; a missing,
# invalid or mismatched record authorizes no operational mode.
uint8 RECORD_NOT_ESTABLISHED=0        # no record loaded
uint8 RECORD_INVALID=1                # record present but fails its schema
uint8 RECORD_VALID=2
uint8 record_status                   # [enum] RECORD_*

bool version_known                    # record_version is meaningful
uint32 record_version                 # [seq] monotonically increasing record version
string record_sha256                  # digest of the loaded record file; empty when none

uint8 MATCH_NOT_EVALUATED=0
uint8 MATCH_MATCHED=1
uint8 MATCH_MISMATCHED=2
uint8 MATCH_NOT_ESTABLISHED=3         # the running value cannot be established (for example firmware identity)
uint8 firmware_match                  # [enum] MATCH_*
uint8 configuration_match             # [enum] MATCH_*

bool manual_authorized                # the record authorizes MANUAL and matches
bool mission_authorized               # the record authorizes MISSION and matches
string[] authorized_activities        # commissioning activity authorizations in force
string[] reasons
