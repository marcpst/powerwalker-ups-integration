"""Central register map for the PowerWalker UPS Modbus TCP protocol.

All addresses are zero-based Modbus PDU addresses and are identical to the
hexadecimal address indices in the PowerWalker protocol document.

Never add or subtract one from these values. The single model used by this
integration is: documentation hex index == PDU address == HA / pymodbus
address. Device register numbers that count from one (for example 113 for
0x0070) must not be passed to the library.

Only read holding registers (function 03) for the documented read areas are
defined here. The control area (0x00F0, 0x0100-0x0103) is intentionally not
implemented: this integration must never write to the UPS.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

INVALID_REGISTER = 0xFFFF


@dataclass(frozen=True)
class RegisterBlock:
    """A contiguous holding-register read block."""

    name: str
    start: int
    count: int

    @property
    def end(self) -> int:
        return self.start + self.count - 1


# Blocks read once during setup and cached by the coordinator.
IDENTIFIERS_BLOCK = RegisterBlock("identifiers", 0x0000, 0x0040)
CONFIGURATION_BLOCK = RegisterBlock("configuration", 0x00E0, 0x0010)

# Blocks read cyclically by the coordinator: exactly three FC3 requests.
WARNINGS_BLOCK = RegisterBlock("warnings", 0x0060, 0x0003)
STATUS_BLOCK = RegisterBlock("status", 0x0070, 0x0005)
MEASUREMENTS_BLOCK = RegisterBlock("measurements", 0x0080, 0x0031)

STATIC_BLOCKS: Tuple[RegisterBlock, ...] = (IDENTIFIERS_BLOCK, CONFIGURATION_BLOCK)
CYCLIC_BLOCKS: Tuple[RegisterBlock, ...] = (
    WARNINGS_BLOCK,
    STATUS_BLOCK,
    MEASUREMENTS_BLOCK,
)

# ---------------------------------------------------------------------------
# Identifiers (0x0000-0x003F)
# ---------------------------------------------------------------------------
MANUFACTURER_REGISTER = 0x0000
MANUFACTURER_LENGTH = 0x0010
MODEL_REGISTER = 0x0010
MODEL_LENGTH = 0x0020
FIRMWARE_REGISTER = 0x0030
FIRMWARE_LENGTH = 0x0008
SERIAL_REGISTER = 0x0038
SERIAL_LENGTH = 0x0008

# ---------------------------------------------------------------------------
# Status (0x0070-0x0074)
# ---------------------------------------------------------------------------
REG_STATUS = 0x0070
REG_PHASE_COUNTS = 0x0071
REG_BATTERY_STATUS = 0x0072
REG_INPUT_SOURCE = 0x0073
REG_BATTERY_CELLS_AND_ABM = 0x0074

UPS_TOPOLOGY_VALUES: Dict[int, str] = {
    0: "online",
    1: "offline",
}

UPS_MODE_VALUES: Dict[int, str] = {
    1: "power_on",
    2: "stand_by",
    3: "bypass",
    4: "line",
    5: "battery",
    6: "battery_test",
    7: "reserve",
    8: "converter",
    9: "eco",
    10: "shutdown",
    11: "on_booster",
    12: "on_reducer",
    13: "other",
}

BATTERY_STATUS_VALUES: Dict[int, str] = {
    1: "reserve",
    2: "normal",
    3: "low",
    4: "depleted",
    5: "discharging",
    6: "failure",
}

BATTERY_TEST_RESULT_VALUES: Dict[int, str] = {
    1: "idle",
    2: "processing",
    3: "no_failure",
    4: "failure_or_warning",
    5: "reserve",
    6: "test_cancel",
}

ABM_STATUS_VALUES: Dict[int, str] = {
    1: "charge",
    2: "float",
    3: "rest",
    4: "discharge",
    5: "disable",
}

# ---------------------------------------------------------------------------
# Warnings (0x0060-0x0062)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WarningDefinition:
    """One documented warning bit."""

    key: str
    register: int
    mask: int
    severity: str
    icon: str


WARNING_DEFINITIONS: Tuple[WarningDefinition, ...] = (
    WarningDefinition(
        "warning_power_failure", 0x0060, 0x8000, "problem", "mdi:power-plug-off"
    ),
    WarningDefinition(
        "warning_low_battery", 0x0060, 0x4000, "problem", "mdi:battery-low"
    ),
    WarningDefinition(
        "warning_ups_failed", 0x0060, 0x2000, "problem", "mdi:alert-circle"
    ),
    WarningDefinition("warning_on_battery", 0x0060, 0x1000, "info", "mdi:battery"),
    WarningDefinition(
        "warning_battery_test_in_progress",
        0x0060,
        0x0800,
        "info",
        "mdi:progress-clock",
    ),
    WarningDefinition(
        "warning_bypass_active", 0x0060, 0x0400, "info", "mdi:swap-horizontal"
    ),
    WarningDefinition(
        "warning_communication_lost",
        0x0060,
        0x0200,
        "problem",
        "mdi:lan-disconnect",
    ),
    WarningDefinition(
        "warning_going_shutdown", 0x0060, 0x0100, "problem", "mdi:power-standby"
    ),
    WarningDefinition(
        "warning_overtemperature",
        0x0060,
        0x0010,
        "problem",
        "mdi:thermometer-alert",
    ),
    WarningDefinition("warning_overload", 0x0060, 0x0008, "problem", "mdi:speedometer"),
    WarningDefinition(
        "warning_epo_active", 0x0061, 0x0400, "problem", "mdi:stop-circle"
    ),
    WarningDefinition(
        "warning_main_neutral_loss", 0x0061, 0x0100, "problem", "mdi:flash-alert"
    ),
    WarningDefinition(
        "warning_main_phase_error", 0x0061, 0x0080, "problem", "mdi:sine-wave"
    ),
    WarningDefinition(
        "warning_site_fault", 0x0061, 0x0040, "problem", "mdi:home-alert"
    ),
    WarningDefinition(
        "warning_bypass_abnormal",
        0x0061,
        0x0020,
        "problem",
        "mdi:swap-horizontal",
    ),
    WarningDefinition(
        "warning_bypass_phase_error",
        0x0061,
        0x0010,
        "problem",
        "mdi:sine-wave",
    ),
    WarningDefinition(
        "warning_battery_open", 0x0061, 0x0008, "problem", "mdi:battery-off"
    ),
    WarningDefinition(
        "warning_battery_overcharge",
        0x0061,
        0x0004,
        "problem",
        "mdi:battery-plus",
    ),
    WarningDefinition(
        "warning_overload_warning",
        0x0062,
        0x8000,
        "problem",
        "mdi:speedometer",
    ),
    WarningDefinition("warning_fan_lock", 0x0062, 0x4000, "problem", "mdi:fan-off"),
    WarningDefinition(
        "warning_maintain_cover_open",
        0x0062,
        0x2000,
        "problem",
        "mdi:door-open",
    ),
    WarningDefinition(
        "warning_charger_fault",
        0x0062,
        0x1000,
        "problem",
        "mdi:battery-charging-off",
    ),
)

WARNING_BY_KEY: Dict[str, WarningDefinition] = {
    definition.key: definition for definition in WARNING_DEFINITIONS
}

# ---------------------------------------------------------------------------
# Measurements (0x0080-0x00B0)
# ---------------------------------------------------------------------------
PHASES: Tuple[str, ...] = ("r", "s", "t")

REG_TEMPERATURE = 0x0080
REG_INPUT_FREQUENCY_R = 0x0081

INPUT_VOLTAGE_REGISTERS: Dict[str, int] = {
    "r": 0x0084,
    "s": 0x0085,
    "t": 0x0086,
}
OUTPUT_VOLTAGE_REGISTERS: Dict[str, int] = {
    "r": 0x0093,
    "s": 0x0094,
    "t": 0x0095,
}
OUTPUT_CURRENT_REGISTERS: Dict[str, int] = {
    "r": 0x0099,
    "s": 0x009A,
    "t": 0x009B,
}
OUTPUT_REAL_POWER_REGISTERS: Dict[str, int] = {
    "r": 0x009C,
    "s": 0x009D,
    "t": 0x009E,
}
OUTPUT_APPARENT_POWER_REGISTERS: Dict[str, int] = {
    "r": 0x009F,
    "s": 0x00A0,
    "t": 0x00A1,
}
OUTPUT_LOAD_REGISTERS: Dict[str, int] = {
    "r": 0x00A2,
    "s": 0x00A3,
    "t": 0x00A4,
}

REG_RUNTIME_MINUTES = 0x00A5
REG_RUNTIME_SECONDS = 0x00A6
REG_BATTERY_LEVEL = 0x00A9
REG_BATTERY_VOLTAGE_POSITIVE = 0x00AA
REG_BATTERY_VOLTAGE_NEGATIVE = 0x00AB
REG_BYPASS_FREQUENCY_R = 0x00AD
REG_BYPASS_VOLTAGE_R = 0x00B0

# ---------------------------------------------------------------------------
# Configuration (0x00E0-0x00EF)
# ---------------------------------------------------------------------------
REG_CONFIG_RATED_APPARENT_POWER = 0x00E1
# K-02: semantics of 0x00E2 are not confirmed (raw 20 * 0.1 V = 2.0 V does
# not match the measured battery voltage). It is kept in diagnostics as a
# raw register value only and never exposed as a voltage entity.
REG_CONFIG_NOMINAL_BATTERY_VOLTAGE_RAW = 0x00E2
REG_CONFIG_NOMINAL_OUTPUT_VOLTAGE = 0x00E4
REG_CONFIG_NOMINAL_OUTPUT_FREQUENCY = 0x00E5
REG_CONFIG_RATED_ACTIVE_POWER = 0x00E6
REG_CONFIG_LOAD_SEGMENT_SUPPORT = 0x00EB
REG_CONFIG_LOAD_SEGMENT_COUNT = 0x00EC
