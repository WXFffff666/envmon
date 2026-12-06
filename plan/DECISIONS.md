# 设计决策记录 · 为什么最终是这个方案

> 这份文档记录 **改过什么、为什么改**。不是为了显得严谨，是因为不写下来，
> 三个月后自己都想不起来当时为什么放弃手写固件。

---

## 决策 1：放弃自写固件，改用 ESPHome 配置

### 最初的做法（已删除）

第一版写了 600 行 `main.cpp`，自己实现：
- SHT40 的 I²C 时序 + CRC-8 校验
- SGP40 的 `0x260F` 命令 + RH/T 补偿编码 + CRC
- SSD1306 的 U8g2 绘图 + 3 页界面切换
- PubSubClient 的 MQTT 重连状态机
- WebServer 的 HTML/JSON 输出
- 按键的多击判定、LED 呼吸状态机

### 为什么推翻

**这些全部是已经解决的问题，而且解决得比我好。**

| 我写的 | ESPHome 已有的 | 差距 |
|---|---|---|
| SHT40 手写 CRC-8 | `sensor: sht4x` 2022 年就有，含精度档位、加热器除凝露、滑动平均 | 我的版本没有加热器控制，除凝露是 SHT40 的官方特性 |
| SGP40 手写补偿 | `sensor: sgp4x` **内置 Sensirion 官方 Gas Index 算法**，参数可调（index_offset / learning_time / gating） | 我的版本用库但要自己管理采样间隔一致性 |
| U8g2 三页 UI | `display: ssd1306_i2c` + lambda | 相当，但 ESPHome 的 lambda 改完不用重新理解框架 |
| 手写 MQTT 重连 | `mqtt:` 组件自带断线重连、遗嘱、QoS、保留消息 | 我的重连逻辑有 bug（配网模式会把 SoftAP 弄掉，修过一次） |
| WebServer 拼 HTML | `web_server: version: 3` 自带移动端 UI + 实体列表 | 它的 UI 比我的好看，还自带 OTA 入口 |
| 按键多击判定 | `on_multi_click` + `delayed_on` | 我第一版写错过（长按后松开多翻一页） |
| 手写 OTA | `ota: platform: esphome` | 我根本没写 OTA |

**结论：自写固件在这件事上纯属造轮子，而且是造得比原厂差的轮子。**

### 改成了什么

```
firmware/
├─ display.yaml          带屏版，~270 行 YAML
├─ headless.yaml         无屏版，~180 行 YAML
└─ secrets.yaml.example  配置模板
```

两份配置 90% 相同，差异只在 `display` / `font` 段。

### 保留的自写部分（因为确实没有现成的）

