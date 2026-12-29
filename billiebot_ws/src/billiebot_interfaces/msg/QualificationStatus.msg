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

uint8 STAGE_NOT_ESTABLISHED=0
uint8 STAGE_V0=1                      # commissioning entries only
uint8 STAGE_V1=2                      # MANUAL only
uint8 STAGE_V2=3                      # MISSION for integrated verification only
uint8 STAGE_V3=4                      # MISSION, restricted operational (MV-01)
uint8 qualification_stage             # [enum] STAGE_*

uint8 MISSION_SCOPE_NOT_PERMITTED=0
uint8 MISSION_SCOPE_INTEGRATED_VERIFICATION_ONLY=1
uint8 MISSION_SCOPE_RESTRICTED_OPERATIONAL=2
uint8 mission_scope                   # [enum] MISSION_SCOPE_*; what the stage permits, not that it is met

uint8 SUPERSESSION_NOT_EVALUATED=0
uint8 SUPERSESSION_CONSISTENT=1       # follows the independently established prior record
uint8 SUPERSESSION_VIOLATED=2         # rollback, or a version that was accepted with other content
uint8 SUPERSESSION_NOT_ESTABLISHED=3  # no prior record to compare with
uint8 supersession                    # [enum] SUPERSESSION_*
uint8 hardware_match                  # [enum] MATCH_*

bool manual_authorized                # the record authorizes MANUAL and matches
bool mission_authorized               # the record authorizes MISSION and matches
string[] manual_unmet                 # prerequisites that stand against MANUAL; empty only when it is authorized
string[] mission_unmet                # prerequisites that stand against MISSION; empty only when it is authorized
string[] map_ids                      # maps in which the record permits navigation
string[] restrictions
string[] authorized_activities        # commissioning entries of the record (activity identifiers); none authorizes an operational mode
string[] reasons
