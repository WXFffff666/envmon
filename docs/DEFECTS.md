# 独立审判团结论 · 缺陷清单

> 2026-12-07 由 **5 位空白上下文的独立评审员**分别审查（电气 / 可制造性 / 固件与米家 /
> 文档 / 工程性），他们只读代码、跑脚本、查数据手册与官方文档，不引用作者自评。
> 本文件是他们的结论汇总 + 处置状态。**先看这一节，再看别的文档。**

---

## 结论：现在不能交付，也不能下单

理由不是"文档写得不好"，而是下面这几条被判为**致命**的问题同时存在。

---

## 一、致命（会让板子做出来不能用）

### 1.1 PCB 没布通 —— 阻塞下单

| 项 | 实测值 |
|---|---|
| 未连接焊盘 | **69**（SMD 58 + 插件 10 + 过孔 1） |
| 间距违规 | **62**（其中 **46 条 minDistance=0，即铜与铜相触 = 短路**） |
| 其中盘中孔 | 5 处（免费券工艺不支持） |
| 走线压在钻孔上 | 6 处 |
| 原理图↔PCB 网表错误 | 1 条 |

`tools/lceda/drc_last.json` = `{"state":"failed","totalCount":134}`。
`route_plan.json` 自己记录 `failed: 9` 个网络。

**原因（已定位）**：网格布线器的焊盘避让与实际写出的线对不上——例如 I2C_SDA 的
`(1796.26,1107.28)→(1796.26,1176.18)→(1865.16,1176.18)` 直接横穿 R3 的两个焊盘
`(1801.05,1181.10)` / `(1860.37,1181.10)`，把 3V3 与 I2C_SDA 短在一起。

**状态：未修复。** 这条是当前第一优先。

### 1.2 SW1/SW2 的四脚开关接法可能把 GPIO0/GPIO1 永久短到 GND

`design.py` 里 `GPIO0 = {SW1.1, SW1.3}`、`GND = {SW1.2, SW1.4}`。
四脚轻触开关内部是"两侧各两个端子、同侧常通"。若库里 1/2 同侧、3/4 同侧，
则 1 与 3 分属两极 —— **GPIO0 同时接了两极 = 永久短地**。
配合现有固件（`INPUT_PULLUP` + inverted + 长按 5s 触发 `factory_reset`），
表现为**每次开机 5 秒后自动清 WiFi**，设备永远停在配网 AP。

**状态：未修复。** 需要先量实物"不按时哪两脚常通"，再把同侧两脚并到同一网络。
这是必须由人拿万用表确认的，我不替你猜。

### 1.3 燃气版 / 水位版的配网键是死键

`firmware/variants/envmon_gas.yaml` / `envmon_water.yaml` 用 `button_pin: GPIO3`，
但板上只有 SW1/SW2，`GPIO3` 在 `design.py` 里是单点网络 `["U1.6"]`，也没引到任何排针。
→ 这两个版本"长按 5s 清配网"物理上不存在。

**状态：未修复。** 要么加 SW3，要么把配网键改到 SW2 并把 GPIO1 的 MOS 挪走，
要么明确声明这两个版本没有配网键。

### 1.4 "CO₂ / VOC / 漏水进米家"在协议层不成立

巴法官方《小爱同学接入》只支持 **7 个品类**：001 插座、002 灯、003 风扇、
**004 传感器（只读 on/t/h/pm25/pa）**、005 空调、006 开关、009 窗帘。
`019`（空气质量）与 `016`（漏水）只存在于巴法**本地网关**的品类表里，
直连云 MQTT 走不到那条路。

→ 米家里能看到的只有 `xxx004` 的**温度和湿度，且只读**；VOC / CO₂ / 漏水都不存在。
`RESEARCH.md`、`co2.yaml`、`audit_report.json` 的"米家主题一致"互相自证，但与官方口径不符。

**状态：文档未更正。** 硬件能做，但"米家多参数"这个卖点必须删掉或改走本地网关。

### 1.5 手绘原理图曾把脚号整体印错（**已修**）

`hardware/make_schematic.py` 的图上印的 U1 脚号是编的：`2=3V3、11=EN、5/6=I²C、18/19=USB`。
照图接线 → **3V3 接到 pad2（真实 GND）→ 电源短地；EN 接到 pad11（真实 GND）→ 芯片常关**。
SGP40 还被画成 4 脚（真实 6 脚，VDDH 丢失）。

