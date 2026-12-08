# 用 CLI 驱动嘉立创 EDA 专业版（本板原理图 + PCB 全流程已跑通）

这套脚本把「EnvMon 原理图与 PCB」从设计定义一路画进嘉立创 EDA 专业版，并用 EDA 自身网表、飞线统计、DRC 与 `format validate` 反向闭环验账。
2026-12-08 实测通过：
- **原理图**：30 个器件（全含 `Supplier Part`）、156 个引脚、21 个网络、24 个 No-Connect，100% 逐脚一致；
- **PCB**：61×55mm 双面板、U1 天线净空区、双面无死铜覆铜，**总飞线 0**，**DRC `passed`（0 错误）**，`.esch2`/`.epcb2` **`format validate` 0 error / 0 warning**。

---

## 1. 一条命令跑完

```bash
cd <repo>/iot-env-monitor

python hardware/design.py                 # 设计自洽性校验（改电路后先跑这个）
python tools/lceda/reset_project.py       # 重建一套干净文档，刷新 project.json
python tools/lceda/plan_sch.py            # 算布局 + 连线，输出 plan_sch.json（会做图框/重叠自检）
python tools/lceda/run_plan.py            # 真正写进 EDA（含 Supplier Part）
python tools/lceda/verify_sch.py --fetch  # 反向读网表，逐脚对账

# PCB 全流程（导入网表 → 板框/孔/禁布区/摆位 → 自动布线+覆铜 → 精修过孔 → 0飞线/0DRC 校验）
python tools/lceda/pcb_build.py
python tools/lceda/pcb_route2.py
python tools/lceda/pcb_post_fix.py
python tools/lceda/pcb_verify.py
python tools/sync_eda.py                  # 同步实时工程到仓库 eda/EnvMon-v3/
```

`reset_project.py` 不能省。原因见第 3 节第 1 条。

---

## 2. 各文件职责

| 文件 | 作用 |
|---|---|
| `lceda.py` | CLI 驱动壳。找 exe（注册表/环境变量/PATH）、挑会话、剥 JSON 信封 |
| `project.json` | 工程/板子/原理图/图页/PCB 的**权威 id**。由 `reset_project.py` 写入，脚本一律读它，不硬编码 |
| `reset_docs.js` / `reset_project.py` | 删干净 → `createBoard()` 重建一对 → 改正式名 → 回写 `project.json` |
| `plan_sch.py` | 纯几何：读 `hardware/design.py` + 库符号几何，算器件坐标与引脚引线；含图框/标题栏/重叠自检 |
| `run_plan.py` | 分批调 `apply_ops.js`：放置 → 回读真实引脚坐标 → 画线 → 设 No-Connect → 等落盘 |
| `apply_ops.js` | 通用操作执行器，按 op 列表调 `eda.sch_Source*`；**逐条检查内层 `ok`** |
| `verify_sch.py` | 取 `sch_Netlist` 的 `JLCEDA` 格式网表，与 `design.py` 的 `pin_owner()` 逐脚比对 |
| `dump_symbols.js` / `show_pins.py` | 按立创编号抓符号几何（引脚连接点、所在边、包围盒） |
| `find_drawing_symbols.js` / `drawing_geom.js` | 查图纸模板符号（A4/A3/A2…）及轮廓，用于判断图框尺寸 |
| `inspect_wires.py` | 排查用：直接读 `.esch2` 里的 WIRE/LINE/ATTR 落盘记录 |
| `lib_probe.js` / `probe.js` | 探系统库 UUID、当前工程状态 |

---

## 3. 实测踩过的坑（按严重程度排）

1. **同一页上叠加多轮构建的导线 → 网络名冲突 → 引脚落到自动网名 `$1Nxx`。**
   `deleteBoard` 不连带删它的原理图/PCB；`sch_SourcePrimitiveComponent.remove` 的
   `withWires` 默认 `false` 不删走线。所以"删器件重画"会留下旧线，新线坐标和旧线重合，
   源数据层判定冲突。**表现极具迷惑性**：落盘文件里 `NET=GND` 标签清清楚楚，
   但 EDA 算出的网表里那 18 个脚各自成了 `$1N115…$1N132`。
   → 要干净重画就重建文档（`reset_project.py`），别做局部清理。

2. **折线中间顶点不作为连接点参与并网。**
   曾把 U1 右侧 18 个 GND 脚用短接线接到一根 18 折点的竖向导线上（几何完全重合，
   实测 `start/end` 都是 `(1140, yi)`），网表仍判 18 个孤立网络。
   → 每个脚各自拉一段带网名的引线（`sch_SourcePrimitiveWire.add` 的 `net` 参数），
   连通性由同名网络保证，不依赖几何并点。

