"""Config and options flow for PowerWalker UPS."""

from __future__ import annotations

import logging
from typing import Any, Dict, Mapping, Optional

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback

from .const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_UNIT_ID,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DEFAULT_UNIT_ID,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    OFFICIAL_MODEL,
)
from .errors import (
    PowerWalkerConnectionError,
    PowerWalkerInvalidUnitError,
    PowerWalkerMissingRegistersError,
    PowerWalkerProtocolError,
    PowerWalkerTimeoutError,
    PowerWalkerUnsupportedDeviceError,
)
from .flow_helpers import (
    commercial_model_name,
    endpoint_key,
    is_valid_host,
    normalize_connection_input,
)
from .modbus_client import async_probe_device

_LOGGER = logging.getLogger(__name__)

PROBE_ERROR_KEYS = {
    PowerWalkerTimeoutError: "timeout",
    PowerWalkerInvalidUnitError: "invalid_unit_id",
    PowerWalkerUnsupportedDeviceError: "unsupported_device",
    PowerWalkerMissingRegistersError: "missing_registers",
    PowerWalkerConnectionError: "cannot_connect",
    PowerWalkerProtocolError: "invalid_response",
}


def _probe_error_key(err: Exception) -> str:
    for error_type, key in PROBE_ERROR_KEYS.items():
        if isinstance(err, error_type):
            return key
    return "unknown"


def _connection_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    """User-facing connection fields; polling is configured in Options Flow."""
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=str(defaults.get(CONF_HOST, ""))): str,
            vol.Required(
                CONF_PORT, default=int(defaults.get(CONF_PORT, DEFAULT_PORT))
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(
                CONF_UNIT_ID,
                default=int(defaults.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=247)),
        }
    )


def _options_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=int(defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
            ): vol.All(
                vol.Coerce(int),
                vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
            ),
        }
    )


class PowerWalkerUPSConfigFlow(ConfigFlow, domain=DOMAIN):
    """User config flow with read-only connection validation."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    async def async_step_user(
        self, user_input: Optional[Dict[str, Any]] = None
    ) -> ConfigFlowResult:
        errors: Dict[str, str] = {}
        defaults: Mapping[str, Any] = {
            CONF_HOST: "",
            CONF_PORT: DEFAULT_PORT,
            CONF_UNIT_ID: DEFAULT_UNIT_ID,
        }
        if user_input is not None:
            data = normalize_connection_input(user_input)
            data = {
                CONF_HOST: data[CONF_HOST],
                CONF_PORT: data[CONF_PORT],
                CONF_UNIT_ID: data[CONF_UNIT_ID],
            }
            if not is_valid_host(data[CONF_HOST]):
                errors[CONF_HOST] = "invalid_host"
            else:
                unique_id = endpoint_key(
                    data[CONF_HOST], data[CONF_PORT], data[CONF_UNIT_ID]
                )
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                try:
                    identifiers, _status = await async_probe_device(
                        data[CONF_HOST],
                        data[CONF_PORT],
                        data[CONF_UNIT_ID],
                        timeout=DEFAULT_TIMEOUT,
                    )
                except Exception as err:  # noqa: BLE001 - mapped for the form
                    key = _probe_error_key(err)
                    if key == "unknown":
                        _LOGGER.exception("Unexpected error probing PowerWalker UPS")
                    errors["base"] = key
                else:
                    model = commercial_model_name(identifiers.model) or OFFICIAL_MODEL
                    title = "%s (%s)" % (model, data[CONF_HOST])
                    return self.async_create_entry(title=title, data=data)
            defaults = data
        return self.async_show_form(
            step_id="user",
            data_schema=_connection_schema(defaults),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> "PowerWalkerUPSOptionsFlow":
        return PowerWalkerUPSOptionsFlow()


class PowerWalkerUPSOptionsFlow(OptionsFlowWithReload):
    """Options flow limited to the safe polling interval."""

    async def async_step_init(
        self, user_input: Optional[Dict[str, Any]] = None
    ) -> ConfigFlowResult:
        entry = self.config_entry
        current = {**entry.data, **(entry.options or {})}
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])},
            )
        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(current),
        )
