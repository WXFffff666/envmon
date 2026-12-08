# 组装 · 烧录 · 配网

> 目标：从 5 片 PCBA 到两台能用的监测器。全程 40 分钟。

---

## 0. 到货核对

| 应到 | 数量 | 检查 |
|---|---|---|
| PCBA（已贴片） | 5 | 板面无明显偏移/立碑/连锡 |
| OLED 0.96" 模块 | 1–2 | 4 Pin，I²C，正面有保护膜 |
| USB-C 线 | 1 | **必须是数据线**，纯充电线烧不了 |
| 电源适配器 | 1 | 5V/1A 以上 |
| 外壳（打印件） | 2 套 | 见 enclosure/out |
| M2×5 自攻 | 8 | 4 颗/台 |

---

## 1. 上电前必做（5 分钟）

### 1.1 万用表测短路
```
红笔接 3V3 测试点，黑笔接 GND
读数应 > 1kΩ（正常 5–20kΩ）
若 < 100Ω → 有短路，别上电，先查 U4/U1
```

### 1.2 目视重点
- U1 四边引脚有无桥连（尤其靠天线那一侧）
- J1 USB-C 的 16 个引脚，中间 4 个是 D+/D−，最容易连锡
- U2/U3 的 DFN 焊盘有无偏移（偏移 0.2mm 以上 I²C 就会失败）
- D1/D2 极性（0603 LED 有丝印标记的一端是阴极）

---

## 2. 首次上电（2 分钟）

1. 插 USB-C，**看 D2 绿灯**。
   - 亮 → LDO 正常，继续
   - 不亮 → 查 J1 焊接、CC1/CC2 的 5.1k、U4 输入输出
2. A 版看屏：先确认已手焊 `J2`（1×4P 直插排母，`1=GND 2=3V3 3=SCL 4=SDA`），OLED 模块正放插入（GND 对准左起第 1 脚方焊盘），上电应显示 `EnvMon`。
   - 不亮 → 查 J2 排母是否焊好、OLED 模块脚序是否为 `GND-VCC-SCL-SDA`（极少数老模块 VCC/GND 反序需核对模块丝印）
3. 电脑设备管理器应出现 `USB 串行设备 (COMx)`。
   - 没有 → 可能是纯充电线，或 J1 用了 6P 座（无数据脚）

---

## 3. 烧录固件（ESPHome）

### 3.1 环境准备（一次性，全在 D 盘）

```powershell
setx ESPHOME_ESP_IDF_PREFIX "D:\esphome\idf"
setx ESPHOME_DATA_DIR "D:\esphome\data"
# 关掉终端重开

python -m pip install --target D:\esphome\pylib esphome
$env:PYTHONPATH = "D:\esphome\pylib"
```

> 为什么必须设 `ESPHOME_ESP_IDF_PREFIX`：ESPHome 默认把 3GB 工具链下到
> `C:\Users\<你>\AppData\Local\esphome`。不设这行，C 盘直接掉 3GB。

### 3.2 填 secrets

```powershell
cd iot-env-monitor\firmware
copy secrets.yaml.example secrets.yaml
notepad secrets.yaml
```

要填三项：
- `wifi_ssid` / `wifi_password`：**必须 2.4GHz**，ESP32-C3 不支持 5G
- `api_key`：随便一串 32 字节 base64，生成方法：
  ```powershell
  [Convert]::ToBase64String((1..32 | %{Get-Random -Max 256}))
  ```
- `bemfa_uid`：巴法云控制台首页的私钥

### 3.3 校验（不编译，秒出结果）

```powershell
python -m esphome config display.yaml
```

这一步会检查引脚冲突、实体重名、组件参数。**先过这关再编译**，省时间。

### 3.4 编译 + 烧录

```powershell
# 带屏版
python -m esphome run display.yaml

# 无屏版
python -m esphome run headless.yaml
```

首次编译要下载 ESP-IDF 5.5.6（约 3GB，20–40 分钟校园网）。
之后增量编译 30 秒。

