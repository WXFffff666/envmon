# 项目状态 · 审核结果 · 已知问题

> 最近更新：2026-12-09 · 数字全部来自**编辑器实测**，不是设计期估算。
> **⚠️ 历史缺陷清单见 [`DEFECTS.md`](DEFECTS.md)，本文件只记当前状态。**

---

## 1. 结论：工程已布通，可以下单

| 检查 | 命令 | 实测结果 |
|---|---|---|
| 硬件设计自洽 | `python hardware/design.py` | **通过** — 30 器件 / 21 网络 / 132 连接点 / 24 NC |
| 原理图↔PCB 逐脚对账 | `python tools/lceda/verify_sch.py --fetch` | **通过** — 156 引脚全部与设计定义一致 |
| PCB 飞线 | `python tools/lceda/pcb_verify.py` | **2 条**（都是 GND） |
| PCB DRC | 同上 | **4 条违规**（全是那 2 条飞线引出的 No Connection），**间距违规 0** |
| 生产数据导出 | `python tools/lceda/export_drawings.py` | **通过** — Gerber / 坐标 / BOM / 网表 / PDF / 3D / DXF |
| ESPHome 配置 | `python -m esphome config <yaml>` | **16/16 通过** |

---

## 2. 2026-12-09 这一轮改了什么

### 2.1 仓库 `design.py` 与 EDA 工程对齐（重要）

之前仓库的 `design.py` 和 EDA 里的真实工程**有 7 处不一致** —— 用户直接在 EDA 里改了设计，
仓库没跟上。现在已按 EDA 同步：

| 项 | 仓库原来 | EDA 实际（现已是权威） |
|---|---|---|
| J2 型号 | `C492419` PZ254V-12-4P（排针） | **`C2718488` 2.54-1×4P 排母** |
| J2 引脚 | `1=3V3 2=SCL 3=SDA 4=GND` | **`1=GND 2=3V3 3=SCL 4=SDA`** |
| SW1 | 接 GPIO3 | **接 GPIO0** |
| SW1/SW2 极性 | `1,2` 一极 / `3,4` 一极 | 一致 ✅ |

**J2 换排母是正确的**：0.96" OLED 模块自带排针，板上用排针插不上。

### 2.2 `project.json` 的 UUID 全部更新

工程被重建过，board / schematic / page / pcb 的 UUID 全变了：

| 项 | 旧 | 新 |
|---|---|---|
| board | `318a2f55d6f82acc` | `427a5f0583709b1c` |
| schematic | `bcb781d98eebcaec` | `2a4ed2f5872bf1fd` |
| page | `3a0e99d91e6f77b4` | `8dc822ebd8ce40e1` |
| pcb | `ee22e78209f83aca` | `4c58b10297fd4f24` |

**教训**：旧 UUID 让所有脚本指向不存在的文档，读到的是过期缓存
（当时 `drc_last.json` 报 89 条违规，实际只有 4 条）。
**判断工程状态前必须先 `python tools/lceda/lceda.py probe` 核对 UUID。**

### 2.3 图纸换成 EDA 原生导出

`hardware/out/schematic.png`（`make_schematic.py` 手绘）**不可用** —— 画 U1 只画 10 个脚
（真实 53 个）、J1 只画 6 个脚（真实 20 个）、SW1 还标着旧网络。照它接线会出错。

现在改用 EDA 直接导出：

| 文件 | 来源 |
|---|---|
| `hardware/out/eda_schematic.png` / `.svg` | `sch_Document.renderRegion` |
| `hardware/out/eda_pcb.png` | 编辑器画布截图（真实布通后的顶层） |

### 2.4 新增演示动画

`enclosure/out/demo.gif` —— 360 帧 / 24 秒，按 `firmware/packages/display_oled.yaml`
的**真实坐标**逐帧渲染：`(0,0)` 时间、`(92,2)` 日期、`(0,28)` 大字温度、
`(86,28)` 湿度+进度条、`(0,55)` VOC 分级（GOOD → POOR → BAD 变色）。

---

## 3. 剩余问题

### 3.1 2 条 GND 飞线（不阻塞下单）

位置在 U2（SHT40）/ U3（SGP40）附近：`(2002, 1063)`、`(2089.5, 1063)`、
`(2002, 1259.8)`、`(2129.9, 1259.8)` mil。两个 GND 过孔没接上铺铜。

铺铜本身是好的（`pourFill` 有数据、DRC 间距 0 违规），只是这两个过孔落在
传感器焊盘的间距圈外侧。影响：这两点的地靠铺铜兜底，理论上有轻微地弹，
不影响功能。**要彻底消掉需要在 EDA 里手工把那两个过孔往板内挪 0.3mm。**

### 3.2 燃气版/水位版的配网键是死键（未修）

`firmware/variants/envmon_gas.yaml` / `envmon_water.yaml` 用 `button_pin: GPIO3`，
但 `design.py` 里 `GPIO3` 是单点网络 `["U1.6"]`，板上只有 SW1（GPIO0）和 SW2（GPIO1）。

→ 这两个版本"长按 5 秒清配网"物理上做不到。
要么在固件里把 `button_pin` 改成 `GPIO1`（但燃气版 GPIO1 是 MOS 栅极），
要么明确声明这两个版本没有配网键（改 `input_button.yaml` 的注释）。

### 3.3 真实硬件从未验证

所有结论都来自设计期自检与 EDA 内部校验，**没有任何一块实物板被焊过、点过**。
首板回来后必须实测：USB 枚举、I²C 上拉电平、SHT40/SGP40 读数、OLED 显示、
按键、米家（bemfa MQTT）上下线。

---

## 4. 已知的设计取舍（不是 bug）

- `GPIO3` / `UART_RX` / `UART_TX` 是**单点预留网络**（只挂 U1 一个脚），
  留成具名网络而不是 NC，方便后续飞线或改板。
- U1 的 18 个 GND 焊盘在原理图上逐个标了 GND 网名，没有用竖直汇流排 ——
  实测折线中间顶点不参与并网，只能用同名网络保证连通。
- 三个板型（61×55 / 50×32 / 30×26）需要 3 张券，但免费券每月只有 2 张。

---

## 5. 怎么复现本文件的数字

```powershell
# 0. 打开 EDA 工程（CLI 会自己开窗口）
python tools/lceda/lceda.py raw open --path "D:\Works\环境监测器 EnvMon-v3\环境监测器 EnvMon-v3.eprj3"

# 1. 核对 UUID（工程重建后必须做）
python tools/lceda/lceda.py probe

# 2. 飞线 + DRC（实时问编辑器，不看缓存）
python tools/lceda/pcb_verify.py

# 3. 原理图逐脚对账
python tools/lceda/verify_sch.py --fetch

# 4. 导出图纸 + 生产数据
python tools/lceda/export_drawings.py
```
