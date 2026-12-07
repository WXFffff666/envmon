# 嘉立创 EDA 专业版原生工程（可直接打开、可直接下单）

这里是 **EnvMon 的嘉立创 EDA 专业版原生工程**，`.eprj3` 文件夹格式。
之所以要把这份工程放进仓库：嘉立创的**免费打样券里的「EDA 专用券」要求设计必须是
嘉立创 EDA 原生工程**，用别的软件画完再导入不算。所以这份工程是"首单 0 元"的凭据。

---

## 怎么打开

1. 装 **嘉立创 EDA 专业版桌面客户端** ≥ v4.1.70（<https://lceda.cn/page/download>）。
2. 把 `EnvMon-v3/` 整个文件夹拷到你的工程目录（客户端设置里的「工程路径」）。
3. 客户端 → 文件 → 打开 → 选 `环境监测器 EnvMon-v3.eprj3`。

工程里已经是：板子 `EnvMon` → 原理图 `SCH-EnvMon/P1` + PCB `PCB-EnvMon`。

---

## 里面有什么

| 文件 | 内容 |
|---|---|
| `环境监测器 EnvMon-v3.eprj3` | 工程索引（文件夹格式的唯一入口文件） |
| `sch/SCH-EnvMon/P1.esch2` | 原理图图页源码：30 元件、132 条带网名引线、24 个 No-Connect |
| `sch/SCH-EnvMon/SCH-EnvMon.ecfg` | 该原理图的设计规则与配置 |
| `pcb/PCB-EnvMon.epcb2` | PCB 源码：61×55 R2 板框、4 个 Ø3.2 安装孔、30 器件、双面 GND 铺铜 |
| `panel/Panel1.epan2` | 面板文档（空的，未使用） |
| `eprj3-intro.md` | 官方对 `.eprj3` 格式的说明 |

器件全部用**立创商城真实编号**（U1=C2838502 ESP32-C3-MINI-1-N4、U2=C2909890 SHT40、
U3=C2874215 SGP40 …），所以 SMT 下单时能直接匹配到库存件。

---

## 已验证到什么程度

* **原理图**：从 EDA 反向读网表，与 `hardware/design.py` 的 `pin_owner()` **逐脚对账全部一致**
  —— 30 器件 / 156 引脚 / 21 网络 / 24 个 No-Connect，网名、连接点、NC、用料编号都对得上。
  导出图见 `../hardware/out/eda_schematic.png`。
* **PCB**：板框被编辑器识别（`zoomToBoardOutline` 返回 true），30 个器件按
  `hardware/out/placement.csv` 摆好（中心偏差 ≤2 mil），双面 GND 铺铜，
  **DRC 间距违规 0 条**。
* **未完成**：自动布线尚未布通（DRC 里还有 136 条 No Connection）。
  常规引擎和极速引擎都返回 0/21，作业日志显示所有焊盘在 `sealed precheck` 里被封死。
  详见 `../../docs/STATUS.md`。**在布线完成之前不要拿这块板去下单。**

---

## 这份快照是怎么来的

不是手画的，是用 CLI 驱动 EDA 生成的，全流程可复现：

```bash
python hardware/design.py            # 设计自洽性校验
python tools/lceda/reset_project.py  # 重建文档（重置 id 表）
python tools/lceda/plan_sch.py       # 算布局与连线
python tools/lceda/run_plan.py       # 写进 EDA
python tools/lceda/verify_sch.py --fetch   # 反向读网表逐脚对账
python tools/lceda/pcb_build.py      # 板框 + 安装孔 + 摆放 + 铺铜 + DRC
```

脚本与踩坑记录见 `../../tools/lceda/README.md`。

> ⚠️ 这是一份**时间点快照**。如果你在客户端里改了工程，请以你自己的工作目录为准，
> 不要直接改仓库里这份。
