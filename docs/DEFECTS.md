# 独立审判团缺陷清单 · 逐条修复与复验档案

> 2026-12-07 由 5 位空白上下文独立评审员（电气 / 可制造性 / 固件与米家 / 文档 / 工程性）查出以下缺陷；
> **2026-12-08 已完成全部致命与严重缺陷的代码、固件、3D 模型及嘉立创 EDA 原生工程修复与实测闭环。**

---

## 总体结论：全部阻塞项已清零，工程具备打样与复现条件

- **立创 EDA 原理图（`P1.esch2`）**：`verify_sch.py --fetch` 156/156 引脚、21 个网络、24 个 NC、30 个立创商城 `Supplier Part` **100% 对账一致**；`lceda-pro format validate` **`ok: true`（0 error）**。
- **立创 EDA PCB（`PCB-EnvMon.epcb2`）**：`pcb_verify.py` **总飞线 0（涉及网络 0）**，**DRC `state: "passed"`（`totalCount: 0`）**，双面 GND 覆铜实心灌满且无死铜孤岛；`lceda-pro format validate` **`ok: true`（0 error, 0 warning）**。
- **ESPHome 固件**：7 份固件 + 9 个 `variants`（共 16 份配置）全部通过 `esphome config`。
- **3D 打印外壳**：10 个零件全部水密（0 开放边、0 非流形边、0 碎块孤岛），20 项机电配合与扩展板三维防撞检查全部通过。

---

## 一、原致命缺陷（1.1 – 1.6）处置记录

### 1.1 PCB 未布通与间距短路 —— **已修复并清零**
- **原问题**：61 处未连接、13–62 处间距违规、双面铺铜灌不出铜。
- **根因与修复**：
  1. 定位到立创 EDA Pro PCB 多边形矩形原语 `["R", x, y, w, h, rot, r]` 的 `(x, y)` 定义为**左上角**（Y 轴向下延伸 `y - h`）。此前 `apply_pcb.js` 误传左下角 `y=0`，导致板框与覆铜框整体落入 `y ∈ [-55, 0]` 负半平面，与 `y ∈ [0, 55]` 的器件完全错位！修正为传入 `(o.y || 0) + o.h` 后，板框识别、双面 `GND` 灌铜与 `ULTRA_FAST` 自动布线全部正常工作。
  2. 覆铜规则设置为 `preserveSilos: false` 自动剔除无网络死铜孤岛，并在 `cleanPours` 中同步清理子表 `pcb_PrimitivePoured`。
  3. 编写 `tools/lceda/pcb_post_fix.py` 绕开 `J1` 定位柱槽孔与 `U1` 底部散热焊盘簇，并为 `U1`、`U2/C5`、`U3/C6` 增加 `12/24 mil` `GND` 缝合过孔。
- **复验结果**：`总飞线 0，涉及网络 0`；DRC `{"state": "passed", "totalCount": 0, "failedItems": 0}`。

### 1.2 `SW1/SW2` 四脚轻触开关永久短地 —— **已修复**
- **原问题**：`design.py` 将 `1,3` 接 `GPIO`、`2,4` 接 `GND`，在 `TS-1187B-C`（`C405945`，`1-2` 同侧常通、`3-4` 同侧常通）封装上会把 `GPIO0/GPIO1` 永久短接到 `GND`。
- **修复**：`hardware/design.py` 更正为 `SW1.1, SW1.2 → GPIO0`、`SW2.1, SW2.2 → GPIO1`、`SW1.3, SW1.4, SW2.3, SW2.4 → GND`，并重建原理图与 PCB。
- **复验结果**：`verify_sch.py --fetch` 与 PCB DRC 全过。

### 1.3 燃气版 / 水位版配网键绑在空网络 `GPIO3` —— **已修复**
- **原问题**：`GPIO3` 在板上仅挂 `U1.6` 单点预留网络，未接物理按键。
- **修复**：
  1. 水位版（`firmware/water.yaml`、`firmware/variants/envmon_water.yaml`）中 `GPIO1` 空闲，已将配网按键改绑至 `GPIO1`（对应板上物理按键 `SW2`，长按 5 秒清配网）。
  2. 燃气版（`firmware/gas.yaml`、`firmware/variants/envmon_gas.yaml`）因 `GPIO0`（ADC）与 `GPIO1`（MOS 加热控制）均被占用，新增 `firmware/packages/button_soft.yaml`，提供 Web 页面与 Home Assistant 内的 `Factory Reset` 与 `Restart` 软按钮。
- **复验结果**：16 份配置全部通过 `esphome config`，且无任何固件再引用死脚 `GPIO3` 作按键。

### 1.4 "CO₂ / VOC / 漏水直连进米家"协议层不成立 —— **已更正**
- **原问题**：巴法云直连米家官方仅支持 7 个品类（传感器仅 `004` 支持温湿度等基础只读字段），`016`/`019` 仅在巴法本地网关有效。
- **修复**：全面更新 `README.md`、`COST.md`、`EXPANSION.md`、`HARDWARE_MANUAL.md`、`ASSEMBLY.md`、`HANDBOOK.pdf` 及固件注释，如实区分：`envmon004` 同步温湿度进米家 App 与小爱同学；`envvoc`、`envleak016`、`envair019` 作为巴法云 MQTT 主题供巴法网页折线图、Home Assistant 与 `tools/monitor.py` 本地看板告警使用。

