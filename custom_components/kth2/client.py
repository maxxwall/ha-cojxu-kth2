"""Client for KTH2 and compatible Modbus temperature/humidity sensors.

Uses Home Assistant's shared Modbus connection. Three transports are supported:
MODBUS TCP / protocol gateway, RTU over TCP (serial device server) and a local
RS485 serial port. The register map is UI-configurable so other sensors can be
read; it defaults to the KTH2 manual (table 2-2).

All I/O is async and handled by the shared unit; this module only maps the
device registers.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import struct
from typing import Any

from homeassistant.components.modbus.connection import async_get_unit
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from modbus_connection import ModbusSerialParams, ModbusTcpParams, ModbusUnit

from .const import (
    CONF_BAUD_RATE,
    CONF_CONNECTION_TYPE,
    CONF_ENABLE_DEVICE_INFO,
    CONF_ENABLE_WRITABLE,
    CONF_HUMIDITY_REGISTER,
    CONF_HUMIDITY_SCALE,
    CONF_HUMIDITY_SIGNED,
    CONF_PARITY,
    CONF_REGISTER_TYPE,
    CONF_SERIAL_PORT,
    CONF_SLAVE_ID,
    CONF_TEMPERATURE_REGISTER,
    CONF_TEMPERATURE_SCALE,
    CONF_TEMPERATURE_SIGNED,
    CONNECTION_RTU_OVER_TCP,
    CONNECTION_SERIAL,
    CONNECTION_TCP,
    DEFAULT_BAUD_RATE,
    DEFAULT_ENABLE_DEVICE_INFO,
    DEFAULT_ENABLE_WRITABLE,
    DEFAULT_HUMIDITY_REGISTER,
    DEFAULT_HUMIDITY_SCALE,
    DEFAULT_HUMIDITY_SIGNED,
    DEFAULT_PARITY,
    DEFAULT_REGISTER_TYPE,
    DEFAULT_TCP_PORT,
    DEFAULT_TEMPERATURE_REGISTER,
    DEFAULT_TEMPERATURE_SCALE,
    DEFAULT_TEMPERATURE_SIGNED,
    PARITY_TO_HA,
    REG_DEVICE_MODEL,
    REG_DEVICE_NAME,
    REG_DEVICE_NAME_LEN,
    REG_SLAVE_ADDR,
)

_LOGGER = logging.getLogger(__name__)


class KTH2ModbusError(Exception):
    """Raised when a Modbus request fails."""


@dataclass(frozen=True)
class DeviceConfig:
    """UI-configurable register map for a KTH2 or compatible sensor."""

    temperature_register: int
    humidity_register: int
    temperature_scale: float
    humidity_scale: float
    temperature_signed: bool
    humidity_signed: bool
    register_type: str
    enable_device_info: bool
    enable_writable: bool

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeviceConfig:
        """Build a config from a config entry, defaulting to KTH2 registers."""
        return cls(
            temperature_register=int(
                data.get(CONF_TEMPERATURE_REGISTER, DEFAULT_TEMPERATURE_REGISTER)
            ),
            humidity_register=int(
                data.get(CONF_HUMIDITY_REGISTER, DEFAULT_HUMIDITY_REGISTER)
            ),
            temperature_scale=float(
                data.get(CONF_TEMPERATURE_SCALE, DEFAULT_TEMPERATURE_SCALE)
            ),
            humidity_scale=float(
                data.get(CONF_HUMIDITY_SCALE, DEFAULT_HUMIDITY_SCALE)
            ),
            temperature_signed=bool(
                data.get(CONF_TEMPERATURE_SIGNED, DEFAULT_TEMPERATURE_SIGNED)
            ),
            humidity_signed=bool(
                data.get(CONF_HUMIDITY_SIGNED, DEFAULT_HUMIDITY_SIGNED)
            ),
            register_type=str(data.get(CONF_REGISTER_TYPE, DEFAULT_REGISTER_TYPE)),
            enable_device_info=bool(
                data.get(CONF_ENABLE_DEVICE_INFO, DEFAULT_ENABLE_DEVICE_INFO)
            ),
            enable_writable=bool(
                data.get(CONF_ENABLE_WRITABLE, DEFAULT_ENABLE_WRITABLE)
            ),
        )

    def decode(self, raw: int, *, temperature: bool) -> float:
        """Apply sign and scale to a raw measurement register."""
        signed = self.temperature_signed if temperature else self.humidity_signed
        scale = self.temperature_scale if temperature else self.humidity_scale
        value = signed16(raw) if signed else raw & 0xFFFF
        return value * scale


def signed16(value: int) -> int:
    """Interpret a 16-bit register as a signed two's-complement integer."""
    value &= 0xFFFF
    return value - 0x10000 if value >= 0x8000 else value


