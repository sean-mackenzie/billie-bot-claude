# Per-record-type stream status of the Sensor Nano link (SW §14.4). Supporting type, no header.
string record_type                    # I, M, B, P or S
bool fresh                            # last valid record is within the freshness limit of its type
float64 rate                          # [Hz] measured record rate; NaN when not measurable
float64 age                           # [s] age of the last valid record; NaN when none received
uint32 records_accepted               # [count]