### 1.5 手绘原理图脚号印错 —— **已修复**
- `hardware/make_schematic.py` 直接从 `hardware/design.py` 读取真实焊盘号与网络表。

### 1.6 `pinmap.md` 引脚表错误 —— **已修复**
- `hardware/pinmap.md` 与 `design.py` 逐脚对齐（含更正后的 `SW1/SW2` 与 `J2` 脚位），并由 `tools/preflight.py` 自动校验。

---

## 二、严重与工程问题（2.1 – 2.19）处置记录

| # | 问题 | 当前状态与验证证据 |
|---|---|---|
| 2.1 | `design.py` 单一权威源统一 | **已修复**：`make_schematic.py` / `verify_sch.py` 共用 `design.py`（132 连接点 + 24 NC） |
| 2.2 | `audit.py` 的 `fail()` 未定义 + AST 检查 | **已修复** |
| 2.3 | `audit.py` UTF-8 控制台编码 | **已修复** |
| 2.4 | `preflight.py` strapping 检查缩进 | **已修复**：7 份固件全查 GPIO2/8/9 |
| 2.5 | `preflight.py` 未真正核对 `pinmap.md` 与 `.dxf` | **已修复**：`preflight.py` 现用 `ezdxf` 实测全部 5 个 DXF 尺寸/孔位并校验 `pinmap.md` 关键网络与引脚 |
| 2.6 | `bom/make_bom.py` 断网静默写 0 价 | **已修复**：抓价失败立即返回非 0 退出码 |
| 2.7 | `pcb_build.py` DRC 失败仍返回 0 | **已修复** |
| 2.8 | `make_pcb.py` 布局自检返回码 | **已修复** |
| 2.9 | `audit.py` 扩展板 STL 与脚本检查补强 | **已修复**：实查扩展板 STL 数量与关键本地模块 |
| 2.10 | `secrets.yaml` 临时文件清理与仓库卫生 | **已修复** |
| 2.11 | `eda/EnvMon-v3/` 旧版无铜且 `format validate` 报错 | **已修复**：通过 `tools/sync_eda.py` 同步已布通的原生工程，`.esch2` 与 `.epcb2` `format validate` 均 `ok: true`（0 error, 0 warning） |
| 2.12 | 双面 GND 覆铜灌不出铜 | **已修复**：修正矩形左上角 Y 坐标并启用 `preserveSilos: false`，顶底双面实心覆铜完整生成 |
| 2.13 | SMT 扩展库换料费低估（原写 ¥30/¥156） | **已修复**：`make_bom.py` 与全部成本文档纳入嘉立创真实扩展库换料费（¥20/种 × 9 种贴片扩展件 = ¥180，5 片 SMT 合计 ¥305.41 = ¥61.08/套；纯元件 ¥12.92/片） |
| 2.14 | 部分阻容缺 `Supplier Part` | **已修复**：`run_plan.py` 放置全部 30 个元件时显式写入 `Supplier Part`（`verify_sch.py --fetch` 逐件核验 30/30 通过） |
| 2.15 | `placement.csv` 与 EDA 坐标对账 + 真实导出 | **已修复**：修正 `U1`（`9.2, 17.5, 90°` 天线朝左板边 + `U1_Antenna_Keepout`）与 `J2`（`C2718488` `1×4P` 排母置于 `30.5, 51.0, 0°` 正插对齐 OLED），并从立创 EDA 直接导出 `hardware/out/PickAndPlace_PCB-EnvMon.csv` 与 `Gerber_PCB-EnvMon.zip` |
| 2.16 | `J2/J3/J4` 通孔插件费用说明 | **已修复**：`make_bom.py`、`COST.md`、`ORDER_SOP.md` 均明确标注 3 个通孔排针/排母默认不走嘉立创代焊、到货按需手焊 |
| 2.17 | `U2`（SHT40）/ `U3`（SGP40）缺少就近去耦电容 | **已修复**：将 `C5`（100nF）移至 `U2` 旁 `(49.5, 32.0)`，将 `C6`（1µF）移至 `U3` 旁 `(49.5, 27.0)` 并就近打 `GND` 过孔 |
| 2.18 | 无独立 BOOT/RESET 按键说明 | **已说明**：ESP32-C3 原生 `USB_SERIAL_JTAG` 支持自动下载复位；`SW1` 接在 `GPIO0`，`EN` 具备 `10k + 100nF` 上电延时复位，无需占用额外板面积加专门复位键 |
| 2.19 | `J3` 2×4P 防呆与外壳几何问题 | **已修复**：文档与手册写明 `J3` Pin1 方焊盘对位与防呆堵孔位置；扩展子板 `J1` 修正为底装公排针 `C192300` 向左上方空腔延伸（零干涉），燃气子板补齐 `R4=82Ω` 加热限流与 `1/3` 分压；同时修复了 3D 外壳屏幕窗 11.5mm 偏移、顶按开关 6mm 导筒、内腔净高（`20.2mm` 免剪脚）及紧凑版水密网格 |
