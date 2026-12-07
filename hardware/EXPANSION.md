# 燃气 / CO₂ 扩展板设计

> 主板（61×41mm）只做「温湿度 + VOC」。需要**可燃气体**或**真 CO₂** 时，
> 插一块 30×25mm 的扩展板到主板 J3。
>
> 这样做的理由：MiCS-5524 要 5V、STCC4 要额外 I²C 地址，
> 都塞进 61×41 会让主板变成"四不像"，而且基础版用户多付钱。

---

## 为什么燃气必须用 MiCS-5524，不能用 MQ-2/MQ-5/MQ-135

先说结论：**MQ 系列在嘉立创全部 0 库存**，而且技术上也不适合。

### 库存实测（2026-12，跑 `bom/make_bom_tiers.py --refresh` 可复核）

| 型号 | LCSC | 库存 | 单价 |
|---|---|---|---|
| MQ-2 | C99296 | **0** | ¥1.34 |
| MQ-5 | C99297 | **0** | ¥1.55 |
| MQ-135 | C9900192117 | **0** | — |
| MQ-7 | C242495 | **0** | ¥2.93 |
| TGS2600 | C9900008686 | **0** | — |
| TGS2611 | C9900048356 | **0** | — |
| **MiCS-5524** | **C3659348** | **1747** | **¥6.45** |

### 技术上的三个硬伤（不只是缺货）

1. **需要 24 小时老化（burn-in）**
   MQ 系列第一次通电要连续烧 24–48h 才能稳定。宿舍没法这么干。

2. **必须手工标定 R0**
   要在洁净空气里测出基准电阻 R0，再套公式算 ppm。
   没有标定气体、没有温湿度补偿曲线，读出来的数**没有物理意义**。

3. **加热丝功耗 800mW 以上**
   整机从 USB 取 5V/500mA，MQ 系列一颗就吃掉 150mA+，还要降压。

### MiCS-5524 为什么可以

| 项 | 值 | 来源 |
|---|---|---|
| 供电 Vsupply | **4.9 – 5.1 V** | 数据手册 rev8 p.3 |
| 加热电压 VH | 2.4 V（模块内部降压） | 同上 |
| 加热功率 PH | 76 mW | 同上 |
| 封装 | **SMD-10P 7×5mm** | 可过 SMT |
| ESPHome 支持 | **官方 `mics_5524` 组件** | 已确认 |
| 检测对象 | CO 1–1000 ppm、H₂、乙醇、可燃气体 | 数据手册 p.2 |

**76mW vs 800mW** —— 差 10 倍，这才是一个 USB 口带得动的量级。

---

## 扩展板 1：燃气板（MiCS-5524）

### 尺寸与接口

```
30.0 × 25.0 mm   双面 1.6mm   OSP
底面 2×4P 2.54 排针，插主板 J3
```

### 电路

```
        VBUS 5V ─────┬───────────────┬──────┐
                     │               │      │
                    ┌┴┐ C1           │    ┌─┴─┐
                    │ │ 10uF         │    │EN │  (低电平使能，接 Q1 漏极)
                    └┬┘              │    └─┬─┘
                     │               │      │
                    ┌┴┐ R1 10k       │   ┌──┴──┐
                    │ │              └───┤ VCC │
                    └┬┘                  │     │
                     │                   │MiCS │
        GND ─────────┴───────────────────┤ GND │
                                         │     │
                                         │ AO ├──┬──→ 分压 → GPIO0/ADC
                                         └─────┘  │
                                                  ├─ R2 20k ─┐
                                                  │          │
                                                 GND        R3 10k
                                                             │
                                                            GND

        Q1 (SI2302, N-MOS) 栅极 ← GPIO1 (高=开)
```

### 关键设计点

| 项 | 值 | 理由 |
|---|---|---|
| **分压比** | 20k / (10k+20k) = **2/3** | AO 输出最高接近 5V，ESP32-C3 ADC 上限 3.3V。2/3 分压后 5V→3.33V，刚好 |
| 分压总阻 | 30kΩ | MiCS 的 AO 驱动能力弱，分压电阻不能太小（会拉低读数），30k 是 Adafruit 参考设计值 |
| 使能 MOS | SI2302 (C181087) | Rds(on) 28mΩ @4.5V，压降可忽略；¥0.028 |
| 使能逻辑 | **低电平有效** | MiCS-5524 的 EN 脚是 active-low，所以用 N-MOS 拉低 |
| 预热 | 3 分钟 | ESPHome `calibration: delay: 3min` |
| 供电 | **必须 5V** | 3.3V 带不动加热丝，读数会偏低且漂移 |

### ESPHome 配置（已写进 `firmware/gas.yaml`）

```yaml
sensor:
  - platform: adc
    id: mics_ao
    pin: GPIO0
    attenuation: 12db
    update_interval: 5s

  - platform: mics_5524
    voltage: mics_ao
    voltage_multiplier: 1.5      # 1/(2/3) = 1.5，抵消分压
    calibration:
      delay: 3min                # 预热 3 分钟再取洁净空气基准
    carbon_monoxide:
      name: "CO"
    hydrogen:
      name: "H2"

switch:
  - platform: gpio
    id: mics_en
    pin: GPIO1
    name: "MiCS 加热"
    restore_mode: ALWAYS_ON
```