def decode_device_name(registers: list[int]) -> str:
    """Decode the 10-register device name (big-endian words)."""
    raw = b"".join(struct.pack(">H", value & 0xFFFF) for value in registers)
    if not any(raw):
        return ""
    for encoding in ("ascii", "utf-8", "gb18030"):
        try:
            text = raw.decode(encoding).rstrip("\x00").strip()
        except UnicodeDecodeError:
            continue
        if text and all(char.isprintable() for char in text):
            return text
    return raw.hex(" ").upper()


def build_params(data: dict[str, Any]) -> ModbusTcpParams | ModbusSerialParams:
    """Build shared-connection parameters for one of the three transports."""
    connection_type = data[CONF_CONNECTION_TYPE]
    # NumberSelector returns floats; coerce defensively so an already saved
    # 502.0 never becomes an invalid "socket://host:502.0" URL.
    port = int(data.get(CONF_PORT, DEFAULT_TCP_PORT))
    if connection_type == CONNECTION_TCP:
        return ModbusTcpParams(host=data[CONF_HOST], port=port)
    if connection_type == CONNECTION_RTU_OVER_TCP:
        # HA canonicalises an RTU-framed TCP link to a socket:// serial device,
        # so both spellings share the same connection.
        host = data[CONF_HOST]
        return ModbusSerialParams(
            device=f"socket://{host}:{port}",
            baudrate=115200,
            bytesize=8,
            parity="N",
            stopbits=1,
            framer="rtu",
        )
    if connection_type == CONNECTION_SERIAL:
        return ModbusSerialParams(
            device=data[CONF_SERIAL_PORT],
            baudrate=data.get(CONF_BAUD_RATE, DEFAULT_BAUD_RATE),
            bytesize=8,
            parity=PARITY_TO_HA[data.get(CONF_PARITY, DEFAULT_PARITY)],
            stopbits=1,
            framer="rtu",
        )
    raise ValueError(f"unknown connection type: {connection_type}")


async def async_build_client(
    hass: HomeAssistant,
    entry: ConfigEntry,
    data: dict[str, Any] | None = None,
) -> KTH2ModbusClient:
    """Acquire a unit on HA's shared connection, released when entry unloads."""
    config = data or {**entry.data, **entry.options}
    unit = async_get_unit(hass, entry, build_params(config), config[CONF_SLAVE_ID])
    return KTH2ModbusClient(unit, DeviceConfig.from_dict(config))


