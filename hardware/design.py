# -*- coding: utf-8 -*-
"""
EnvMon 硬件设计单一权威源（Single Source of Truth）。

为什么要有这个文件
------------------
原来引脚定义散在 `make_schematic.py` 的 COMPONENTS / PASSIVES / mcu_map 三处，
而且 U1 的焊盘号是**凭印象编的**：写成 pin2=3V3、pin11=EN、pin3=GPIO0……
拿立创库里的真实符号（`lib_Symbol.getGeometry`）一对，全错：

    真实 ESP32-C3-MINI-1-N4 焊盘表
      1,2 GND      3 3V3     8 EN
      12 IO0      13 IO1    18 IO4     19 IO5
      20 IO6      21 IO7    26 IO18    27 IO19
      30 RXD0     31 TXD0   36..53 GND
      4,7,9,10,15,17,24,25,28,29,32..35 NC
      5 IO2  6 IO3  16 IO10  22 IO8  23 IO9

同批查出来的另外三处错：
  · SGP40 的 SDA/SCL/VDD 焊盘号也是编的（真实 1=VDD 2=VSS 3=SDA 5=VDDH 6=SCL 7=GND）；
  · LED 的 A/K 反了（真实符号 pin1=K、pin2=A），而且 R5 被网络表短路成悬空；
  · SRV05-4 把 VBUS 接到 pin1（那是 I/O 脚）、VCC 脚(pin5)悬空 —— 真实定义是
    1/3/4/6 = I/O，2 = GND，5 = VCC。接错等于把 5V 灌进数据脚。

所以这里按**库里的真实符号**重写一遍，并把「哪个脚接哪个网络」写死成显式表：
一个脚只能出现在一个网络里，没写的脚一律 No-Connect，由 `validate()` 强制。

坐标与单位
----------
原理图坐标单位是 10 mil（`easyeda-format.md` 明写，JS API 亦是），
本节只描述连接关系，不含坐标；布局在 `tools/lceda/plan_sch.py` 里算。
"""

from __future__ import annotations

