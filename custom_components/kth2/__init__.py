"""The KTH2-R / KTH2-RL RS485 temperature and humidity sensor integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .client import async_build_client
from .const import PLATFORMS
from .coordinator import KTH2Coordinator

_LOGGER = logging.getLogger(__name__)


@dataclass
class KTH2RuntimeData:
    """Objects kept alive while the config entry is loaded."""

    coordinator: KTH2Coordinator


type KTH2ConfigEntry = ConfigEntry[KTH2RuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: KTH2ConfigEntry) -> None:
    """Set up KTH2 from a config entry using HA's shared Modbus connection."""
    client = await async_build_client(hass, entry)
    coordinator = KTH2Coordinator(hass, entry, client)
    
    # 针对首帧超时的网关，启动时增加一次重试
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        # 如果是首帧超时导致的失败，等待 1 秒后重试一次
        await asyncio.sleep(1.0)
        await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = KTH2RuntimeData(coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Options changes and changes to the device's serial settings both update
    # the entry, so a single listener handles reconnection in both cases.
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))


async def _async_update_listener(hass: HomeAssistant, entry: KTH2ConfigEntry) -> None:
    """Reload the entry so new settings take effect."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: KTH2ConfigEntry) -> None:
    """Unload a config entry; the shared unit is released automatically."""
    await hass.config_entries.async_unload_platforms(entry, PLATFORMS)