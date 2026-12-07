# 复用来源与致谢

这个项目的核心工作不是"写代码"，而是**把别人的东西拼对**。
下面逐条列出用了什么、用在哪、为什么不自己写。

---

## 固件：几乎全部复用 ESPHome

| 复用的东西 | 来源 | 许可 | 用在哪 |
|---|---|---|---|
| **ESPHome 固件框架** | [esphome/esphome](https://github.com/esphome/esphome) | GPLv3 | 整个 `firmware/*.yaml` 的运行时 |
| **SHT4X 温湿度组件** | ESPHome 官方 `sensor: sht4x` | GPLv3 | `display.yaml:90` / `headless.yaml:60` |
| **SGP4X VOC 组件** | ESPHome 官方 `sensor: sgp4x` | GPLv3 | `display.yaml:107` / `headless.yaml:79` |
| ↳ 其中内置 | [Sensirion/gas-index-algorithm](https://github.com/Sensirion/gas-index-algorithm) | BSD-3-Clause | VOC 原始信号 → 0–500 Index 的换算 |
| **SSD1306 OLED 组件** | ESPHome 官方 `display: ssd1306_i2c` | GPLv3 | `display.yaml:150` |
| **SNTP 网络对时** | ESPHome 官方 `time: sntp` | GPLv3 | `display.yaml:78` |
| **MQTT 客户端** | ESPHome 官方 `mqtt:` | GPLv3 | 巴法云上报 |
| **Web Server** | ESPHome 官方 `web_server:` v3 | GPLv3 | 本地网页界面（自带，没自己写） |
| **OTA 升级** | ESPHome 官方 `ota:` | GPLv3 | 无线刷机 |
| **配网热点 / Captive Portal** | ESPHome 官方 `captive_portal:` | GPLv3 | 首次配网 |
| **状态灯 / 按键多击** | ESPHome 官方 `status_led:` `on_multi_click` | GPLv3 | LED 状态 + 长按重置 |

### 关于 Sensirion 算法

ESPHome 的 `sgp4x` 组件内部调用的是 Sensirion 官方的 Gas Index Algorithm 库。
这个库是 BSD-3-Clause，**允许商用、允许闭源衍生**，但要求保留版权声明并不得用
Sensirion 名义为衍生品背书。它的存在是这个项目能给出"有意义的空气质量读数"的
根本原因 —— 没有它，SGP40 只能输出一个 0–65535 的原始电阻比值，人类读不懂。

算法原理（来自官方 README）：基于统计学的 gain-offset 归一化，
用指数衰减函数持续学习环境的基线和增益，所以能适应不同房间，
且器件之间的一致性远好于直接读原始值。

---

## 硬件：借鉴但未直接复用

| 项目 | Star | 借鉴了什么 | 为什么没直接用 |
|---|---|---|---|
| [roepkefeller/air-quality-sensor](https://github.com/roepkefeller/air-quality-sensor) | 60 | **"传感器远离主控"这条布局铁律**、ESP32-C3 + Sensirion 的组合选型 | 它用 4 层板，成本是本方案的 4 倍 |
| [ohdarling/AirCube](https://github.com/ohdarling/AirCube) | 103 | ESPHome 全家桶的组织方式、传感器数据滤波策略 | 它追求功能全覆盖（PM2.5/CO2/光照/气压），不是最低成本 |
| [yashmulgaonkar/halo](https://github.com/yashmulgaonkar/halo) | 963 | OLED 界面信息层级（大字温度 + 进度条） | 触摸屏 + RGB 环 + 4 层板，与"最便宜"目标相反 |
| [melkati/CO2-Gadget](https://github.com/melkati/CO2-Gadget) | 111 | CO₂ 检测仪的 UI 语义（GOOD/FAIR/POOR 分级） | 依赖官方 CO2 模块，¥200+ |

**没有一行硬件设计文件是从这些项目复制的。** PCB 布局、板框、外壳都是本项目原创，
只借鉴了它们踩坑后总结出的经验。

---

## 巴法云接入：参考了社区实现

| 来源 | 用了什么 |
|---|---|
| [巴法云官方文档](https://cloud.bemfa.com/docs/) | MQTT 参数（bemfa.com:9501/9503）、主题命名规则（后缀 004=温湿度、019=空气质量）、消息格式 `#温度#湿度` |
| [wanjiban/esphome-bemfa-cloud](https://github.com/wanjiban/esphome-bemfa-cloud) | 确认了 `mqtt: client_id: !secret` 这条路可行（但它演示的是继电器控制，不是传感器上报） |

传感器上报这部分（`interval` + `mqtt.publish` + 私有 payload 格式）是**本项目原创的组合**，
因为社区那个例子只做了"收指令"，没做"推数据"。

---

## 外壳建模：脚本化生成，没有用 CAD

| 工具 | 用途 |
|---|---|
| [manifold3d](https://github.com/elalish/manifold) (Apache-2.0) | 参数化实体建模 + 布尔运算 → STL |
| [Pillow](https://github.com/python-pillow/Pillow) (MIT) | 三视图预览渲染（自己写的软光栅化，没装 OpenGL） |
| [ezdxf](https://github.com/mozman/ezdxf) (MIT) | 生成并校验板框 DXF（R2000） |

选择脚本化而不是 FreeCAD/OpenSCAD 的理由：
1. 不用在 C 盘装 CAD（用户明确要求）
2. 参数改一行就能重新生成全部 10 个 STL
3. Python 脚本可版本控制、可 diff

---

## 文档与规范参考

| 来源 | 用了什么 |
|---|---|
| [嘉立创免费打样规则](https://www.jlc.com/portal/server_guide_65083.html) | 免费券的尺寸/层数/数量/工艺约束 |
| [嘉立创 SMT 收费说明](https://www.jlc.com/portal/server_guide_4025.html) | 经济型 ¥50 工程费 + ¥0.01/焊点 + 不收钢网费 |
| [嘉立创焊点超低价说明](https://www.jlc.com/portal/server_guide_42886.html) | 焊点费规则（EDA 设计 + >1㎡ 可降至 0.005） |
| [嘉立创器件损耗规则](https://www.jlc.com/portal/server_guide_42767.html) | BOM 里损耗数量的计算依据 |
| [嘉立创元件库 API](https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList) | BOM 里全部实时单价与库存 |

---

## 许可证归属

| 部分 | 许可 | 说明 |
|---|---|---|
| 硬件设计（PCB/外壳/DXF） | **CERN-OHL-P-2.0** | 见 `LICENSE-HARDWARE` |
| 固件配置与本仓库文档 | **GPL-3.0** | 见 `LICENSE`（因链接 ESPHome 运行时） |
| Sensirion Gas Index 算法 | BSD-3-Clause | 通过 ESPHome 间接使用，未修改 |
| ESPHome 本身 | GPLv3 + MIT 双段 | 未修改，按原样依赖 |

### 为什么固件是 GPLv3 而不是 MIT

这是被迫的，不是选择。ESPHome 的 LICENSE 原文：

> The C++/runtime codebase of the ESPHome project (file extensions .c, .cpp,
> .h, .hpp, .tcc, .ino) are published under the GPLv3 license.

我们的 YAML 编译出的固件会静态链接这些 `.cpp`/`.h` 代码，
所以整个二进制是 GPLv3 衍生作品。想绕开只有一条路：
不用 ESPHome，自己用 ESP-IDF（Apache-2.0）重写全部驱动。那等于把 600 行
自写固件的活重做一遍，且质量不如现在。**不值得。**

如果将来要做闭源商业版，那时再考虑用 ESP-IDF 重写。
