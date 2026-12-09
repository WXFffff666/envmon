# 嘉立创官方地址 · 免费打板 · EDA 命令行（CLI）

> 本文所有地址和规则于 **2026-12-07** 抓自嘉立创官方站点核实，
> 来源链接在每节末尾。规则会变，下单前请以官方页面当时的文字为准。

---

## 一、官网和常用入口

### 主站

| 站 | 地址 | 说明 |
|---|---|---|
| **嘉立创（国内主站）** | <https://www.jlc.com/> | PCB 打样/小批量、SMT、FPC、钢网、3D 打印的**总入口** |
| JLCPCB（海外站） | <https://jlcpcb.com/> | 同一家公司的国际站点，英文下单 |
| 立创商城（元器件） | <https://www.szlcsc.com/> | BOM 里的 LCSC 编号就在这里查价查库存 |
| 嘉立创社区 | <https://www.jlc-bbs.com/> | 技术交流 |

> 注意：**下单用的是 `jlc.com`，不是 `jlcpcb.com`**。
> 两个站账号不通用，国内发货、人民币结算走 `jlc.com`。

### 下单

| 用途 | 地址 |
|---|---|
| **PCB 在线报价 / 下单** | <https://www.jlc.com/newOrder/#/pcb/pcbPlaceOrder> |
| PCB 下单（短域名） | <https://pcb.jlc.com/newOrder/> |
| **SMT 贴片**（贴片订单入口） | <https://www.jlc-smt.com/> |
| SMT 在线计价 | <https://www.jlcsmt.com/calc-online> |
| 钢网 | <https://www.jlc-gw.com/> |
| FPC 软板 | <https://www.jlc-fpc.com/> |
| 3D 打印（外壳） | <https://www.jlc-3dp.cn/> |
| 面板定制（亚克力面板） | <https://www.szlcmb.com/> |
| 下单助手（PC 客户端） | <https://www.jlc.com/portal/appDownloadsWithConfig.html> |

### 设计工具

| 用途 | 地址 |
|---|---|
| **嘉立创 EDA 官网** | <https://lceda.cn/> |
| **EDA 专业版**（推荐，本项目用这个） | <https://pro.lceda.cn/> |
| EDA 专业版在线编辑器 | <https://pro.lceda.cn/editor> |
| EDA 客户端下载 | <https://lceda.cn/page/download> |
| 开源硬件平台（抄板/参考设计） | <https://oshwhub.com/> |
| 嘉立创开放平台（API） | <https://open.jlc.com/> |

### 查资料

| 用途 | 地址 |
|---|---|
| PCB/FPC/SMT **工艺能力总览** | <https://www.jlc.com/portal/vtechnology.html> |
| 帮助文档总目录 | <https://www.jlc.com/portal/serviceGuide/PCB400001> |
| 阻抗计算工具 | <https://tools.jlc.com/jlcTools/index.html#/impedanceCalculatenew> |
| 人工客服 | <https://www.jlc.com/portal/1/vcontact.html> |

---

## 二、免费打板：在哪领、什么规则

### 领券入口

**<https://www.jlc.com/coupons>**

用**下单账号**登录，然后微信扫码领取。手机端在下单助手里走
「优惠券中心 → PCB 免费券」，是同一个入口。

### 领券页面有 9 张券，本板只领这一张

页面按工艺分三组（OSP / 沉金 / FPC），每组又有「EDA 专用券」和「通用券」两种。
看着多，其实**本项目只需要一张**：

