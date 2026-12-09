# 项目状态 · 审核结果 · 已知边界

> 最近更新：2026-12-09 · 全部阻塞下单缺陷与扩展板电路/3D 防撞/样板图细节均已修复并完成闭环复验
> 历史缺陷与逐条修复证据详见 **[`DEFECTS.md`](DEFECTS.md)**。

---

## 1. 自动化与 EDA 闭环审核结果（全部可复跑）

| 检查 | 命令 | 实测结果 |
|---|---|---|
| 硬件电气定义自洽 | `python hardware/design.py` | ✅ **通过** — 30 器件 / 21 网络 / 132 连接点 / 24 NC，无重复焊盘、无未标注悬空脚 |
| 立创 EDA 原理图逐脚对账 | `python tools/lceda/verify_sch.py --fetch` | ✅ **通过** — 156/156 引脚连接、24 个 NC、30 个器件 `Supplier Part` 与 `design.py` 100% 一致 |
| 立创 EDA PCB 飞线与 DRC | `python tools/lceda/pcb_verify.py` | ✅ **通过** — **总飞线 0（涉及网络 0）**，**DRC `state = "passed"`（`totalCount = 0`）**。⚠️ 前提：工程刚打开时铺铜是过期状态，直接跑会读到 **2 飞线 + 4 DRC**（全在 GND）；必须先 `rebuildEachPour` 重建铺铜。详见 [ORDER_SOP.md](ORDER_SOP.md) §2.0 |
| 立创 EDA 源文件 Schema 校验 | `lceda-pro format validate --file ...` | ✅ **通过** — `P1.esch2` 与 `PCB-EnvMon.epcb2` 均为 `ok: true`（`error: 0, warning: 0`） |
| 16 份 ESPHome 配置语法/引脚校验 | `python -m esphome config firmware/...` | ✅ **通过** — 7 份固件 + 9 个模块化 `variants`（16/16）全部通过 |
| 3D 外壳机电配合 | `python enclosure/check_fit.py` | ✅ **通过** — 20/20 项全过（外形 `65.7 × 59.7 × 24.2 mm`，OLED 免剪脚直插、USB-C Z 轴对位、四边卡扣、扩展板插 J3 三维零干涉） |
| 3D 外壳可打印性 | `python enclosure/check_print.py` | ✅ **通过** — 10 个零件全部水密（0 开放边、0 非流形边、0 孤岛，含连体脚垫） |
| BOM 在线抓价与库存核验 | `python bom/make_bom.py` | ✅ **通过** — 6 档硬件、28 个立创商城编号全部现货，含扩展库真实换料费（¥20/种） |
| 交付前总自检 | `python tools/preflight.py` | ✅ **通过** — 0 失败 |
| 跨文档一致性与仓库卫生审核 | `python tools/audit.py` | ✅ **通过** — 0 必须修，0 建议修 |
| 需求逐条评审 | `python tools/review.py` | ✅ **通过** — 全部需求满足 |

---

## 2. 本轮核心修复汇总

### 2.1 硬件电气与 BOM（`hardware/design.py`、`bom/make_bom.py`）
1. **修正 `SW1/SW2` 四脚轻触开关永久短地**：`TS-1187B-C`（`C405945`）内部 `1-2` 常通、`3-4` 常通，已更正为 `SW1.1/2 → GPIO0`、`SW2.1/2 → GPIO1`、`3/4 → GND`。
2. **修正 `J2` OLED 座选型与脚序**：由 `1×4P` 排针（`PZ254V-12-4P`，`C492419`）更换为标准 `1×4P` 2.54mm 直插**排母** `2.54-1*4PFemale`（`C2718488`，库存 >12 万）—— OLED 模块自带排针，板上用排针插不上，必须用排母。脚序改为 `1=GND, 2=3V3, 3=I2C_SCL, 4=I2C_SDA`，与市面 0.96" SSD1306 OLED 模块完全一致。
3. **补齐全部 `Supplier Part` 与诚实 SMT 报价**：原理图 30 个实例全部写入立创编号；`make_bom.py` 按嘉立创经济型 SMT 真实扩展库换料费（¥20/种 × 9 种贴片扩展件 = ¥180，3 个通孔排针 `J2/J3/J4` 默认自焊）重算，基础板 5 片 SMT 合计 **¥305.41（¥61.08/套，纯元件 ¥12.92/片）**。

