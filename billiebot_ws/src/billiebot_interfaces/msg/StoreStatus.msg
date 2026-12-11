# IF-ROS-40 /records/store_status: event store state (SW §11.4, §24.6).
# Producer: event_store. header.stamp = publication time.
std_msgs/Header header

uint8 STATE_UNKNOWN=0
uint8 STATE_READY=1
uint8 STATE_DEGRADED=2
uint8 STATE_UNAVAILABLE=3
uint8 store_state                     # [enum] STATE_*
string[] reasons

uint32 schema_version                 # [seq] database schema version
uint64 size_bytes                     # [B]
bool last_write_valid                 # false: no write since start
builtin_interfaces/Time last_write

uint8 INTEGRITY_NOT_CHECKED=0
uint8 INTEGRITY_OK=1
uint8 INTEGRITY_FAILED=2
uint8 integrity_result                # [enum] INTEGRITY_*

uint8 RETENTION_UNKNOWN=0
uint8 RETENTION_WITHIN_LIMITS=1
uint8 RETENTION_PRUNING=2
uint8 RETENTION_SIZE_CAP_REACHED=3
uint8 retention_state                 # [enum] RETENTION_*
