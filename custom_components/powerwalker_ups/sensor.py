"""Sensor platform for the PowerWalker UPS integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Tuple

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfApparentPower,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import PowerWalkerCoordinator, RuntimeData
from .entity import PowerWalkerEntity
from .models import PowerWalkerSnapshot
from .registers import (
    ABM_STATUS_VALUES,
    BATTERY_STATUS_VALUES,
    BATTERY_TEST_RESULT_VALUES,
    PHASES,
    UPS_MODE_VALUES,
    UPS_TOPOLOGY_VALUES,
)

PHASE_INDEX = {phase: index for index, phase in enumerate(PHASES)}


@dataclass(frozen=True)
class SensorSpec:
    """Definition of one sensor entity."""

    key: str
    value: Callable[[PowerWalkerSnapshot], Any]
    device_class: Optional[SensorDeviceClass] = None
    unit: Optional[str] = None
    precision: Optional[int] = None
    icon: Optional[str] = None
    state_class: Optional[SensorStateClass] = None
    entity_category: Optional[EntityCategory] = None
    options: Optional[Tuple[str, ...]] = None
    phase: Optional[str] = None
    phase_group: Optional[str] = None


def _phase_values(
    phase: str, family: str
) -> Callable[[PowerWalkerSnapshot], Optional[float]]:
    if family == "input_voltage":
        return lambda snapshot: snapshot.measurements.input_voltage.get(phase)
    if family == "output_voltage":
        return lambda snapshot: snapshot.measurements.output_voltage.get(phase)
    if family == "output_current":
        return lambda snapshot: snapshot.measurements.output_current.get(phase)
    if family == "output_real_power":
        return lambda snapshot: snapshot.measurements.output_real_power.get(phase)
    if family == "output_apparent_power":
        return lambda snapshot: snapshot.measurements.output_apparent_power.get(phase)
    if family == "output_load":
        return lambda snapshot: snapshot.measurements.output_load.get(phase)
    raise ValueError("Unknown phase family: %s" % family)


def _phase_specs(
    key: str,
    family: str,
    device_class: Optional[SensorDeviceClass],
    unit: Optional[str],
    precision: int,
    icon: str,
    phase_group: str,
) -> Tuple[SensorSpec, ...]:
    return tuple(
        SensorSpec(
            key="%s_%s" % (key, phase),
            value=_phase_values(phase, family),
            device_class=device_class,
            unit=unit,
            precision=precision,
            icon=icon,
            state_class=SensorStateClass.MEASUREMENT,
            phase=phase,
            phase_group=phase_group,
        )
        for phase in PHASES
    )


STATIC_SENSOR_SPECS: Tuple[SensorSpec, ...] = (
    SensorSpec(
        key="manufacturer",
        value=lambda snapshot: snapshot.identifiers.manufacturer,
        icon="mdi:factory",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="model",
        value=lambda snapshot: snapshot.identifiers.model,
        icon="mdi:information-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="firmware",
        value=lambda snapshot: snapshot.identifiers.firmware,
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="serial_number",
        value=lambda snapshot: snapshot.identifiers.serial,
        icon="mdi:identifier",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="mode",
        value=lambda snapshot: snapshot.status.mode,
        device_class=SensorDeviceClass.ENUM,
        icon="mdi:power-plug",
        options=tuple(UPS_MODE_VALUES.values()),
    ),
    SensorSpec(
        key="topology",
        value=lambda snapshot: snapshot.status.topology,
        device_class=SensorDeviceClass.ENUM,
        icon="mdi:server-network",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=tuple(UPS_TOPOLOGY_VALUES.values()),
    ),
    SensorSpec(
        key="battery_level",
        value=lambda snapshot: snapshot.measurements.battery_level,
        device_class=SensorDeviceClass.BATTERY,
        unit=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="battery_status",
        value=lambda snapshot: snapshot.status.battery_status,
        device_class=SensorDeviceClass.ENUM,
        icon="mdi:battery-heart-variant",
        options=tuple(BATTERY_STATUS_VALUES.values()),
    ),
    SensorSpec(
        key="battery_test_result",
        value=lambda snapshot: snapshot.status.battery_test_result,
        device_class=SensorDeviceClass.ENUM,
        icon="mdi:battery-check",
        options=tuple(BATTERY_TEST_RESULT_VALUES.values()),
    ),
    SensorSpec(
        key="battery_runtime",
        value=lambda snapshot: snapshot.measurements.battery_runtime_seconds,
        device_class=SensorDeviceClass.DURATION,
        unit=UnitOfTime.SECONDS,
        precision=0,
        icon="mdi:timer-outline",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="battery_voltage_positive",
        value=lambda snapshot: snapshot.measurements.battery_voltage_positive,
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
        icon="mdi:battery-plus",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="battery_voltage_negative",
        value=lambda snapshot: snapshot.measurements.battery_voltage_negative,
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
        icon="mdi:battery-minus",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="temperature",
        value=lambda snapshot: snapshot.measurements.temperature,
        device_class=SensorDeviceClass.TEMPERATURE,
        unit=UnitOfTemperature.CELSIUS,
        precision=1,
        icon="mdi:thermometer",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="input_frequency",
        value=lambda snapshot: snapshot.measurements.input_frequency,
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=1,
        icon="mdi:sine-wave",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="bypass_frequency",
        value=lambda snapshot: snapshot.measurements.bypass_frequency,
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=1,
        icon="mdi:sine-wave",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="bypass_voltage",
        value=lambda snapshot: snapshot.measurements.bypass_voltage,
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
        icon="mdi:flash",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorSpec(
        key="input_phases",
        value=lambda snapshot: snapshot.status.input_phases,
        icon="mdi:counter",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="output_phases",
        value=lambda snapshot: snapshot.status.output_phases,
        icon="mdi:counter",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="input_source",
        value=lambda snapshot: snapshot.status.input_source,
        icon="mdi:power-plug",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="bypass_phases",
        value=lambda snapshot: snapshot.status.bypass_phases,
        icon="mdi:counter",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="battery_cells",
        value=lambda snapshot: snapshot.status.battery_cells,
        icon="mdi:battery",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="abm_status",
        value=lambda snapshot: snapshot.status.abm_status,
        device_class=SensorDeviceClass.ENUM,
        icon="mdi:battery-sync",
        entity_category=EntityCategory.DIAGNOSTIC,
        options=tuple(ABM_STATUS_VALUES.values()),
    ),
    SensorSpec(
        key="rated_apparent_power",
        value=lambda snapshot: snapshot.configuration.rated_apparent_power,
        device_class=SensorDeviceClass.APPARENT_POWER,
        unit=UnitOfApparentPower.VOLT_AMPERE,
        precision=0,
        icon="mdi:flash",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="rated_active_power",
        value=lambda snapshot: snapshot.configuration.rated_active_power,
        device_class=SensorDeviceClass.POWER,
        unit=UnitOfPower.WATT,
        precision=0,
        icon="mdi:flash-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="nominal_output_voltage",
        value=lambda snapshot: snapshot.configuration.nominal_output_voltage,
        device_class=SensorDeviceClass.VOLTAGE,
        unit=UnitOfElectricPotential.VOLT,
        precision=1,
        icon="mdi:flash",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="nominal_output_frequency",
        value=lambda snapshot: snapshot.configuration.nominal_output_frequency,
        device_class=SensorDeviceClass.FREQUENCY,
        unit=UnitOfFrequency.HERTZ,
        precision=1,
        icon="mdi:sine-wave",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="load_segment_count",
        value=lambda snapshot: snapshot.configuration.load_segment_count,
        icon="mdi:toggle-switch",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)

PHASE_SENSOR_SPECS: Tuple[SensorSpec, ...] = (
    _phase_specs(
        "input_voltage",
        "input_voltage",
        SensorDeviceClass.VOLTAGE,
        UnitOfElectricPotential.VOLT,
        1,
        "mdi:flash",
        "input",
    )
    + _phase_specs(
        "output_voltage",
        "output_voltage",
        SensorDeviceClass.VOLTAGE,
        UnitOfElectricPotential.VOLT,
        1,
        "mdi:flash",
        "output",
    )
    + _phase_specs(
        "output_current",
        "output_current",
        SensorDeviceClass.CURRENT,
        UnitOfElectricCurrent.AMPERE,
        1,
        "mdi:current-ac",
        "output",
    )
    + _phase_specs(
        "output_real_power",
        "output_real_power",
        SensorDeviceClass.POWER,
        UnitOfPower.WATT,
        0,
        "mdi:flash",
        "output",
    )
    + _phase_specs(
        "output_apparent_power",
        "output_apparent_power",
        SensorDeviceClass.APPARENT_POWER,
        UnitOfApparentPower.VOLT_AMPERE,
        0,
        "mdi:flash",
        "output",
    )
    + _phase_specs(
        "output_load",
        "output_load",
        None,
        PERCENTAGE,
        0,
        "mdi:gauge",
        "output",
    )
)


def _phase_count_for(snapshot: Optional[PowerWalkerSnapshot], group: str) -> int:
    if snapshot is None:
        return 1
    if group == "input":
        count = snapshot.status.input_phases
    else:
        count = snapshot.status.output_phases
    if count is None:
        return 1
    return min(max(count, 1), len(PHASES))


def build_sensor_specs(
    snapshot: Optional[PowerWalkerSnapshot],
) -> Tuple[SensorSpec, ...]:
    """Return all sensor specs supported by the current device phase layout."""
    specs: List[SensorSpec] = list(STATIC_SENSOR_SPECS)
    input_count = _phase_count_for(snapshot, "input")
    output_count = _phase_count_for(snapshot, "output")
    for spec in PHASE_SENSOR_SPECS:
        if spec.phase is None:
            specs.append(spec)
            continue
        index = PHASE_INDEX[spec.phase]
        limit = input_count if spec.phase_group == "input" else output_count
        if index < limit:
            specs.append(spec)
    return tuple(specs)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors for one config entry."""
    runtime: RuntimeData = entry.runtime_data
    coordinator = runtime.coordinator
    specs = build_sensor_specs(coordinator.data)
    async_add_entities([PowerWalkerSensor(coordinator, entry, spec) for spec in specs])


class PowerWalkerSensor(PowerWalkerEntity, SensorEntity):
    """Read-only sensor backed by the shared coordinator."""

    def __init__(
        self,
        coordinator: PowerWalkerCoordinator,
        entry: ConfigEntry,
        spec: SensorSpec,
    ) -> None:
        super().__init__(coordinator, entry, spec.key, "sensor")
        self._spec = spec
        self._attr_device_class = spec.device_class
        self._attr_native_unit_of_measurement = spec.unit
        if spec.precision is not None:
            self._attr_suggested_display_precision = spec.precision
        self._attr_icon = spec.icon
        self._attr_state_class = spec.state_class
        self._attr_entity_category = spec.entity_category
        if spec.options is not None:
            self._attr_options = list(spec.options)

    @property
    def native_value(self) -> Any:
        snapshot = self.snapshot
        if snapshot is None:
            return None
        return self._spec.value(snapshot)

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        return self.native_value is not None
