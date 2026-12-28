"""Binary sensor platform for the PowerWalker UPS integration."""

from __future__ import annotations

from typing import Callable, List, Optional

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import PowerWalkerCoordinator, RuntimeData
from .entity import PowerWalkerEntity
from .models import PowerWalkerSnapshot
from .registers import WARNING_DEFINITIONS, WarningDefinition


class PowerWalkerWarningBinarySensor(PowerWalkerEntity, BinarySensorEntity):
    """One documented warning bit exposed as its own binary sensor."""

    def __init__(
        self,
        coordinator: PowerWalkerCoordinator,
        entry: ConfigEntry,
        definition: WarningDefinition,
    ) -> None:
        super().__init__(coordinator, entry, definition.key, "binary_sensor")
        self._definition = definition
        self._attr_icon = definition.icon
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if definition.severity == "problem":
            self._attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> Optional[bool]:
        snapshot = self.snapshot
        if snapshot is None:
            return None
        return bool(snapshot.warnings.get(self._definition.key, False))


class PowerWalkerConfigurationBinarySensor(PowerWalkerEntity, BinarySensorEntity):
    """Binary diagnostic sensor for a configuration flag."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "load_segment_supported"

    def __init__(
        self,
        coordinator: PowerWalkerCoordinator,
        entry: ConfigEntry,
        key: str,
        icon: str,
        value: Callable[[PowerWalkerSnapshot], Optional[bool]],
    ) -> None:
        super().__init__(coordinator, entry, key, "binary_sensor")
        self._value = value
        self._attr_icon = icon

    @property
    def is_on(self) -> Optional[bool]:
        snapshot = self.snapshot
        if snapshot is None:
            return None
        return self._value(snapshot)

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        return self.is_on is not None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up all warning binary sensors and configuration flags."""
    runtime: RuntimeData = entry.runtime_data
    coordinator = runtime.coordinator
    entities: List[BinarySensorEntity] = [
        PowerWalkerWarningBinarySensor(coordinator, entry, definition)
        for definition in WARNING_DEFINITIONS
    ]
    entities.append(
        PowerWalkerConfigurationBinarySensor(
            coordinator,
            entry,
            "load_segment_supported",
            "mdi:toggle-switch",
            lambda snapshot: snapshot.configuration.load_segment_supported,
        )
    )
    async_add_entities(entities)