编译成功的样子（实测输出）：
```
RAM:   [===       ]  33.5% (used 107484 bytes from 321296 bytes)
Flash: [======    ]  59.7% (used 1095100 bytes from 1835008 bytes)
INFO Successfully compiled program.
```

### 3.5 看日志

```powershell
python -m esphome logs display.yaml
```

正常启动应该看到：
```
[C][sht4x:...]: Temperature: 26.5°C
[C][sht4x:...]: Humidity: 58.2%
[C][sgp4x:...]: VOC Index: 100
```

若看到 `[E][i2c:...]: bus error`，是传感器没焊好或 SDA/SCL 接反。

### 3.6 浏览器烧录（连 Python 都不想装）

1. Chrome 打开 <https://web.esphome.io>
2. Connect → 选 COM 口 → 上传 `firmware.factory.bin`

产物位置：`D:\esphome\data\build\envmon-d\build\firmware.factory.bin`

### 3.7 无本地环境时的替代

用 ESPHome Dashboard（Docker 版），或直接让手机连设备热点配网 —— 出厂固件已
预置了空 WiFi 配置，上电会自动开 `EnvMon-Setup` 热点。
---

## 4. 配网（3 分钟）

1. 手机连 `EnvMon-Setup`（密码 `envmon123`）
2. 浏览器开 `http://192.168.4.1`（ESPHome captive portal 会自动跳出）
3. 填：
   - WiFi 名称 / 密码（**必须是 2.4GHz**，ESP32-C3 不支持 5G）
   - 巴法云 UID
4. 保存 → 设备自动重启 → 连上路由器

成功标志：
- A 版：屏上时间开始跳秒
- B 版：蓝灯从快闪变常亮
- 串口打印 `[wifi] <SSID> ip=192.168.x.x` 和 `[mqtt] connected`

---

## 5. 接米家（5 分钟）

1. <https://cloud.bemfa.com> 注册（如果还没有）
2. 控制台 → 新建主题 `envmon004`
   - 后缀 `004` 必须是三位数字（巴法云直连米家官方支持的温湿度传感器品类），**改了就不同步米家**
3. 再建 `envvoc`（普通 MQTT 主题），可在巴法云网页/App 看 VOC 折线图，或用 `tools/monitor.py` / Home Assistant 订阅（注：巴法云直连米家只同步 `004` 的温湿度，VOC / CO₂ / 漏水不会出现在米家 App 里）
4. 米家 App → 我的 → 其他平台设备 → 添加 → 巴法 → 输入巴法账号
5. 设备自动出现，可以问小爱："传感器温度多少"

---

## 6. 装外壳（15 分钟）

```
1. PCB 四角对准底壳 4 个螺柱落下
2. M2x5 自攻 4 颗从【壳内板面】往下拧进螺柱（正反两面均无外露螺丝孔；拧到刚贴住板面即可，别用力，塑料会滑丝）
3. A 版：将 OLED 模块正放插入板顶 J2（1=GND 2=3V3 3=SCL 4=SDA，内腔已留足 20.2mm 净高，免剪脚直插），对准顶盖上半部的 26x19 窗口
4. 顶盖四边子母卡扣对准底壳顶部卡槽，垂直压下咔哒锁紧（顶盖右下方带 2 个 Ø2.6mm 顶按垂直导筒，正对板上 SW1/SW2）
5. 背面压入 4 颗 Ø6×2 磁铁上墙，或掰开 4 颗连体脚垫贴底桌面平放
```

### 装配示意（俯视，A 版，61×55mm）

```
        ┌─────────────────────────────┐
        │      [J2: GND 3V3 SCL SDA]  │  ← J2 在顶部 (30.5, 51.0)
        │      ┌───────────────┐      │
        │      │  0.96" OLED   │ · ·  │  ← 26x19 显示窗(偏上)  · = 传感器进气孔
        │      └───────────────┘ · ·  │
        │                    [U2][U3] │  ← SHT40 / SGP40 在右侧远角 + 本地去耦
        │ [U1 ESP32-C3]          (o)  │  ← U1 天线朝左板边净空区；(o)=SW2 针孔
        │ (天线朝左)             (o)  │  ← (o)=SW1 针孔
        │  [J1 USB-C] [U5][U4]   [J3] │
        └─────────────────────────────┘
              ↑ USB-C（左下底边）
```

