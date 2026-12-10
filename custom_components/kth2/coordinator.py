"""DataUpdateCoordinator for the KTH2 integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import KTH2ModbusClient
from .const import (
    CONF_POLL_INTERVAL_MS,
    DEFAULT_POLL_INTERVAL_MS,
    DOMAIN,
)

if TYPE_CHECKING:
    from . import KTH2ConfigEntry

_LOGGER = logging.getLogger(__name__)


class KTH2Coordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll all KTH2 registers at a user configurable interval."""

    config_entry: KTH2ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: KTH2ConfigEntry,
        client: KTH2ModbusClient,
    ) -> None:
        interval_ms = entry.options.get(
            CONF_POLL_INTERVAL_MS,
            entry.data.get(CONF_POLL_INTERVAL_MS, DEFAULT_POLL_INTERVAL_MS),
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(milliseconds=interval_ms),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.read_all()
        except Exception as err:
            # 如果是超时问题，等待 0.5 秒后重试一次，避免集成直接报错变不可用
            await asyncio.sleep(0.5)
            try:
                return await self.client.read_all()
            except Exception as retry_err:
                raise UpdateFailed(f"与 KTH2 设备通讯失败: {retry_err}") from retry_err