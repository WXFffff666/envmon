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
| **可选扩展** | **燃气板（MiCS-5524）/ CO₂ 板（STCC4）** | 同 |

### 四个固件版本

| 文件 | 传感器 | 适用 |
|---|---|---|
| `display.yaml` | SHT40 + SGP40 | 带屏 + VOC |
| `headless.yaml` | SHT40 + SGP40 | 无屏 + VOC |
| `gas.yaml` | SHT40 + SGP40 + **MiCS-5524** | 加可燃气体（CO/H₂） |
| `co2.yaml` | SHT40 + **STCC4** | 真 CO₂ ppm |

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
│  ├─ display.yaml           带屏版（SHT40+SGP40）
│  ├─ headless.yaml          无屏版（SHT40+SGP40）
│  ├─ gas.yaml               燃气版（+MiCS-5524）
│  ├─ co2.yaml               真CO₂版（+STCC4）
│  └─ secrets.yaml.example
├─ bom/
│  ├─ BOM_JLC_standard.csv   ★ 直接上传嘉立创 SMT（18 个 LCSC 编号已在线核实有库存）
│  ├─ BOM_JLC_gas.csv        燃气版（+MiCS-5524）
│  ├─ BOM_JLC_co2.csv        真CO₂版（+STCC4）
│  ├─ BOM_JLC_full.csv       全能版（四合一）
│  ├─ costs.json             实时成本数据
│  ├─ make_bom_tiers.py      ★ 四档 BOM 生成 + 价格核验
│  ├─ BOM_EnvMonitor.xlsx    三档 BOM + 成本核算表
│  └─ make_bom*.py           生成脚本
├─ hardware/
│  ├─ pinmap.md              ★ 引脚表 + 网络表 + 布局 + J3 扩展接口
│  ├─ EXPANSION.md           ★ 燃气板/CO₂ 板电路与尺寸
│  ├─ board_outline.dxf      主板框 61×41（R2000, mm）
│  ├─ exp_gas.dxf            燃气扩展板框 30×25
│  ├─ exp_co2.dxf            CO₂ 扩展板框 25×20
│  ├─ make_dxf.py            主板 DXF 生成
│  └─ make_expansion_dxf.py  扩展板 DXF 生成
├─ enclosure/
│  ├─ make_case.py           ★ 参数化建模（manifold3d）
│  ├─ check_print.py         可打印性检查（水密/悬垂/壁厚/重量）
│  ├─ check_fit.py           机电配合检查（12 项）
│  ├─ pack_stl.py            打包成可下单的 zip
│  └─ out/
│     ├─ parts/              5 个单件 STL
│     ├─ bundles/            ★ 3 个 zip，含打印说明，直接给代打
│     ├─ MANIFEST.json       每件用途/尺寸/重量/摆放方向
│     ├─ fits.json           配合检查结果
│     └─ printability.json   可打印性结果
├─ tools/
│  ├─ preflight.py           ★ 交付前总检查（28 项）
│  ├─ probe_bemfa.py         巴法云 MQTT 协议实测
│  └─ verify_payload.py      米家报文格式验证
├─ docs/
│  ├─ SETUP_WINDOWS.md       ★ 环境搭建（工具链全在 D 盘）
│  ├─ ORDER_SOP.md           ★ 下单逐步 + 翻车点
│  ├─ PRINTING.md            ★ 3D 打印（含翻面原因与支撑建议）
│  ├─ COST.md                ★ 成本核验报告（含被否决方案）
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

## 成本

| 档位 | 组成 | 5 片 PCBA | 单套 |
|---|---|---|---|
| **standard** 标准 | SHT40 + SGP40 | **¥155.55** | ¥31.11 |
| **gas** 燃气 | + MiCS-5524 | **¥188.61** | ¥37.72 |
| **co2** 真CO₂ | + STCC4 | **¥175.39** | ¥35.08 |
| **full** 全能 | SHT45+SGP40+STCC4+MiCS | **¥266.59** | ¥53.32 |

- PCB 免费券 **¥0**，运费包邮
- 外购件（OLED/电源/线/外壳/螺丝）**¥43**
- 全部价格走嘉立创实时接口，`python bom\make_bom_tiers.py --refresh` 可复核

完整核验过程和被否决的方案（MQ 系列为何不能用）见 **[docs/COST.md](docs/COST.md)**。

---

## 3D 打印

三个 zip 在 `enclosure/out/bundles/`，**里面自带打印说明**，直接上传给代打服务：

| 文件 | 内容 |
|---|---|
| `envmon_A_display.zip` | 带屏版：底壳 + OLED 顶盖 + 脚垫 |
| `envmon_B_headless.zip` | 无屏版：底壳 + 格栅顶盖 + 脚垫 |
| `envmon_both.zip` | 两版全套 5 件 |

- 全套 5 件约 **15.1 g PETG**，材料成本约 ¥1.36
- 全部 **水密**（0 开放边 / 0 非流形边），可打印性检查全过
- 顶盖已**翻面导出**：外表面贴热床，凸缘朝上，免支撑且表面最光洁
- 底壳需边缘支撑（USB 与按键开孔处悬空）

详见 [docs/PRINTING.md](docs/PRINTING.md)。

---

## 交付前验证

`tools/preflight.py` 做 28 项交叉验证，全部通过：

```powershell
python tools\preflight.py
```

它检查：
- 建模脚本与校验脚本的参数是否一致（10 项）
- **18 个 LCSC 编号是否在嘉立创实时有库存**（走官方接口，基础库+扩展库都查）
- YAML 引脚 ↔ pinmap ↔ DXF 是否三方一致，有无占用 strapping 脚
- STL ↔ MANIFEST ↔ ZIP 是否完整，配合检查是否全过
- `secrets.yaml` 是否已排除

另外两个工具：
- `tools/probe_bemfa.py` — 实测巴法云 MQTT（已验证随机 client_id 被拒，证明鉴权强制）
- `tools/verify_payload.py` — 验证米家报文格式，确认发布主题无前缀、payload 是 `#温度#湿度`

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
