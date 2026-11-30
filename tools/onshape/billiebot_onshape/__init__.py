"""BillieBot CAD-to-ROS geometry extraction pipeline (read-only Onshape client).

This package runs on the development host only. Robot computers consume the generated,
approved geometry files and never need Onshape credentials or this package.
"""

__version__ = "0.2.0"
EXTRACTOR_NAME = "billiebot_onshape"
CONFIG_SCHEMA_VERSION = 1
GEOMETRY_SCHEMA_VERSION = 2
