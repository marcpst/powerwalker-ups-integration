"""PowerWalker UPS integration (read-only Modbus TCP).

Home Assistant imports are intentionally performed inside setup functions so
the pure decoder, poller and model modules remain importable by the
standard-library test suite without a Home Assistant installation.
"""

from __future__ import annotations

from .const import DOMAIN

__all__ = ["DOMAIN", "async_setup", "async_setup_entry", "async_unload_entry"]


async def async_setup(hass, config) -> bool:
    """Integration is configured exclusively through config entries."""
    return True


async def async_setup_entry(hass, entry) -> bool:
    """Set up PowerWalker UPS from a config entry."""
    from homeassistant.const import Platform

    from .coordinator import PowerWalkerCoordinator, RuntimeData

    platforms = (Platform.SENSOR, Platform.BINARY_SENSOR)
    coordinator = PowerWalkerCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = RuntimeData(coordinator=coordinator)
    try:
        await hass.config_entries.async_forward_entry_setups(entry, platforms)
    except Exception:
        await coordinator.async_shutdown()
        raise
    return True


async def async_unload_entry(hass, entry) -> bool:
    """Unload platforms; the coordinator closes its client via unload callback."""
    from homeassistant.const import Platform

    platforms = (Platform.SENSOR, Platform.BINARY_SENSOR)
    return await hass.config_entries.async_unload_platforms(entry, platforms)
