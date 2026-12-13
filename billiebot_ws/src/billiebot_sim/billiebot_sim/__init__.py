"""BillieBot device simulators: development and verification infrastructure (SW §31.4; #102).

Layers, each testable on its own:

  clock, cint        simulation time and ATmega328P (avr-gcc) integer and float semantics
  motor_nano         RevB firmware state machine (firmware.py), synthetic wheel model (wheel.py)
                     and the device that joins them with boot, reset and faults (device.py)
  sensor_nano        firmware scheduler and record formation, framing and CRC, synthetic sources
  faults, scenario   reproducible fault schedules and scenario identity
  events             structured simulator event history
  transport          Linux pseudoterminal endpoint and the real-time pump used in E2
  isolation          validation that a serial path is a live simulator endpoint and nothing else
  observation        boundary for future synthetic observation sources

Data produced here is never physical: its data source is MOCK (SW Figure SW-36).
"""

DATA_SOURCE = "MOCK"
