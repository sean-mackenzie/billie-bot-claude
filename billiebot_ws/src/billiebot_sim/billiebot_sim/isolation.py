"""Simulator endpoint validation: the implementation is billiebot_common.serial_endpoint (INC-3).

Re-exported under its INC-2 name for the simulator and its test clients. The checks were moved, not
changed, so that the production drivers use the same validation without depending on this package.
"""

from billiebot_common.serial_endpoint import (ENDPOINT_FILE, FORMAT, PTY_SLAVE_MAJORS, EndpointError,  # noqa: F401
                                              open_validated, read_endpoint_record, validate_endpoint)
