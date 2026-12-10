"""Writable select entities for baud rate and serial parity."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KTH2ConfigEntry
from .const import (
    BAUD_RATES,
    CONF_BAUD_RATE,
    CONF_ENABLE_WRITABLE,
    CONF_PARITY,
    DEFAULT_ENABLE_WRITABLE,
    PARITY_MODES,
    PARITY_TO_REG,
    REG_BAUD_RATE,
    REG_PARITY,
)
from .coordinator import KTH2Coordinator
from .entity import KTH2Entity


@dataclass(frozen=True, kw_only=True)
class KTH2SelectDescription(SelectEntityDescription):
    """Select description with register and config mappings."""

    register: int
    index_key: str
    to_register: Callable[[str], int]
    config_key: str
    config_value: Callable[[str], Any]


SELECTS: tuple[KTH2SelectDescription, ...] = (
    KTH2SelectDescription(
        key="baud_rate",
        translation_key="baud_rate",
        icon="mdi:speedometer",
        options=tuple(str(rate) for rate in BAUD_RATES),
        register=REG_BAUD_RATE,
        index_key="baud_rate_index",
        to_register=lambda option: BAUD_RATES.index(int(option)),
        config_key=CONF_BAUD_RATE,
        config_value=lambda option: int(option),
    ),
    KTH2SelectDescription(
        key="parity",
        translation_key="parity",
        icon="mdi:alpha-p-circle-outline",
        options=PARITY_MODES,
        register=REG_PARITY,
        index_key="parity_index",
        to_register=lambda option: PARITY_TO_REG[option],
        config_key=CONF_PARITY,
        config_value=lambda option: option,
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
    async_add_entities(KTH2Select(coordinator, description) for description in SELECTS)


class KTH2Select(KTH2Entity, SelectEntity):
    """A device setting exposed as a dropdown."""

    entity_description: KTH2SelectDescription

    def __init__(
        self, coordinator: KTH2Coordinator, description: KTH2SelectDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def current_option(self) -> str | None:
        index = self.coordinator.data[self.entity_description.index_key]
        options = self.entity_description.options
        if index is None or not isinstance(index, int) or not 0 <= index < len(options):
            return None
        return options[index]

    async def async_select_option(self, option: str) -> None:
        """Write the new setting, then reconnect with the new serial parameters."""
        description = self.entity_description
        await self.coordinator.client.write_register(
            description.register, description.to_register(option)
        )

        # The device applies the new serial parameters immediately.  Give it a
        # moment to finish the echo response, then let the update listener
        # reload the entry with the new configuration.
        await asyncio.sleep(0.5)
        entry = self.coordinator.config_entry
        self.hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, description.config_key: description.config_value(option)},
        )