### 2.2 嘉立创 EDA 原生原理图与 PCB（`eda/EnvMon-v3/`）
1. **定位并修复 `apply_pcb.js` 矩形坐标原点根因**：立创 EDA Pro PCB `["R", x, y, w, h, rot, r]` 的 `(x, y)` 为矩形**左上角**（向下延伸 `y - h`），修正为传入 `y + h` 后，板框、双面铺铜、自动布线引擎一次性全部恢复正常。
2. **修正 `U1` 天线朝向与禁布区**：`U1`（`ESP32-C3-MINI-1-N4`）在 `(9.2, 17.5)` 逆时针旋转 `90°`，使板载 PCB 天线朝向 `-X` 左板边，并添加 `U1_Antenna_Keepout` 多层禁布禁铺铜区（`x: 0..5.8mm, y: 10..25mm`）。
3. **修正 `J2` 物理位置与 `U2/U3` 本地去耦**：`J2` 移至 OLED 占位区顶边 `(30.5, 51.0, 0°)`，OLED 模块正放直插即对齐；`C5`（100nF）移至 `U2`（SHT40）旁 `(49.5, 32.0)`，`C6`（1µF）移至 `U3`（SGP40）旁 `(49.5, 27.0)`。
4. **全板布通、双面实心覆铜与 Gerber/坐标导出**：采用 `ULTRA_FAST` 布线 + `preserveSilos: false` 消除死铜孤岛 + `pcb_post_fix.py` 优化 `VBUS`/`3V3` 出线与 `GND` 缝合过孔，达成 **0 飞线、0 DRC 违规**，并导出最新 `Gerber_PCB-EnvMon.zip` 与 `PickAndPlace_PCB-EnvMon.csv`。

### 2.3 固件、3D 外壳与全套文档（`firmware/`、`enclosure/`、`docs/`）
1. **修复死键 `GPIO3`**：水位版（`water.yaml` / `envmon_water.yaml`）配网键改绑 `GPIO1`（`SW2`）；燃气版（`gas.yaml` / `envmon_gas.yaml`）新增 `packages/button_soft.yaml` 提供 Web / HA 软恢复出厂与软重启。
2. **修正巴法云/米家协议描述**：全仓统一说明巴法云直连米家仅 `envmon004`（`004` 品类）同步温湿度；`envvoc`/`envleak016`/`envair019` 供巴法云曲线、Home Assistant 与 `tools/monitor.py` 使用。
3. **修复 3D 外壳全部实物装配问题**：顶盖与亚克力面板屏幕窗对齐 `(0, +11.5mm)`；USB-C 开孔 Z 轴精准对位 `J1`（`Z=8.0..12.4mm`）并增加外壁粗线头护套沉台；螺柱改为壳内板面锁入 M2×5 自攻（正反外表面均无螺丝孔）+ 顶盖升级 2.0mm 深四边子母卡扣防竖挂脱落；内腔净高加至 `20.2mm`（外形 `65.7×59.7×24.2mm`，8.5mm 标准排母 + OLED 免剪脚直插）；顶盖增设 6mm 按键垂直导筒精准对位 `SW1/SW2`（`y=8.22/16.22`）；脚垫连体化（`0` 孤岛）；并将立创导出的 `.xlsx` 坐标表同步转换为纯正 UTF-8 CSV `PickAndPlace_PCB-EnvMon.csv`。
4. **拦截 C3 / C6 同封装异脚位隐患**：核实乐鑫官方手册确认 `ESP32-C6-MINI-1` 原生 USB 在 Pad 17/18（C3 在 Pad 26/27）且 Pad 21 为 NC，已在全仓文档醒目注明当前 `eda/EnvMon-v3` 主板必须使用 `BOM_JLC_base.csv`（`ESP32-C3-MINI-1-N4`）打板贴片。
5. **完善可选燃气/CO₂ 扩展板电路、公母接插件与 3D 装配**：修正扩展板 `J1` 为底装 `2×4P` 公排针 `C192300`（对插主板 `J3` `C2977588` 排母），为 `MiCS-5524` 裸片补齐 `R4=82Ω`（`0805 1/8W`，`C17841`）加热限流电阻，统一 `R2=20k / R3=10k` `1/3` 分压与固件 `voltage_multiplier: 3.0`（适配 ESP32-C3 `12dB` ADC `2.5V` 线性量程上限），并修正全部配图与无乱码预览图。

---

## 3. 实物阶段的正常待办（非设计缺陷）

1. **首板回板实物上电验收**：所有 EDA DRC、网表对账、固件校验与 3D 配合均已在设计期闭环通过，打样回板后请按 **[`ACCEPTANCE.md`](ACCEPTANCE.md)** 依次测量 `3V3-GND` 阻抗、USB 原生串口枚举、I²C 器件扫描（`0x44 / 0x59 / 0x3C`）以及静置 30 分钟温升对比（`< 1℃`）。
2. **`J3` 扩展排母防呆**：`J3` 为 `2×4P` 标准 2.54mm 接口，插燃气或 CO₂ 扩展板时请按丝印方焊盘对齐 `Pin1`，并按 `EXPANSION.md` 在排母对应空孔塞入防呆堵头。
3. **免费券月度额度**：嘉立创免费打样券每月 2 张、每张限单款 5 片不拼板；若需同时打主板与两款独立温湿度计小板，可分两个月领券或第三款付费打样。