| 分组 | 券名 | 本项目 |
|---|---|---|
| **PCB+SMT OSP 免费券** | **1-6层板 OSP EDA专用券** | ✅ **就是这张** |
| PCB+SMT OSP 免费券 | 1-6层板 OSP 通用券 | ❌ 要上月实付 ≥¥20 |
| PCB+SMT 沉金免费券 | 6层板 沉金 EDA专用券 | ❌ 沉金工艺，不需要 |
| PCB+SMT 沉金免费券 | 6层板 沉金 通用券 | ❌ 同上 |
| PCB+SMT 沉金免费券 | 2-4层板 沉金 EDA专用券 | ❌ 同上 |
| PCB+SMT 沉金免费券 | 2-4层板 沉金 通用券 | ❌ 同上 |
| FPC 免费券 | FPC 免费打样通用券 | ❌ 柔性板，本板是刚性板 |

**核对三点即可，不用记名字**（活动改版后名字会变）：

1. **表面处理是 OSP** —— 免费打样已全部换成 OSP，喷锡已下线
2. **层数范围含 2 层** —— 本板是 2 层
3. **EDA 专用** —— 工程是原生 `.eprj3`，符合硬约束

> 沉金券也能做 OSP 板，但它每月限免 1 次，用了会占掉当月额度，
> 而且本板没有沉金需求（沉金是给金手指/高可靠场景的）。别选。

### 领券资格（这一条最关键）

| 你上个月的情况 | 这个月能领 |
|---|---|
| PCB **实付 ≥ ¥20** 且订单已发货 | 通用券 **或** EDA 专用券（二选一） |
| 实付 **< ¥20**（含没下过单） | **只能领 EDA 专用券** |

**新账号的第一次，一定落在第二行。**

而 EDA 专用券有一条硬约束：

> 下单文件必须是**嘉立创 EDA 原生设计**，不能是别的软件导出的 PCB 文件改一改。

具体边界：

- ✅ 全程在嘉立创 EDA 里画原理图和 PCB
- ✅ 从别的软件**导入库文件/封装**，再在嘉立创 EDA 里从头画 —— 允许
- ❌ 直接导入 Altium / KiCad / AD 导出的 PCB 再改 —— 不允许

通用券不受软件限制。

### 额度与有效期

- 每月 **2 张**，FR-4 / 铝基板 / FPC 共享额度
- FPC 券每月限 1 张；6 层券每月只能用 1 张；沉金券每月限免 1 次
- 自领取起 **30 天**内有效，过期不补、不可延期
- **一张券 = 一个订单 = 5 片同一款板**，单片出货，不拼板

### 免费范围（逐项）

| 规格 | 免费范围 |
|---|---|
| 层数 | 1–6 层 FR-4（铝基板 1–4 层，FPC 1–4 层） |
| **尺寸** | **长宽均 ≤ 10cm**；长或宽 **小于 1cm 的板不在免费范围** |
| 数量/出货 | 5 片，单片出货（**不拼板**） |
| 板厚 | 0.8–1.6 mm（4 层和 6 层只能 1.6） |
| 阻焊颜色 | **双面板支持杂色**；单/四/六层只能绿油 |
| 表面处理 | 无铅 OSP，或沉金（沉金面积 ≤ 整板 20%） |
| 阻抗 | 不支持 |
| 交期/运费 | 正常交期，按样板订单包邮政策 |

> 免费打样已全部换成 **OSP**，喷锡不再是无铅喷锡券的选项。

### 本项目逐条对照

| 券要求 | 本板 | 结论 |
|---|---|---|
| 长宽 ≤ 10cm | 61 × 55 mm | ✅ 过 |
| 任一边 ≥ 1cm | 最短边 26mm（温湿度计无屏） | ✅ 过 |
| 层数 ≤ 6 | 2 层 | ✅ 过 |
| 板厚 0.8–1.6 | 1.6 mm | ✅ 过 |
| 5 片单片出货 | 我们本来就要 5 片 | ✅ 过 |
| 不拼板 | 单板 | ✅ 过 |
| 不加阻抗 | 没加 | ✅ 过 |
| 表面处理 OSP | OSP | ✅ 过 |
| 阻焊 | 绿油（双面板其实杂色也行） | ✅ 过 |

**板子本身完全符合免费条件。真正卡住的不是板，是第 3 节那个"原生设计"。**