---

## 扩展板 2：水位（v2 新增，不打板）

### 为什么不做板子

水位检测只需要**两根电极 + 一个 GPIO**，主板已经焊了 J4 水位座：

```
主板 J4（2P 2.54）
  Pin1 → GND
  Pin2 → GPIO0（内部上拉）
```

电极：两根不锈钢丝或镀金排针，间距 5–10mm。
- 平时：GPIO0 被内部上拉到 3.3V（高电平）
- 水接触：两极导通，GPIO0 被拉到 GND（低电平）→ 触发

**成本 ¥3（两根导线）**，比单独打一块 ¥50 工程费的连接器板便宜得多。

### 为什么不能用触摸方案

原想复用 [esphome-safer-laundry](https://github.com/daneabernathy/esphome-safer-laundry)（ESP32 触摸感应 + 裸线）。
查 ESPHome 源码 `esphome/components/esp32_touch/__init__.py`：

```python
VARIANT_ESP32, VARIANT_ESP32P4, VARIANT_ESP32S2, VARIANT_ESP32S3
# 没有 VARIANT_ESP32C3
```

**ESP32-C3 没有触摸引脚**，这是硬件限制。所以改用最原始的导通检测。

### ESPHome 配置（已写进 `firmware/water.yaml`）

```yaml
binary_sensor:
  - platform: gpio
    id: water_leak
    pin:
      number: GPIO0
      mode:
        input: true
        pullup: true        # 关键：内部上拉
      inverted: true        # 水接触 → 导通拉低 → true
    name: "漏水"
    device_class: moisture
    filters:
      - delayed_on: 300ms   # 防抖，避免水滴飞溅误报
      - delayed_off: 2s     # 报警状态保持，避免接触不良反复跳变
    on_press:
      - mqtt.publish:
          topic: "envleak016/up"    # 016 = 漏水传感器，米家认
          payload: '{"on":true,"leak":true,"err":"none"}'
          retain: true              # 保留消息，米家打开就能看到上次报警
```

### 局限

| 问题 | 应对 |
|---|---|
| 电极会氧化（电解） | 用镀金排针或不锈钢丝；定期清洁 |
| 只能测"有没有水"，不能测水位高度 | 需要连续水位得用浮球或超声波 |
| 水要流到电极位置才报警 | 放在最可能漏水的地方（洗衣机后、水槽下） |

---

## 主板需要的改动

| 位号 | 改动 | 说明 |
|---|---|---|
| J3 | **新增** 2×4P 2.54 排针 | 燃气扩展口 |
| J4 | **新增** 2P 2.54 排针 | 水位电极座 |
| GPIO0 | 从"按键"改为 **ADC/水位输入** | 燃气版 ADC，水位版 GPIO |
| GPIO1 | 从"按键"改为 **MOS 栅极** | 燃气版 |
| SW2 | 改接到 **GPIO3** | 配网按键（燃气/水位版） |

### J3 引脚定义（燃气）

```
     ┌───────────────────┐
  1  │ VBUS 5V   3V3 │  2
  3  │ GND       GND │  4
  5  │ GPIO0/ADC  GPIO1│  6
  7  │ GPIO4/SDA GPIO5/SCL│ 8
     └───────────────────┘
```

燃气板用 Pin1（VBUS）、Pin5（ADC）、Pin6（MOS）。
**防呆**：燃气板把 Pin7 孔堵住，物理上插不进 CO₂ 板的位置。

---

## 成本对比

| 档位 | 5 片 PCBA | 单套 | 说明 |
|---|---|---|---|
| base 基础板 | ¥156.11 | ¥31.22 | 必要功能全含 |
| gas 燃气扩展 | ¥102.10 | ¥20.42 | 可选 |
| water 水位 | **¥0** | **¥0** | 不打板，¥3 导线 |

数字每次跑 `python bom/make_bom.py --refresh` 会重新抓实时价。

---

## 装配注意

1. 扩展板必须在主板上电前插好，热插拔会打火
2. MiCS-5524 首次使用要**连续通电 24h** 才稳定（3 分钟只是取基线）
3. **不要用手直接摸 MiCS 的感应层**，油脂会毒化敏感材料
4. 燃气板要远离酒精、香水、洗甲水 —— 这些会让读数瞬间爆表
5. 水位电极不要用铜线（会电解），用不锈钢或镀金

---

## 真 CO₂ 怎么办

v2 把 CO₂ 移出了必要功能（成本翻倍，且 SGP40 的 VOC Index 已能反映"闷不闷"）。

如果确实需要真 CO₂ ppm 数字，最省的方式是**单独买一个成品 CO₂ 检测仪**
（米家生态有 ¥199 的），比在 ESP32 上加 STCC4 扩展板更划算。

真要做的话，参考 `docs/COST.md` 里 STCC4 的价格（¥11.33，库存 2553），
ESPHome 有官方 `stcc4` 组件，但需要重新画板。
