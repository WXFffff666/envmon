# 嘉立创 EDA 专业版原生工程（已全板布通 · 0 飞线 · 0 DRC · 可直接下单）

这里是 **EnvMon 的嘉立创 EDA 专业版原生工程**，`.eprj3` 文件夹格式。
之所以要把这份工程放进仓库：嘉立创**免费打样券里的「EDA 专用券」要求设计必须是嘉立创 EDA 原生工程**，用别的软件画完再导入不算。所以这份工程是首单 0 元免费打板的原生凭据。

---

## 怎么打开

1. 安装 **嘉立创 EDA 专业版桌面客户端** ≥ v4.1.70（<https://lceda.cn/page/download>）。
2. 把 `EnvMon-v3/` 整个文件夹拷到你的工程目录（客户端设置里的「工程路径」）。
3. 客户端 → 文件 → 打开 → 选择 `EnvMon-v3/EnvMon-v3.eprj3`。

工程内结构：板子 `EnvMon` → 原理图 `SCH-EnvMon / P1` + PCB `PCB-EnvMon`。

---

## 里面有什么

| 文件 | 内容 |
|---|---|
| `EnvMon-v3.eprj3` | 工程索引（文件夹格式的入口文件，`defaultSheet` 指向 `P1`） |
| `sch/SCH-EnvMon/P1.esch2` | 原理图图页源码：30 元件（全部含 `Supplier Part`）、132 条带网名引线、24 个 No-Connect |
| `sch/SCH-EnvMon/SCH-EnvMon.ecfg` | 原理图设计规则与配置 |
| `pcb/PCB-EnvMon.epcb2` | PCB 源码：61×55mm R2 板框、4 个 Ø3.2 安装孔、30 器件、U1 左侧天线禁布区、全板双层走线 + 双面 GND 实心覆铜 + 缝合过孔 |
| `panel/Panel1.epan2` | 面板文档（未使用，免费券要求单片出货不拼板） |
| `eprj3-intro.md` | 官方对 `.eprj3` 文件夹化格式的说明 |

---

## 已验证状态（2026-12-08 实测闭环）

* **原理图（`P1.esch2`）**：`python tools/lceda/verify_sch.py --fetch` 从立创 EDA 反向提取网表，与 `hardware/design.py` **逐脚对账 100% 一致**（30 器件 / 156 引脚 / 21 网络 / 24 个 NC / 30 个立创编号全匹配）。导出图见 `../hardware/out/eda_schematic.png`。
* **PCB（`PCB-EnvMon.epcb2`）**：`python tools/lceda/pcb_verify.py` 实测 **总飞线 0（涉及网络 0）**，**DRC `state = "passed"`（`totalCount = 0`）**（⚠️ 需先重建铺铜：刚打开工程直接跑是 2 飞线 + 4 条 GND 连接性错误，属铺铜过期，见 `docs/ORDER_SOP.md` §2.0）；`U1` 逆时针旋转 90° 天线朝左板边并设 `U1_Antenna_Keepout` 禁布禁铺铜区，`J2`（`C2718488`，`1=GND 2=3V3 3=SCL 4=SDA`）置于 `(30.5, 51.0)` 正放直插对齐 OLED，`U2/U3` 配备就近去耦电容 `C5/C6`。导出图与制造文件见 `../hardware/out/eda_pcb.png`、`Gerber_PCB-EnvMon.zip`、`PickAndPlace_PCB-EnvMon.csv`。
* **源文件 Schema 校验**：`lceda-pro format validate` 对 `P1.esch2` 与 `PCB-EnvMon.epcb2` 均返回 `ok: true`（`error: 0, warning: 0`）。

---

## 复现与同步命令

全流程由 CLI 驱动立创 EDA 专业版自动完成并可一键同步：

```bash
python hardware/design.py                  # 1. 设计自洽性校验
python tools/lceda/reset_project.py        # 2. 重建干净文档（保留工程内置器件库）
python tools/lceda/plan_sch.py             # 3. 计算原理图布局与引线（含防重叠检查）
python tools/lceda/run_plan.py             # 4. 写入原理图元件、立创编号、网络与 NC
python tools/lceda/verify_sch.py --fetch   # 5. 反向读网表逐脚对账
python tools/lceda/pcb_build.py            # 6. 导入网表 + 板框/安装孔/禁布区/摆放
python tools/lceda/pcb_route2.py           # 7. 自动布线 + 双面无死铜覆铜
python tools/lceda/pcb_post_fix.py         # 8. VBUS/3V3 出线优化 + GND 缝合过孔
python tools/lceda/pcb_verify.py           # 9. 校验 0 飞线 + 0 DRC
python tools/sync_eda.py                   # 10. 同步实时工程到 eda/EnvMon-v3/
```

脚本细节与踩坑记录见 `../tools/lceda/README.md`。
