# EnvMon v2 · 项目说明

一块 **61×55mm** 的 ESP32-C3 板，用**嘉立创免费打板 + SMT 贴片**做的环境监测器。

**必要功能**：温湿度 + 空气质量 + 时钟 + 米家同步
**可选功能**：显示屏 / 燃气 / 水位

[![ESPHome](https://img.shields.io/badge/ESPHome-2026.11.2-blue)](https://esphome.io)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
[![Hardware: CERN-OHL-P-2.0](https://img.shields.io/badge/hardware-CERN--OHL--P--2.0-green)](LICENSE-HARDWARE)

> ## ✅ 工程状态：全部致命/严重设计缺陷已修复并通过嘉立创 EDA 闭环校验（2026-12-08）
>
> 此前独立评审查出的全部阻塞下单问题均已在原生嘉立创 EDA 专业版工程与仓库源码中修复并逐项实测通过（完整复盘见 **[docs/DEFECTS.md](docs/DEFECTS.md)**，实时验收状态见 **[docs/STATUS.md](docs/STATUS.md)**）：
>
> | # | 原缺陷 | 修复与实测验证结果 |
> |---|---|---|
> | 1 | PCB 未布通（69 未连接 + 62 间距违规）且覆铜失败 | **已清零**：修复 `TPcbSinglePolygon` 矩形顶左角原点偏移、`U1` 旋转 90° 天线朝左板边 + `U1_Antenna_Keepout` 多层禁布区、`U2/U3` 本地去耦、双面 GND 实心灌铜 + 缝合过孔；实测 **总飞线 0**，**DRC `passed`（0 错误）**，`.esch2`/`.epcb2` **`format validate` 0 错误** |
> | 2 | `SW1/SW2` 四脚开关接法将 `GPIO0/1` 永久短地 | **已修复**：按 `TS-1187B-C`（`C405945`）同侧常通脚更正为 `1,2→GPIO`、`3,4→GND`；`J2` 改为 `1×4P` 直插排母 `C2718488`（`1=GND 2=3V3 3=SCL 4=SDA`）置于板顶 `(30.5, 51.0)`；`verify_sch.py --fetch` **156 脚 100% 一致**，30 个器件全部写入 `Supplier Part` |
> | 3 | 燃气版/水位版配网键绑在悬空 `GPIO3` | **已修复**：水位版配网键改绑 `GPIO1`（`SW2`）；燃气版（`GPIO0/1` 均被占用）新增 `packages/button_soft.yaml` 提供 Web / Home Assistant 软恢复出厂与重启按钮；16 份 ESPHome 配置全部通过 `esphome config` |
> | 4 | 米家直连协议范围与 SMT 换料费口径失真 | **已更正**：明确巴法云直连米家仅 `envmon004`（`004` 品类）同步温湿度，`envvoc`/`envleak016`/`envair019` 供巴法云曲线、HA 与 `monitor.py` 订阅；SMT 报价纳入嘉立创扩展库真实换料费（¥20/种，3 个通孔排针自焊） |
> | 5 | 3D 外壳屏幕窗错位、USB-C Z 轴偏低、顶盖松脱与脚垫孤岛 | **已修复**：屏幕窗与 `OLED` 中心对齐、USB-C 开孔 Z 轴精准对位 `J1` 并加粗插头护套沉台、内腔加高至 `20.2mm`（外形 `65.7×59.7×24.2mm`，**OLED 直插 8.5mm 标准排母免剪脚**）、顶盖升级四边子母卡扣 + 6mm 按键垂直导筒、脚垫井字筋连体；**10 个零件全部水密且 0 孤岛**，**20 项机电配合与扩展板三维防撞全过** |
> | 6 | 原文档误称 `ESP32-C6-MINI-1` 可免改板直接换贴到 C3 主板 | **已核查拦截**：核对乐鑫官方手册确认 C6 原生 USB 在 Pad 17/18（C3 在 Pad 26/27）、Pad 21 为 NC；**当前 `eda/EnvMon-v3` 主板打板 SMT 必须用 `BOM_JLC_base.csv`（`ESP32-C3-MINI-1-N4` `C2838502`）**，切勿直接换贴 C6 |
>
> **📂 核心分类归档与防丢复用导航**（所有 3D 模型、样板图、制造包与采购单均已按类整理入库）：
> - **[bom/README.md](bom/README.md)** —— **全套元器件 BOM + 按需自焊插件 + 外购组装配件（OLED/螺丝/磁铁/线材）分类采购总表**
> - **[enclosure/out/README.md](enclosure/out/README.md)** —— **全部 3D 模型（10 个外壳 STL + 2 个扩展板 STL）+ 零件样板图 12 张 + 版本样板图 6 张 + 6 个下单直传 ZIP 包分类图鉴**
> - **[hardware/out/README.md](hardware/out/README.md)** —— **打板直传 Gerber + 纯正 UTF-8 CSV/XLSX 贴片坐标表 + 全套原理图/布局图/接线图分类归档**
> - **[eda/README.md](eda/README.md)** —— **嘉立创 EDA 专业版原生工程（0 飞线 / 0 DRC，可直接领免费券下单）**

---

## 图纸（画板照这个）

![封面](docs/img/cover.webp)

| 原理图 | PCB 布局图 |
|---|---|
| ![原理图](hardware/out/eda_schematic.png) | ![PCB](hardware/out/eda_pcb.png) |

![接线图](hardware/out/wiring.png)

- **嘉立创 EDA 原生工程**：`eda/EnvMon-v3/EnvMon-v3.eprj3`（含导出快照 `hardware/out/eda_schematic.png`、`hardware/out/eda_pcb.png`、`Gerber_PCB-EnvMon.zip`、`PickAndPlace_PCB-EnvMon.csv`）
- **原理图**：21 个电气网络、30 个真实器件（156 脚全部对账一致），含"画板必查 5 项"
- **PCB 布局图**：30 个贴装位号 + OLED 占位区、U1 左边天线净空区、双面铺铜、0 飞线 0 DRC
- **接线图**：J2（`1=GND 2=3V3 3=SCL 4=SDA`）/ J3 引脚顺序、外壳开孔对照、装配顺序

> ⚠️ **不要用 `hardware/out/schematic.png` 和 `pcb_layout.png`** —— 那是脚本手绘的示意图，
> 器件画不全（U1 只画 10 个脚，真实 53 个）。原理图一律看 EDA 原生导出的 `eda_schematic.png`。

> **要打印就看 `docs/HANDBOOK.pdf`**（20 页 A4，2.9MB）。
> 重新生成：`python docs/make_handbook.py`
- 配套数据：`netlist.json`（网络表）、`placement.csv`（嘉立创 SMT 坐标格式）
- **生产数据**：`hardware/out/production/` —— Gerber / 贴片坐标 / BOM / 网表 / PDF / 3D 模型 / DXF
  （重新导出：`python tools/lceda/export_drawings.py`，需 EDA 客户端在线）
  - ⚠️ **下单请用 `EnvMon_gerber_clean.zip`**（13 项 / 54 KB）。原始 `EnvMon_gerber.zip` 里多带了
    `Gerber_DocumentLayer.GDL` 和 `Gerber_DrillDrawingLayer.GDD`（钻孔图表，160 KB / 6389 行），
    嘉立创的实物图预览会把这张表当成板子内容渲染出来。详见 [ORDER_SOP.md §3.1.5](docs/ORDER_SOP.md)。

> ⚠️ 板框是 **61×55mm**，不是 61×41。0.96" OLED 模块 27.3mm 加上 U1 16.6mm
> 在 41mm 高的板上放不下（上一版漏算水平重叠，OLED 会压住 U1）。

---

## 成品效果

![带屏版与无屏版对比 + 三种空气状态](docs/img/mockup-compare.webp)

| 3D 打印外壳零件 | 六个版本 |
|---|---|
| ![外壳零件](docs/img/enclosure-3d.webp) | ![六个版本](docs/img/variants-grid.webp) |

屏幕内容按 `firmware/display.yaml` 的真实布局绘制：顶栏时间+日期、大字温度、湿度进度条、VOC 分级（`0.96" SSD1306` 单色 OLED 反白高亮角标自动切换 `GOOD / ! POOR / ! BAD`）。

> 这 4 张图由 `scripts/envmon_art/` 生成（`python scripts/envmon_art/cover.py` 等），
> OLED 一律纯黑底白字单色，与固件里的真实坐标一致。
> STL 真实渲染图见 `enclosure/out/`（`preview_all.png`、`parts_preview/`、`variant_preview/`）。

---

## 功能矩阵

| 功能 | 必要性 | 实现 | 成本 |
|---|---|---|---|
| 温度 | **必要** | SHT40 ±0.2℃ | 基础板 |
| 湿度 | **必要** | SHT40 ±1.8%RH | 基础板 |
| 空气质量 | **必要** | SGP40 → VOC Index 0–500 | 基础板 |
| 时钟 | **必要** | SNTP 网络对时 | 基础板 |
| 米家同步 | **必要** | 巴法云 MQTT（`004` 品类）→ 米家/小爱（同步温湿度） | 基础板 |
| 显示屏 | 可选 | 0.96" OLED（直插 `J2`） | +¥7 |
| 燃气（CO/H₂） | 可选 | MiCS-5524 扩展板 | +¥29.31/套（纯元件 ¥6.62） |
| **真 CO₂ (ppm)** | 可选 | **STCC4 扩展板** | **+¥26.07/套（纯元件 ¥11.39）** |
| 水位/漏水 | 可选 | 电极 + GPIO | +¥3 |
| 亚克力面板 | 可选 | 立创面板定制 | +¥20 |

**基础板单套 ¥61.08**（5 片经济型 SMT 含 ¥180 扩展库换料费共 **¥305.41**；若自行焊接，**纯元件仅 ¥12.92/片**）

> **关于「单片多少钱」**，详见 [COST.md「单片电路板成本」](docs/COST.md)：
> - **按 5 片打（免费券，实际就这样）** → 摊薄 **¥61.08/片**
> - **真的只让嘉立创做 1 片** → **¥248.28/片**（工程费 ¥50 + 换料费 ¥180 不摊了，**贵 4.1 倍**）
>
> 免费券固定 5 片不是"多送 4 片"，而是把每片的固定成本从 ¥202 压到 ¥46。
>
> **单台整机**（1 片 PCBA + 外壳 + 电源 + 线 + 磁铁 + 螺丝）：
> 无屏 **¥101.08** / 带屏 **¥108.08** / 带屏+亚克力面板 **¥128.08**
> （自己焊元件则分别是 ¥52.92 / ¥59.92）

---

## 固件：9 个模块化 variants + 7 个整包备份

### 模块化 variants（推荐用这套）

由 14 个 packages 组合，改一个模块全部配置生效：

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
esphome run firmware/variants/envmon_display.yaml
```

### 整包固件（根目录，保留作备份）

`display.yaml` / `headless.yaml` / `gas.yaml` / `water.yaml` /
`co2.yaml` / `thermo_display.yaml` / `thermo_headless.yaml` ——
7 份固件完整配置，不依赖 packages。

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
| `input_button` | 物理配网按键（长按 5s 清配网） |
| `button_soft` | Web / HA 软恢复出厂与软重启按钮（燃气版专用） |
| `mqtt_bemfa` | 巴法云上报（`004` 同步米家温湿度） |
| `mqtt_voc` | VOC 巴法云曲线 / 看板上报 |
| `mqtt_co2` | CO₂ 巴法云曲线 / 看板上报 |

> ⚠️ **GPIO0/GPIO1 在三个版本里用途不同，固件不能混刷。**
> 混刷会导致按键失效或燃气/水位不工作。

---

## 温湿度计（独立产品）

只测温湿度，去掉 SGP40 与扩展口，体积更小：

| 项 | 温湿度计 | EnvMon |
|---|---|---|
| 传感器 | SHT40 | SHT40 + SGP40 |
| 板框 | 50×32（带屏）/ 30×26（无屏） | 61×55 |
| 外壳 | 54.7×36.7×24.2 / 34.7×30.7×24.2 | 65.7×59.7×24.2 |
| **单套 PCBA（含换料费）** | **¥49.11**（纯元件 ¥5.27） | ¥61.08（纯元件 ¥12.92） |
| VOC | ❌ | ✅ |
| 扩展口 | ❌ | ✅ |

固件：`thermo_display.yaml` / `thermo_headless.yaml`
板框：`hardware/thermo_display_outline.dxf` / `thermo_headless_outline.dxf`
外壳：`enclosure/out/thermo_d_*.stl` / `thermo_h_*.stl`

---

## WiFi 6/7 路由器连接与 C3/C6 引脚兼容性必读

若家里是**双频合一 WiFi 6 / WiFi 7 路由器**，使用主力板 `ESP32-C3-MINI-1-N4`（`C2838502`）只需在路由器开启 2.4GHz（WPA2-PSK 或华硕/小米 IoT 专网）即可稳定连接。

> ⚠️ **硬件选型重要提醒（切勿直接换贴 C6）**：
> `ESP32-C6-MINI-1-N4`（`C5736265`，单套 ¥61.95 vs C3 ¥61.08）虽然外观同为 `16.6×13.2mm` 53 脚封装，但**内部模块焊盘功能与 C3 不兼容**（C6 原生 USB 在 Pad 17/18，而当前 `eda/EnvMon-v3` 主板按 C3 接在 Pad 26/27；I²C 与 Pad 21 亦不同）。**因此直接打现有主板请务必使用 `bom/BOM_JLC_base.csv`（`ESP32-C3-MINI-1-N4`）**，`base_wifi6` 仅作为将来单独改画 C6 版 PCB 时的固件与 BOM 储备。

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
cd envmon\firmware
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
1. jlc.com      领免费券 → 打开 eda/EnvMon-v3 原生工程 → 下 PCB(¥0)+SMT（5片 ¥305.41，或自焊元件 ¥12.92/片）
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
envmon/
├─ eda/EnvMon-v3/            ★ 嘉立创 EDA 专业版原生工程（0 飞线 / 0 DRC / 可直接用免费券下单）
├─ firmware/                 ★ ESPHome 配置
│  ├─ packages/              ★ 14 个可复用模块
│  ├─ variants/              ★ 9 个模块化配置（推荐）
│  ├─ display.yaml ...       7 份固件（整包备份）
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
│  ├─ out/schematic.*        原理图
│  ├─ out/pcb_layout.*       PCB 布局图
│  ├─ out/wiring.*           接线图
│  ├─ out/netlist.json       网络表
│  └─ out/placement.csv      嘉立创 SMT 坐标格式
│  ├─ out/exp_gas.stl        燃气板 3D 模型
│  ├─ out/exp_co2.stl        ★ CO2 板 3D 模型
│  ├─ make_dxf.py / make_expansion_dxf.py
│  └─ make_expansion_stl.py  ★ 扩展板 3D 建模
├─ enclosure/
│  ├─ make_case.py           ★ 参数化建模（manifold3d）
│  ├─ check_print.py         可打印性检查
│  ├─ check_fit.py           机电配合检查（20 项含扩展板防撞）
│  ├─ pack_stl.py            打包成可下单 zip（含效果图）
│  ├─ make_mockup.py         ★ 成品效果图生成
│  ├─ make_samples.py        ★ 样板图生成（零件+版本）
│  └─ out/
│     ├─ bundles/*.zip       ★ 6 个分类打包，含打印说明
│     ├─ MANIFEST.json       每件用途/尺寸/摆放
│     ├─ fits.json           配合检查结果
│     ├─ printability.json   可打印性结果
│     ├─ mockup_*.png        ★ 成品效果图（屏幕点亮）
│     ├─ parts_preview/      ★ 零件样板图 ×12（全模型覆盖）
│     └─ variant_preview/    ★ 版本样板图 ×6（六大版本对照）
├─ tools/
│  ├─ monitor.py             ★ 本地监控看板（MQTT+SQLite+告警）
│  ├─ wifi_diag.py           ★ WiFi 6/7 兼容性诊断
│  ├─ preflight.py           ★ 交付前 60 项总检查
│  ├─ review.py              ★ 需求逐条对照（21 条）
│  ├─ probe_bemfa.py         巴法云 MQTT 实测
│  ├─ verify_payload.py      米家报文验证
│  ├─ push_via_api.py        校园网走 API 推送
│  └─ lceda/                 ★ 接管嘉立创 EDA 专业版的 CLI 驱动
├─ docs/
│  ├─ HANDBOOK.pdf           ★ 硬件手册（20 页 A4，直接打印）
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

主题名末尾三位决定巴法云品类（**注意：巴法云直连米家云端官方仅支持 `004` 温湿度传感器等 7 个基础品类**）：

| 主题 | 协议角色 | 用途 |
|---|---|---|
| `envmon004` | `004` = 米家直连温湿度传感器 | **米家 App 显示温湿度 + 小爱语音查询** |
| `envvoc` | 巴法云普通 MQTT 主题 | 巴法云折线图 / Home Assistant / `tools/monitor.py` 告警 |
| `envleak016` | 巴法云 MQTT 主题（water 版） | 巴法云推送 / Home Assistant / `tools/monitor.py` 漏水告警（不直出米家 App） |
| `envair019` | 巴法云 MQTT 主题（co2 版） | 巴法云曲线 / Home Assistant / `tools/monitor.py` CO₂ 告警（不直出米家 App） |

已实测：随机 client_id 被服务器拒绝（`Not authorized`），证明鉴权强制。

---

## 已知限制

| 限制 | 说明 |
|---|---|
| VOC ≠ CO₂ | SGP40 测 TVOC 当量。真 CO₂ 需 STCC4（见 `hardware/EXPANSION.md`） |
| 断电丢时间 | 无 RTC，重连 NTP 约 3s 恢复 |
| 米家只显示温湿度 | 巴法云直连米家仅同步 `004` 温湿度；VOC / CO₂ / 漏水走巴法云折线图、Home Assistant 或 `tools/monitor.py` |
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
| 七份固件 + 9 个 variants config | ✅ 16 份配置全部通过 `esphome config` |
| 嘉立创 EDA 原理图逐脚对账 | ✅ 156/156 引脚 & 30 个 LCSC 编号 100% 一致（`verify_sch.py --fetch`） |
| 嘉立创 EDA PCB 布线 & DRC | ✅ **总飞线 0**，**DRC `passed`（0 错误）**，`.esch2`/`.epcb2` **`format validate` 0 错误** |
| 机电配合 | ✅ 20 项全过（`65.7×59.7×24.2 mm`，OLED 免剪脚直插、USB-C Z 轴精准对位、四边卡扣、扩展板插 J3 零干涉） |
| 可打印性 | ✅ 10 个零件全部水密，0 开放边、0 非流形边、0 悬空孤岛（含连体脚垫） |
| BOM 在线核价 | ✅ 6 档硬件、29 个 LCSC 编号全部有库存（含扩展库真实换料费与外购件总表） |
| 交付前总检查 & 独立审核 | ✅ `preflight.py` / `audit.py` / `review.py` 全绿通过 |
| 样板图 | ✅ 零件样板图 12 张 + 版本样板图 6 张，已分类归档并进 zip |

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
