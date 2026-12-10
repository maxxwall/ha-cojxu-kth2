"""Config and options flows for the KTH2 / compatible Modbus sensors."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.modbus.connection import async_get_temporary_unit
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv, selector

from .client import KTH2ModbusClient, build_params
from .const import (
    BAUD_RATES,
    CONF_BAUD_RATE,
    CONF_CONNECTION_TYPE,
    CONF_ENABLE_DEVICE_INFO,
    CONF_ENABLE_WRITABLE,
    CONF_HUMIDITY_REGISTER,
    CONF_HUMIDITY_SCALE,
    CONF_HUMIDITY_SIGNED,
    CONF_PARITY,
    CONF_POLL_INTERVAL_MS,
    CONF_REGISTER_TYPE,
    CONF_SERIAL_PORT,
    CONF_SLAVE_ID,
    CONF_TEMPERATURE_REGISTER,
    CONF_TEMPERATURE_SCALE,
    CONF_TEMPERATURE_SIGNED,
    CONNECTION_SERIAL,
    CONNECTION_TCP,
    CONNECTION_TYPES,
    DEFAULT_BAUD_RATE,
    DEFAULT_ENABLE_DEVICE_INFO,
    DEFAULT_ENABLE_WRITABLE,
    DEFAULT_HUMIDITY_REGISTER,
    DEFAULT_HUMIDITY_SCALE,
    DEFAULT_HUMIDITY_SIGNED,
    DEFAULT_PARITY,
    DEFAULT_POLL_INTERVAL_MS,
    DEFAULT_REGISTER_TYPE,
    DEFAULT_SLAVE_ID,
    DEFAULT_TCP_PORT,
    DEFAULT_TEMPERATURE_REGISTER,
    DEFAULT_TEMPERATURE_SCALE,
    DEFAULT_TEMPERATURE_SIGNED,
    DOMAIN,
    MAX_POLL_INTERVAL_MS,
    MIN_POLL_INTERVAL_MS,
    PARITY_MODES,
    REGISTER_TYPES,
)

_LOGGER = logging.getLogger(__name__)


def _number_field(default: float, minimum: float, maximum: float, step: float) -> Any:
    """A numeric input box with coercion to a plain int/float."""
    return vol.All(
        selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=minimum, max=maximum, step=step, mode=selector.NumberSelectorMode.BOX
            )
        ),
        vol.Coerce(int) if step >= 1 else vol.Coerce(float),
    )


def _register_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Schema for the UI-configurable register map."""
    return vol.Schema(
        {
            vol.Required(
                CONF_TEMPERATURE_REGISTER,
                default=defaults.get(
                    CONF_TEMPERATURE_REGISTER, DEFAULT_TEMPERATURE_REGISTER
                ),
            ): _number_field(DEFAULT_TEMPERATURE_REGISTER, 0, 65535, 1),
            vol.Required(
                CONF_HUMIDITY_REGISTER,
                default=defaults.get(CONF_HUMIDITY_REGISTER, DEFAULT_HUMIDITY_REGISTER),
            ): _number_field(DEFAULT_HUMIDITY_REGISTER, 0, 65535, 1),
            vol.Required(
                CONF_REGISTER_TYPE,
                default=defaults.get(CONF_REGISTER_TYPE, DEFAULT_REGISTER_TYPE),
            ): vol.In(REGISTER_TYPES),
            vol.Required(
                CONF_TEMPERATURE_SCALE,
                default=defaults.get(CONF_TEMPERATURE_SCALE, DEFAULT_TEMPERATURE_SCALE),
            ): _number_field(DEFAULT_TEMPERATURE_SCALE, 0.0001, 1000, 0.001),
            vol.Required(
                CONF_HUMIDITY_SCALE,
                default=defaults.get(CONF_HUMIDITY_SCALE, DEFAULT_HUMIDITY_SCALE),
            ): _number_field(DEFAULT_HUMIDITY_SCALE, 0.0001, 1000, 0.001),
            vol.Required(
                CONF_TEMPERATURE_SIGNED,
                default=defaults.get(CONF_TEMPERATURE_SIGNED, DEFAULT_TEMPERATURE_SIGNED),
            ): cv.boolean,
            vol.Required(
                CONF_HUMIDITY_SIGNED,
                default=defaults.get(CONF_HUMIDITY_SIGNED, DEFAULT_HUMIDITY_SIGNED),
            ): cv.boolean,
            vol.Required(
                CONF_ENABLE_DEVICE_INFO,
                default=defaults.get(CONF_ENABLE_DEVICE_INFO, DEFAULT_ENABLE_DEVICE_INFO),
            ): cv.boolean,
            vol.Required(
                CONF_ENABLE_WRITABLE,
                default=defaults.get(CONF_ENABLE_WRITABLE, DEFAULT_ENABLE_WRITABLE),
            ): cv.boolean,
        }
    )


