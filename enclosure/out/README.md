# 3D 打印外壳模型 · 样板图 · 下单压缩包分类归档

> 本目录已将全部 **10 个外壳/配件 STL 源文件**、**6 个按需下单直传 ZIP 包**、**零件样板图 12 张**、**版本样板图 6 张** 与 **4 张成品效果图** 按用途完整分类并纳入 Git 版本库永久备份，可直接下载复用或上传至 [嘉立创三维猴 jlc-3dp.cn](https://www.jlc-3dp.cn) 下单。

---

## 一、一键下单直传 ZIP 包（`bundles/`，推荐直接传这个）

每个压缩包内均已按套配齐对应的 `.stl` 文件、`README.txt` 打印摆放说明及全套预览样板图：

| 分类 | 压缩包文件 | 内含 STL 零件 | 适用场景 |
|---|---|---|---|
| **主机带屏版** | [bundles/envmon_A_display.zip](bundles/envmon_A_display.zip) | `A_shell_bottom.stl` + `A_cover_oled.stl` + `feet_x4.stl` | **最常用**：61×55 主板 + 0.96" OLED 免剪脚直插 |
| **主机带屏+面板** | [bundles/envmon_A_display_panel.zip](bundles/envmon_A_display_panel.zip) | 上述 3 件 + `panel_acrylic.stl`（面板定制参考件） | 带屏版 + 正面亚克力面板定制参考 |
| **主机无屏版** | [bundles/envmon_B_headless.zip](bundles/envmon_B_headless.zip) | `B_shell_bottom.stl` + `B_cover_grille.stl` + `feet_x4.stl` | 无屏 / 燃气扩展 / 真 CO2 扩展 / 漏水检测版通用 |
| **主机双版合集** | [bundles/envmon_both.zip](bundles/envmon_both.zip) | A 版底壳+顶盖 + B 版底壳+顶盖 + 连体脚垫 | 5 片 PCB 一次做出 1 台带屏 + 1 台无屏，合并省运费 |
| **独立温湿度计(带屏)** | [bundles/envmon_thermo_display.zip](bundles/envmon_thermo_display.zip) | `thermo_d_shell.stl` + `thermo_d_cover.stl` + `feet_x4.stl` | 50×32 紧凑温湿度计小板方案（需单独画小板 PCB） |
| **独立温湿度计(无屏)** | [bundles/envmon_thermo_headless.zip](bundles/envmon_thermo_headless.zip) | `thermo_h_shell.stl` + `thermo_h_cover.stl` + `feet_x4.stl` | 30×26 迷你温湿度计小板方案（需单独画小板 PCB） |

**推荐打印工艺参数**：FDM · **PETG**（哑光白或黑，耐温有韧性，四边卡扣不易断）· 层高 `0.2 mm` · 3 层壁 · 填充 `20%` · 底壳开局部支撑，顶盖与脚垫已翻面免支撑。

---

## 二、版本成品样板图（版本样板图 6 张，`variant_preview/`）

| 带屏主力版 (`display`) | 无屏主力版 (`headless`) |
|---|---|
| ![带屏主力版](variant_preview/variant_display.png) | ![无屏主力版](variant_preview/variant_headless.png) |

| 厨房燃气版 (`gas`) | 卧室真 CO2 版 (`co2`) |
|---|---|
| ![厨房燃气版](variant_preview/variant_gas.png) | ![卧室真 CO2 版](variant_preview/variant_co2.png) |

| 水槽漏水检测版 (`water`) | 独立迷你温湿度计 (`thermo`) |
|---|---|
| ![水槽漏水检测版](variant_preview/variant_water.png) | ![独立迷你温湿度计](variant_preview/variant_thermo.png) |

---

## 三、3D 模型零件样板图分类总览（零件样板图 12 张，`parts_preview/`）

### 分类 ①：主机外壳 · 带屏版（适配 `61×55mm` `PCB-EnvMon`，外形 `65.7×59.7×24.2mm`）
- **源文件**：[A_shell_bottom.stl](A_shell_bottom.stl) · [A_cover_oled.stl](A_cover_oled.stl)

| 带屏版底壳 | 带屏版四边卡扣顶盖 |
|---|---|
| ![A_shell_bottom](parts_preview/part_A_shell_bottom.png) | ![A_cover_oled](parts_preview/part_A_cover_oled.png) |

### 分类 ②：主机外壳 · 无屏格栅版（适配无屏 / 燃气 / CO2 / 漏水版，外形 `65.7×59.7×24.2mm`）
- **源文件**：[B_shell_bottom.stl](B_shell_bottom.stl) · [B_cover_grille.stl](B_cover_grille.stl)

| 无屏版底壳（与 A 版通用） | 无屏版四边卡扣格栅顶盖 |
|---|---|
| ![B_shell_bottom](parts_preview/part_B_shell_bottom.png) | ![B_cover_grille](parts_preview/part_B_cover_grille.png) |

### 分类 ③：通用外观与桌面配件（亚克力面板参考件 + 井字连体脚垫）
- **源文件**：[panel_acrylic.stl](panel_acrylic.stl) · [feet_x4.stl](feet_x4.stl)（单连通网格 0 孤岛，嘉立创 3D 打印按 1 件计费，手掰即分 4 颗）

| 亚克力面板定制参考件 (`65.1×59.1×1.0mm`) | 连体防滑脚垫 ×4 (`16.4×16.4×1.2mm`) |
|---|---|
| ![panel_acrylic](parts_preview/part_panel_acrylic.png) | ![feet_x4](parts_preview/part_feet_x4.png) |

### 分类 ④：独立紧凑温湿度计外壳（`50×32mm` 带屏 / `30×26mm` 无屏小板方案储备）
- **源文件**：[thermo_d_shell.stl](thermo_d_shell.stl) · [thermo_d_cover.stl](thermo_d_cover.stl) · [thermo_h_shell.stl](thermo_h_shell.stl) · [thermo_h_cover.stl](thermo_h_cover.stl)

| 温湿度计带屏底壳 | 温湿度计带屏顶盖 |
|---|---|
| ![thermo_d_shell](parts_preview/part_thermo_d_shell.png) | ![thermo_d_cover](parts_preview/part_thermo_d_cover.png) |

| 温湿度计无屏迷你底壳 | 温湿度计无屏迷你顶盖 |
|---|---|
| ![thermo_h_shell](parts_preview/part_thermo_h_shell.png) | ![thermo_h_cover](parts_preview/part_thermo_h_cover.png) |

### 分类 ⑤：J3 扩展子板 3D 装配校验模型（非打印件，用于核对壳内净空）
- **源文件**：[../../hardware/out/exp_gas.stl](../../hardware/out/exp_gas.stl) · [../../hardware/out/exp_co2.stl](../../hardware/out/exp_co2.stl)

| 燃气扩展板 3D 模型 (`30×25mm`) | 真 CO2 扩展板 3D 模型 (`20×16mm`) |
|---|---|
| ![exp_gas](parts_preview/part_exp_gas.png) | ![exp_co2](parts_preview/part_exp_co2.png) |

---

## 四、成品点亮与磁吸上墙比例效果图（`mockup_*.png`）

| 正面点亮效果 | 上墙与手机真实比例对照 (`65.7×59.7×24.2mm`) |
|---|---|
| ![正面](mockup_front.png) | ![上墙](mockup_wall.png) |

![版本与空气质量状态对比](mockup_compare.png)

---

## 五、校验报告文件

- [MANIFEST.json](MANIFEST.json)：10 个 STL 零件的尺寸、体积、克重、打印朝向与 6 个打包方案机器可读清单
- [printability.json](printability.json)：水密性（10/10 封闭流形、0 开放边、0 非流形边、0 孤岛）实测报告
- [fits.json](fits.json)：PCB ↔ 外壳 ↔ 排母/OLED/USB-C 16 项机电配合实测报告
