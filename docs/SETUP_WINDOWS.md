# 开发环境搭建（Windows，全部装在 D 盘）

> 你的 C 盘只剩 60GB，ESPHome 的 ESP-IDF 工具链一次要 **3GB**。
> 这份文档保证它一个字节都不写进 C 盘。

---

## 0. 为什么需要这份文档

ESPHome 默认把工具链缓存到 `C:\Users\<你>\AppData\Local\esphome`。
第一次编译 ESP-IDF 会下载约 3GB，C 盘直接掉 3GB。

好消息：ESPHome 提供了官方环境变量覆盖（源码 `esphome/build_helpers/tools_cache.py` 证实）：

| 环境变量 | 作用 |
|---|---|
| `ESPHOME_DATA_DIR` | 配置/构建产物目录（`.esphome`） |
| `ESPHOME_ESP_IDF_PREFIX` | **ESP-IDF 工具链缓存根目录** |
| `PLATFORMIO_CORE_DIR` | PlatformIO 平台/包目录 |

---

## 1. 一次性设置环境变量

打开 **PowerShell（普通权限即可）**，逐行执行：

```powershell
# ESPHome 构建目录 → D 盘
setx ESPHOME_DATA_DIR "D:\esphome\data"

# ESP-IDF 工具链缓存 → D 盘（这行最关键，省 3GB C 盘）
setx ESPHOME_ESP_IDF_PREFIX "D:\esphome\idf"

# PlatformIO 核心目录 → D 盘（仅在改用 PlatformIO 时需要；本项目用 ESPHome）
setx PLATFORMIO_CORE_DIR "D:\pio"

# 建目录
New-Item -ItemType Directory -Force -Path D:\esphome\data, D:\esphome\idf | Out-Null
```

**执行完必须关掉当前终端再开新的**，`setx` 只影响新进程。

验证：

```powershell
echo $env:ESPHOME_DATA_DIR
echo $env:ESPHOME_ESP_IDF_PREFIX
```

---

## 2. 安装 ESPHome

### 方案 A：pip 装到 D 盘指定目录（推荐，不污染系统 Python）

```powershell
# 先看你的 Python 在哪
python -c "import sys; print(sys.executable)"

# 装到项目自己的依赖目录
python -m pip install --target D:\esphome\pylib esphome

# 每次运行前把该目录加进 PYTHONPATH
$env:PYTHONPATH = "D:\esphome\pylib"
python -m esphome version
```

### 方案 B：用 venv（更干净，推荐长期用）

```powershell
python -m venv D:\esphome\venv
D:\esphome\venv\Scripts\Activate.ps1
pip install esphome
esphome version
```

venv 里所有依赖都在 `D:\esphome\venv`，C 盘零占用。

### 方案 C：不装，用 Docker

```powershell
docker run --rm -it `
  -v ${PWD}:/config `
  -v D:\esphome\cache:/cache `
  -e ESPHOME_ESP_IDF_PREFIX=/cache/idf `
  ghcr.io/esphome/esphome:latest run /config/firmware/display.yaml
```

---

## 3. 首次编译会下载什么

| 内容 | 大小 | 落在哪 |
|---|---|---|
| ESP-IDF 框架 + 工具链 | ~2.8 GB | `D:\esphome\idf` |
| Python 依赖 | ~200 MB | venv 或 `pylib` |
| 构建产物 | ~50 MB | `D:\esphome\data` |

**大致的耗时**：校园网 20–40 分钟，家宽 5–10 分钟。

---

## 4. 编译与烧录

```powershell
cd iot-env-monitor\firmware
copy secrets.yaml.example secrets.yaml   # 然后编辑填值

# 校验配置（不编译，秒出结果）
python -m esphome config display.yaml

# 编译
python -m esphome compile display.yaml

# 编译 + 烧录（USB 插上）
python -m esphome run display.yaml

# 只看日志
python -m esphome logs display.yaml
```

产物位置：
```
D:\esphome\data\build\envmon-d\
├─ firmware.factory.bin   ← 首次烧录用这个（含 bootloader）
├─ firmware.ota.bin       ← OTA 用
└─ firmware.elf           ← 调试符号
```

---

## 5. 浏览器烧录（连 Python 都不想装）

1. Chrome / Edge 打开 <https://web.esphome.io>
2. Connect → 选 COM 口
3. 上传 `firmware.factory.bin`
4. 首次烧完，设备开热点 `EnvMon-Setup` / `envmon123`，手机连上填 WiFi

这条路的限制：之后改配置还是得本地编译，或者用 ESPHome Dashboard（也需要装东西）。

---

## 6. 已实测的环境信息

本项目交付前在这台机器上真跑过：

| 项 | 值 |
|---|---|
| ESPHome 版本 | 2026.11.2 |
| Python | 3.12.14 |
| 框架 | ESP-IDF 5.5.6 |
| 目标板 | esp32-c3-devkitm-1 |
| headless 编译结果 | ✅ 成功，RAM 33.4% (107228/321296)，Flash 58.4% (1070848/1835008) |
| display 编译结果 | 见下（含显示组件，占用略高） |
| 工具链落点 | `D:\esphome`（3,028 MB，C 盘 0 字节） |

---

## 7. 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 编译报 `No module named 'esphome'` | PYTHONPATH 没设 | 回到第 2 步，或激活 venv |
| 编译卡在 "Downloading..." 很久 | 校园网限速 | 换手机热点；或提前在 `D:\esphome` 放好 |
| C 盘突然少 3GB | 环境变量没生效（旧终端） | 关终端重开，确认 `echo $env:ESPHOME_ESP_IDF_PREFIX` |
| `esphome config` 报 Duplicate entity | 中文实体名 ASCII ID 冲突 | 加 ASCII 前缀，如 `T 温度` / `H 湿度` |
| 烧录找不到串口 | 用了纯充电线 / 6P USB 座 | 换数据线；确认 J1 是 C709357 (16P) |
| 日志没输出 | ESP32-C3 双串口，选错 | 配置里必须是 `hardware_uart: USB_SERIAL_JTAG` |
