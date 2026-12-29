# IF-ROS-11 /sensor_nano/battery_raw: one validated Sensor Nano B record (SW §11.4, §14.4, §14.5).
# Producer: sensor_nano_driver. No calibration or policy is applied here.
# header.stamp = estimated measurement time (host receipt time minus half the averaging interval).
std_msgs/Header header

float64 adc_mean                      # [count] mean ADC reading, 10-bit, reference AVcc, 0..1023
uint32 device_sequence                # [seq] shared record sequence of the Sensor Nano
uint32 device_time_us                 # [us] device micros() at record formation; wraps; restarts on reset

uint8 STAMP_SOURCE_UNKNOWN=0
uint8 STAMP_SOURCE_HOST_RECEIPT=1     # host receipt time corrected by half the averaging interval
uint8 stamp_source                    # [enum] STAMP_SOURCE_*
bool stamp_degraded                   # host inter-arrival and device inter-record times disagree beyond the limit
string instance_id                    # process instance of sensor_nano_driver
uint32 stream_generation              # [seq] increases at every connection, device reset and recovery: records of two generations are never continuous
bool crc_valid                        # CRC verified (records failing CRC are never published)
