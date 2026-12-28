"""Read-only Modbus TCP poller for PowerWalker UPS.

This module has no Home Assistant imports. It owns the single shared
pymodbus client, a single asyncio lock and the only permitted operation:
Read Holding Registers (function 03). There are no write methods or write
code paths in this integration.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional, Tuple

from .const import (
    DEFAULT_MESSAGE_WAIT,
    DEFAULT_TIMEOUT,
    SUPPORTED_MANUFACTURERS,
    SUPPORTED_PROTOCOL_MODELS,
)
from .decoder import decode_identifiers, decode_snapshot
from .errors import (
    PowerWalkerConnectionError,
    PowerWalkerError,
    PowerWalkerInvalidUnitError,
    PowerWalkerMissingRegistersError,
    PowerWalkerProtocolError,
    PowerWalkerTimeoutError,
    PowerWalkerUnsupportedDeviceError,
)
from .models import DeviceIdentifiers, PowerWalkerSnapshot, UpsStatus
from .registers import (
    CONFIGURATION_BLOCK,
    CYCLIC_BLOCKS,
    IDENTIFIERS_BLOCK,
    MEASUREMENTS_BLOCK,
    STATUS_BLOCK,
    WARNINGS_BLOCK,
    RegisterBlock,
)

_LOGGER = logging.getLogger(__name__)


PowerWalkerModbusError = PowerWalkerError


def _is_timeout_error(err: Exception) -> bool:
    """Recognise built-in, asyncio and pymodbus timeout failures."""
    if isinstance(err, (TimeoutError, asyncio.TimeoutError)):
        return True
    name = type(err).__name__.lower()
    text = str(err).lower()
    return "timeout" in name or "timed out" in text or "timeout" in text


def validate_supported_identifiers(identifiers: DeviceIdentifiers) -> None:
    """Accept only the confirmed PowerWalker model/protocol identity."""
    manufacturer = " ".join(str(identifiers.manufacturer or "").split()).upper()
    protocol_model = " ".join(str(identifiers.model or "").split()).upper()
    if manufacturer not in SUPPORTED_MANUFACTURERS:
        raise PowerWalkerUnsupportedDeviceError(
            "Unsupported UPS manufacturer %r; supported: %s"
            % (identifiers.manufacturer, ", ".join(sorted(SUPPORTED_MANUFACTURERS)))
        )
    if protocol_model not in SUPPORTED_PROTOCOL_MODELS:
        raise PowerWalkerUnsupportedDeviceError(
            "Unsupported UPS protocol model %r; supported: %s"
            % (identifiers.model, ", ".join(sorted(SUPPORTED_PROTOCOL_MODELS)))
        )


def _utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def create_pymodbus_tcp_client(host: str, port: int, timeout: float) -> Any:
    """Create the pymodbus AsyncModbusTcpClient used in production."""
    from pymodbus.client import AsyncModbusTcpClient

    return AsyncModbusTcpClient(
        host,
        port=port,
        timeout=timeout,
        retries=0,
        reconnect_delay=0,
    )


def _response_is_error(response: Any) -> bool:
    for attr in ("isError", "is_error"):
        checker = getattr(response, attr, None)
        if callable(checker):
            return bool(checker())
    return False


async def _async_read_block(
    client: Any,
    block: RegisterBlock,
    unit_id: int,
    *,
    exception_error: Optional[type] = None,
    missing_error: Optional[type] = None,
) -> Tuple[int, ...]:
    """Read one register block with FC3 only and validate the response."""
    try:
        response = await client.read_holding_registers(
            address=block.start,
            count=block.count,
            device_id=unit_id,
        )
    except PowerWalkerError:
        raise
    except Exception as err:  # noqa: BLE001 - transport errors vary by pymodbus
        if _is_timeout_error(err):
            raise PowerWalkerTimeoutError(
                "Modbus timeout for %s at 0x%04X: %s" % (block.name, block.start, err)
            ) from err
        raise PowerWalkerConnectionError(
            "Modbus read failed for %s at 0x%04X: %s" % (block.name, block.start, err)
        ) from err

    if response is None:
        raise PowerWalkerProtocolError("Empty Modbus response for %s" % block.name)
    if _response_is_error(response):
        code = getattr(response, "exception_code", None)
        error_class = exception_error or missing_error or PowerWalkerProtocolError
        raise error_class("Modbus exception for %s (code %s)" % (block.name, code))
    registers = getattr(response, "registers", None)
    if registers is None or len(registers) != block.count:
        error_class = missing_error or PowerWalkerProtocolError
        raise error_class(
            "Unexpected register count for %s: expected %s, got %s"
            % (
                block.name,
                block.count,
                None if registers is None else len(registers),
            )
        )
    validated = []
    for value in registers:
        if not isinstance(value, int) or isinstance(value, bool):
            raise PowerWalkerProtocolError(
                "Non-integer register value in %s" % block.name
            )
        if value < 0 or value > 0xFFFF:
            raise PowerWalkerProtocolError(
                "Register value out of range in %s" % block.name
            )
        validated.append(value)
    return tuple(validated)


class PowerWalkerPoller:
    """Single-client, locked, read-only poller with static block caching."""

    def __init__(
        self,
        host: str,
        port: int,
        unit_id: int,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        message_wait: float = DEFAULT_MESSAGE_WAIT,
        client_factory: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.host = host
        self.port = port
        self.unit_id = unit_id
        self.timeout = timeout
        self.message_wait = message_wait
        self._client_factory = client_factory
        self._client: Optional[Any] = None
        self._lock = asyncio.Lock()
        self._identifiers_raw: Optional[Tuple[int, ...]] = None
        self._configuration_raw: Optional[Tuple[int, ...]] = None

        self.last_error: Optional[str] = None
        self.last_error_type: Optional[str] = None
        self.consecutive_failures = 0
        self.last_successful_update: Optional[str] = None
        self.last_read_blocks: Tuple[str, ...] = ()

    @property
    def static_loaded(self) -> bool:
        return self._identifiers_raw is not None and self._configuration_raw is not None

    def _create_client(self) -> Any:
        if self._client_factory is not None:
            return self._client_factory()
        return create_pymodbus_tcp_client(self.host, self.port, self.timeout)

    async def _async_get_client(self) -> Any:
        if self._client is None:
            self._client = self._create_client()
        if not getattr(self._client, "connected", False):
            try:
                connected = await self._client.connect()
            except Exception as err:  # noqa: BLE001 - transport errors vary
                if _is_timeout_error(err):
                    raise PowerWalkerTimeoutError(
                        "Timed out connecting to UPS at %s:%s: %s"
                        % (self.host, self.port, err)
                    ) from err
                raise PowerWalkerConnectionError(
                    "Could not connect to UPS at %s:%s: %s"
                    % (self.host, self.port, err)
                ) from err
            if not connected:
                raise PowerWalkerConnectionError(
                    "Could not connect to UPS at %s:%s" % (self.host, self.port)
                )
        return self._client

    def _close_client(self) -> None:
        client = self._client
        self._client = None
        if client is None:
            return
        try:
            client.close()
        except Exception:  # noqa: BLE001 - closing must never mask the error
            _LOGGER.debug("Error while closing Modbus client", exc_info=True)

    def _record_failure(self, err: Exception) -> None:
        self.last_error = str(err)
        self.last_error_type = type(err).__name__
        self.consecutive_failures += 1

    async def async_poll(self) -> PowerWalkerSnapshot:
        """Read three cyclic blocks (+ static blocks once) and decode."""
        async with self._lock:
            try:
                client = await self._async_get_client()
                reads = []
                if not self.static_loaded:
                    identifiers_raw = await _async_read_block(
                        client, IDENTIFIERS_BLOCK, self.unit_id
                    )
                    reads.append(IDENTIFIERS_BLOCK.name)
                    configuration_raw = await _async_read_block(
                        client, CONFIGURATION_BLOCK, self.unit_id
                    )
                    reads.append(CONFIGURATION_BLOCK.name)
                    self._identifiers_raw = identifiers_raw
                    self._configuration_raw = configuration_raw

                if self.message_wait > 0:
                    await asyncio.sleep(self.message_wait)

                cyclic_raw = []
                for block in CYCLIC_BLOCKS:
                    cyclic_raw.append(
                        await _async_read_block(client, block, self.unit_id)
                    )
                    reads.append(block.name)
                    if self.message_wait > 0:
                        await asyncio.sleep(self.message_wait)

                assert self._identifiers_raw is not None
                assert self._configuration_raw is not None
                snapshot = decode_snapshot(
                    self._identifiers_raw,
                    self._configuration_raw,
                    cyclic_raw[0],
                    cyclic_raw[1],
                    cyclic_raw[2],
                    _utc_now_iso(),
                )
            except PowerWalkerError as err:
                self._record_failure(err)
                self._close_client()
                raise
            except Exception as err:  # noqa: BLE001 - decode/protocol guard
                wrapped = PowerWalkerProtocolError(
                    "Invalid register data from UPS: %s" % err
                )
                self._record_failure(wrapped)
                self._close_client()
                raise wrapped from err

            self.last_error = None
            self.last_error_type = None
            self.consecutive_failures = 0
            self.last_successful_update = snapshot.fetched_at
            self.last_read_blocks = tuple(reads)
            return snapshot

    async def async_close(self) -> None:
        """Close the shared client safely."""
        async with self._lock:
            self._close_client()


async def async_probe_device(
    host: str,
    port: int,
    unit_id: int,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    client_factory: Optional[Callable[[], Any]] = None,
) -> Tuple[DeviceIdentifiers, UpsStatus]:
    """Validate identity and all required FC3 blocks, then close the client."""
    client = (
        client_factory()
        if client_factory is not None
        else create_pymodbus_tcp_client(host, port, timeout)
    )
    try:
        try:
            connected = await client.connect()
        except Exception as err:  # noqa: BLE001 - transport errors vary
            if _is_timeout_error(err):
                raise PowerWalkerTimeoutError(
                    "Timed out connecting to UPS at %s:%s: %s" % (host, port, err)
                ) from err
            raise PowerWalkerConnectionError(
                "Could not connect to UPS at %s:%s: %s" % (host, port, err)
            ) from err
        if not connected:
            raise PowerWalkerConnectionError(
                "Could not connect to UPS at %s:%s" % (host, port)
            )

        identifiers_raw = await _async_read_block(
            client,
            IDENTIFIERS_BLOCK,
            unit_id,
            exception_error=PowerWalkerInvalidUnitError,
        )
        identifiers = decode_identifiers(identifiers_raw)
        validate_supported_identifiers(identifiers)

        configuration_raw = await _async_read_block(
            client,
            CONFIGURATION_BLOCK,
            unit_id,
            missing_error=PowerWalkerMissingRegistersError,
        )
        warnings_raw = await _async_read_block(
            client,
            WARNINGS_BLOCK,
            unit_id,
            missing_error=PowerWalkerMissingRegistersError,
        )
        status_raw = await _async_read_block(
            client,
            STATUS_BLOCK,
            unit_id,
            missing_error=PowerWalkerMissingRegistersError,
        )
        measurements_raw = await _async_read_block(
            client,
            MEASUREMENTS_BLOCK,
            unit_id,
            missing_error=PowerWalkerMissingRegistersError,
        )
        snapshot = decode_snapshot(
            identifiers_raw,
            configuration_raw,
            warnings_raw,
            status_raw,
            measurements_raw,
            _utc_now_iso(),
        )
        return identifiers, snapshot.status
    except PowerWalkerError:
        raise
    except Exception as err:  # noqa: BLE001 - transport errors vary
        if _is_timeout_error(err):
            raise PowerWalkerTimeoutError(
                "Timed out probing UPS at %s:%s: %s" % (host, port, err)
            ) from err
        raise PowerWalkerConnectionError(
            "Could not connect to UPS at %s:%s: %s" % (host, port, err)
        ) from err
    finally:
        try:
            client.close()
        except Exception:  # noqa: BLE001 - never mask probe result
            _LOGGER.debug("Error while closing probe Modbus client", exc_info=True)
