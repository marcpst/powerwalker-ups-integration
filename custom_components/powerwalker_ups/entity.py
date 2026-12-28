"""Base entities for the PowerWalker UPS integration."""

from __future__ import annotations

from typing import Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PowerWalkerCoordinator
from .flow_helpers import (
    canonical_entity_id,
    commercial_model_name,
    connection_settings,
)
from .models import PowerWalkerSnapshot


class PowerWalkerEntity(CoordinatorEntity[PowerWalkerCoordinator]):
    """Common entity with its own device registry and unique ID."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: PowerWalkerCoordinator,
        entry: ConfigEntry,
        key: str,
        platform: str = "sensor",
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._key = key
        self._attr_unique_id = "%s_%s" % (entry.entry_id, key)
        self._attr_translation_key = key
        self.entity_id = canonical_entity_id(platform, key)

        settings = connection_settings(entry.data, entry.options)
        snapshot = coordinator.data
        identifiers = snapshot.identifiers if snapshot is not None else None

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=settings["name"],
            manufacturer=(
                identifiers.manufacturer if identifiers is not None else None
            ),
            model=(
                commercial_model_name(identifiers.model)
                if identifiers is not None
                else None
            ),
            sw_version=identifiers.firmware if identifiers is not None else None,
            serial_number=identifiers.serial if identifiers is not None else None,
        )

    @property
    def snapshot(self) -> Optional[PowerWalkerSnapshot]:
        return self.coordinator.data

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self.snapshot is not None
