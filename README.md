# KTH2 温湿度传感器 Home Assistant 集成

![GitHub release (latest by date)](https://img.shields.io/github/v/release/maxxwall/ha-cojxu-kth2)
![GitHub](https://img.shields.io/github/license/maxxwall/ha-cojxu-kth2)

这是一个用于接入成都科杰迅（KTH2-R / KTH2-RL）及其他兼容 Modbus RTU 协议的温湿度传感器的 Home Assistant 自定义集成。

<div align="center">
  <img src="images/kth2-sensor.jpg" alt="KTH2 温湿度传感器" width="600">
</div>

## ✨ 特性

- 支持 **Modbus TCP** (协议网关)、**RTU over TCP** (串口服务器) 以及 **本地 RS485 串口**。
- **高度可配置的寄存器映射**：不仅支持 KTH2，还可以通过 UI 配置寄存器地址、数据缩放比例，适配其他品牌的 Modbus 温湿度传感器。
- **解决网关首帧超时问题**：内置了首帧重试机制，专门针对部分串口服务器（如部分廉价 USR-TCP232 等）在 TCP 连接建立后第一帧数据丢失的硬件缺陷。
- 支持读取温度、湿度，以及设置温湿度偏移量、设备地址、波特率等参数。
- 自动获取设备型号、固件版本和设备名称。

## 📦 安装方法

### 方法一：适用于 2026.12 版本
[![打开您的 Home Assistant 实例并打开此仓库。](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=maxxwall&repository=ha-cojxu-kth2&category=integration)

### 方法二：通过 HACS 安装（推荐）
1. 确保你已安装了 [HACS](https://hacs.xyz/)。
2. 在 HACS 中点击“集成” -> 右上角三个点 -> “自定义存储库”。
3. 添加此仓库的 URL (`https://github.com/maxxwall/ha-cojxu-kth2`)，类别选择“Integration”。
4. 搜索并下载 "KTH2"，然后重启 Home Assistant。

### 方法三：手动安装
1. 下载此仓库的最新代码。
2. 将 `custom_components/kth2` 文件夹复制到你 Home Assistant 配置目录的 `custom_components` 文件夹中。
3. 重启 Home Assistant。

## ⚙️ 配置指南

1. 前往 **设置** -> **设备与服务** -> **添加集成**。
2. 搜索 **KTH2**。
3. 选择你的连接方式（通常是 `MODBUS TCP / 协议网关` 或 `串口服务器`）。
4. 输入网关的 IP 地址和端口（默认 502）。
5. 在接下来的表单中，你可以自定义寄存器的映射（默认已适配 KTH2：温度 `0x0300`，湿度 `0x0301`）。

## 或者点此一键配置
[![打开您的 Home Assistant 实例并开始设置新集成。](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=kth2)

## 🛠️ 常见问题排查

- **提示“TCP 已连通但设备未应答”**：此集成已默认加入首帧重试机制。如果仍然报错，请检查串口服务器是否工作在 `TCP Server` 模式，且波特率与传感器一致（默认 9600 8 N 1）。
- **数据不准或为负数**：请检查配置中的“缩放比例”和“是否为有符号数”设置是否正确。

## 🤖 开发与鸣谢声明 (Acknowledgments)

- **硬件调试与抓包**：通过 `mbpoll` 等工具实际测试了 KTH2 传感器及串口网关，发现了特定网关“首帧无响应”的底层通讯问题，并确立了解决方案。
- **AI 辅助开发**：本项目的代码架构、协议解析逻辑、配置流（Config Flow）UI 以及网关异常重试（Retry）机制的代码，由 **WorkBuddy** 与 **DeepSeek** 大语言模型辅助生成、审查与优化。
- 感谢开源社区提供的灵感与 Home Assistant 强大的 Modbus 共享连接框架。

## 📄 许可证
[MIT License](LICENSE)
