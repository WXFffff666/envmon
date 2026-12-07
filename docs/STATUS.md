# 项目状态 · 审核结果 · 已知问题

> 最近审核：2026-12-07 · 提交见 `git log`
> **⚠️ 先读 [`DEFECTS.md`](DEFECTS.md)：5 位独立评审员查出的致命问题在那里，本文件只记状态。**
> 这份文件的用途：把"哪些已经验证过可以用"和"哪些还没做完"分开写清楚，
> 避免别人拿到仓库后误以为可以直接下单。

---

## 1. 审核结果（可复跑）

| 检查 | 命令 | 结果 |
|---|---|---|
| 硬件设计自洽 | `python hardware/design.py` | **通过** — 30 器件 / 21 网络 / 132 连接点 / 24 NC，无重复焊盘、无悬空未标注 |
| 原理图逐脚对账 | `python tools/lceda/verify_sch.py --fetch` | **通过** — 从 EDA 反向读网表，156 引脚全部与设计定义一致 |
| 文档/仓库审核 | `python tools/audit.py` | **通过** — 32 项 OK，0 建议，0 必须修 |
| 交付前自检 | `python tools/preflight.py` | **通过** — 49 项 OK，0 警告，0 失败 |
| PCB 间距 DRC | `python tools/lceda/pcb_drc_report.py` | ❌ **62 条 Safe Spacing（46 条铜贴铜）** |

---

## 2. 已完成且已验证

### 硬件定义
`hardware/design.py` 是唯一权威源（器件真实焊盘表 + 显式网络表 + 自校验）。
这一轮按立创库的真实符号修掉了 4 个会让首板直接报废的错误：

| # | 问题 | 后果 |
|---|---|---|
| 1 | ESP32-C3-MINI-1 焊盘号整体错位（真实 `3=3V3`、`8=EN`、`12=IO0`、`26/27=USB`、`30/31=UART`） | 3V3 与 GND 接反，上电即烧 |
| 2 | SGP40 的 SDA/SCL/VDD 焊盘号错（真实 `1=VDD 2=VSS 3=SDA 5=VDDH 6=SCL 7=GND`） | VOC 传感器接不上 I²C |
| 3 | LED 阳极/阴极反了（符号 `pin1=K`、`pin2=A`），且 R5 被网络表短路成悬空 | 灯不亮 + 限流电阻形同虚设 |
| 4 | SRV05-4 把 VBUS 接到 pin1、VCC(pin5) 悬空（真实 `1/3/4/6=I/O`、`2=GND`、`5=VCC`） | 5V 直灌 USB 数据线 |

另外补全了 USB-C 16P 全脚位（A/B 两排 VBUS/GND/D± 并联）与 U1 全部 18 个 GND 焊盘。

### 原理图（嘉立创 EDA 原生）
`eda/EnvMon-v3/`，30 元件、132 条带网名引线、24 个 No-Connect，A4 图框内无重叠。
导出图：`hardware/out/eda_schematic.png`。这份原生工程是「EDA 专用券」首单 0 元的凭据。

### PCB 板级结构
板框 61×55 R2（编辑器识别为板框）、4 个 Ø3.2 非金属化安装孔、30 器件按
`hardware/out/placement.csv` 摆放（中心偏差 ≤2 mil）、双面 GND 铺铜。

### 外壳
`enclosure/out/*.stl` 已按正确外廓 65.7×59.7×21.0mm 重建。
USB 开孔与按键孔的位置**改为从 `placement.csv` 反推**——原来写死在 +X 壁，
和板上 J1(y=4.5 下边)/SW1/SW2(y=8/16 右侧) 完全对不上，装上去插头插不进、按键按不到。
`tools/audit.py` 已加入这条一致性检查（`audit_mech()`），防止复发。

---

## 3. 未完成 · 下单前必须解决

### 3.1 PCB 自动布线未布通（阻塞下单）

> 实测 DRC：**No Connection 69 + Safe Spacing 62（46 条铜贴铜）**。
> 板子做出来是没连线、还带短路的，**不能下单**。数字以 	ools/lceda/drc_last.json 为准。

实测：

| 引擎 | 结果 |
|---|---|
| `autoRouting`（常规，COMPLETION） | 0 / 21 布通 |
| `startAutoRouting` + `ULTRA_FAST` + `engineConfig` | 0 / 21 布通 |

作业日志的关键行：

```
0.1 sealed precheck: .1(3V3) .1(3V3) ... .5(VBUS)     ← 所有焊盘被判 sealed
0.1 net round 0 open -
0.1 segs 0 vias 0 len 0 violations 0
已写回：过孔 0、导线 0
```

已排除的原因：

- **文档未激活** —— 已确认 `activateDocument` 的参数是 **tabId**（不是文档 UUID），
  传错会静默返回 false，作业"完成"但一根线不出。现在返回 true。
- **铺铜遮挡** —— 单独一次 invoke 先清空铺铜（复查 found=0）再布线，仍 0 通。
- **板框未识别** —— `zoomToBoardOutline` 返回 true。
- **焊盘压板边** —— 器件包围盒 maxX 曾正好等于板框右边界（2401.574 vs 2401.576），
  已把按键内移，maxX 降到 2322.9，仍 0 通。
- **区域/填充遮挡** —— regions 0、fills 0、pours 0、lines 0。

下一步待试：搭一块**手工指定网络**的最小对照板（两个不同阻值电阻共一个网络），
判断是引擎在本机/本版本不出结果，还是这块板有残余结构问题。

### 3.2 真实硬件从未验证

所有结论都来自设计期自检与 EDA 内部校验，**没有任何一块实物板被焊过、点过**。
首板回来后必须实测：USB 枚举、I²C 上拉电平、SHT40/SGP40 读数、OLED 显示、
按键、米家（bemfa MQTT）上下线。

---

## 4. 已知的设计取舍（不是 bug）

- `GPIO3` / `UART_RX` / `UART_TX` 是**单点预留网络**（只挂 U1 一个脚），
  留成具名网络而不是 NC，方便后续飞线或改板。`design.py` 的 `RESERVED_SINGLE` 里有说明。
- U1 的 18 个 GND 焊盘在原理图上逐个标了 GND 网名，没有用竖直汇流排 ——
  实测折线中间顶点不参与并网，只能用同名网络保证连通。
- 三个板型（61×55 / 50×32 / 30×26）需要 3 张券，但免费券每月只有 2 张。
