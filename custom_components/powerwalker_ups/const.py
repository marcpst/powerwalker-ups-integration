"""Constants for the PowerWalker UPS integration."""

from __future__ import annotations

DOMAIN = "powerwalker_ups"
NAME = "PowerWalker UPS"
VERSION = "2.1.0"
OFFICIAL_MODEL = "PowerWalker VFI 1500 ICT IoT"

# Raw register identifiers are product codes, not marketing names. Only map
# identifiers confirmed by the device nameplate; unknown models fall back to
# the raw Modbus string.
COMMERCIAL_MODEL_NAMES = {
    "RT 1.5K": OFFICIAL_MODEL,
}
SUPPORTED_MANUFACTURERS = frozenset({"PHOENIXTEC"})
SUPPORTED_PROTOCOL_MODELS = frozenset(COMMERCIAL_MODEL_NAMES)

CONFIG_ENTRY_VERSION = 1
CONFIG_ENTRY_MINOR_VERSION = 1

CONF_HOST = "host"
CONF_PORT = "port"
CONF_UNIT_ID = "unit_id"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_NAME = "name"

DEFAULT_NAME = OFFICIAL_MODEL
DEFAULT_PORT = 502
DEFAULT_UNIT_ID = 1
DEFAULT_SCAN_INTERVAL = 15
MIN_SCAN_INTERVAL = 5
MAX_SCAN_INTERVAL = 3600
DEFAULT_TIMEOUT = 3.0
DEFAULT_MESSAGE_WAIT = 0.0