**状态：本轮已修。** `draw_ic()` 现在把"字典 key"和"印出来的脚号"分开，
U1/U3/U5 的显示号改成 `design.py` 的真实焊盘号，`schematic.png/svg`、`netlist.*` 已重生成。

### 1.6 `pinmap.md` 引脚表 15 行错 14 行（**已修**）

整张表把模组焊盘号写错（`2=3V3`、`11/14=EN`、`5/6=I²C`、`18/19=USB`、`20/21=UART`），
而 README 与 ORDER_SOP 都让人"按 pinmap 连线"。

**状态：本轮已修。** §2 现在由 `design.py` 直接生成，并标注"不要手改"。

---

## 二、严重

| # | 问题 | 证据 | 状态 |
|---|---|---|---|
| 2.1 | `design.py` 不是单一权威源：`make_schematic.py` 自带一套 `COMPONENTS/PASSIVES/mcu_map`，导致 `netlist.json` 只有 93 个焊盘、与设计源差 **26 个网络名**（`U1.3` 一边 3V3 一边 GPIO0、`U5.1` 一边 USB_DM_C 一边 VBUS） | 评审员逐脚比对 | **已修**：`make_schematic.py` 改为 `from design import ...`，`netlist.json` 现在 132 点、与 design 完全一致 |
| 2.2 | `audit.py` 的 `fail()` 从未定义 → 机械一致性检查一失败就 `NameError` 崩掉，报告不写出 | 实跑复现 | **已修**：补 `fail()`，并把 `audit_mech` 的子串检查换成 AST 判定 |
| 2.3 | `audit.py` 在默认 GBK 控制台崩于 `¥` | 实跑复现 | **已修**：`main()` 开头 `stdout.reconfigure(utf-8)` |
| 2.4 | `preflight.py` strapping 检查缩进写坏：`FW_LIST` 在内层循环里，实际只查 GPIO9，`ok()` 无条件执行 | 把 `GPIO3` 改成 `GPIO8` 仍报 OK | **已修**：7 个固件 × GPIO8/9 全查 |
| 2.5 | `preflight.py` 读了 `pinmap.md` 却从未使用；全文件无 `.dxf` 引用 | 改 pinmap 后仍报"与 pinmap 一致" | **待修** |
| 2.6 | `bom/make_bom.py` 断网时把失败项写成 `price: 0.0`、照常输出 `costs.json`、退出码 0（base 单价 ¥31.19 → ¥18.30），还把 `err:true` 写进 6 小时缓存 | 把接口改死地址实测 | **已修**：价格失败即中止（退出码 2），缓存只写成功项 |
| 2.7 | `pcb_build.py` DRC 失败仍 `print("✓ PCB 构建完成")` 并 `return 0` | `drc_last.json` 是 failed | **已修**：DRC 未过返回 1 |
| 2.8 | `make_pcb.py` 布局自检只 print、照样写 `placement.csv`、退出码 0 | 把 U1 挪到 x=8 仍 exit 0 | **已修**：收集 FAIL，最后返回 1 |
| 2.9 | 一批"只有壳"的检查：`audit_scripts` 两个循环 `pass` 结尾后无条件 OK；"扩展板 STL 2 个"不看数字；`audit_repro` 只做 `ast.parse` | 代码可见 | **待修** |
| 2.10 | git 不可用时 `secrets.yaml` / 缓存两类检查静默变绿 | 非仓库副本实测 | **待修** |
| 2.11 | 仓库里的 `eda/EnvMon-v3/` 是**无铜旧版**（0 根走线），且 `format validate` 报 4 个 schema error + 16 条孤儿 POURED | `format validate` 实跑 | **待修**：需要把 live 工程重新导出同步 |
| 2.12 | 铺铜灌不出铜：`POUR=0`、38 条 `POURED` 的 `pourFill` 全空；`rebuildAllCopperRegions`/`rebuildCopperRegionsByLayer`/对象自身 `rebuildCopperRegion` 全返回空 | 三种填充方式 + 直接改规则 + 设 `Direct-connected` 都试过 | **未解决**，GND 26 条飞线的直接原因 |
| 2.13 | 免费券只免 PCB，SMT 不免：13 种扩展库换料费 ≈ **¥260 起**（官方 20 元/种编带），而 `ORDER_SOP.md` 写"换料费 ¥30、合计 ≈¥156" | 官方说明 + 逐个查 20 个编号 | **待修**：报价低估约一个数量级 |
| 2.14 | `R3/R4/R7/R8` 在 EDA 工程里没有 `Supplier Part`，走"从 EDA 带入 BOM"会缺 4 行（R7/R8 是 USB-C 的 CC 下拉，缺了不通电） | 评审员查工程 | **待修** |
| 2.15 | `hardware/out/placement.csv` 不是这块板的坐标表：含不在板上的 `OLED` 行；U1 与 EDA 实际摆放差 **2.74mm** | 评审员比对 | **待修**：坐标应一律用 EDA 导出 |
| 2.16 | J2/J3/J4 是插件件，BOM 与 SMT 报价里没单列（官方：插件工程费 ¥20 + ¥0.1/焊点） | 官方问答 | **待修** |
| 2.17 | `U2/U3` 没有本地去耦（U3 到最近 3V3 电容 24mm），SGP40 手册要求 VDD 用 RC 去耦、VDDH 1µF | 手册 §2.5 + placement | **待修**（下一步改板） |
| 2.18 | 没有 BOOT 键、没有复位键（GPIO9 悬空，EN 只有 RC） | design.py | **待修** |
| 2.19 | J3 的 `1=VBUS` 与 `2=3V3` 相邻，2×4 排针可 180° 反插 → 5V 灌 3V3 | pinmap §9 | **待修**：加防呆或改针序 |