# --------------------------------------------------------------- 器件（真实焊盘表）
# ref: (型号, 立创编号, 封装, {焊盘号: 焊盘名})
# 焊盘名与焊盘号全部来自立创系统库符号，不要手改去"对齐"记忆里的数据手册。
DEVICES: dict[str, tuple[str, str, str, dict[str, str]]] = {
    "U1": ("ESP32-C3-MINI-1-N4", "C2838502", "SMD 16.6x13.2", {
        "1": "GND", "2": "GND", "3": "3V3", "4": "NC", "5": "IO2", "6": "IO3",
        "7": "NC", "8": "EN", "9": "NC", "10": "NC", "11": "GND",
        "12": "IO0", "13": "IO1", "14": "GND", "15": "NC", "16": "IO10",
        "17": "NC", "18": "IO4", "19": "IO5", "20": "IO6", "21": "IO7",
        "22": "IO8", "23": "IO9", "24": "NC", "25": "NC", "26": "IO18",
        "27": "IO19", "28": "NC", "29": "NC", "30": "RXD0", "31": "TXD0",
        "32": "NC", "33": "NC", "34": "NC", "35": "NC",
        **{str(p): "GND" for p in range(36, 54)},
    }),
    "U2": ("SHT40-AD1B-R2", "C2909890", "DFN-4 1.5x1.5", {
        "1": "SDA", "2": "SCL", "3": "VDD", "4": "VSS", "5": "EP",
    }),
    "U3": ("SGP40-D-R4", "C2874215", "DFN-6 2.4x2.4", {
        "1": "VDD", "2": "VSS", "3": "SDA", "4": "n/a", "5": "VDDH", "6": "SCL",
        "7": "GND",
    }),
    "U4": ("ME6211C33M5G-N", "C82942", "SOT-23-5", {
        "1": "VIN", "2": "VSS", "3": "CE", "4": "NC", "5": "VOUT",
    }),
    "U5": ("SRV05-4.TCT", "C13612", "SOT-23-6", {
        "1": "I/O1", "2": "GND", "3": "I/O2", "4": "I/O3", "5": "VCC", "6": "I/O4",
    }),
    "J1": ("KH-TYPE-C-16P", "C709357", "USB-C SMD", {
        "A1": "GND", "A4": "VBUS", "A5": "CC1", "A6": "DP1", "A7": "DN1",
        "A8": "SBU1", "A9": "VBUS", "A12": "GND",
        "B1": "GND", "B4": "VBUS", "B5": "CC2", "B6": "DP2", "B7": "DN2",
        "B8": "SBU2", "B9": "VBUS", "B12": "GND",
        "1": "EP", "2": "EP", "3": "EP", "4": "EP",
    }),
    # ⚠️ J2 必须是**排母**（female socket），不能是排针。
    # 0.96" OLED 模块自带的是排针，板上用排针就插不上。
    # 2026-12-09 实测 EDA 工程里用的是 BOOMELE 2.54-1*4P 排母（C2718488），
    # 引脚顺序是 1=GND 2=3V3 3=SCL 4=SDA（与旧排针 C492419 的 1=3V3 2=SCL 3=SDA 4=GND 不同）。
    "J2": ("2.54-1*4P", "C2718488", "HDR 1x4 P2.54 排母", {
        "1": "1", "2": "2", "3": "3", "4": "4",
    }),
    "J3": ("2.54-2*4", "C2977588", "HDR 2x4 P2.54", {
        **{str(p): str(p) for p in range(1, 9)},
    }),
    "J4": ("PZ254V-11-02P", "C492401", "HDR 1x2 P2.54", {"1": "1", "2": "2"}),
    "SW1": ("TS-1187B-C", "C405945", "SW SMD 4.8x4.8", {
        "1": "1", "2": "2", "3": "3", "4": "4",
    }),
    "SW2": ("TS-1187B-C", "C405945", "SW SMD 4.8x4.8", {
        "1": "1", "2": "2", "3": "3", "4": "4",
    }),
    # ⚠️ TS-1187B-C 的四个脚不是"1/3 一组、2/4 一组"，而是 **1—2 同极、3—4 同极**。
    # 依据（三处互相印证）：
    #   1) 立创官方符号图 https://lceda.cn/components_pngs/C405945_sch.png
    #      —— 1 和 2 画在同一条导体上，3 和 4 画在另一条上，中间是 SPST 触点；
    #   2) 立创官方焊盘图 C405945_pcb.png + 本板实测焊盘坐标：
    #      SW1 的 1/2 都在 y=387.8（同一排），3/4 都在 y=242.1（另一排）；
    #   3) 商城参数"电路结构：单刀单掷"，数据手册 PDF（research/TS-1187B-C.pdf）。
    # 所以同极两脚必须接同一个网络。曾按"1/3 一组"接线 → GPIO0 经内部导体 1→2
    # 永久短到 GND，配合 INPUT_PULLUP+inverted+长按5s → 每次开机 5 秒后自动清 WiFi。
    # ⚠️ 上板前仍建议用万用表实测"不按时哪两脚常通"复核一次（10 秒的事）。
    # 发光二极管：库符号 pin1 = K（阴极），pin2 = A（阳极）—— 与"1=A"的直觉相反
    "D1": ("KT-0603B", "C2288", "LED 0603 蓝", {"1": "K", "2": "A"}),
    "D2": ("KT-0603G", "C12624", "LED 0603 绿", {"1": "K", "2": "A"}),
    # 0603 无源：库符号 pin1 在左、pin2 在右，均为无极性
    "R1": ("0603WAF220JT5E", "C23345", "0603 22R", {"1": "1", "2": "2"}),
    "R2": ("0603WAF220JT5E", "C23345", "0603 22R", {"1": "1", "2": "2"}),
    "R3": ("0603WAF4701T5E", "C23162", "0603 4.7k", {"1": "1", "2": "2"}),
    "R4": ("0603WAF4701T5E", "C23162", "0603 4.7k", {"1": "1", "2": "2"}),
    "R5": ("0603WAF1001T5E", "C21190", "0603 1k", {"1": "1", "2": "2"}),
    "R6": ("0603WAF1001T5E", "C21190", "0603 1k", {"1": "1", "2": "2"}),
    "R7": ("0603WAF5101T5E", "C23186", "0603 5.1k", {"1": "1", "2": "2"}),
    "R8": ("0603WAF5101T5E", "C23186", "0603 5.1k", {"1": "1", "2": "2"}),
    "R9": ("0603WAF1002T5E", "C25804", "0603 10k", {"1": "1", "2": "2"}),
    "C1": ("CC0603KRX7R9BB104", "C14663", "0603 100nF", {"1": "1", "2": "2"}),
    "C2": ("CL10A105KB8NNNC", "C15849", "0603 1uF", {"1": "1", "2": "2"}),
    "C3": ("CL10A106KP8NNNC", "C19702", "0603 10uF", {"1": "1", "2": "2"}),
    "C4": ("CC0603KRX7R9BB104", "C14663", "0603 100nF", {"1": "1", "2": "2"}),
    "C5": ("CC0603KRX7R9BB104", "C14663", "0603 100nF", {"1": "1", "2": "2"}),
    "C6": ("CL10A105KB8NNNC", "C15849", "0603 1uF", {"1": "1", "2": "2"}),
    "C7": ("CC0603KRX7R9BB104", "C14663", "0603 100nF", {"1": "1", "2": "2"}),
    "C8": ("CL10A106KP8NNNC", "C19702", "0603 10uF", {"1": "1", "2": "2"}),
}

