"""Pure helpers shared by config/options flow, coordinator, entities and diagnostics."""

from __future__ import annotations

import ipaddress
import re
from typing import Any, Dict, Mapping, Optional

from .const import (
    COMMERCIAL_MODEL_NAMES,
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_UNIT_ID,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UNIT_ID,
    DOMAIN,
)

_HOST_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def is_valid_host(host: Any) -> bool:
    """Return True for an IPv4/IPv6 literal or a syntactically valid hostname."""
    if not isinstance(host, str):
        return False
    value = host.strip()
    if not value or len(value) > 253 or any(ch.isspace() for ch in value):
        return False
    if value != host or value.startswith("[") or value.endswith("]"):
        return False
    if any(token in value for token in ("://", "/", "\\", "@", "#", "?")):
        return False
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        pass
    if re.fullmatch(r"[0-9.]+", value):
        return False
    if value.endswith("."):
        value = value[:-1]
    labels = value.split(".")
    return bool(labels) and all(_HOST_LABEL.match(label) for label in labels)


def endpoint_key(host: str, port: int, unit_id: int) -> str:
    """Stable config-entry unique ID for a Modbus endpoint."""
    normalized_host = str(host).strip().lower().rstrip(".")
    return "%s:%s:%s" % (normalized_host, int(port), int(unit_id))


def commercial_model_name(raw_model: Optional[str]) -> Optional[str]:
    """Map a confirmed raw Modbus model code to its official marketing name.

    The raw register value is never overwritten; this helper is used only for
    device metadata. Unknown identifiers are returned unchanged.
    """
    if raw_model is None:
        return None
    key = str(raw_model).strip()
    if not key:
        return None
    return COMMERCIAL_MODEL_NAMES.get(key, key)


def canonical_entity_id(platform: str, key: str) -> str:
    """Stable language-independent entity ID for an integration entity.

    Home Assistant 2026.12 uses native-language object IDs for Polish UI, so
    relying on translated entity names would produce IDs such as
    ``sensor.powerwalker_ups_poziom_baterii`` and break the card's canonical
    defaults. Setting the entity ID explicitly keeps ``sensor.powerwalker_ups_*``
    and ``binary_sensor.powerwalker_ups_*`` stable regardless of UI language.
    """
    return "%s.%s_%s" % (platform, DOMAIN, key)


def normalize_connection_input(user_input: Mapping[str, Any]) -> Dict[str, Any]:
    """Normalise user input from the config/options flow."""
    host = str(user_input.get(CONF_HOST, "")).strip()
    name = str(user_input.get(CONF_NAME, DEFAULT_NAME)).strip() or DEFAULT_NAME
    return {
        CONF_HOST: host,
        CONF_PORT: int(user_input.get(CONF_PORT, DEFAULT_PORT)),
        CONF_UNIT_ID: int(user_input.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)),
        CONF_SCAN_INTERVAL: int(
            user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        ),
        CONF_NAME: name,
    }


def connection_settings(
    data: Mapping[str, Any],
    options: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Merge entry data/options with safe defaults."""
    config = {**dict(data), **dict(options or {})}
    name = str(config.get(CONF_NAME, DEFAULT_NAME)).strip() or DEFAULT_NAME
    return {
        CONF_HOST: str(config.get(CONF_HOST, "")),
        CONF_PORT: int(config.get(CONF_PORT, DEFAULT_PORT)),
        CONF_UNIT_ID: int(config.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)),
        CONF_SCAN_INTERVAL: int(config.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
        CONF_NAME: name,
    }
