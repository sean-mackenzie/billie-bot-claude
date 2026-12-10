# Record envelope and payload (IF-FILE-03; SW §24.5). Element of IngestRecords, no header.
string record_id                      # UUID assigned once by the producer
string record_class                   # one of the record classes of SW §24.4
uint32 schema_version                 # [seq] version of the payload schema
string source_host
string source_node
string boot_id                        # identifier of the producer process start
uint64 source_seq                     # [seq] monotonic per node and boot
builtin_interfaces/Time t_start       # acquisition start (UTC)
builtin_interfaces/Time t_end         # acquisition end (UTC)
string validity                       # VALID, DEGRADED or a class-specific value
DataSource data_source
string configuration_identity
string mission_id                     # empty when not applicable
string payload_json                   # class payload, validated against its schema at ingestion
