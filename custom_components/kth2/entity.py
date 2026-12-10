"""Shared entity base class for the KTH2 integration."""

from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_CONNECTION_TYPE,
    CONF_SERIAL_PORT,
    CONNECTION_SERIAL,
    DEFAULT_TCP_PORT,
    DOMAIN,
    MANUFACTURER,
    MODEL,
)
from .coordinator import KTH2Coordinator


def version_string(value: int | None) -> str | None:
    """Format a 16-bit firmware version register as major.minor."""
    if value is None:
        return None
    return f"{(value >> 8) & 0xFF}.{value & 0xFF}"


def connection_label(entry_data: dict[str, Any]) -> str:
    """Human readable endpoint for the fallback device name."""
    if entry_data.get(CONF_CONNECTION_TYPE) == CONNECTION_SERIAL:
        return str(entry_data.get(CONF_SERIAL_PORT, ""))
    return (
        f"{entry_data.get(CONF_HOST, '')}:"
        f"{entry_data.get(CONF_PORT, DEFAULT_TCP_PORT)}"
    )


class KTH2Entity(CoordinatorEntity[KTH2Coordinator]):
    """Base class tying entities to the device and the polling coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: KTH2Coordinator, key: str) -> None:
        super().__init__(coordinator)
        data: dict[str, Any] = coordinator.data or {}
        entry_data = coordinator.config_entry.data
        device_name = data.get("device_name") or (
            f"KTH2 温湿度传感器 ({connection_label(entry_data)})"
        )
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.config_entry.entry_id)},
            name=device_name,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=version_string(data.get("software_version_raw")),
        )