# 位号前缀 → 默认顺序（BOM 排序用）
PREFIX_ORDER = ["U", "J", "SW", "D", "R", "C"]

# --------------------------------------------------------------- 网络表（唯一权威）
# net: [ref.pin, ...]
# 规则：一个焊盘只能出现在一个网络里；没出现的焊盘 = No-Connect（不用显式列出）。
NETS: dict[str, list[str]] = {
    # ---- 电源
    "VBUS": [
        "J1.A4", "J1.A9", "J1.B4", "J1.B9",
        "U5.5",                        # SRV05-4 的 VCC 脚（不是 I/O 脚）
        "U4.1", "U4.3",                # LDO VIN + CE 一起上电
        "C1.1", "C2.1",
        "J3.1",
    ],
    "3V3": [
        "U4.5",
        "C3.1", "C5.1", "C6.1", "C7.1", "C8.1",
        "U1.3",
        "U2.3",                        # SHT40 VDD
        "U3.1", "U3.5",                # SGP40 VDD + VDDH 都要供电
        "J2.2", "J3.2",
        "R3.1", "R4.1", "R9.1",
    ],
    "GND": [
        "J1.A1", "J1.A12", "J1.B1", "J1.B12", "J1.1", "J1.2", "J1.3", "J1.4",
        "U5.2", "U4.2",
        "C1.2", "C2.2", "C3.2", "C4.2", "C5.2", "C6.2", "C7.2", "C8.2",
        "U1.1", "U1.2", "U1.11", "U1.14",
        *[f"U1.{p}" for p in range(36, 54)],
        "U2.4", "U2.5",                # VSS + 散热焊盘
        "U3.2", "U3.7",                # VSS + 独立 GND 脚
        "D1.1", "D2.1",                # LED 阴极（pin1 = K）
        # 按键：同极两脚并联（1-2 一极、3-4 一极），见 DEVICES 里 SW1 的注释。
        # 极 A（1+2）接 GPIO，极 B（3+4）接 GND —— 平时断开，按下导通到 GND。
        "SW1.3", "SW1.4", "SW2.3", "SW2.4",
        "R7.2", "R8.2",
        "J2.1", "J3.3", "J3.4", "J4.1",
    ],
    # ---- 复位
    "EN": ["U1.8", "R9.2", "C4.1"],
    # ---- I2C
    "I2C_SDA": ["U1.18", "U2.1", "U3.3", "J2.4", "J3.7", "R3.2"],
    "I2C_SCL": ["U1.19", "U2.2", "U3.6", "J2.3", "J3.8", "R4.2"],
    # ---- 按键 / 扩展
    # SW1 → GPIO0（翻页键），SW2 → GPIO1（配网键）。
    #
    # 2026-12-09 实测 EDA 工程：SW1 接 GPIO0，不是 GPIO3。
    # 之前有一版把它改到 GPIO3 是为了让燃气/水位版的配网键有实体按键，
    # 但用户保留了 SW1→GPIO0 的原设计 —— 所以那两个版本的 button_pin: GPIO3
    # 在板上仍然没有对应的键（见 DEFECTS.md 1.3）。
    "GPIO0": ["U1.12", "SW1.1", "SW1.2", "J3.5", "J4.2"],
    "GPIO1": ["U1.13", "SW2.1", "SW2.2", "J3.6"],
    "GPIO3": ["U1.6"],                 # 预留，板上没有接任何按键
    # ---- LED（GPIO → 限流电阻 → 阳极 pin2 → 阴极 pin1 → GND）
    "LED_STATUS": ["U1.20", "R5.1"],
    "LED_PWR":    ["U1.21", "R6.1"],
    "D1_A":       ["R5.2", "D1.2"],
    "D2_A":       ["R6.2", "D2.2"],
    # ---- USB（器件侧 / 连接器侧分开，中间串 22R）
    "USB_DM":   ["U1.26", "R1.1"],
    "USB_DM_C": ["R1.2", "J1.A7", "J1.B7", "U5.1"],
    "USB_DP":   ["U1.27", "R2.1"],
    "USB_DP_C": ["R2.2", "J1.A6", "J1.B6", "U5.3"],
    # ---- USB-C CC 下拉（16P 全脚位）
    "CC1": ["J1.A5", "R7.1"],
    "CC2": ["J1.B5", "R8.1"],
    # ---- UART 调试
    "UART_RX": ["U1.30"],
    "UART_TX": ["U1.31"],
}