### 关键细节
- **传感器不能被挡住**：SHT40/SGP40 在右侧，正对顶盖 10 个进气孔。装的时候别把线束压在上面。
- **别用胶带封死底壳狭缝**：后侧 2 条 16×2.4 是进气对流用的，封了温度会虚高 2–3℃。
- **天线朝左外侧**：U1 逆时针旋转 90° 后 PCB 天线朝左板边（`-X`），板上有 `5.8mm` 禁铺铜净空区，外壳左侧切勿贴金属片。
- **按键复位说明**：基础版/CO₂ 版长按 `SW2`（`GPIO1`）5s 清配网；水位版同样长按 `SW2`（`GPIO1`）5s 清配网；燃气版因 `GPIO0/GPIO1` 均被传感器占用，通过 Web 页面（`http://<设备IP>`）或 Home Assistant 里的 `Factory Reset` 软按钮清配网。

---

## 7. 校准与验证（10 分钟）

### 7.1 温度对比
放到桌上静置 30 分钟（等热平衡），和一个可信温度计对比：
- 差值 < 1℃ → 合格
- 差值 2–3℃ 且偏高 → 传感器被主控烤了，检查进气孔是否遮挡
- 差值 > 3℃ → 传感器焊接问题或外壳密闭

### 7.2 湿度验证
对着设备呼一口气（别真吹，用手掌靠近即可）：
- 湿度应在 10s 内明显上升 → SHT40 工作正常
- 毫无反应 → 传感器被外壳挡住，或 I²C 只读到缓存

### 7.3 VOC 验证
1. 开机预热 30s（屏上显示 `warming up`）
2. 酒精棉片放在进气孔附近 10cm
3. VOC Index 应在 30s 内从 ~100 冲到 200+
4. 移开后 2–3 分钟回落

若一直卡在 0 或不动 → SGP40 没焊好，或 I²C 地址冲突。

### 7.4 云端验证
- 巴法云控制台 → `envmon004` 应每 60s 有新数据
- 米家 App → 设备应显示温湿度
- 小爱："传感器温度多少" 应有回应

---

## 8. 常见故障定位表

| 症状 | 最可能原因 | 定位方法 |
|---|---|---|
| 绿灯不亮 | CC1/CC2 未接 5.1k | 万用表测 J1 CC 脚对地，应 5.1k |
| 灯亮但无串口 | USB-C 是 6P 座 / 充电线 | 换数据线试；查 J1 型号 C709357（KH-TYPE-C-16P，16P） |
| 屏全黑 | OLED 方向反 / 地址非 0x3C | 日志看 `[C][ssd1306_i2c]` 初始化 |
| 屏亮但花屏 | I²C 上拉缺失 / 线太长 | 查 R3/R4 是否 4.7k |
| 温度恒定不变 | SHT40 通信失败 | 日志 `[E][sht4x]` 报错 |
| VOC 永远 0 | 预热未完成 / 基线学习中 | 等 30s 冷启动 + 12h 基线学习，属正常 |
| WiFi 连不上 | 5GHz 网络 / 密码错 | 换 2.4G；长按 KEY_WIFI 5s 重置 |
| MQTT 连不上 | 学校网络封 9501 | 手机热点验证；或改 9503 |
| 时间不跳 | NTP 被封 | 换 `ntp.aliyun.com`；或忽略（不影响测温） |
| 米家搜不到 | 主题后缀不是 004 | 改主题名，重启设备 |

---

## 9. 长期使用建议

| 项 | 建议 |
|---|---|
| 供电 | 长期插 USB，固件已做看门狗，断电自动重连 |
| 位置 | 离人 1–2m、离墙 >10cm、避开空调出风口与阳光直射 |
| 清洁 | 每 3 个月用气吹清理进气孔积灰（灰会堵住 SGP40） |
| 传感器寿命 | SGP40 约 5 年；SHT40 约 10 年 |
| 重校准 | SGP40 有自动基线校准，连续通电 12h 后趋于稳定；搬房间后需重新适应 12h |
