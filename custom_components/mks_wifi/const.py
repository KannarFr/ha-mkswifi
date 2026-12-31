"""Constants for the MKS WIFI integration."""

import logging

DOMAIN = "mks_wifi"
LOGGER = logging.getLogger(__package__)

DEFAULT_PORT = 8080

CONF_SCAN_INTERVAL_IDLE = "scan_interval_idle"
CONF_SCAN_INTERVAL_PRINTING = "scan_interval_printing"
CONF_SCAN_INTERVAL_OFFLINE = "scan_interval_offline"

DEFAULT_SCAN_INTERVAL_IDLE = 60
DEFAULT_SCAN_INTERVAL_PRINTING = 30
DEFAULT_SCAN_INTERVAL_OFFLINE = 120

MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 600