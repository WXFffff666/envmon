# IoT 环境监测器 · 温湿度 + 空气质量

一块 **61×41mm** 的 ESP32-C3 板，用 **嘉立创免费打板 + SMT 贴片**做出来的桌面环境监测器。
带屏/无屏两个版本共用同一块 PCB。

**5 套 PCBA ¥140–165（单套 ¥28–33）**

[![ESPHome](https://img.shields.io/badge/ESPHome-2026.11.2-blue)](https://esphome.io)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-green)](LICENSE-HARDWARE)

---

## 这个项目做了什么

| | A 版（带屏） | B 版（无屏） |
|---|---|---|
| 主控 | ESP32-C3-MINI-1-N4（Wi-Fi + BLE5 + 原生 USB） | 同 |
| 温湿度 | SHT40 ±0.2℃ / ±1.8%RH | 同 |
| 空气质量 | SGP40 → VOC Index 0–500 | 同 |
| 显示 | 0.96" SSD1306 OLED（时间 + 温湿度 + VOC） | 双 LED |
| 时间 | SNTP 网络对时 | 同（不显示） |
| 米家 | 巴法云 MQTT → 米家 App / 小爱同学 | 同 |
| 本地 | Web 界面 + `/api` | 同 |
| 外壳 | 65.3 × 45.3 × 19.8 mm | 同尺寸，顶盖换格栅 |

**固件不是手写的。** 全部用 ESPHome 组件拼装：
`sht4x` / `sgp4x`（内置 Sensirion 官方算法）/ `ssd1306_i2c` / `sntp` / `mqtt` / `web_server` / `ota`。
自己只写了 70 行：OLED 布局 + 巴法云上报格式。理由见 [plan/DECISIONS.md](plan/DECISIONS.md)。

---

## 快速开始

```powershell
# 1. 环境（关键：把 3GB 工具链指到 D 盘，别占 C）
setx ESPHOME_ESP_IDF_PREFIX "D:\esphome\idf"
setx ESPHOME_DATA_DIR "D:\esphome\data"
# 关掉终端重开

# 2. 装 ESPHome（装到项目自己的目录）
python -m pip install --target D:\esphome\pylib esphome
$env:PYTHONPATH = "D:\esphome\pylib"

# 3. 配密钥
cd iot-env-monitor\firmware
copy secrets.yaml.example secrets.yaml
notepad secrets.yaml        # 填 WiFi + 巴法云 UID + 随机 api_key

# 4. 编译烧录
python -m esphome run display.yaml      # 带屏版
python -m esphome run headless.yaml     # 无屏版
```

详细环境搭建见 [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md)。

---

## 目录结构

```
iot-env-monitor/
├─ firmware/                 ★ ESPHome 配置（核心）
│  ├─ display.yaml           带屏版
│  ├─ headless.yaml          无屏版
│  └─ secrets.yaml.example
├─ bom/
│  ├─ BOM_JLC_standard.csv   ★ 直接上传嘉立创 SMT
│  ├─ BOM_JLC_cheap.csv      极限降本（AHT20，无 VOC）
│  ├─ BOM_JLC_premium.csv    增强版（SHT45 + SCD40 真 CO2）
│  ├─ BOM_EnvMonitor.xlsx    三档 BOM + 成本核算表
│  └─ make_bom*.py           生成脚本
├─ hardware/
│  ├─ pinmap.md              ★ 引脚表 + 网络表 + 布局坐标 + EDA 步骤
│  ├─ board_outline.dxf      板框 61×41 R2（R2000, mm）
│  └─ make_dxf.py            DXF 生成（ezdxf）
├─ enclosure/
│  ├─ make_case.py           ★ 参数化建模（manifold3d）
│  ├─ preview.py             三视图预览（Pillow 软光栅）
│  └─ out/*.stl              5 个打印件
├─ docs/
│  ├─ SETUP_WINDOWS.md       ★ 环境搭建（全 D 盘）
│  ├─ ORDER_SOP.md           ★ 下单逐步 + 翻车点
│  ├─ ASSEMBLY.md            组装 + 烧录 + 配网 + 故障表
│  └─ ACCEPTANCE.md          7 组验收清单
├─ plan/
│  ├─ PLAN.md                方案 + 成本核算 + 风险
│  └─ DECISIONS.md           ★ 为什么改过方案（含推翻自写固件的理由）
└─ research/RESEARCH.md      GitHub 调研 + 云方案对比 + 实时价格依据
```

★ = 最该先看的

---

## 三条关键设计决策

### 1. 传感器离主控 ≥20mm，外壳独立进气

ESP32 待机 45mA 全变热，密闭腔里会把空气烤高 2–3℃、湿度拉低。
所以 U2/U3 布在板子最远角，顶盖对应位置开 10 个 Ø2 进气孔，底壳后侧留 2 条对流狭缝。

### 2. 顶盖开窗在顶面，不在正面

0.96" OLED 模块外形 27.3×27.3，比 18mm 高的侧壁还大。只有顶面装得下，
且不需要转接板 / 弯针 / FPC 座。

### 3. 一块板出两个版本

B 版只是不焊 J2 和 OLED。5 片板能出 2 台带屏 + 3 台无屏，或任意组合。

---

## 米家接入

巴法云是个人开发者进米家的唯一通路（小米 IoT 平台要企业认证）。

```
ESP32 --MQTT--> bemfa.com:9501 --同步--> 米家「我的 → 其他平台设备 → 添加 → 巴法」
```

主题名末尾三位决定品类，**改错就不同步**：

| 主题 | 后缀含义 | 用途 |
|---|---|---|
| `envmon004` | 004 = 温湿度传感器 | 米家显示 + 小爱语音查询 |
| `envvoc` | 普通主题 | VOC 折线图（019 不认识 voc 字段） |

⚠️ 想让米家显示 **CO₂ 数字**，必须换 SCD40（+¥8.2/套）并改用 `019` 主题。
SGP40 测的是 TVOC 当量，不是 CO₂ —— 这点不糊弄。

---

## 已知限制

| 限制 | 说明 |
|---|---|
| VOC ≠ CO₂ | TVOC 当量，趋势可信，绝对浓度需 SCD40 |
| 断电丢时间 | 无 RTC，重连 NTP 约 3s 恢复 |
| 米家只显示温湿度 | VOC 走普通主题，在巴法云看 |
| 只支持 2.4G WiFi | ESP32-C3 硬件限制 |
| 5 片板固定 | 免费券规则，多出的当备件 |
| 固件是 GPL-3.0 | 因链接 ESPHome 运行时，见下方许可 |

---

## 许可证

| 部分 | 许可 |
|---|---|
| 硬件设计（PCB / STL / DXF） | [CERN-OHL-P-2.0](LICENSE-HARDWARE) — 允许闭源商用 |
| 固件配置 / 文档 / 脚本 | [GPL-3.0](LICENSE) — 因链接 ESPHome 运行时 |

**为什么固件是被迫 GPL 的**：ESPHome 的 C++ 运行时是 GPLv3，编译出的固件二进制是
其衍生作品。想绕开只能用 ESP-IDF 全部重写，等于把已经写好的驱动重做一遍且质量更差。
详见 [plan/DECISIONS.md](plan/DECISIONS.md#决策-2许可证选择)。

想闭源卖硬件的话，硬件部分（CERN-OHL-P）完全允许，固件需要提供源码。

---

## 复用来源

这个项目 90% 的价值来自整合别人已经做好的东西。
逐条列在 [CREDITS.md](CREDITS.md)，包括：

- **ESPHome** — 整个固件框架（GPLv3）
- **Sensirion Gas Index Algorithm** — VOC Index 算法（BSD-3-Clause）
- **roepkefeller/air-quality-sensor** — "传感器远离主控"布局铁律
- **ohdarling/AirCube** — ESPHome 组织方式参考

---

## 实测数据

交付前在本机真编译过，不是纸上方案：

| 项 | display | headless |
|---|---|---|
| ESPHome | 2026.11.2 | 同 |
| 框架 | ESP-IDF 5.5.6 | 同 |
| 编译结果 | ✅ 成功 | ✅ 成功 |
| RAM | 33.5% (107484 / 321296 B) | 33.4% (107228 / 321296 B) |
| Flash | 59.7% (1095100 / 1835008 B) | 58.4% (1070848 / 1835008 B) |
| factory.bin | 1134 KB | 1110 KB |
| 工具链落点 | `D:\esphome` (3,028 MB)，C 盘 0 字节 | 同 |