class KTH2ModbusClient:
    """Read and write registers through a shared Modbus unit."""

    def __init__(self, unit: ModbusUnit, device: DeviceConfig | None = None) -> None:
        self._unit = unit
        self._device = device or DeviceConfig.from_dict({})
        # Device identity is static: read it once, then reuse on every poll.
        self._cached_identity: dict[str, Any] = {}

    async def _read(self, address: int, count: int) -> list[int]:
        """Read registers using the configured function code (03 or 04)."""
        if self._device.register_type == "input":
            return list(await self._unit.read_input_registers(address, count))
        return list(await self._unit.read_holding_registers(address, count))

    async def verify_connection(self) -> None:
        """Minimal probe used by the config flow: read the temperature register."""
        for attempt in range(2):
            try:
                registers = await self._read(self._device.temperature_register, 1)
                if registers:
                    return  # 读取成功，直接返回
            except Exception as err:
                if attempt == 1:
                    # 第二次依然失败，才真正抛出异常
                    raise KTH2ModbusError(f"设备返回的数据不完整或超时: {err}") from err
                # 第一次失败后，稍作等待让网关的串口芯片就绪
                await asyncio.sleep(0.5)

    async def read_all(self) -> dict[str, Any]:
        """Read every enabled register, with graceful degradation."""
        device = self._device
        data: dict[str, Any] = {
            "device_model_raw": None,
            "software_version_raw": None,
            "device_name": None,
            "slave_id": None,
            "baud_rate_index": None,
            "parity_index": None,
            "temperature_raw": None,
            "humidity_raw": None,
            "temperature": None,
            "humidity": None,
            "temperature_offset": None,
            "humidity_offset": None,
        }

        # Temperature and humidity are read separately so devices whose
        # measurement registers are not adjacent are also supported.
        try:
            raw = (await self._read(device.temperature_register, 1))[0]
            data["temperature_raw"] = raw
            data["temperature"] = device.decode(raw, temperature=True)
        except Exception as err:
            _LOGGER.debug("读取温度寄存器 %#06x 失败: %s", device.temperature_register, err)

        try:
            raw = (await self._read(device.humidity_register, 1))[0]
            data["humidity_raw"] = raw
            data["humidity"] = device.decode(raw, temperature=False)
        except Exception as err:
            _LOGGER.debug("读取湿度寄存器 %#06x 失败: %s", device.humidity_register, err)

        if data["temperature"] is None and data["humidity"] is None:
            raise KTH2ModbusError("无法读取温湿度寄存器")

        # Static identity, optional and read once. These registers are KTH2
        # specific and are skipped for generic sensors when disabled.
        if device.enable_device_info and not self._cached_identity.get("loaded"):
            identity: dict[str, Any] = {"loaded": True}
            try:
                ident = list(await self._read(REG_DEVICE_MODEL, 2))
                if len(ident) > 0:
                    identity["device_model_raw"] = ident[0]
                if len(ident) > 1:
                    identity["software_version_raw"] = ident[1]
            except Exception as err:
                _LOGGER.debug("读取设备型号/版本寄存器失败: %s", err)
            try:
                name_regs = list(await self._read(REG_DEVICE_NAME, REG_DEVICE_NAME_LEN))
                identity["device_name"] = decode_device_name(name_regs) or None
            except Exception as err:
                _LOGGER.debug("读取设备名称寄存器 0x0002 失败: %s", err)
            self._cached_identity = identity
        if device.enable_device_info:
            for key in ("device_model_raw", "software_version_raw", "device_name"):
                if key in self._cached_identity:
                    data[key] = self._cached_identity[key]

        # Writable KTH2 registers (offsets / communication settings) are
        # optional; other sensors may not expose them.
        if device.enable_writable:
            try:
                offsets = list(await self._read(device.temperature_register + 2, 2))
                if len(offsets) > 0:
                    data["temperature_offset"] = signed16(offsets[0]) * device.temperature_scale
                if len(offsets) > 1:
                    data["humidity_offset"] = signed16(offsets[1]) * device.humidity_scale
            except Exception as err:
                _LOGGER.debug("读取偏移寄存器失败: %s", err)
            try:
                config = list(await self._read(REG_SLAVE_ADDR, 3))
                if len(config) > 0:
                    data["slave_id"] = config[0]
                if len(config) > 1:
                    data["baud_rate_index"] = config[1]
                if len(config) > 2:
                    data["parity_index"] = config[2]
            except Exception as err:
                _LOGGER.debug("读取通讯参数寄存器 0x000C 失败: %s", err)

        return data

    async def write_register(self, address: int, value: int) -> None:
        """Write a single holding register (function code 06)."""
        await self._unit.write_register(address, value & 0xFFFF)