# 有意只挂一个点的网络：这些是留给后续版本 / 测试点的，不是漏写。
# 留成具名网络而不是 NC，是为了 PCB 上能留焊盘、飞线或改板时直接用。
RESERVED_SINGLE = {
    "GPIO3": "预留 IO，板上只有 U1.6 一个点，没有接任何按键",
    "UART_RX": "RXD0 调试点，本期不焊排针",
    "UART_TX": "TXD0 调试点，本期不焊排针",
}

# 有意留空的焊盘（不必列全，validate() 会把没接的脚都当 NC，这里只标注"特殊说明"）
NC_NOTES = {
    "U1.4": "NC", "U1.5": "IO2 strapping，不接", "U1.7": "NC",
    "U1.9": "NC", "U1.10": "NC", "U1.15": "NC", "U1.16": "IO10 预留",
    "U1.17": "NC", "U1.22": "IO8 预留", "U1.23": "IO9 预留",
    "U1.24": "NC", "U1.25": "NC", "U1.28": "NC", "U1.29": "NC",
    "U1.32": "NC", "U1.33": "NC", "U1.34": "NC", "U1.35": "NC",
    "U3.4": "n/a",
    "U4.4": "NC",
    "U5.4": "I/O3 未用", "U5.6": "I/O4 未用",
    "J1.A8": "SBU1 未用", "J1.B8": "SBU2 未用",
}

# 线宽要求（PCB 走线用，单位 mm）
TRACE_WIDTH = {
    "VBUS": "0.6（峰值 300mA）",
    "3V3": "0.5",
    "GND": "铺铜 + 多打过孔",
    "USB_DP": "0.2 差分", "USB_DM": "0.2 差分",
    "USB_DP_C": "0.2 差分", "USB_DM_C": "0.2 差分",
    "I2C_SDA": "0.2", "I2C_SCL": "0.2",
    "EN": "0.2",
}

I2C_ADDRESSES = {"SHT40": "0x44", "SGP40": "0x59", "OLED(SSD1306)": "0x3C"}