class KTH2ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a KTH2 / compatible sensor configured through the UI."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        self._connection_type: str = CONNECTION_TCP
        self._data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask how the sensor is connected to Home Assistant."""
        if user_input is not None:
            self._connection_type = user_input[CONF_CONNECTION_TYPE]
            return await self.async_step_settings()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_CONNECTION_TYPE, default=CONNECTION_TCP
                    ): vol.In(CONNECTION_TYPES),
                }
            ),
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect connection details."""
        if user_input is not None:
            self._data = {CONF_CONNECTION_TYPE: self._connection_type, **user_input}
            return await self.async_step_registers()

        return self.async_show_form(
            step_id="settings",
            data_schema=self._settings_schema(),
        )

    async def async_step_registers(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Collect the register map, then verify the device responds."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**self._data, **user_input}
            try:
                # Verify with the exact register map the user configured.
                async with async_get_temporary_unit(
                    self.hass, build_params(data), data[CONF_SLAVE_ID]
                ) as unit:
                    await KTH2ModbusClient(unit).verify_connection()
            except Exception as err:
                _LOGGER.debug("连接验证失败 (%s): %s", type(err).__name__, err)
                text = str(err).lower()
                if "timed out" in text or "timeout" in text:
                    errors["base"] = "no_response"
                else:
                    errors["base"] = "cannot_connect"
            else:
                endpoint = self._endpoint(data)
                await self.async_set_unique_id(
                    f"{self._connection_type}:{endpoint}:{data[CONF_SLAVE_ID]}"
                )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"KTH2 ({endpoint})", data=data
                )

        return self.async_show_form(
            step_id="registers",
            data_schema=_register_schema(self._data),
            errors=errors,
        )

    @staticmethod
    def _endpoint(data: dict[str, Any]) -> str:
        if data[CONF_CONNECTION_TYPE] == CONNECTION_SERIAL:
            return str(data[CONF_SERIAL_PORT])
        return f"{data[CONF_HOST]}:{data.get(CONF_PORT, DEFAULT_TCP_PORT)}"

    def _settings_schema(self) -> vol.Schema:
        fields: dict[Any, Any] = {}
        if self._connection_type == CONNECTION_SERIAL:
            fields[
                vol.Required(CONF_SERIAL_PORT, default="", description="COM3 or /dev/ttyUSB0")
            ] = cv.string
            fields[vol.Required(CONF_BAUD_RATE, default=DEFAULT_BAUD_RATE)] = vol.In(
                BAUD_RATES
            )
            fields[vol.Required(CONF_PARITY, default=DEFAULT_PARITY)] = vol.In(
                PARITY_MODES
            )
        else:
            fields[vol.Required(CONF_HOST, default="")] = cv.string
            fields[vol.Required(CONF_PORT, default=DEFAULT_TCP_PORT)] = _number_field(
                DEFAULT_TCP_PORT, 1, 65535, 1
            )

        fields[vol.Required(CONF_SLAVE_ID, default=DEFAULT_SLAVE_ID)] = _number_field(
            DEFAULT_SLAVE_ID, 1, 247, 1
        )
        fields[
            vol.Required(CONF_POLL_INTERVAL_MS, default=DEFAULT_POLL_INTERVAL_MS)
        ] = _number_field(DEFAULT_POLL_INTERVAL_MS, MIN_POLL_INTERVAL_MS, MAX_POLL_INTERVAL_MS, 1)
        return vol.Schema(fields)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> KTH2OptionsFlow:
        """Return the options flow."""
        return KTH2OptionsFlow()


class KTH2OptionsFlow(OptionsFlow):
    """Allow changing the polling interval and the register map."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        merged = {**self.config_entry.data, **self.config_entry.options}
        # Build with defaults from the existing config so entries created by
        # older versions (which lack the register keys) still show valid values.
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_POLL_INTERVAL_MS,
                    default=merged.get(CONF_POLL_INTERVAL_MS, DEFAULT_POLL_INTERVAL_MS),
                ): _number_field(
                    DEFAULT_POLL_INTERVAL_MS,
                    MIN_POLL_INTERVAL_MS,
                    MAX_POLL_INTERVAL_MS,
                    1,
                ),
                **dict(_register_schema(merged).schema.items()),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
