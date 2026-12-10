"""Writable number entities for the KTH2 offsets and Modbus address."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KTH2ConfigEntry
from .const import (
    CONF_ENABLE_WRITABLE,
    CONF_SLAVE_ID,
    DEFAULT_ENABLE_WRITABLE,
    REG_HUM_OFFSET,
    REG_SLAVE_ADDR,
    REG_TEMP_OFFSET,
)
from .coordinator import KTH2Coordinator
from .entity import KTH2Entity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class KTH2NumberDescription(NumberEntityDescription):
    """Number description with register mapping."""

    register: int
    value_fn: Callable[[dict[str, Any]], float | None]
    to_raw: Callable[[float], int]
    config_key: str | None = None
    config_value: Callable[[float], Any] | None = None


NUMBERS: tuple[KTH2NumberDescription, ...] = (
    KTH2NumberDescription(
        key="temperature_offset",
        translation_key="temperature_offset",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=-3276.8,
        native_max_value=3276.7,
        native_step=0.1,
        mode=NumberMode.BOX,
        icon="mdi:thermometer-plus",
        register=REG_TEMP_OFFSET,
        value_fn=lambda data: data["temperature_offset"],
        to_raw=lambda value: int(round(value * 10)),
    ),
    KTH2NumberDescription(
        key="humidity_offset",
        translation_key="humidity_offset",
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=-3276.8,
        native_max_value=3276.7,
        native_step=0.1,
        mode=NumberMode.BOX,
        icon="mdi:water-plus",
        register=REG_HUM_OFFSET,
        value_fn=lambda data: data["humidity_offset"],
        to_raw=lambda value: int(round(value * 10)),
    ),
    KTH2NumberDescription(
        key="slave_id",
        translation_key="slave_id",
        native_min_value=1,
        native_max_value=254,
        native_step=1,
        mode=NumberMode.BOX,
        icon="mdi:identifier",
        register=REG_SLAVE_ADDR,
        value_fn=lambda data: data["slave_id"],
        to_raw=lambda value: int(value),
        config_key=CONF_SLAVE_ID,
        config_value=lambda value: int(value),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KTH2ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    config = {**entry.data, **entry.options}
    if not config.get(CONF_ENABLE_WRITABLE, DEFAULT_ENABLE_WRITABLE):
        return
    coordinator = entry.runtime_data.coordinator
    async_add_entities(KTH2Number(coordinator, description) for description in NUMBERS)


class KTH2Number(KTH2Entity, NumberEntity):
    """A register that can be read and written directly from Home Assistant."""

    entity_description: KTH2NumberDescription

    def __init__(
        self, coordinator: KTH2Coordinator, description: KTH2NumberDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        return self.entity_description.value_fn(self.coordinator.data)

    async def async_set_native_value(self, value: float) -> None:
        """Write the value to the device register (function code 06)."""
        description = self.entity_description
        await self.coordinator.client.write_register(
            description.register, description.to_raw(value)
        )

        if description.config_key is None:
            await self.coordinator.async_request_refresh()
            return

        # Changing the Modbus address changes how we must reach the device.
        # Update the entry first; the entry update listener reloads the
        # integration with the new slave id.
        entry = self.coordinator.config_entry
        await asyncio.sleep(0.5)
        self.hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                description.config_key: description.config_value(value),  # type: ignore[misc]
            },
        )