# --------------------------------------------------------------- 派生与校验
def pin_owner() -> dict[str, str]:
    """焊盘 → 网络名。一个焊盘出现在两个网络里会在这里被发现。"""
    owner: dict[str, str] = {}
    clashes = []
    for net, pins in NETS.items():
        for p in pins:
            if p in owner:
                clashes.append((p, owner[p], net))
            else:
                owner[p] = net
    if clashes:
        detail = "; ".join(f"{p}: {a} 与 {b}" for p, a, b in clashes)
        raise ValueError(f"焊盘被重复分配：{detail}")
    return owner


def validate() -> list[str]:
    """返回问题列表，空列表表示设计自洽。"""
    problems: list[str] = []
    owner = pin_owner()

    # 1. 每个网络的焊盘必须真实存在于器件上
    for net, pins in NETS.items():
        for p in pins:
            ref, _, pad = p.partition(".")
            if ref not in DEVICES:
                problems.append(f"网络 {net} 引用了不存在的位号 {ref}（{p}）")
                continue
            pads = DEVICES[ref][3]
            if pad not in pads:
                problems.append(f"网络 {net} 引用了 {ref} 上不存在的焊盘 {pad}")

    # 2. 每个焊盘要么在一个网络里，要么是 NC —— 不允许漏
    for ref, (_m, _l, _p, pads) in DEVICES.items():
        for pad, name in pads.items():
            key = f"{ref}.{pad}"
            if key in owner:
                continue
            if name.upper() not in ("NC", "N/A", "EP") and key not in NC_NOTES:
                problems.append(f"{key}（{name}）既没接网络也没标注 NC")

    # 3. 电源网络至少要有 2 个连接点，否则一定是写错了
    for net in ("VBUS", "3V3", "GND"):
        if len(NETS.get(net, [])) < 2:
            problems.append(f"电源网络 {net} 连接点少于 2 个")

    # 4. 单点网络：只允许白名单里的预留网络
    for net, pins in NETS.items():
        if len(pins) < 2 and net not in RESERVED_SINGLE:
            problems.append(f"网络 {net} 只有 1 个连接点（{pins[0]}），检查是否是漏写")
    return problems


def no_connect_pins() -> list[str]:
    """所有应设 No-Connect 的焊盘。"""
    owner = pin_owner()
    out = []
    for ref, (_m, _l, _p, pads) in DEVICES.items():
        for pad in pads:
            if f"{ref}.{pad}" not in owner:
                out.append(f"{ref}.{pad}")
    return out


def refs_sorted() -> list[str]:
    def key(r: str):
        pre = "".join(ch for ch in r if ch.isalpha())
        num = "".join(ch for ch in r if ch.isdigit())
        return (PREFIX_ORDER.index(pre) if pre in PREFIX_ORDER else 99, int(num or 0))
    return sorted(DEVICES, key=key)


def net_of(ref_pin: str) -> str | None:
    return pin_owner().get(ref_pin)


def two_pin_passives() -> list[tuple[str, str]]:
    """(位号, 值) 列表，供 BOM / 文档表格用。"""
    out = []
    for ref in refs_sorted():
        model, lcsc, pkg, pads = DEVICES[ref]
        if len(pads) == 2 and model.startswith("0603"):
            # 值从封装描述里取，如 "0603 22R" → "22R"
            out.append((ref, pkg.split(" ", 1)[1] if " " in pkg else pkg))
    return out


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    probs = validate()
    print(f"器件 {len(DEVICES)} 个 · 网络 {len(NETS)} 个 · "
          f"连接点 {sum(len(v) for v in NETS.values())} 个 · "
          f"NC {len(no_connect_pins())} 个")
    if probs:
        print(f"\n发现 {len(probs)} 个问题：")
        for p in probs:
            print("  ✗", p)
        raise SystemExit(1)
    print("✓ 设计自洽：无重复焊盘、无悬空未标注、电源网络齐全")

    print("\n逐网络：")
    for net in sorted(NETS, key=lambda n: (-len(NETS[n]), n)):
        print(f"  {net:<10} {len(NETS[net]):>2}  {', '.join(NETS[net])}")