3. **引脚坐标必须回读，不能只信库符号几何。**
   流程是"先放置 → `sch_SourcePin.getGeometry` 拿真实绝对坐标 → 再画线"，
   `run_plan.py` 会把计划坐标和实测坐标逐点比对，不一致就按实测纠正。

4. **`createProject` 建出来的工程不含任何文档；`createBoard()` 无参才会成对建
   原理图 + PCB 并关联。** 工程打开后客户端可能自带一个默认 Board，
   所以要先回读再决定要不要 `createBoard()`，否则多一块板。

5. **改名只对已打开的文档生效**：先 `openDocument(pageUuid)` + `waitForDocumentReady()`，
   再 `modifySchematicName` / `modifyPcbName`。英文名可能被归一化成小写，一律回读真实值。

6. **画布类接口（网表 / DRC / 导出 PNG）要求图页已激活**：`openDocument` +
   `activateDocument` + `waitForAllDocsConsistent`。只打开工程不够，会返回空网表。

7. **`sys_FileSystem.saveFileToFileSystem` 的路径白名单**：`uri` 传**完整文件名**
   才写成功；传"目录 + `fileName`"（目录以 `/` 结尾）实测返回 `false`。
   可写范围是 `getProjectsPaths()`（本机 `D:\Works`）。

8. **`sch_Source*` 接口返回自带信封** `{ ok, value } | { ok, error }`。
   外层 CLI 的 `ok:true` 只代表代码跑完了，写入成败必须看内层 `ok`。

9. **`createSchematic` 在空工程上会抛** `Cannot read properties of undefined (reading 'schematic')`
   —— 它内部要拿 `board.schematic`。正常路径是 `createBoard()`。

10. **Windows 命令行上限 ~32KB**，整份操作列表塞不进 `--args`，所以 `run_plan.py`
    按 JSON 长度切批（每批 ≤4000 字符）。

11. **PCB 矩形多边形 `["R", x, y, width, height, rot, r]` 的 `(x, y)` 是左上角（Y 向下减 `height`）**！
    若误传左下角 `y=0`，板框和覆铜框会落入 `y ∈ [-h, 0]` 负半平面，与正半平面器件完全脱节，导致覆铜灌不出铜、自动布线报 `sealed precheck`。在 `apply_pcb.js` 中统一传 `(o.y || 0) + o.h` 即可对齐。

---

## 4. 版面标定（A4 横版，10 mil 单位）

| 量 | 值 | 怎么来的 |
|---|---|---|
| 图框 | x 0..1169，y 30..800 | 导出 PNG 里已知器件的像素位置反推 |
| 标题栏禁区 | x > 460 且 y < 200 | 同上；**不要**用 `lib_Symbol.getGeometry` 的局部盒直接加实例坐标算——那套 Y 约定和 API 绝对坐标不一致，会估偏 100+ 单位 |
| 引脚引线长度 | 40（U1 信号脚 50） | 够放网名又不互相压 |

`plan_sch.py` 的 `check_frame()` 会把"出框 / 压标题栏 / 器件重叠 / 引线压本体"全部报出来，
排版阶段就能发现，不用等导出图。

---

## 5. 会话与安全

- `python tools/lceda/lceda.py doctor` 看桥接；`sessions` 列窗口。
- 只写工程目录内。本机工程根 `D:\Works`（`config.json` 的 `APP_PROJECT_DIR`）。
- 一切装在 **D 盘**，不要动 C 盘。
- 工程在 `D:\Works\环境监测器 EnvMon-v3\`，是 `.eprj3` 文件夹格式：
  `sch/SCH-EnvMon/P1.esch2`、`pcb/PCB-EnvMon.epcb2`。

---

## 6. 重新生成 API 文档缓存

`tools/lceda/apidoc/` 不入库（`.gitignore` 里已排除），需要时现取：

```powershell
$exe = "D:\Program  Flies\lceda-pro\lceda-pro.exe"
$out = "tools\lceda\apidoc"
New-Item -ItemType Directory -Force -Path $out | Out-Null
foreach ($c in @('DMT_Project','DMT_Schematic','SCH_SourcePrimitiveComponent')) {
  & $exe doc api --class-name $c 2>&1 | Out-File "$out\$c.json" -Encoding utf8
}
```

文档永远是运行时真相：`lceda-pro doc api`、`lceda-pro doc format`、`lceda-pro <cmd> --help`。
官方说明见 `D:\Program  Flies\lceda-pro\docs\`（`cli-for-ai.md`、`easyeda-cli.md`、`easyeda-format.md`）。
