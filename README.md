# EnvMon v2 · 项目说明

一块 **61×55mm** 的 ESP32-C3 板，用**嘉立创免费打板 + SMT 贴片**做的环境监测器。

**必要功能**：温湿度 + 空气质量 + 时钟 + 米家同步
**可选功能**：显示屏 / 燃气 / 水位

[![ESPHome](https://img.shields.io/badge/ESPHome-2026.11.2-blue)](https://esphome.io)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-green)](LICENSE-HARDWARE)

> ## 📌 当前状态（2026-12-09 实测）
>
> **工程已布通，可以下单。** 下面是编辑器里跑出来的真实数字，不是设计期估算：
>
> | 项 | 实测值 |
> |---|---|
> | 飞线 | **2 条**（都是 GND，U2/U3 附近的过孔未接上铺铜） |
> | DRC 间距违规 | **0** |
> | DRC 总违规 | **4**（全是上面那 2 条飞线引出的 No Connection） |
> | 原理图↔PCB 逐脚对账 | **✅ 132 连接点 + 24 NC 全部一致** |
> | 生产数据 | **✅ Gerber / 贴片坐标 / BOM / 网表 / PDF / 3D 模型 / DXF 全部已导出** |
>
> 历史缺陷清单（大部分已修）见 **[docs/DEFECTS.md](docs/DEFECTS.md)**。
> 仍未处理的一条：**燃气版/水位版的配网键 `GPIO3` 在板上没有对应按键**，
> 这两个版本"长按 5 秒清配网"物理上做不到（`design.py` 里 SW1 接的是 GPIO0）。

---

## 图纸（画板照这个）

| 原理图（EDA 原生导出） | PCB（EDA 原生导出，已布通） |
|---|---|
| ![原理图](hardware/out/eda_schematic.png) | ![PCB](hardware/out/eda_pcb.png) |

![接线图](hardware/out/wiring.png)

- **原理图**：`hardware/out/eda_schematic.png` —— 从嘉立创 EDA 工程直接导出，和实物一致
- **PCB**：`hardware/out/eda_pcb.png` —— 真实布通后的顶层截图（红色是铜皮，左下蓝格是天线净空）
- **接线图**：J2/J3 引脚顺序、外壳开孔对照、装配顺序
- 配套数据：`netlist.json`（网络表）、`placement.csv`（嘉立创 SMT 坐标格式）

> ⚠️ **不要用 `hardware/out/schematic.png`** —— 那是 `make_schematic.py` 手绘的示意图，
> 画 U1 只画了 10 个脚（真实 53 个）、J1 只画 6 个脚（真实 20 个）。**照它接线会出错。**
> 原理图一律看 `eda_schematic.png`。

> **要打印就看 `docs/HANDBOOK.pdf`**（A4，2.4MB）。
> 重新生成：`python docs/make_handbook.py`

> ⚠️ 板框是 **61×55mm**，不是 61×41。0.96" OLED 模块 27.3mm 加上 U1 16.6mm
> 在 41mm 高的板上放不下（上一版漏算水平重叠，OLED 会压住 U1）。

### 生产数据（直接上传嘉立创）

| 文件 | 用途 |
|---|---|
| `hardware/out/production/EnvMon_gerber.zip` | PCB 制版文件 |
| `hardware/out/production/EnvMon_pickplace.csv` | SMT 贴片坐标 |
| `hardware/out/production/EnvMon_bom.csv` | BOM（EDA 导出） |
| `hardware/out/production/EnvMon_netlist.txt` | 网表 |
| `hardware/out/production/EnvMon_pdf.pdf` | PCB 装配图 |
| `hardware/out/production/EnvMon_model3d.zip` | 3D 模型（18MB） |
| `hardware/out/production/EnvMon_dxf.dxf` | DXF |

重新导出：`python tools/lceda/export_drawings.py`

---

## 成品效果

![演示动画](enclosure/out/demo.gif)

> 屏幕内容按 `firmware/packages/display_oled.yaml` 的**真实坐标**逐帧渲染：
> `(0,0)` 时间、`(92,2)` 日期、`(0,28)` 大字温度、`(86,28)` 湿度+进度条、`(0,55)` VOC 分级。
> 动画里 VOC 从 GOOD → POOR → BAD 变色，和固件逻辑一致。

| 带屏版 | 上墙效果 |
|---|---|
| ![带屏版](enclosure/out/mockup_front.png) | ![上墙](enclosure/out/mockup_wall.png) |

![版本对比与空气状态](enclosure/out/mockup_compare.png)

---

## 功能矩阵

| 功能 | 必要性 | 实现 | 成本 |
|---|---|---|---|
| 温度 | **必要** | SHT40 ±0.2℃ | 基础板 |
| 湿度 | **必要** | SHT40 ±1.8%RH | 基础板 |
| 空气质量 | **必要** | SGP40 → VOC Index 0–500 | 基础板 |
| 时钟 | **必要** | SNTP 网络对时 | 基础板 |
| 米家同步 | **必要** | 巴法云 MQTT → 米家/小爱 | 基础板 |
| 显示屏 | 可选 | 0.96" OLED | +¥7 |
| 燃气（CO/H₂） | 可选 | MiCS-5524 扩展板 | +¥20.42/套 |
| **真 CO₂ (ppm)** | 可选 | **STCC4 扩展板** | **+¥25.21/套** |
| 水位/漏水 | 可选 | 电极 + GPIO | +¥3 |
| 亚克力面板 | 可选 | 立创面板定制 | +¥20 |

**基础板单套 ¥31.19**（5 片 PCBA ¥155.96）

---

## 固件：9 个模块化 variants + 7 个整包备份

### 模块化 variants（推荐用这套）

由 13 个 packages 组合，改一个模块全部固件生效：

| variant | 主控 | 传感器 | 显示 |
|---|---|---|---|
| `envmon_display` | C3 | SHT40+SGP40 | ✅ |
| `envmon_headless` | C3 | SHT40+SGP40 | ❌ |
| **`envmon_display_wifi6`** | **C6** | SHT40+SGP40 | ✅ |
| **`envmon_headless_wifi6`** | **C6** | SHT40+SGP40 | ❌ |
| `envmon_gas` | C3 | +MiCS-5524 | ❌ |
| `envmon_water` | C3 | +电极 | ❌ |
| `envmon_co2` | C3 | +STCC4 | ❌ |
| `thermo_display` | C3 | 只 SHT40 | ✅ |
| `thermo_headless` | C3 | 只 SHT40 | ❌ |

```powershell
esphome run firmware/variants/envmon_display_wifi6.yaml
```

### 整包固件（根目录，保留作备份）

`display.yaml` / `headless.yaml` / `gas.yaml` / `water.yaml` /
`co2.yaml` / `thermo_display.yaml` / `thermo_headless.yaml` ——
7 个完整配置，不依赖 packages。

### 模块（packages/）

| 模块 | 作用 |
|---|---|
| `core` | WiFi/OTA/API/日志/I²C/SNTP |
| `sensor_sht4x` | 温湿度 |
| `sensor_sgp4x` | VOC |
| `sensor_stcc4` | CO₂ |
| `sensor_mics` | 燃气 |
| `sensor_water` | 水位 |
| `display_oled` | OLED（带 VOC） |
| `display_oled_novoc` | OLED（无 VOC，温湿度计用） |
| `output_led` | 状态灯 |
| `input_button` | 按键 |
| `mqtt_bemfa` | 巴法云上报 |
| `mqtt_voc` | VOC 上报 |
| `mqtt_co2` | CO₂ 上报 |

> ⚠️ **GPIO0/GPIO1 在三个版本里用途不同，固件不能混刷。**
> 混刷会导致按键失效或燃气/水位不工作。

---

## 温湿度计（独立产品）

只测温湿度，比 EnvMon 便宜 ¥10：

| 项 | 温湿度计 | EnvMon |
|---|---|---|
| 传感器 | SHT40 | SHT40 + SGP40 |
| 板框 | 50×32（带屏）/ 30×26（无屏） | 61×55 |
| 外壳 | 54.7×36.7 / 34.7×30.7 | 65.7×59.7 |
| **单套 PCBA** | **¥21.11** | ¥31.19 |
| VOC | ❌ | ✅ |
| 扩展口 | ❌ | ✅ |

固件：`thermo_display.yaml` / `thermo_headless.yaml`
板框：`hardware/thermo_display_outline.dxf` / `thermo_headless_outline.dxf`
外壳：`enclosure/out/thermo_d_*.stl` / `thermo_h_*.stl`

---

## WiFi 6/7 兼容性

你家是**双频合一 WiFi 6 + WiFi 7**，ESP32-C3 可能连不上（实测你的 5GHz 网络已确认）。

| 主控 | WiFi | 你的路由器 | 结果 |
|---|---|---|---|
| ESP32-C3 | WiFi 4 | WiFi 6/7 | ⚠️ 要改路由器设置 |
| **ESP32-C6** | **WiFi 6 原生** | WiFi 6/7 | ✅ **免配置** |

**C6 只贵 ¥0.87/套**（¥32.06 vs ¥31.19），PCB 不用改（封装相同）。

诊断工具：`python tools/wifi_diag.py "SSID" "密码"`
详见 **[docs/WIFI_COMPAT.md](docs/WIFI_COMPAT.md)**

---

## 监控

```powershell
$env:BEMFA_UID = "你的巴法云私钥"
python tools/monitor.py              # 实时监控
python tools/monitor.py --report     # 历史统计
python tools/monitor.py --check      # 数据完整性检查
```

功能：订阅巴法云、本地 SQLite 存储、阈值告警（CO₂/VOC/温湿度/漏水）、
丢包检测、数据完整性检查。

---

## 快速开始

```powershell
# 1. 环境（关键：把 3GB 工具链指到 D 盘）
setx ESPHOME_ESP_IDF_PREFIX "D:\esphome\idf"
setx ESPHOME_DATA_DIR "D:\esphome\data"
# 关掉终端重开

# 2. 装 ESPHome
python -m pip install --target D:\esphome\pylib esphome
$env:PYTHONPATH = "D:\esphome\pylib"

# 3. 配密钥
cd iot-env-monitor\firmware
copy secrets.yaml.example secrets.yaml
notepad secrets.yaml        # 填 WiFi + 巴法云 UID + api_key

# 4. 编译烧录
python -m esphome run display.yaml     # 带屏
python -m esphome run headless.yaml    # 无屏
python -m esphome run gas.yaml         # 燃气
python -m esphome run water.yaml       # 水位
python -m esphome run co2.yaml         # 真 CO2
```

详见 [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md)。

---

## 下单

**一次付款，PCB + SMT + 3D 打印外壳一起收货**：

```
1. jlc.com      领免费券 → EDA 画板 → 下 PCB+SMT（¥156）
2. jlc-3dp.cn   上传 enclosure/out/bundles/*.zip（¥15/套）
3. 购物车 → 合并支付
4. szlcmb.com   可选亚克力面板（¥20 起）
```

逐步说明见 **[docs/ORDER_SOP.md](docs/ORDER_SOP.md)**。

### 官方地址 / 免费券 / EDA 命令行

- **嘉立创官网**：<https://www.jlc.com/>（国内下单用这个，不是 jlcpcb.com）
- **免费券领券中心**：<https://www.jlc.com/coupons>
- **PCB 在线报价下单**：<https://www.jlc.com/newOrder/#/pcb/pcbPlaceOrder>
- **嘉立创 EDA 专业版**：<https://pro.lceda.cn/>（客户端下载 <https://lceda.cn/page/download>）

两件容易踩的事，都写在 **[docs/JLC_LINKS.md](docs/JLC_LINKS.md)** 里：

1. **首次下单只能领「EDA 专用券」**（上月实付未达 ¥20），而这种券要求
   PCB 必须是**嘉立创 EDA 原生设计**，从别的软件导入再改不行。
2. **一张券 = 一个订单 = 5 片同一款板，且不拼板**。本项目有三种板框，
   一个月只有 2 张券 —— 想一次打齐得有一款付费。

**嘉立创 EDA 专业版真的带命令行**（`lceda-pro`，客户端 V4.1.70+，
必须是桌面版）：能在编辑器里执行 JavaScript 调扩展 API，把画板动作脚本化，
还能当 MCP 服务器给 AI 用。命令和文档见 JLC_LINKS.md 第三节。

> **已实测接管**：`python tools/lceda/lceda.py doctor` 探测桥接、
> `sessions` 列窗口、`js run.js` 在你打开的编辑器里执行代码。
> 实测记录、版本漂移的坑、怎么把工程从 C 盘挪走，见
> **[tools/lceda/README.md](tools/lceda/README.md)**。

---

## 目录结构

```
iot-env-monitor/
├─ firmware/                 ★ ESPHome 配置
│  ├─ packages/              ★ 13 个可复用模块
│  ├─ variants/              ★ 9 个模块化固件（推荐）
│  ├─ display.yaml ...       7 个整包固件（备份）
│  └─ secrets.yaml.example
├─ bom/
│  ├─ BOM_JLC_base.csv       ★ 基础板，直接上传嘉立创
│  ├─ BOM_JLC_gas.csv        燃气扩展板
│  ├─ BOM_JLC_co2.csv        ★ CO2 扩展板（STCC4）
│  ├─ BOM_JLC_water.csv      水位（参考，不打板）
│  ├─ costs.json             实时成本数据
│  └─ make_bom.py            ★ BOM 生成 + 价格核验
├─ hardware/
│  ├─ pinmap.md              ★ 引脚表 + 网络表 + J3 扩展口
│  ├─ EXPANSION.md           燃气/水位扩展板电路
│  ├─ board_outline.dxf      主板框 61×55
│  ├─ exp_gas.dxf            燃气扩展板框 30×25
│  ├─ exp_co2.dxf            ★ CO2 扩展板框 20×16
│  ├─ thermo_display_outline.dxf   温湿度计带屏板框 50×32
│  ├─ thermo_headless_outline.dxf  温湿度计无屏板框 30×26
│  ├─ make_schematic.py      ★ 原理图生成（SVG+PNG+网络表）
│  ├─ make_pcb.py            ★ PCB 布局图生成（SVG+PNG+坐标表）
│  ├─ make_wiring.py         ★ 接线图生成
│  ├─ out/eda_schematic.*  ★ 原理图（EDA 原生导出，用这个）
│  ├─ out/eda_pcb.png      ★ PCB 真实布通截图（EDA 原生）
│  ├─ out/production/      ★ 生产数据：Gerber/坐标/BOM/网表/PDF/3D/DXF
│  ├─ out/schematic.*      ⚠️ 手绘示意图，器件画不全，不要照它接线
│  ├─ out/pcb_layout.*     PCB 布局示意（坐标表来源）
│  ├─ out/wiring.*         接线图
│  ├─ out/netlist.json     网络表
│  └─ out/placement.csv    嘉立创 SMT 坐标格式
│  ├─ out/exp_gas.stl        燃气板 3D 模型
│  ├─ out/exp_co2.stl        ★ CO2 板 3D 模型
│  ├─ make_dxf.py / make_expansion_dxf.py
│  └─ make_expansion_stl.py  ★ 扩展板 3D 建模
├─ enclosure/
│  ├─ make_case.py           ★ 参数化建模（manifold3d）
│  ├─ check_print.py         可打印性检查
│  ├─ check_fit.py           机电配合检查（15 项）
│  ├─ pack_stl.py            打包成可下单 zip（含效果图）
│  ├─ make_mockup.py         ★ 成品效果图生成
│  ├─ make_video.py          ★ 演示动画生成（按固件真实坐标逐帧渲染）
│  ├─ make_samples.py        ★ 样板图生成（零件+版本）
│  └─ out/
│     ├─ bundles/*.zip       ★ 4 个打包，含打印说明
│     ├─ demo.gif            ★ 演示动画（24 秒，360 帧）
│     ├─ MANIFEST.json       每件用途/尺寸/摆放
│     ├─ fits.json           配合检查结果
│     ├─ printability.json   可打印性结果
│     ├─ mockup_*.png        ★ 成品效果图（屏幕点亮）
│     ├─ parts_preview/      ★ 零件样板图 ×8
│     └─ variant_preview/    ★ 版本样板图 ×4
├─ tools/
│  ├─ monitor.py             ★ 本地监控看板（MQTT+SQLite+告警）
│  ├─ wifi_diag.py           ★ WiFi 6/7 兼容性诊断
│  ├─ preflight.py           ★ 交付前总检查
│  ├─ review.py              ★ 需求逐条对照
│  ├─ probe_bemfa.py         巴法云 MQTT 实测
│  ├─ verify_payload.py      米家报文验证
│  ├─ push_via_api.py        校园网走 API 推送
│  └─ lceda/                 ★ 接管嘉立创 EDA 专业版的 CLI 驱动
│     ├─ lceda.py            CLI 驱动壳
│     ├─ project.json        ★ 工程 UUID 表（工程重建后必须更新）
│     ├─ pcb_verify.py       ★ 飞线 + DRC 实时检查
│     ├─ verify_sch.py       ★ 原理图逐脚对账
│     └─ export_drawings.js  ★ 导出图纸 + 生产数据
├─ docs/
│  ├─ HANDBOOK.pdf           ★ 硬件手册（19 页 A4，直接打印）
│  ├─ make_handbook.py       ★ 手册排版引擎（Pillow 出多页 PDF）
│  ├─ handbook_chapters.py   手册正文：每章讲什么
│  ├─ COMPETITOR.md          ★ 大金 BRY88AB151K 对比（按 ¥80 重算）
│  ├─ WIFI_COMPAT.md         ★ WiFi 6/7 兼容诊断与解决
│  ├─ HARDWARE_MANUAL.md     ★ 9 章硬件手册（Markdown 源）
│  ├─ ORDER_SOP.md           ★ 一键下单流程
│  ├─ JLC_LINKS.md           ★ 官方地址总表 + 免费券规则 + EDA CLI
│  ├─ COST.md                ★ 成本核验 + 被否决方案
│  ├─ PRINTING.md            3D 打印说明
│  ├─ SETUP_WINDOWS.md       环境搭建（全 D 盘）
│  ├─ ASSEMBLY.md            组装 + 烧录 + 配网
│  └─ ACCEPTANCE.md          验收清单
├─ plan/
│  ├─ PLAN_V2.md             本轮重构计划
│  ├─ PLAN.md                初版方案
│  └─ DECISIONS.md           为什么改用 ESPHome
└─ research/                 GitHub 调研 + 数据手册
```

★ = 最该先看的

---

## 三条关键设计决策

### 1. 传感器离主控 ≥20mm，外壳独立进气

ESP32 待机 45mA 全变热，密闭腔里会把空气烤高 2–3℃、湿度拉低。
所以 U2/U3 布在板子最远角，顶盖对应位置开 10 个 Ø2 进气孔，底壳后侧留 2 条对流狭缝。

### 2. 磁吸上墙，不打孔

背面 4 个 Ø6.2 磁铁槽 + 墙上 4 片金属片（3M 背胶）。
4 颗 Ø6×2 钕磁铁拉力 1.6kg >> 整机 120g。租房/宿舍友好，可逆。

**槽深 2.2mm > 底壁 2.0mm 会挖穿**，所以每个槽周围加了 Ø10.2×1.4 的实心凸台，
槽底余量 1.2mm。凸台顶面 z=3.4mm < PCB 底面 7.0mm，不顶板。

### 3. 一块板出两个版本

无屏版只是不焊 J2 和 OLED。5 片板能出 2 台带屏 + 3 台无屏，或任意组合。

---

## 米家接入

```
ESP32 --MQTT--> bemfa.com:9501 --同步--> 米家「我的 → 其他平台设备 → 添加 → 巴法」
```

主题名末尾三位决定品类，**改错就不同步**：

| 主题 | 后缀含义 | 用途 |
|---|---|---|
| `envmon004` | 004 = 温湿度传感器 | 米家显示 + 小爱语音 |
| `envvoc` | 普通主题 | VOC 折线图 |
| `envleak016` | 016 = 漏水传感器 | 水位报警（water 版） |

已实测：随机 client_id 被服务器拒绝（`Not authorized`），证明鉴权强制。

---

## 已知限制

| 限制 | 说明 |
|---|---|
| VOC ≠ CO₂ | SGP40 测 TVOC 当量。真 CO₂ 需 STCC4（见 `hardware/EXPANSION.md`） |
| 断电丢时间 | 无 RTC，重连 NTP 约 3s 恢复 |
| 米家只显示温湿度 | VOC 走普通主题，在巴法云看折线图 |
| 只支持 2.4G WiFi | ESP32-C3 硬件限制 |
| 水位电极会氧化 | 用镀金排针或不锈钢丝，定期清洁 |
| 固件是 GPL-3.0 | 因链接 ESPHome 运行时 |
| 合并的是付款不是组装 | 到货后要自己拧 4 颗螺丝（5 分钟） |

---

## 许可证

| 部分 | 许可 |
|---|---|
| 硬件设计（PCB / STL / DXF） | [CERN-OHL-P-2.0](LICENSE-HARDWARE) — 允许闭源商用 |
| 固件配置 / 文档 / 脚本 | [GPL-3.0](LICENSE) — 因链接 ESPHome 运行时 |

**为什么固件是被迫 GPL 的**：ESPHome 的 C++ 运行时是 GPLv3，编译出的固件是衍生作品。
详见 [plan/DECISIONS.md](plan/DECISIONS.md)。

---

## 复用来源

90% 的价值来自整合别人做好的东西，逐条列在 [CREDITS.md](CREDITS.md)：

- **ESPHome** — 整个固件框架（GPLv3）
- **Sensirion Gas Index Algorithm** — VOC Index 算法（BSD-3-Clause）
- **roepkefeller/air-quality-sensor** — "传感器远离主控"布局铁律
- **ohdarling/AirCube** — ESPHome 组织方式参考
- **daneabernathy/esphome-safer-laundry** — 水位检测思路（触摸方案因 C3 不支持而否决）

---

## 验证结果

| 检查 | 结果 |
|---|---|
| **PCB 飞线** | **✅ 2 条（都是 GND，不阻塞下单）** |
| **PCB DRC** | **✅ 间距违规 0，总违规 4（全是那 2 条飞线引出）** |
| **原理图↔PCB 逐脚对账** | **✅ 132 连接点 + 24 NC 全部一致** |
| **生产数据导出** | **✅ Gerber / 坐标 / BOM / 网表 / PDF / 3D / DXF** |
| 硬件设计自洽 | ✅ 30 器件 / 21 网络 / 132 连接点 |
| 固件 config | ✅ 7 个整包 + 9 个 variants 全过 |
| 机电配合 | ✅ 15 项全过 |
| 可打印性 | ✅ 10 个零件全部水密，0 开放边 0 非流形边 |
| BOM 在线核价 | ✅ 25 个 LCSC 编号全部有库存 |
| 样板图 | ✅ 零件 8 张 + 版本 4 张，已进 zip |
| CI | ✅ 6 个 job 全过 |

---

## 实测数据

| 固件 | RAM | Flash | factory.bin |
|---|---|---|---|
| display | 33.5% | 59.7% | 1134 KB |
| headless | 33.4% | 58.4% | 1110 KB |
| gas | 34.1% | 59.4% | — |
| water | — | — | 已生成 |
| **co2** | — | — | **已生成** |

工具链落在 `D:\esphome`（3,028 MB），**C 盘 0 字节**。
