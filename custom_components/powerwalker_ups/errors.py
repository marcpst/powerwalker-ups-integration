"""Typed, Home Assistant-independent errors for the PowerWalker UPS integration."""

from __future__ import annotations


class PowerWalkerError(Exception):
    """Base class for all integration errors."""

    error_key = "unknown"


class PowerWalkerConnectionError(PowerWalkerError):
    """The UPS could not be reached or the TCP request failed."""

    error_key = "cannot_connect"


class PowerWalkerTimeoutError(PowerWalkerConnectionError):
    """The Modbus connection or a request timed out."""

    error_key = "timeout"


class PowerWalkerInvalidUnitError(PowerWalkerError):
    """No supported PowerWalker register map answered at the configured unit ID."""

    error_key = "invalid_unit_id"


class PowerWalkerProtocolError(PowerWalkerError):
    """The device returned an invalid or unexpected Modbus response."""

    error_key = "invalid_response"


class PowerWalkerMissingRegistersError(PowerWalkerProtocolError):
    """A required documented register block is missing or rejected."""

    error_key = "missing_registers"


class PowerWalkerUnsupportedDeviceError(PowerWalkerError):
    """The device identification does not match a confirmed supported UPS."""

    error_key = "unsupported_device"
