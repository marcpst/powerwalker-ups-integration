"""Diagnostics for the PowerWalker UPS integration.

The integration stores no credentials or other secrets. Diagnostics contain
connection parameters, raw register blocks, decoded values and communication
error state so every reading can be audited.
"""

from __future__ import annotations

from typing import Any, Dict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, VERSION
from .coordinator import RuntimeData
from .flow_helpers import connection_settings
from .models import snapshot_to_dict


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> Dict[str, Any]:
    """Return configuration and the latest read-only snapshot."""
    settings = connection_settings(entry.data, entry.options)
    result: Dict[str, Any] = {
        "domain": DOMAIN,
        "version": VERSION,
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "connection": {
                "host": settings["host"],
                "port": settings["port"],
                "unit_id": settings["unit_id"],
                "scan_interval": settings["scan_interval"],
            },
        },
    }
    runtime = getattr(entry, "runtime_data", None)
    if isinstance(runtime, RuntimeData):
        coordinator = runtime.coordinator
        result["last_update_success"] = coordinator.last_update_success
        result["last_error"] = coordinator.last_error
        result["last_error_type"] = coordinator.last_error_type
        result["consecutive_failures"] = coordinator.consecutive_failures
        result["last_successful_update"] = coordinator.last_successful_update
        result["static_data_cached"] = coordinator.poller.static_loaded
        result["last_read_blocks"] = list(coordinator.poller.last_read_blocks)
        if coordinator.data is not None:
            result["snapshot"] = snapshot_to_dict(coordinator.data)
    return result
