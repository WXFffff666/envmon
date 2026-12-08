# 打板制造文件（Gerber / 贴片坐标）与工程图纸分类归档

> 本目录集中保存了从嘉立创 EDA 专业版导出的**直接用于工厂生产的制造文件**以及脚本生成的**全套工程图纸与网表**，全部纳入 Git 版本控制防丢备查。

---

## 一、嘉立创 PCB 打样 + SMT 贴片直传文件

如果你不打开嘉立创 EDA 客户端、而是直接去 [嘉立创官网 jlc.com](https://www.jlc.com) 网页上传文件下单（注：若领的是「EDA 专用免费券」，请直接在嘉立创 EDA 专业版客户端里打开 `eda/EnvMon-v3/EnvMon-v3.eprj3` 点下单），直接用以下 3 个文件：

| 用途 | 文件 | 格式校验 | 下单参数说明 |
|---|---|---|---|
| **1. PCB 制板层文件** | [Gerber_PCB-EnvMon.zip](Gerber_PCB-EnvMon.zip) | 含顶底铜层 `GTL/GBL`、阻焊 `GTS/GBS`、丝印 `GTO/GBO`、锡膏 `GTP`、边框 `GKO`、钻孔 `DRL` 共 15 个标准文件 | 双面板 · `61.0 × 55.0 mm` · 板厚 `1.6 mm` · 绿油 · 无铅 OSP · 5 片单片出货 |
| **2. SMT 贴片坐标表 (CSV)** | [PickAndPlace_PCB-EnvMon.csv](PickAndPlace_PCB-EnvMon.csv) | 纯正 `UTF-8-BOM` 逗号分隔 CSV（30 个器件真实封装中心 `Mid X/Y` 与旋转角，`U1=90°`） | 与 [../../bom/BOM_JLC_base.csv](../../bom/BOM_JLC_base.csv) 配套上传经济型 SMT（`J2/J3/J4` 通孔排针可设为不贴自焊） |
| **3. SMT 贴片坐标表 (Excel)** | [PickAndPlace_PCB-EnvMon.xlsx](PickAndPlace_PCB-EnvMon.xlsx) | 立创 EDA 原始导出的 `.xlsx` 工作簿备份 | 内容与 `.csv` 完全一致，任选其一上传均可 |

---

## 二、嘉立创 EDA 专业版原生工程渲染快照

由 [eda/EnvMon-v3](../../eda/EnvMon-v3/EnvMon-v3.eprj3)（0 飞线、0 DRC 报错）直接渲染导出：

| 立创 EDA 原生原理图 (`P1.esch2`) | 立创 EDA 原生双面布线覆铜图 (`PCB-EnvMon.epcb2`) |
|---|---|
| ![立创原理图](eda_schematic.png) | ![立创PCB](eda_pcb.png) |

---

## 三、可读工程图纸与机器可读网表

由 `hardware/make_schematic.py`、`make_pcb.py`、`make_wiring.py`、`make_expansion_stl.py` 从单一权威源 `hardware/design.py` 自动生成：

| 分类 | 文件 | 说明 |
|---|---|---|
| **系统原理图** | [schematic.svg](schematic.svg) · [schematic.png](schematic.png) | 分模块清晰标注阻容取值与画板必查 5 项 |
| **PCB 顶层摆位图** | [pcb_layout.svg](pcb_layout.svg) · [pcb_layout.png](pcb_layout.png) | 标注 61×55mm 坐标网格、OLED 占位框、天线禁布区与热隔离距离 |
| **整机装配接线图** | [wiring.svg](wiring.svg) · [wiring.png](wiring.png) | J2/J3 引脚防反插特写、外壳开孔对照与 4 步装配流程 |
| **权威网络表** | [netlist.json](netlist.json) · [netlist.md](netlist.md) | 30 个器件、21 个网络、132 个焊盘连接点明细 |
| **设计摆位表** | [placement.csv](placement.csv) · [placement.json](placement.json) | 供 3D 外壳 `make_case.py` 动态读取开孔位置的权威坐标源 |
| **扩展子板 3D 模型** | [exp_gas.stl](exp_gas.stl) · [exp_co2.stl](exp_co2.stl) | 燃气扩展板 (`30×25mm`) 与真 CO2 扩展板 (`20×16mm`) 3D 装配参考模型 |
