# 开源项目调研与选型结论

> 调研时间：2026-12。数据来源：GitHub API（实时 star/更新时间）、嘉立创 SMT 元件库接口（实时价格/库存）、
> 嘉立创官方帮助文档、巴法云官方文档、Sensirion 官方库源码。
> **所有结论都是核对过实时数据得出的，不是凭印象。**

---

## 1. GitHub 上找到的真实项目

| 项目 | Star | 更新 | 语言 | 许可 | 判断 |
|---|---|---|---|---|---|
| [yashmulgaonkar/halo](https://github.com/yashmulgaonkar/halo) | 963 | 2026-12 | C++ | 自定义 | 最完整的 ESP32 空气质量监测器，带 RGB 环 + 触摸屏。**硬件太复杂，不适合低成本复刻**（多层板、触摸屏、RGB 环） |
| [melkati/CO2-Gadget](https://github.com/melkati/CO2-Gadget) | 111 | 2026-12 | C++ | GPL-3.0 | 功能极全（BLE/WiFi/MQTT/ESP-Now + APP），但依赖官方 CO2 模块，成本高 |
| [ohdarling/AirCube](https://github.com/ohdarling/AirCube) | 103 | 2026-12 | Shell/ESPHome | **MIT** | ⭐ **最值得借鉴**：ESPHome 全配置化，PM2.5/CO2/光照/温湿度/气压全都有，一个人做的家用项目，结构清晰 |
| [roepkefeller/air-quality-sensor](https://github.com/roepkefeller/air-quality-sensor) | 60 | 2026-11 | HTML | 未标注 | ESP32-C3 + 4 颗 Sensirion/Bosch 传感器 + **4 层自绘 PCB** + ESPHome。⭐ **硬件思路和我这个方案最接近** |
| [Sensirion/gas-index-algorithm](https://github.com/Sensirion/gas-index-algorithm) | 48 | — | C | BSD-3 | ⭐ **必用**：官方 VOC Index 算法，把 SGP40 的原始计数变成 0–500 可读指数 |
| [Sensirion/arduino-gas-index-algorithm](https://github.com/Sensirion/arduino-gas-index-algorithm) | 13 | — | C++ | BSD-3 | 上面那个的 Arduino 封装，`VOCGasIndexAlgorithm` 直接可用 |
| [adafruit/Adafruit_SGP40](https://github.com/adafruit/Adafruit_SGP40) | 16 | — | C++ | BSD | SGP40 驱动，我**没有采用**——多一层依赖，自己写 40 行 I²C 更可控 |
| [mike-rankin/ESP32-C6_CO2_Monitor](https://github.com/mike-rankin/ESP32-C6_CO2_Monitor) | 50 | — | — | — | ESP32-C6 + STCC4，新一代传感器，但 STCC4 在嘉立创基本无货 |

### 结论：不直接 fork，只借鉴三样东西

1. **ESPHome 的传感数据处理思路**（AirCube）→ 但不用 ESPHome，因为要接巴法云 + 自定义 OLED 界面，ESPHome 反而更绕。
2. **Sensirion 官方 Gas Index 算法**（直接用，BSD-3 可商用）。
3. **"传感器远离主控 + 独立进气"这条布局铁律**（roepkefeller 的项目里踩过这个坑）。

---

## 2. 为什么不选另外几条路

| 方案 | 为什么不选 |
|---|---|
| **ESPHome + Home Assistant** | HA 要一台常开的机器（树莓派/旧电脑/NAS）。宿舍环境 + 你要"接米家" → HA 只是中间层，最终还是要巴法云。多一层反而多一个故障点。**但方案里保留了 ESPHome 配置作为备选**（见下） |
| **米家官方 IoT 平台** | 个人开发者拿不到接入权限，要企业认证。死路 |
| **直连小米云 API（miauth 逆向）** | 要抓包 + 模拟登录，账号有风险，且小米随时改。不适合"想稳定用"的场景 |
| **ThingsBoard / 自建 MQTT** | 要公网服务器。学校网络 + 无公网 IP = 做不了 |
| **Blinker / 点灯科技** | 免费额度有限，且米家同步不如巴法云直接 |
| **涂鸦 IoT** | 要买涂鸦模组（贵 3–5 倍），且要企业开发者资质 |

### 备选：ESPHome 路线（如果你后来想上 HA）

```yaml
# 仅供参考，不作为主线
esphome:
  name: envmon
esp32:
  board: esp32-c3-devkitm-1
  framework:
    type: arduino
i2c:
  sda: GPIO4
  scl: GPIO5
sensor:
  - platform: sht4x
    temperature: { name: "温度" }
    humidity:    { name: "湿度" }
  - platform: sgp40
    voc: { name: "VOC" }
  - platform: wifi_signal
    name: "RSSI"
```
优点：不用写代码、OTA 方便。
缺点：默认没有巴法云组件，要自己写 custom_component 才能进米家 → 绕远了。
**所以主线用自己写的固件。**

---

## 3. 云同步：为什么是巴法云

米家官方 IoT 平台对个人关门，巴法云是社区验证过的最短路径：

```
ESP32 --MQTT--> bemfa.com:9501 --同步--> 米家 App「其他平台设备 → 巴法 → 输入账号」
```

### 关键规则（核对官方文档 2026-11 版）

主题名**末尾三位数字**决定设备品类：

| 后缀 | 品类 | 能同步米家 | 标准字段 |
|---|---|---|---|
| 001 | 插座 | ✅ | on |
| 002 | 灯 | ✅ | on/bri/r/g/b/tv |
| **004** | **温湿度传感器** | ✅ | **t, h（只读）** |
| 006 | 开关 | ✅ | on |
| 010 | 温控器 | ✅ | on/mode/t |
| 013 | 空气净化器 | ✅ | on/v/p |
| 018 | 燃气传感器 | ✅ | gas/value/unit |
| **019** | **空气质量传感器** | ✅ | **co2, pm25, hcho（只读）** |
| 其他 | 普通主题 | ❌ | 自由 JSON |

**关键发现**：019 的字段是 `co2/pm25/hcho`，**没有 voc**。所以：

- 温湿度 → `envmon004`，payload `#26.5#58`（老式格式，米家/小爱认这个）
- VOC → 只能走普通主题 `envvoc` 的原始消息通道 + 折线图
- 想要米家里有"空气质量数字" → 必须上 **SCD40**（真 CO₂，¥15.67），走 019 填 `co2`

这是本方案做"标准版 / 增强版"双 BOM 的直接原因，不是凑选项。

### MQTT 接入参数（官方）

```
服务器：bemfa.com
端口：9501（明文） / 9503（TLS 1.2）
ClientID = 你的私钥 UID（用户名密码可空）
推送：主题名 + /set  （广播）  或 + /up （只更新云端不推送）
QoS：0 或 1（用 2 会被强制下线并可能封号）
```

---

## 4. 元件选型的实时价格依据

以下全部来自嘉立创 SMT 元件库接口（`jlcpcb.com/api/.../smtGood/selectSmtComponentList`），抓取时间 2026-12：

| 型号 | LCSC | 库存 | 单价 | 库类型 |
|---|---|---|---|---|
| ESP32-C3-MINI-1-N4 | C2838502 | 18734 | ¥3.1285 | 扩展库 |
| SHT40-AD1B-R2 | C2909890 | 8877 | ¥1.6560 | 扩展库 |
| SHT45-AD1B-R2 | C5221601 | 5569 | ¥5.7229 | 扩展库 |
| AHT20 | C2757850 | 31515 | ¥0.7895 | 扩展库 |
| SGP40-D-R4 | C2874215 | 4172 | ¥7.4984 | 扩展库 |
| SCD40-D-R1 | C3037696 | 759 | ¥15.6733 | 扩展库 |
| ME6211C33M5G-N | C82942 | 261971 | ¥0.0541 | 扩展库 |
| SRV05-4.TCT | C13612 | 52964 | ¥0.1561 | 扩展库 |
| KH-TYPE-C-16P | C709357 | 260598 | ¥0.0738 | 扩展库 |
| PZ254V-12-4P | C492419 | 104858 | ¥0.0338 | 扩展库 |
| TS-1187B-C | C405945 | 9426 | ¥0.0353 | 扩展库 |
| 0603 10k | C25804 | 49.7M | ¥0.0017 | **基础库** |
| 0603 100nF | C14663 | 33.5M | ¥0.0051 | **基础库** |
| 0603 10µF | C19702 | 9.8M | ¥0.0111 | **基础库** |
| 0603 5.1k | C23186 | 15.1M | ¥0.0015 | **基础库** |

对比淘宝模块价（同样功能）：
- ESP32-C3 开发板 ¥9–15（自己做板载 ¥3.1）
- SHT40 模块 ¥8–12（自己做 ¥1.66）
- SGP40 模块 ¥25–35（自己做 ¥7.5）

**自己做省的是"模块溢价"，但会付出时间 + 一次打样试错。** 这是实话。

---

## 5. 被否掉的几个流行方案（附理由）

| 被否方案 | 否决理由 |
|---|---|
| DHT11/DHT22 | ±2℃/±5%RH，做"监测器"精度不够；采样 1Hz 太慢 |
| MQ-135 空气质量 | 模拟输出，需 24h 预热 + 手工标定曲线；宿舍没条件标定，读数没意义 |
| CCS811 | 单价 ¥23.4，停产流，需 48h burn-in，基线漂移严重 |
| BMP280/BME280 当温度源 | 气压传感器测温精度差（±1℃），且 BME280 ¥12.7 太贵 |
| ST7789 彩屏 | 1.3" 彩屏 ¥4–5 + 需要 SPI + 更多 IO；0.96" OLED ¥7 但只需 I²C 两根线，显示文字信息完全够 |
| 加 RTC（DS3231） | ¥3–7 + 电池座 + 走线；SNTP 免费且更准。断电后重连 3s 就恢复 |
| 加锂电池 + TP4056 | ¥0.2 + 电池 + 充电管理，宿舍长期插 USB 用不上。**但如果要做便携版，这是下一步** |

---

## 6. 关键坑（来自这些项目的 issue 和社区反馈）

1. **USB-C 6P vs 16P**：6P 只有电源没有 D+/D−，插上电脑不识别 → 无法烧录。必须 16P（C709357）。
2. **CC1/CC2 各要 5.1k 下拉**：漏了的话 Type-C 充电器不输出 5V，板子直接不通电。
3. **传感器离主控太近**：ESP32 待机约 45mA，全部变热，会把周围空气烤高 2–3℃。必须 ≥20mm 且独立进气。
4. **SGP40 需要 30s 预热 + 12h 基线学习**：刚开机读数是 0，别以为是坏的。
5. **巴法云主题后缀写错**：`envmon04` 或 `envmon0004` 都不会同步米家，必须正好三位 `004`。
6. **免费券要求 EDA 原生设计**：从 AD/KiCad 导入再改，券会变灰。
7. **SMT 经济型只焊一面**：所有元件必须放同一面（本方案全在顶层）。
