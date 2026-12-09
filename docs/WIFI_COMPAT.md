# WiFi 6/7 兼容性 · 诊断与解决

> 你的环境：**双频合一 WiFi 6 + 另一台 WiFi 7**。
> 这份文档说明会不会连不上、怎么查、怎么解决。

调研来源：
- [ASUS 官方 FAQ 1054763](https://www.asus.com/support/faq/1054763/)（WiFi 7 路由器 IoT 设备连不上）
- [ElectricalFlux: ESP32 Cannot Connect to WiFi 6 Router](https://electricalflux.com/mcu-general/esp32-wifi6-router-connection-fixes)
- 嘉立创元件库实时价格（2026-12-07）

---

## 一、直接回答：会不会连不上？

**取决于你用哪个主控**：

| 主控 | WiFi 标准 | 你的路由器 | 结果 |
|---|---|---|---|
| ESP32-C3 | 802.11b/g/n（WiFi 4） | WiFi 6 双频合一 | ⚠️ **可能要改设置** |
| ESP32-C3 | WiFi 4 | WiFi 7 | ❌ **大概率连不上** |
| **ESP32-C6** | **802.11ax（WiFi 6）** | WiFi 6 | ✅ **免配置** |
| **ESP32-C6** | WiFi 6 | WiFi 7 | ✅ **向下兼容** |

**⚠️ 打板前极重要硬件提醒：现有 `eda/EnvMon-v3` 主板必须贴 `ESP32-C3-MINI-1-N4`（`C2838502`）！**
> 虽然 `ESP32-C6-MINI-1-N4`（`C5736265`）与 `ESP32-C3-MINI-1-N4` 外形尺寸同为 `16.6×13.2mm` 53 脚，但据乐鑫官方数据手册，**两者的焊盘功能定义不兼容**（C6 的原生 USB `D-/D+` 在 **Pad 17/18**，而 C3 在 **Pad 26/27**；C6 的 `IO4/IO5` 在 **Pad 9/10**，C3 在 **Pad 18/19**；且 C6 的 **Pad 21 为 NC**）。
> 因此：**直接打当前现成 PCB 请务必用 `BOM_JLC_base.csv`（`ESP32-C3-MINI-1-N4`）+ 下方第四节路由器 2.4GHz IoT 设置**；若将来要上 `ESP32-C6`，需按 C6 焊盘表重新调整 `U1` 引线后再用 `BOM_JLC_base_wifi6.csv`。

---

## 二、为什么 C3 会连不上

### 2.1 四个具体原因

| 问题 | 技术原因 | 症状 |
|---|---|---|
| **WPA3** | WiFi 6/7 路由器默认 WPA2/WPA3 混合 | `AUTH_EXPIRE` 握手失败 |
| **PMF (802.11w)** | WiFi 6 强制要求，C3 旧栈不支持 | 连上 10 秒后断开 |
| **双频合一** | 2.4G/5G 合并成一个 SSID | `NO_AP_FOUND` 找不到网络 |
| **40MHz 信道** | 路由器自动选 40MHz | 丢包、解码失败 |

ASUS 官方文档明确写道：
> 许多 WiFi 7 路由器默认使用 WPA3 加密，这些老设备可能无法建立连接。
> 解决方案：为 IoT 设备配置专用无线网络（默认 WPA2-Personal）。

### 2.2 诊断对照表

| 串口日志 | 可能原因 | 解决 |
|---|---|---|
| `NO_AP_FOUND` | 双频合一 | 分开 2.4G/5G 的 SSID |
| `AUTH_EXPIRE` / `ASSOC_EXPIRE` | WPA3 或混合模式 | 改 WPA2-PSK (AES) |
| 连上 10 秒后断 | PMF 设为 Required | PMF 改 Optional 或关 |
| 连上但没 IP | AP 隔离 / IoT VLAN | 关 AP 隔离 |

---

## 三、方案 A：换 ESP32-C6（推荐）

### 3.1 C6 的优势

```
ESP32-C6-MINI-1-N4   C5736265   ¥3.9972   库存 3650
ESP32-C3-MINI-1-N4   C2838502   ¥3.1289   库存 17695
                              差价 ¥0.87/套
```

| 能力 | C3 | C6 |
|---|---|---|
| WiFi 标准 | 802.11b/g/n | **802.11ax（WiFi 6）** |
| WPA3-SAE | ❌ | ✅ |
| PMF (802.11w) | ❌ | ✅ |
| TWT 省电 | ❌ | ✅ |
| Thread/Zigbee | ❌ | ✅ |
| 封装外形 | 16.6×13.2mm | 外形相同，**但 USB/GPIO 焊盘号不同，换 C6 必须改 PCB 走线！** |
| ESPHome 支持 | ✅ | ✅ 已验证编译 |

### 3.2 已验证

```
ESPHome 2026.11.2 + esp32-c6-devkitm-1
RAM:   31.4% (141738 / 452112)
Flash: 42.2% (774570 / 1835008)
INFO Successfully compiled program.
```

### 3.3 固件

| 文件 | 说明 |
|---|---|
| `firmware/variants/envmon_display_wifi6.yaml` | 带屏 WiFi 6 版 |
| `firmware/variants/envmon_headless_wifi6.yaml` | 无屏 WiFi 6 版 |

---

## 四、方案 B：路由器建 IoT 专网（不改硬件）

如果你已经打了 C3 的板，可以这样配路由器：

### 4.1 华硕（ASUS）

ASUS WiFi 7 路由器**自带 IoT 网络功能**：

1. 登录 `http://www.asusrouter.com`
2. 找到「IoT 网络」或「访客网络 Pro」
3. 创建 IoT 专用 SSID（名字会带 `_IOT` 后缀）
4. **默认就是 WPA2-Personal**（ASUS 已经为你设好了）
5. 设备连这个 SSID

### 4.2 小米 / 红米

1. 米家 App → 路由器 → 设置
2. 关闭「双频合一」
3. 2.4G 和 5G 分别设不同名字
4. 2.4G 的安全模式改 **WPA2-PSK**（不要 WPA3）
5. 设备连 2.4G 那个

### 4.3 TP-Link

1. 登录 `192.168.1.1`
2. 无线设置 → 关闭「Smart Connect」
3. 2.4G 频段：安全模式 WPA2-PSK，加密 AES
4. 信道固定 1/6/11，带宽 20MHz
5. 关闭「PMF」或设为「可选」

### 4.4 通用检查清单

```
[ ] 2.4G 和 5G 分成不同 SSID（关双频合一）
[ ] 2.4G 安全模式 = WPA2-PSK (AES)，不要 WPA3
[ ] PMF (802.11w) = 关闭 或 可选
[ ] 信道 = 1 / 6 / 11（不要自动）
[ ] 带宽 = 20MHz（不要 40MHz）
[ ] 关闭 AP 隔离 / IoT VLAN 隔离
[ ] 关闭 MAC 地址过滤
```

---

## 五、方案 C：先诊断再决定

### 5.1 用 ESPHome 日志看

```powershell
esphome logs firmware/variants/envmon_display.yaml
```

看这几行：
```
[I][wifi:xxx]: Connecting to '你的SSID'
[W][wifi:xxx]: Disconnected: reason=2   <- 2 = AUTH_EXPIRE（WPA3/密码错）
[W][wifi:xxx]: Disconnected: reason=201 <- 201 = NO_AP_FOUND（找不到）
```

### 5.2 常见 reason 代码

| 代码 | 含义 | 原因 |
|---|---|---|
| 2 | AUTH_EXPIRE | WPA3 / 密码错 / PMF |
| 201 | NO_AP_FOUND | 双频合一 / 5G only |
| 15 | 4WAY_HANDSHAKE_TIMEOUT | 密码错 |
| 205 | DHCP_TIMEOUT | AP 隔离 / VLAN |

### 5.3 一键诊断脚本

```powershell
python tools\wifi_diag.py "你的SSID" "你的密码"
```

它会：
1. 扫描周围 AP，列出每个的频段/加密方式/信道
2. 尝试连接，输出详细日志
3. 给出具体建议

---

## 六、成本对比

| 方案 | 单套 PCBA（含扩展库换料费） | 纯元件/片 | 需要改路由器 | 可靠性 |
|---|---|---|---|---|
| C3 + 改路由器 | ¥61.08（理论）/ 实测约 ¥160 | ¥12.92 | ✅ 要 | ⭐⭐⭐ |
| **C6 免配置** | **¥61.95** | **¥13.79** | ❌ 不用 | ⭐⭐⭐⭐⭐ |

**差价 ¥0.87，换来不用折腾路由器。**

如果你已经打了 C3 的板，那只能走方案 B（改路由器）。
如果还没下单，直接选 C6。

---

## 七、我的建议

```
直接打现有现成主板 (eda/EnvMon-v3) → 必须选 base（ESP32-C3-MINI-1-N4，C2838502），按第四节开路由器 2.4GHz / IoT 专网即可
将来想改版做免配路由器 Wi-Fi 6 版  → 需在 EDA 里把 USB D-/D+ 改接到 Pad 17/18、I2C 改接到对应 IO 后再贴 C6（¥309.75/5片）
```

**注意**：C3 和 C6 的固件不能混刷（`esp32:` 段不同），
文件名已经带 `_wifi6` 后缀区分。
