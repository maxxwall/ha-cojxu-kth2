"""Constants for the KTH2-R / KTH2-RL RS485 temperature and humidity sensor.

The register map defaults to the KTH2 manual (table 2-2) but is configurable
through the UI so compatible Modbus sensors can be used as well.
"""

from homeassistant.const import Platform

DOMAIN = "kth2"
MANUFACTURER = "成都科杰迅电子科技有限公司"
MODEL = "KTH2-R / KTH2-RL"

# Connection types, matching Home Assistant's shared Modbus transports.
CONNECTION_TCP = "tcp"
CONNECTION_RTU_OVER_TCP = "rtuovertcp"
CONNECTION_SERIAL = "serial"
CONNECTION_TYPES = {
    CONNECTION_TCP: "MODBUS TCP / 协议网关",
    CONNECTION_RTU_OVER_TCP: "串口服务器 (RTU over TCP)",
    CONNECTION_SERIAL: "本地串口 (RS485)",
}

# Connection configuration keys
CONF_CONNECTION_TYPE = "connection_type"
CONF_SERIAL_PORT = "serial_port"
CONF_BAUD_RATE = "baud_rate"
CONF_PARITY = "parity"
CONF_SLAVE_ID = "slave_id"
CONF_POLL_INTERVAL_MS = "poll_interval_ms"

# Register-map configuration keys (UI configurable for other devices)
CONF_TEMPERATURE_REGISTER = "temperature_register"
CONF_HUMIDITY_REGISTER = "humidity_register"
CONF_TEMPERATURE_SCALE = "temperature_scale"
CONF_HUMIDITY_SCALE = "humidity_scale"
CONF_TEMPERATURE_SIGNED = "temperature_signed"
CONF_HUMIDITY_SIGNED = "humidity_signed"
CONF_REGISTER_TYPE = "register_type"
CONF_ENABLE_DEVICE_INFO = "enable_device_info"
CONF_ENABLE_WRITABLE = "enable_writable"

DEFAULT_BAUD_RATE = 9600
DEFAULT_PARITY = "none"
DEFAULT_SLAVE_ID = 1
DEFAULT_POLL_INTERVAL_MS = 1000
DEFAULT_TCP_PORT = 502

MIN_POLL_INTERVAL_MS = 50
MAX_POLL_INTERVAL_MS = 600000

BAUD_RATES = (1200, 2400, 4800, 9600, 19200)
PARITY_MODES = ("none", "odd", "even")
PARITY_TO_REG = {"none": 0, "odd": 1, "even": 2}
PARITY_TO_HA = {"none": "N", "odd": "O", "even": "E"}
REG_TO_PARITY = {value: key for key, value in PARITY_TO_REG.items()}

# Holding registers (manual table 2-2)
REG_DEVICE_MODEL = 0x0000       # 40001, 1 register, read only
REG_SW_VERSION = 0x0001         # 40002, 1 register, read only
REG_DEVICE_NAME = 0x0002        # 40003, 10 registers, read only
REG_DEVICE_NAME_LEN = 10
REG_SLAVE_ADDR = 0x000C         # 40013, 1 register, read/write 0x00-0xFF
REG_BAUD_RATE = 0x000D          # 40014, 1 register, read/write
REG_PARITY = 0x000E             # 40015, 1 register, read/write
REG_TEMPERATURE = 0x0300        # 40769, 1 register, read only, signed * 0.1 degC
REG_HUMIDITY = 0x0301           # 40770, 1 register, read only, unsigned * 0.1 %RH
REG_TEMP_OFFSET = 0x0302        # 40771, 1 register, read/write, signed * 0.1 degC
REG_HUM_OFFSET = 0x0303         # 40772, 1 register, read/write, signed * 0.1 degC

# Register-map defaults for the UI configuration step
DEFAULT_TEMPERATURE_REGISTER = REG_TEMPERATURE        # 0x0300 / 768
DEFAULT_HUMIDITY_REGISTER = REG_HUMIDITY              # 0x0301 / 769
DEFAULT_TEMPERATURE_SCALE = 0.1
DEFAULT_HUMIDITY_SCALE = 0.1
DEFAULT_TEMPERATURE_SIGNED = True
DEFAULT_HUMIDITY_SIGNED = False
DEFAULT_REGISTER_TYPE = "holding"                     # holding=FC03, input=FC04
DEFAULT_ENABLE_DEVICE_INFO = True
DEFAULT_ENABLE_WRITABLE = True

REGISTER_TYPES = {
    "holding": "保持寄存器 (功能码 03)",
    "input": "输入寄存器 (功能码 04)",
}

PLATFORMS = [Platform.SENSOR, Platform.NUMBER, Platform.SELECT]
