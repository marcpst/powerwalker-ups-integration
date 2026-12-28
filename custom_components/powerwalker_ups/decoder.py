"""Decoders for PowerWalker UPS register blocks.

This module is pure Python (no Home Assistant imports) and is covered by
standard-library unit tests.
"""

from __future__ import annotations

from typing import Dict, Iterable, Optional, Sequence, Tuple

from .models import (
    DeviceConfiguration,
    DeviceIdentifiers,
    Measurements,
    PowerWalkerSnapshot,
    UpsStatus,
)
from .registers import (
    ABM_STATUS_VALUES,
    BATTERY_STATUS_VALUES,
    BATTERY_TEST_RESULT_VALUES,
    CONFIGURATION_BLOCK,
    FIRMWARE_LENGTH,
    FIRMWARE_REGISTER,
    IDENTIFIERS_BLOCK,
    INPUT_VOLTAGE_REGISTERS,
    INVALID_REGISTER,
    MANUFACTURER_LENGTH,
    MANUFACTURER_REGISTER,
    MEASUREMENTS_BLOCK,
    MODEL_LENGTH,
    MODEL_REGISTER,
    OUTPUT_APPARENT_POWER_REGISTERS,
    OUTPUT_CURRENT_REGISTERS,
    OUTPUT_LOAD_REGISTERS,
    OUTPUT_REAL_POWER_REGISTERS,
    OUTPUT_VOLTAGE_REGISTERS,
    PHASES,
    REG_BATTERY_CELLS_AND_ABM,
    REG_BATTERY_LEVEL,
    REG_BATTERY_STATUS,
    REG_BATTERY_VOLTAGE_NEGATIVE,
    REG_BATTERY_VOLTAGE_POSITIVE,
    REG_BYPASS_FREQUENCY_R,
    REG_BYPASS_VOLTAGE_R,
    REG_CONFIG_LOAD_SEGMENT_COUNT,
    REG_CONFIG_LOAD_SEGMENT_SUPPORT,
    REG_CONFIG_NOMINAL_BATTERY_VOLTAGE_RAW,
    REG_CONFIG_NOMINAL_OUTPUT_FREQUENCY,
    REG_CONFIG_NOMINAL_OUTPUT_VOLTAGE,
    REG_CONFIG_RATED_ACTIVE_POWER,
    REG_CONFIG_RATED_APPARENT_POWER,
    REG_INPUT_FREQUENCY_R,
    REG_INPUT_SOURCE,
    REG_PHASE_COUNTS,
    REG_RUNTIME_MINUTES,
    REG_RUNTIME_SECONDS,
    REG_STATUS,
    REG_TEMPERATURE,
    SERIAL_LENGTH,
    SERIAL_REGISTER,
    STATUS_BLOCK,
    UPS_MODE_VALUES,
    UPS_TOPOLOGY_VALUES,
    WARNING_DEFINITIONS,
    WARNINGS_BLOCK,
)


def _require_length(registers: Sequence[int], block: object) -> None:
    expected = getattr(block, "count")
    if len(registers) != expected:
        raise ValueError(
            "Expected %s registers for %s block, got %s"
            % (expected, getattr(block, "name"), len(registers))
        )


def _word(registers: Sequence[int], block: object, address: int) -> int:
    start = getattr(block, "start")
    value = registers[address - start]
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError("Register value at 0x%04X is not an int" % address)
    if value < 0 or value > 0xFFFF:
        raise ValueError("Register value at 0x%04X out of range" % address)
    return value


def _split_word(value: int) -> Tuple[int, int]:
    return (value >> 8) & 0xFF, value & 0xFF


def decode_ascii(registers: Iterable[int]) -> Optional[str]:
    """Decode a NUL-terminated ASCII field, stopping at invalid bytes.

    The device model field contains uninitialised garbage after the first NUL
    byte; values below ASCII 32 or above ASCII 123 are invalid according to the
    protocol document and terminate decoding as well.
    """
    chars = []
    for register in registers:
        if not isinstance(register, int) or register < 0 or register > 0xFFFF:
            return "".join(chars).strip() or None
        for byte in ((register >> 8) & 0xFF, register & 0xFF):
            if byte == 0:
                return "".join(chars).strip() or None
            if 32 <= byte <= 123:
                chars.append(chr(byte))
            else:
                return "".join(chars).strip() or None
    return "".join(chars).strip() or None


def _ascii_field(
    registers: Sequence[int], block: object, start: int, length: int
) -> Optional[str]:
    offset = start - getattr(block, "start")
    return decode_ascii(registers[offset : offset + length])


