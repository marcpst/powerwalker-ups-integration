"""Pure data models for the PowerWalker UPS integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from .registers import (
    CONFIGURATION_BLOCK,
    IDENTIFIERS_BLOCK,
    MEASUREMENTS_BLOCK,
    STATUS_BLOCK,
    WARNINGS_BLOCK,
)


@dataclass(frozen=True)
class DeviceIdentifiers:
    """Static identification strings read from 0x0000-0x003F."""

    manufacturer: Optional[str]
    model: Optional[str]
    firmware: Optional[str]
    serial: Optional[str]


@dataclass(frozen=True)
class UpsStatus:
    """Decoded status block 0x0070-0x0074."""

    topology: Optional[str]
    mode: Optional[str]
    input_phases: Optional[int]
    output_phases: Optional[int]
    battery_status: Optional[str]
    battery_test_result: Optional[str]
    input_source: Optional[int]
    bypass_phases: Optional[int]
    battery_cells: Optional[int]
    abm_status: Optional[str]


@dataclass(frozen=True)
class Measurements:
    """Decoded measurements block 0x0080-0x00B0."""

    temperature: Optional[float]
    input_frequency: Optional[float]
    input_voltage: Dict[str, Optional[float]]
    output_voltage: Dict[str, Optional[float]]
    output_current: Dict[str, Optional[float]]
    output_real_power: Dict[str, Optional[int]]
    output_apparent_power: Dict[str, Optional[int]]
    output_load: Dict[str, Optional[int]]
    battery_runtime_seconds: Optional[int]
    battery_level: Optional[int]
    battery_voltage_positive: Optional[float]
    battery_voltage_negative: Optional[float]
    bypass_frequency: Optional[float]
    bypass_voltage: Optional[float]


@dataclass(frozen=True)
class DeviceConfiguration:
    """Decoded configuration block 0x00E0-0x00EF.

    ``nominal_battery_voltage_raw`` is a raw register value kept for
    diagnostics only (K-02); it is deliberately not exposed as a measurement.
    """

    rated_apparent_power: Optional[int]
    nominal_output_voltage: Optional[float]
    nominal_output_frequency: Optional[float]
    rated_active_power: Optional[int]
    load_segment_supported: Optional[bool]
    load_segment_count: Optional[int]
    nominal_battery_voltage_raw: Optional[int]


@dataclass(frozen=True)
class PowerWalkerSnapshot:
    """One complete decoded snapshot of the UPS."""

    identifiers: DeviceIdentifiers
    configuration: DeviceConfiguration
    identifiers_raw: Tuple[int, ...]
    configuration_raw: Tuple[int, ...]
    warnings_raw: Tuple[int, int, int]
    warnings: Dict[str, bool]
    status_raw: Tuple[int, ...]
    status: UpsStatus
    measurements_raw: Tuple[int, ...]
    measurements: Measurements
    fetched_at: str

    @property
    def active_warnings(self) -> Tuple[str, ...]:
        """Return active warning keys in register definition order."""
        return tuple(key for key, active in self.warnings.items() if active)


def _block_dict(block_name: str, block: Any, raw: Tuple[int, ...]) -> Dict[str, Any]:
    return {
        "name": block_name,
        "start": block.start,
        "start_hex": f"0x{block.start:04X}",
        "count": block.count,
        "raw": list(raw),
        "hex": [f"0x{value:04X}" for value in raw],
    }


def snapshot_to_dict(snapshot: PowerWalkerSnapshot) -> Dict[str, Any]:
    """Serialise a snapshot for diagnostics (pure, JSON-serialisable)."""
    return {
        "fetched_at": snapshot.fetched_at,
        "identifiers": {
            "manufacturer": snapshot.identifiers.manufacturer,
            "model": snapshot.identifiers.model,
            "firmware": snapshot.identifiers.firmware,
            "serial": snapshot.identifiers.serial,
        },
        "configuration": {
            "rated_apparent_power_va": snapshot.configuration.rated_apparent_power,
            "nominal_output_voltage_v": snapshot.configuration.nominal_output_voltage,
            "nominal_output_frequency_hz": snapshot.configuration.nominal_output_frequency,
            "rated_active_power_w": snapshot.configuration.rated_active_power,
            "load_segment_supported": snapshot.configuration.load_segment_supported,
            "load_segment_count": snapshot.configuration.load_segment_count,
            "nominal_battery_voltage_raw": snapshot.configuration.nominal_battery_voltage_raw,
            "nominal_battery_voltage_semantics": (
                "unconfirmed (K-02); raw register value only, not exposed as voltage"
            ),
        },
        "status": {
            "topology": snapshot.status.topology,
            "mode": snapshot.status.mode,
            "input_phases": snapshot.status.input_phases,
            "output_phases": snapshot.status.output_phases,
            "battery_status": snapshot.status.battery_status,
            "battery_test_result": snapshot.status.battery_test_result,
            "input_source": snapshot.status.input_source,
            "bypass_phases": snapshot.status.bypass_phases,
            "battery_cells": snapshot.status.battery_cells,
            "abm_status": snapshot.status.abm_status,
        },
        "warnings": {
            "raw": list(snapshot.warnings_raw),
            "raw_hex": [f"0x{value:04X}" for value in snapshot.warnings_raw],
            "flags": dict(snapshot.warnings),
            "active": list(snapshot.active_warnings),
        },
        "measurements": {
            "temperature_c": snapshot.measurements.temperature,
            "input_frequency_hz": snapshot.measurements.input_frequency,
            "input_voltage_v": dict(snapshot.measurements.input_voltage),
            "output_voltage_v": dict(snapshot.measurements.output_voltage),
            "output_current_a": dict(snapshot.measurements.output_current),
            "output_real_power_w": dict(snapshot.measurements.output_real_power),
            "output_apparent_power_va": dict(
                snapshot.measurements.output_apparent_power
            ),
            "output_load_percent": dict(snapshot.measurements.output_load),
            "battery_runtime_seconds": snapshot.measurements.battery_runtime_seconds,
            "battery_level_percent": snapshot.measurements.battery_level,
            "battery_voltage_positive_v": snapshot.measurements.battery_voltage_positive,
            "battery_voltage_negative_v": snapshot.measurements.battery_voltage_negative,
            "bypass_frequency_hz": snapshot.measurements.bypass_frequency,
            "bypass_voltage_v": snapshot.measurements.bypass_voltage,
        },
        "raw_blocks": {
            "identifiers": _block_dict(
                IDENTIFIERS_BLOCK.name, IDENTIFIERS_BLOCK, snapshot.identifiers_raw
            ),
            "configuration": _block_dict(
                CONFIGURATION_BLOCK.name,
                CONFIGURATION_BLOCK,
                snapshot.configuration_raw,
            ),
            "warnings": _block_dict(
                WARNINGS_BLOCK.name, WARNINGS_BLOCK, snapshot.warnings_raw
            ),
            "status": _block_dict(STATUS_BLOCK.name, STATUS_BLOCK, snapshot.status_raw),
            "measurements": _block_dict(
                MEASUREMENTS_BLOCK.name,
                MEASUREMENTS_BLOCK,
                snapshot.measurements_raw,
            ),
        },
    }