### ⚠️ 三款板 = 需要 3 张券，而每月只有 2 张

本项目有三种板框，且免费券**不允许拼板**：

| 板 | 板框 | 券 |
|---|---|---|
| EnvMon 主板 | 61 × 55 mm | 1 张 |
| 温湿度计带屏 | 50 × 32 mm | 1 张 |
| 温湿度计无屏 | 30 × 26 mm | 1 张 |

**一个月最多打两款。** 想一次打齐三种，要么等下个月，要么其中一款付费（付费可以随便拼板、随便几款）。

来源：
[免费打样规则及领券教程](https://www.jlc.com/portal/server_guide_65083.html) ·
[领券中心](https://www.jlc.com/coupons) ·
[PCB 免费打样说明](https://www.jlc.com/portal/t7i37578.html) ·
[6 层板券规则](https://www.jlc.com/portal/server_guide_37576.html) ·
[OSP 替换无铅喷锡公告](https://www.jlc.com/portal/q33i63041.html)

---

## 三、嘉立创 EDA 命令行（CLI）

**官方确实有 CLI，而且就在 EDA 专业版桌面客户端里。**
它不是独立的下载包，是客户端自带的一个可执行文件。

官方仓库：<https://github.com/easyeda/easyeda-client-cli>（Apache-2.0）

### 能力

- 打开、新建工程，在多个编辑器窗口（会话）之间切换
- **在编辑器里执行 JavaScript**，从而调用任意扩展 API —— 等于把整个画图动作都能脚本化
- 查询扩展 API 参考、设计文件格式规范（`.eprj3`）
- 结果统一返回 JSON，方便脚本和 AI 解析
- 可以 **MCP 服务器**模式运行，直接给 AI 编程助手当工具用

### 硬性前提

| 项 | 要求 |
|---|---|
| 客户端版本 | **V4.1.70 及以上**（更早的没有 CLI），建议直接下最新 |
| 客户端形态 | **必须是桌面客户端**；浏览器/在线版不支持会话与桥接 |
| 可执行文件名 | 国内版 **`lceda-pro`**，国际版 `easyeda-pro` |
| 系统 | 与 EDA 客户端一致（Windows / macOS / Linux） |

下载：<https://lceda.cn/page/download>

### 快速开始

> ⚠️ **网上流传的三条命令在 4.1.126 上已经不作数了。**
> 官方 README 写的是 `session open` 和 `invoke --ext-uuid eda "..."`，
> 而 4.1.126 实测：没有 `session open`（是 `open`），
> `invoke` 要 `--session <ID>` 且代码从 `--code` / `--code-file` 给。
> **以 `lceda-pro --help` 为准**，下面这套是在 4.1.126 上实际跑通过的：

```bash
lceda-pro --help                       # 看命令表，头部会打印确切版本
lceda-pro doctor                       # 探测桥接服务（返回 endpoint / connected）
lceda-pro session list                 # 列出编辑器窗口，拿到 sessionId
lceda-pro open --path <工程.eprj3>      # 打开或新建工程，返回会话 ID
lceda-pro invoke --session <SID> --code-file run.js   # 在那个窗口里执行 JS
lceda-pro doc api --search createBoard # 查 API（不会就查，别背）
lceda-pro format validate --file x.esch2  # 校验自己生成的 eprj3 源文件
```

`invoke --code` 的内容是**一个 async 函数的函数体**，返回值原样回传：

```javascript
// run.js
const p = await eda.dmt_Project.getCurrentProjectInfo();
return { project: p, at: Date.now() };
```

三条实测注意事项：

1. **PowerShell 用 `&` 或 `>` 抓不到它的 stdout**，这是程序自己在帮助里写的。
   必须走管道（`| Out-String`），或者用 `subprocess` / `Start-Process -RedirectStandardOutput`。
2. `ok:true` **只代表代码跑通了，不代表业务成功**。业务判断写在 JS 里，
   不满足就 `throw`。
3. 命令行长度上限约 32 KB，生成的源代码走 `--code-file`。

### 官方文档

| 文档 | 内容 |
|---|---|
| [easyeda-cli.md](https://github.com/easyeda/easyeda-client-cli/blob/main/easyeda-cli.md) | 双语概览：版本要求、能力、核心概念、运行时怎么发现命令 |
| [cli-for-ai.md](https://github.com/easyeda/easyeda-client-cli/blob/main/cli-for-ai.md) | 写给 AI 编程助手：怎么在运行时查命令、搜关键词、读 `--help` |
| [easyeda-format.md](https://github.com/easyeda/easyeda-client-cli/blob/main/easyeda-format.md) | `.eprj3` 背后的 V3 设计文件格式（原理图 10 mil、PCB mil） |
| [扩展 API 参考](https://prodocs.easyeda.com/cn/api/reference/pro-api.html) | CLI 能调用的全部接口 |

### 第三方的选择

| 项目 | 说明 |
|---|---|
| [zhoushoujianwork/easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent) | 1.4k★，开源 AI 自动化：原理图、PCB 布局布线、工程检查，支持 CLI / Agent Skill / MCP。站点 <https://eda.daboluo.cc> |
| [easyeda/easyeda-cli-skill](https://github.com/easyeda/easyeda-cli-skill) | 官方出的 CLI Skill 包 |

---

## 四、本项目走哪条路（要花钱的地方在这）

三条路，代价不同，**这是个要现在决定的岔口**：

### 路线 A：LCEDA 专业版重画 + EDA 专用券 → 首单免费

- 在 EDA 专业版里按 `hardware/pinmap.md` 的网络表和 `placement.csv` 的坐标重新画一遍
- 可以用上面那套 CLI 半自动做（先把图元批量生成成 JS 调用，再 `invoke` 进去）
- 拿到的是**原生 `.eprj3` 工程**，**首单就能用 EDA 专用券，5 片 0 元**
- 代价：要花时间重画；不过本项目的网络表有 22 个、位号 30 个，量不大

### 路线 B：先付一次钱，解锁通用券

- 用现在脚本出的图（`hardware/out/*.svg`、板框 DXF）在别的 EDA 里出 Gerber，或直接在 LCEDA 里导入封装后重画
- 第一次实付 ≥ ¥20 且发货 → **下个月**就能领通用券，之后不限软件
- 代价：首单要付钱，5 片 61×55 双面板的价格以[在线计价页](https://www.jlc.com/newOrder/#/pcb/pcbPlaceOrder)为准

### 路线 C：付费到底

- 不碰免费券，随时下单，可以拼板、可以一次打三款板
- 代价：每款板几十元

> **推荐 A。** 本项目本来就是"设计已经算好了，只差把它落进 EDA"的状态，
> 网络表、坐标、板框全都现成，重画的成本主要在点鼠标，而不是重新思考电路。
> 而且 A 顺带把 CLI 这条链路跑通了 —— 后面想改板，可以脚本改完再 `invoke` 一遍。

---

## 五、地址可靠性

上面每个域名都在 2026-12-07 实际访问过。要再核一遍可以用官方自己放的索引：

**<https://www.jlc.com/llms.txt>** —— 嘉立创给 AI 爬虫准备的站点索引，
把主站、SMT、商城、EDA、社区、开放平台全部列在一处，
比翻页脚找链接快，也不容易抄错。

---

## 参考

- 免费打样规则及领券教程：<https://www.jlc.com/portal/server_guide_65083.html>
- 领券中心：<https://www.jlc.com/coupons>
- 官方站点索引：<https://www.jlc.com/llms.txt>
- CLI 仓库：<https://github.com/easyeda/easyeda-client-cli>
- CLI 文档：<https://prodocs.easyeda.com/cn/api/guide/cli.html>
- EDA 专业版：<https://pro.lceda.cn/>