def decode_identifiers(registers: Sequence[int]) -> DeviceIdentifiers:
    """Decode the 64-register identifiers block (0x0000-0x003F)."""
    _require_length(registers, IDENTIFIERS_BLOCK)
    return DeviceIdentifiers(
        manufacturer=_ascii_field(
            registers, IDENTIFIERS_BLOCK, MANUFACTURER_REGISTER, MANUFACTURER_LENGTH
        ),
        model=_ascii_field(registers, IDENTIFIERS_BLOCK, MODEL_REGISTER, MODEL_LENGTH),
        firmware=_ascii_field(
            registers, IDENTIFIERS_BLOCK, FIRMWARE_REGISTER, FIRMWARE_LENGTH
        ),
        serial=_ascii_field(
            registers, IDENTIFIERS_BLOCK, SERIAL_REGISTER, SERIAL_LENGTH
        ),
    )


def _enum_value(mapping: Dict[int, str], raw: int) -> Optional[str]:
    return mapping.get(raw)


def _phase_count(raw: int) -> Optional[int]:
    if 1 <= raw <= 3:
        return raw
    return None


def _byte_count(raw: int) -> Optional[int]:
    if 0 < raw <= 0xFF:
        return raw
    return None


def decode_status(registers: Sequence[int]) -> UpsStatus:
    """Decode the 5-register status block (0x0070-0x0074)."""
    _require_length(registers, STATUS_BLOCK)
    status_word = _word(registers, STATUS_BLOCK, REG_STATUS)
    topology_raw, mode_raw = _split_word(status_word)

    phase_word = _word(registers, STATUS_BLOCK, REG_PHASE_COUNTS)
    input_phases_raw, output_phases_raw = _split_word(phase_word)

    battery_word = _word(registers, STATUS_BLOCK, REG_BATTERY_STATUS)
    battery_status_raw, battery_test_raw = _split_word(battery_word)

    source_word = _word(registers, STATUS_BLOCK, REG_INPUT_SOURCE)
    input_source_raw, bypass_phases_raw = _split_word(source_word)

    cells_word = _word(registers, STATUS_BLOCK, REG_BATTERY_CELLS_AND_ABM)
    battery_cells_raw, abm_raw = _split_word(cells_word)

    input_source: Optional[int] = None
    if 1 <= input_source_raw <= 2:
        input_source = input_source_raw

    return UpsStatus(
        topology=_enum_value(UPS_TOPOLOGY_VALUES, topology_raw),
        mode=_enum_value(UPS_MODE_VALUES, mode_raw),
        input_phases=_phase_count(input_phases_raw),
        output_phases=_phase_count(output_phases_raw),
        battery_status=_enum_value(BATTERY_STATUS_VALUES, battery_status_raw),
        battery_test_result=_enum_value(BATTERY_TEST_RESULT_VALUES, battery_test_raw),
        input_source=input_source,
        bypass_phases=_phase_count(bypass_phases_raw),
        battery_cells=_byte_count(battery_cells_raw),
        abm_status=_enum_value(ABM_STATUS_VALUES, abm_raw),
    )


def decode_warnings(registers: Sequence[int]) -> Dict[str, bool]:
    """Decode all 22 documented warning bits from 0x0060-0x0062."""
    _require_length(registers, WARNINGS_BLOCK)
    result: Dict[str, bool] = {}
    for definition in WARNING_DEFINITIONS:
        word = _word(registers, WARNINGS_BLOCK, definition.register)
        result[definition.key] = bool(word & definition.mask)
    return result


def _tenth(registers: Sequence[int], address: int) -> Optional[float]:
    raw = _word(registers, MEASUREMENTS_BLOCK, address)
    if raw == INVALID_REGISTER:
        return None
    return round(raw / 10.0, 1)


def _hundred(registers: Sequence[int], address: int) -> Optional[int]:
    raw = _word(registers, MEASUREMENTS_BLOCK, address)
    if raw == INVALID_REGISTER:
        return None
    return raw * 100


def _percent(registers: Sequence[int], address: int) -> Optional[int]:
    raw = _word(registers, MEASUREMENTS_BLOCK, address)
    if raw == INVALID_REGISTER:
        return None
    return raw


def _phase_tenth(
    registers: Sequence[int], register_map: Dict[str, int]
) -> Dict[str, Optional[float]]:
    return {phase: _tenth(registers, register_map[phase]) for phase in PHASES}


def _phase_hundred(
    registers: Sequence[int], register_map: Dict[str, int]
) -> Dict[str, Optional[int]]:
    return {phase: _hundred(registers, register_map[phase]) for phase in PHASES}


def _phase_percent(
    registers: Sequence[int], register_map: Dict[str, int]
) -> Dict[str, Optional[int]]:
    return {phase: _percent(registers, register_map[phase]) for phase in PHASES}