---

## 三、已确认可用的部分（评审员逐条核对通过）

- `design.py` 的 **53 脚 ESP32-C3-MINI-1 表**与数据手册 v1.3 §3.1 / Table 3 完全一致
- SHT40 / SGP40 / ME6211 / SRV05-4 / USB-C 16P 的引脚定义与接法均与手册一致
- `SRV05-4`：ESD 在连接器侧、22R 在 MCU 侧、VCC 挂 VBUS —— 正确
- USB-C：CC1/CC2 各 5.1k 下拉、D± 串 22R —— 符合 sink 规范
- I²C 上拉只有一组 4.7k，不会重复
- 固件引脚与 `design.py` 一致（I²C=GPIO4/5 ↔ pad18/19、LED=GPIO6/7 ↔ pad20/21、
  按键=GPIO1 ↔ pad13、ADC/MOS=GPIO0/1 ↔ pad12/13）
- `esphome config` 16/16 全部通过（7 个整包 + 9 个 variants），无语法/平台/id 错误
- 立创编号全部库内有货（20 个编号逐个查过）
- 免费券资格逐项符合（61×55 / 2 层 / 1.6mm / OSP / 5 片 / 单板 / 无阻抗 / 原生 .eprj3）
- 外部链接 15 个全部 200 可访问
- `bom/costs.json` 的 7 组价格与文档表格一致

---

## 四、下单前必须做完的顺序

1. **量 SW1/SW2 实物**，确认哪两脚常通 → 改 `design.py` → 重建原理图 → `importChanges` → 直到 `verify_sch.py --fetch` 通过、DRC 的 Netlist Error 消失。
2. **整片删掉现有走线重布**（46 处是铜贴铜，逐条挪没意义），验收线：`总飞线 0` 且 `DRC state=passed`。
3. **解决 GND**：要么让覆铜真的灌出铜（`pourFill` 非空），要么手工布通剩余 GND。
4. **补 R3/R4/R7/R8 的 `Supplier Part`**；明确 J2/J3/J4 走插件还是手焊，写进 `ORDER_SOP.md`。
5. **坐标一律用 EDA 导出的**，不要用 `hardware/out/placement.csv`。
6. **把 live 工程重新导出到 `eda/EnvMon-v3/`**，并跑 `format validate` 到 0 error。
7. **改报价**：PCB ¥0（券）+ SMT 换料费 ≈¥260 + 工程费 ¥50 + 元件 ≈¥65 + 插件 ≈¥20，合计 ≈¥400 量级。
8. **删掉/改写"米家能看 CO₂/VOC/漏水"的表述**，或改走巴法本地网关。

---

## 五、给对方的一句话

**这套设计的"意图"是对的（数据手册级的引脚定义、ESD/USB/去耦都对），
但"发给别人照着做的东西"目前是错的**：图上的脚号、网表、pinmap、下单文档各说一套，
而且板子没布通。

在 1.1 / 1.2 / 1.3 / 1.4 四条解决之前，请不要拿这块板下单，也不要把这套文档当作
"可以照着做"的教程。
