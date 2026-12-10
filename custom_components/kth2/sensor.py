"""Read-only sensors exposing every readable KTH2 register."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KTH2ConfigEntry
from .const import CONF_ENABLE_DEVICE_INFO, DEFAULT_ENABLE_DEVICE_INFO
from .coordinator import KTH2Coordinator
from .entity import KTH2Entity, version_string

INFO_KEYS = {"device_model", "software_version", "device_name"}


def _ascii_pair(value: int | None) -> str | None:
    """Decode a two-byte register as printable ASCII, if possible."""
    if value is None:
        return None
    chars = [(value >> 8) & 0xFF, value & 0xFF]
    if all(32 <= char < 127 for char in chars):
        return "".join(chr(char) for char in chars)
    return None


def _hex16(value: int | None) -> str | None:
    """Format a 16-bit register as hex, tolerating a missing value."""
    return None if value is None else f"0x{value:04X}"


@dataclass(frozen=True, kw_only=True)
class KTH2SensorDescription(SensorEntityDescription):
    """Sensor description with a value extractor."""

    value_fn: Callable[[dict[str, Any]], Any]
    attributes_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


SENSORS: tuple[KTH2SensorDescription, ...] = (
    KTH2SensorDescription(
        key="temperature",
        translation_key="temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data["temperature"],
    ),
    KTH2SensorDescription(
        key="humidity",
        translation_key="humidity",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data["humidity"],
    ),
    KTH2SensorDescription(
        key="device_model",
        translation_key="device_model",
        icon="mdi:identifier",
        value_fn=lambda data: data["device_model_raw"],
        attributes_fn=lambda data: {
            "raw_hex": _hex16(data["device_model_raw"]),
            "ascii": _ascii_pair(data["device_model_raw"]),
        },
    ),
    KTH2SensorDescription(
        key="software_version",
        translation_key="software_version",
        icon="mdi:tag-text",
        value_fn=lambda data: version_string(data["software_version_raw"]),
        attributes_fn=lambda data: {
            "raw": data["software_version_raw"],
            "raw_hex": _hex16(data["software_version_raw"]),
        },
    ),
    KTH2SensorDescription(
        key="device_name",
        translation_key="device_name",
        icon="mdi:card-text",
        value_fn=lambda data: data["device_name"],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KTH2ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    config = {**entry.data, **entry.options}
    enable_info = config.get(CONF_ENABLE_DEVICE_INFO, DEFAULT_ENABLE_DEVICE_INFO)
    descriptions = [
        description
        for description in SENSORS
        if enable_info or description.key not in INFO_KEYS
    ]
    async_add_entities(KTH2Sensor(coordinator, description) for description in descriptions)


class KTH2Sensor(KTH2Entity, SensorEntity):
    """Representation of a KTH2 sensor."""

    entity_description: KTH2SensorDescription

    def __init__(
        self, coordinator: KTH2Coordinator, description: KTH2SensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)