1. **巴法云上报**：ESPHome 官方没有巴法云组件。
   社区有 [wanjiban/esphome-bemfa-cloud](https://github.com/wanjiban/esphome-bemfa-cloud)，
   但它演示的是 **继电器控制**（`on_message` 收指令），不是**传感器上报**。
   传感器上报要的是 `mqtt.publish` + 巴法云私有格式 `#温度#湿度`。
   → 这部分用 `interval` + `mqtt.publish` + lambda 实现，约 25 行。

2. **OLED 布局**：显示什么、怎么排版是这个项目独有的。
   → lambda 里画，约 45 行。

这两块加起来 70 行，其余全部复用。

---

## 决策 2：许可证选择

### 硬件部分 → CERN-OHL-P-2.0

| 候选 | 为什么不选 |
|---|---|
| MIT | 是为**软件**写的，用在 PCB/STL 上法律含义模糊（"source code" 指什么？Gerber 还是原理图？） |
| CC-BY-4.0 | 适合文档/图片，不适合"制造"；没有专利授权条款 |
| CERN-OHL-S-2.0（强互惠） | 要求衍生设计也开源。别人想改一版自己用就必须开源，门槛太高 |
| **CERN-OHL-P-2.0（宽松）** | ✅ 专为**开源硬件**写的：明确覆盖原理图/PCB/机械图/文档；允许闭源修改和商业化；带专利授权；CERN 官方维护 |

选它的核心理由：**它定义了"Source"包含什么**（材料清单、设计文件、制造说明），MIT 没有这个概念。

### 软件部分 → GPL-3.0

这里必须诚实：**这套配置编译出来的固件，链接了 ESPHome 的 C++ 运行时，而 ESPHome 运行时是 GPLv3。**

ESPHome 的 LICENSE 原文写明：

> The C++/runtime codebase of the ESPHome project (file extensions .c, .cpp, .h, .hpp, .tcc, .ino) are published under the GPLv3 license. The python codebase and all other parts of this codebase are published under the MIT license.

所以：
- 我的 YAML 本身可以是任意许可（它是配置不是代码）
- 但**生成的固件二进制**受 GPLv3 约束 → 必须提供对应源码

做法：整个仓库用 GPL-3.0，并在 `CREDITS.md` 里写明"固件包含 ESPHome（GPLv3），源码见 ESPHome 官方仓库与本仓库配置"。这既合规又简单，不用搞双许可的法律体操。

### 一个诚实的提醒

如果你的目标是**卖这个硬件**：
- 硬件设计（CERN-OHL-P）允许闭源商用
- 但固件（GPLv3）要求你提供源码
- 想避开 GPL，唯一的路是**不用 ESPHome**，自己用 ESP-IDF + Apache-2.0 的组件重写

这一点在 PLAN.md 的"已知限制"里也写了。

---

## 决策 3：ESP-IDF 而不是 Arduino 框架

```yaml
esp32:
  framework:
    type: esp-idf
```

理由：
- ESPHome 从 2023 起 ESP-IDF 是一等公民，Arduino 框架标记为 legacy
- ESP-IDF 启动更快、RAM 占用更少（ESP32-C3 只有 400KB SRAM，省下来给 display buffer 用）
- 原生 USB Serial/JTAG 支持更完整

代价：首次编译要下载 ESP-IDF 5.5.6 工具链（**实测 3,028 MB**）。已写进 `docs/SETUP_WINDOWS.md`：设 `ESPHOME_ESP_IDF_PREFIX=D:\esphome\idf` 就能把它挪出 C 盘。

---

## 决策 4：`usb_serial_jtag` 日志

```yaml
logger:
  hardware_uart: USB_SERIAL_JTAG
```

ESP32-C3 有两套串口：UART0（GPIO20/21）和内置 USB Serial/JTAG（GPIO18/19）。
本板把 USB-C 的 D+/D− 直接接到 GPIO18/19，所以日志必须走 `USB_SERIAL_JTAG`，
否则插上电脑看不到任何输出 —— 这是新手最容易卡住的地方。

---

## 决策 5：实体名加 ASCII 前缀

ESPHome 校验时报了这个错：

```
Duplicate sensor entity with name '湿度' found.
Conflicts with entity '温度' (id: temp)
Both convert to ASCII ID: '__'
```

原因：中文实体名转 ASCII ID 时都被压成下划线，`温度` 和 `湿度` 变成同一个 `__`。

解决：加 ASCII 前缀 `T 温度` / `H 湿度`。这样 ID 是 `t__` 和 `h__`，不冲突，
米家/HA 里显示仍是中文。**这是真的踩到才发现的问题，不是预想的。**

---

## 决策 6：30 秒预热要写进文档，不能藏起来

SGP40 的 Gas Index 算法有冷启动期：前 30 秒输出 0，之后 12 小时做基线学习。
如果不在文档里说清楚，第一次上电的人会以为传感器坏了。

已写进：
- `docs/ASSEMBLY.md` 的验证步骤（"等 30s，屏上显示 warming up"）
- `docs/ACCEPTANCE.md` 的 E4 项
- OLED 上直接显示 `WARMUP` 字样

---

## 附：被否掉的替代方案

| 方案 | 否决理由 |
|---|---|
| 用 [AirCube](https://github.com/ohdarling/AirCube) 的 ESPHome 配置 | 它是 PM2.5 + CO2 + 光照全都要，硬件贵 3 倍；且没有米家通路 |
| fork [halo](https://github.com/yashmulgaonkar/halo) | 963 star 但用 4 层板 + 触摸屏 + RGB 环，和"最低成本"完全相反 |
| 完全照抄 [c3screen](https://github.com/txhtxh11/c3screen) | 它是 NAS 状态屏，传感器和云都不一样 |
| 自建 MQTT + 自建 App | 需要公网服务器，学校环境做不到 |
| 米家官方 IoT 平台 | 个人开发者拿不到权限 |
