"""DataUpdateCoordinator for the PowerWalker UPS integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DEFAULT_TIMEOUT, NAME
from .flow_helpers import connection_settings
from .modbus_client import PowerWalkerModbusError, PowerWalkerPoller
from .models import PowerWalkerSnapshot

_LOGGER = logging.getLogger(__name__)


@dataclass
class RuntimeData:
    """Runtime objects stored on the config entry."""

    coordinator: "PowerWalkerCoordinator"


class PowerWalkerCoordinator(DataUpdateCoordinator[PowerWalkerSnapshot]):
    """Own one poller/client per config entry and expose coordinator state."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        poller: Optional[PowerWalkerPoller] = None,
    ) -> None:
        settings = connection_settings(entry.data, entry.options)
        scan_interval = int(settings["scan_interval"])
        host = str(settings["host"])
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="%s (%s)" % (NAME, host),
            update_interval=timedelta(seconds=scan_interval),
        )
        self.entry = entry
        self.host = host
        self.port = int(settings["port"])
        self.unit_id = int(settings["unit_id"])
        self.scan_interval = scan_interval
        self.poller = poller or PowerWalkerPoller(
            host=self.host,
            port=self.port,
            unit_id=self.unit_id,
            timeout=DEFAULT_TIMEOUT,
        )

    @property
    def last_error(self) -> Optional[str]:
        return self.poller.last_error

    @property
    def last_error_type(self) -> Optional[str]:
        return self.poller.last_error_type

    @property
    def consecutive_failures(self) -> int:
        return self.poller.consecutive_failures

    @property
    def last_successful_update(self) -> Optional[str]:
        return self.poller.last_successful_update

    async def _async_update_data(self) -> PowerWalkerSnapshot:
        """Fetch one read-only snapshot from the UPS."""
        try:
            return await self.poller.async_poll()
        except PowerWalkerModbusError as err:
            raise UpdateFailed(str(err)) from err

    async def async_shutdown(self) -> None:
        """Cancel coordinator work and close the shared Modbus client."""
        await super().async_shutdown()
        await self.poller.async_close()