def decode_measurements(registers: Sequence[int]) -> Measurements:
    """Decode the 49-register measurements block (0x0080-0x00B0)."""
    _require_length(registers, MEASUREMENTS_BLOCK)

    runtime_minutes = _word(registers, MEASUREMENTS_BLOCK, REG_RUNTIME_MINUTES)
    runtime_seconds = _word(registers, MEASUREMENTS_BLOCK, REG_RUNTIME_SECONDS)
    if runtime_minutes == INVALID_REGISTER or runtime_seconds == INVALID_REGISTER:
        runtime_total: Optional[int] = None
    else:
        runtime_total = runtime_minutes * 60 + runtime_seconds

    battery_level_raw = _word(registers, MEASUREMENTS_BLOCK, REG_BATTERY_LEVEL)
    battery_level: Optional[int] = None
    if battery_level_raw != INVALID_REGISTER:
        battery_level = battery_level_raw

    return Measurements(
        temperature=_tenth(registers, REG_TEMPERATURE),
        input_frequency=_tenth(registers, REG_INPUT_FREQUENCY_R),
        input_voltage=_phase_tenth(registers, INPUT_VOLTAGE_REGISTERS),
        output_voltage=_phase_tenth(registers, OUTPUT_VOLTAGE_REGISTERS),
        output_current=_phase_tenth(registers, OUTPUT_CURRENT_REGISTERS),
        output_real_power=_phase_hundred(registers, OUTPUT_REAL_POWER_REGISTERS),
        output_apparent_power=_phase_hundred(
            registers, OUTPUT_APPARENT_POWER_REGISTERS
        ),
        output_load=_phase_percent(registers, OUTPUT_LOAD_REGISTERS),
        battery_runtime_seconds=runtime_total,
        battery_level=battery_level,
        battery_voltage_positive=_tenth(registers, REG_BATTERY_VOLTAGE_POSITIVE),
        battery_voltage_negative=_tenth(registers, REG_BATTERY_VOLTAGE_NEGATIVE),
        bypass_frequency=_tenth(registers, REG_BYPASS_FREQUENCY_R),
        bypass_voltage=_tenth(registers, REG_BYPASS_VOLTAGE_R),
    )


def _config_word(registers: Sequence[int], address: int) -> Optional[int]:
    raw = _word(registers, CONFIGURATION_BLOCK, address)
    if raw == INVALID_REGISTER:
        return None
    return raw


def decode_configuration(registers: Sequence[int]) -> DeviceConfiguration:
    """Decode the 16-register configuration block (0x00E0-0x00EF)."""
    _require_length(registers, CONFIGURATION_BLOCK)

    apparent_raw = _config_word(registers, REG_CONFIG_RATED_APPARENT_POWER)
    active_raw = _config_word(registers, REG_CONFIG_RATED_ACTIVE_POWER)
    nominal_voltage_raw = _config_word(registers, REG_CONFIG_NOMINAL_OUTPUT_VOLTAGE)
    nominal_frequency_raw = _config_word(registers, REG_CONFIG_NOMINAL_OUTPUT_FREQUENCY)
    load_support_raw = _config_word(registers, REG_CONFIG_LOAD_SEGMENT_SUPPORT)
    load_count_raw = _config_word(registers, REG_CONFIG_LOAD_SEGMENT_COUNT)

    return DeviceConfiguration(
        rated_apparent_power=(None if apparent_raw is None else apparent_raw * 100),
        nominal_output_voltage=(
            None
            if nominal_voltage_raw is None
            else round(nominal_voltage_raw / 10.0, 1)
        ),
        nominal_output_frequency=(
            None
            if nominal_frequency_raw is None
            else round(nominal_frequency_raw / 10.0, 1)
        ),
        rated_active_power=None if active_raw is None else active_raw * 100,
        load_segment_supported=(
            None if load_support_raw is None else bool(load_support_raw)
        ),
        load_segment_count=load_count_raw,
        nominal_battery_voltage_raw=_config_word(
            registers, REG_CONFIG_NOMINAL_BATTERY_VOLTAGE_RAW
        ),
    )


def decode_snapshot(
    identifiers_raw: Sequence[int],
    configuration_raw: Sequence[int],
    warnings_raw: Sequence[int],
    status_raw: Sequence[int],
    measurements_raw: Sequence[int],
    fetched_at: str,
) -> PowerWalkerSnapshot:
    """Decode all blocks into one immutable snapshot."""
    identifiers = decode_identifiers(identifiers_raw)
    configuration = decode_configuration(configuration_raw)
    warnings = decode_warnings(warnings_raw)
    status = decode_status(status_raw)
    measurements = decode_measurements(measurements_raw)
    warnings_tuple = tuple(int(value) for value in warnings_raw)
    if len(warnings_tuple) != 3:
        raise ValueError("Warnings block must contain exactly 3 registers")
    typed_warnings: Tuple[int, int, int] = (
        warnings_tuple[0],
        warnings_tuple[1],
        warnings_tuple[2],
    )
    return PowerWalkerSnapshot(
        identifiers=identifiers,
        configuration=configuration,
        identifiers_raw=tuple(int(value) for value in identifiers_raw),
        configuration_raw=tuple(int(value) for value in configuration_raw),
        warnings_raw=typed_warnings,
        warnings=warnings,
        status_raw=tuple(int(value) for value in status_raw),
        status=status,
        measurements_raw=tuple(int(value) for value in measurements_raw),
        measurements=measurements,
        fetched_at=fetched_at,
    )
