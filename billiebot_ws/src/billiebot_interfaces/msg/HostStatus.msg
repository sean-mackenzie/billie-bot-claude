# IF-ROS-41 /system/host_status: host resources, clock offset and link (SW §11.4, §27).
# Producer: host_monitor, one per host. header.stamp = sample time. NaN when not available.
std_msgs/Header header

string host
float64 cpu_percent                   # [%]
float64 memory_used                   # [B]
float64 memory_total                  # [B]
float64 storage_used                  # [B]
float64 storage_total                 # [B]
float64 temperature                   # [degC] highest monitored temperature

string reference_host
bool clock_offset_valid               # offset measured and fresh
float64 clock_offset                  # [s] this host minus the reference host; NaN unless valid
float64 round_trip_time               # [s] NaN unless valid
float64 offset_measurement_age        # [s] NaN when never measured

uint8 LINK_UNKNOWN=0
uint8 LINK_UP=1
uint8 LINK_DEGRADED=2
uint8 LINK_DOWN=3
uint8 link_state                      # [enum] LINK_*

CycleJitter[] cycles
