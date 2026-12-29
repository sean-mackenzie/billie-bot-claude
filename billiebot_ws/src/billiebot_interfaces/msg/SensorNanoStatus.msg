# IF-ROS-12 /sensor_nano/status: Sensor Nano link and device health (SW §11.4, §14.3, §14.6).
# Producer: sensor_nano_driver. header.stamp = publication time.
std_msgs/Header header

string instance_id                    # process instance; a new one at every start
uint64 status_sequence                # [seq] from 1; increases with every message of the instance
uint32 stream_generation              # [seq] as in BatteryRaw

uint8 LINK_CLOSED=0
uint8 LINK_SETTLING=1
uint8 LINK_VERIFYING=2
uint8 LINK_STREAMING=3
uint8 LINK_LOST=4
uint8 LINK_FAULT=5                    # device framing untrustworthy (CRC self-check failure line)
uint8 LINK_FAULT_ROLE=6
uint8 link_state                      # [enum] LINK_*
string[] reasons

RoleVerification role_verification
SensorRecordStatus[] streams          # one entry per record type

uint32 crc_errors                     # [count]
uint32 format_errors                  # [count] wrong field count, non-numeric or non-finite fields
uint32 overlong_lines                 # [count]
uint32 sequence_gaps                  # [count]
uint32 queue_overflows                # [count]
uint32 reset_count                    # [count] device resets detected

# Content of the last S (self-check) record. Valid only when self_check_valid is true.
bool self_check_valid
float64 self_check_age                # [s] NaN when no S record received
bool bno_ok
bool bmp_ok
uint8 fusion_mode                     # [enum] BNO055 operating mode code as reported by the firmware
uint32 i2c_errors                     # [count]
uint32 imu_read_errors                # [count]
uint32 bmp_errors                     # [count]
uint32 imu_reinits                    # [count]
uint32 imu_records_dropped            # [count]
