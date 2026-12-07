# -*- coding: utf-8 -*-
"""
原理图生成器 · 输出 SVG（矢量）+ 网络表 JSON。

为什么需要：仓库里只有板框 DXF，没有原理图，用户没法照着画板。
"实际能用"必须先有能看懂的电路图。

不依赖 KiCad/Altium（用户要求不装 C 盘软件），用纯 Python 画 SVG。

输出：
  hardware/out/schematic.svg      原理图（矢量，浏览器可看可缩放）
  hardware/out/netlist.json       网络表（可导入 EDA 或核对）
  hardware/out/schematic.png      位图预览（方便贴文档）

原理图内容全部来自 hardware/pinmap.md 的网络表，不是凭空画。
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

# 板框尺寸（mm）。唯一来源：图纸标题、netlist.json、验收表都从这里取。
# 早期版本这里是 61x41，改成 61x55 时漏了改这套文字和 netlist，
# 结果图上和网表里都留着 41——tools/audit.py 现在会查这一项。
BOARD_MM = (61.0, 55.0)

# ---------------------------------------------------------------- 元件库
# (位号, 型号, LCSC, 封装, 符号类型, 引脚列表)
COMPONENTS = [
    ("U1", "ESP32-C3-MINI-1-N4", "C2838502", "SMD 16.6x13.2", "mcu", [
        ("1", "GND"), ("2", "3V3"), ("3", "GPIO0"), ("4", "GPIO1"),
        ("5", "GPIO4"), ("6", "GPIO5"), ("7", "GPIO2"), ("8", "GPIO3"),
        ("11", "EN"), ("12", "GPIO6"), ("13", "GPIO7"),
        ("18", "GPIO18"), ("19", "GPIO19"), ("20", "GPIO20"), ("21", "GPIO21"),
    ]),
    ("U2", "SHT40-AD1B-R2", "C2909890", "DFN-4 1.5x1.5", "sensor", [
        ("1", "SDA"), ("2", "SCL"), ("3", "VDD"), ("4", "GND"),
    ]),
    ("U3", "SGP40-D-R4", "C2874215", "DFN-6 2.4x2.4", "sensor", [
        ("1", "SDA"), ("2", "SCL"), ("3", "VDD"), ("4", "GND"), ("5", "NC"),
        ("6", "NC"),
    ]),
    ("U4", "ME6211C33M5G-N", "C82942", "SOT-23-5", "ldo", [
        ("1", "VIN"), ("2", "GND"), ("3", "EN"), ("4", "NC"), ("5", "VOUT"),
    ]),
    ("U5", "SRV05-4.TCT", "C13612", "SOT-23-6", "esd", [
        ("1", "VBUS"), ("2", "GND"), ("3", "D-"), ("4", "D+"), ("5", "NC"),
        ("6", "NC"),
    ]),
    ("J1", "KH-TYPE-C-16P", "C709357", "USB-C SMD", "conn", [
        ("A4", "VBUS"), ("A1", "GND"), ("A6", "D+"), ("A7", "D-"),
        ("A5", "CC1"), ("B5", "CC2"),
    ]),
    ("J2", "PZ254V-12-4P", "C492419", "HDR 1x4 P2.54", "conn", [
        ("1", "3V3"), ("2", "SCL"), ("3", "SDA"), ("4", "GND"),
    ]),
    ("J3", "2.54-2*4", "C2977588", "HDR 2x4 P2.54", "conn", [
        ("1", "VBUS"), ("2", "3V3"), ("3", "GND"), ("4", "GND"),
        ("5", "GPIO0"), ("6", "GPIO1"), ("7", "SDA"), ("8", "SCL"),
    ]),
    ("J4", "PZ254V-11-02P", "C492401", "HDR 1x2 P2.54", "conn", [
        ("1", "GND"), ("2", "GPIO0"),
    ]),
    ("SW1", "TS-1187B-C", "C405945", "SW SMD 4.8x4.8", "switch", [
        ("1", "GPIO0"), ("2", "GND"), ("3", "GPIO0"), ("4", "GND"),
    ]),
    ("SW2", "TS-1187B-C", "C405945", "SW SMD 4.8x4.8", "switch", [
        ("1", "GPIO1"), ("2", "GND"), ("3", "GPIO1"), ("4", "GND"),
    ]),
    ("D1", "KT-0603B", "C2288", "LED 0603", "led", [
        ("1", "A"), ("2", "K"),
    ]),
    ("D2", "KT-0603G", "C12624", "LED 0603", "led", [
        ("1", "A"), ("2", "K"),
    ]),
]

# 无源元件 (位号, 值, 封装, LCSC, 连接)
PASSIVES = [
    ("R1", "22R", "0603", "C23345", ("U1.18", "J1.A7")),      # USB D-
    ("R2", "22R", "0603", "C23345", ("U1.19", "J1.A6")),      # USB D+
    ("R3", "4.7k", "0603", "C23162", ("3V3", "I2C_SDA")),     # SDA 上拉
    ("R4", "4.7k", "0603", "C23162", ("3V3", "I2C_SCL")),     # SCL 上拉
    ("R5", "1k", "0603", "C21190", ("U1.12", "D1.A")),        # LED 限流
    ("R6", "1k", "0603", "C21190", ("U1.13", "D2.A")),        # LED 限流
    ("R7", "5.1k", "0603", "C23186", ("J1.A5", "GND")),       # CC1
    ("R8", "5.1k", "0603", "C23186", ("J1.B5", "GND")),       # CC2
    ("R9", "10k", "0603", "C25804", ("3V3", "U1.11")),        # EN 上拉
    ("C1", "100nF", "0603", "C14663", ("VBUS", "GND")),
    ("C2", "1uF", "0603", "C15849", ("VBUS", "GND")),
    ("C3", "10uF", "0603", "C19702", ("3V3", "GND")),
    ("C4", "100nF", "0603", "C14663", ("U1.11", "GND")),      # EN 延时
    ("C5", "100nF", "0603", "C14663", ("3V3", "GND")),
    ("C6", "1uF", "0603", "C15849", ("3V3", "GND")),
    ("C7", "100nF", "0603", "C14663", ("3V3", "GND")),
    ("C8", "10uF", "0603", "C19702", ("3V3", "GND")),
]

# ---------------------------------------------------------------- 网络表
# 从上面的连接关系推导
def build_netlist():
    nets = {}

    def add(net, pin):
        nets.setdefault(net, []).append(pin)

    # 主控引脚 -> 网络名（按 pinmap.md）
    mcu_map = {
        "1": "GND", "2": "3V3", "3": "GPIO0", "4": "GPIO1",
        "5": "I2C_SDA", "6": "I2C_SCL", "7": "NC", "8": "GPIO3",
        "11": "EN", "12": "LED_STATUS", "13": "LED_PWR",
        "18": "USB_DM", "19": "USB_DP", "20": "UART_RX", "21": "UART_TX",
    }
    for pin, net in mcu_map.items():
        add(net, f"U1.{pin}")

    # J1 USB-C
    add("VBUS", "J1.A4"); add("GND", "J1.A1")
    add("USB_DP", "J1.A6"); add("USB_DM", "J1.A7")
    add("CC1", "J1.A5"); add("CC2", "J1.B5")

    # U4 LDO
    add("VBUS", "U4.1"); add("GND", "U4.2"); add("VBUS", "U4.3")
    add("3V3", "U4.5")

    # U5 ESD
    add("VBUS", "U5.1"); add("GND", "U5.2")
    add("USB_DM", "U5.3"); add("USB_DP", "U5.4")

    # U2 SHT40
    add("I2C_SDA", "U2.1"); add("I2C_SCL", "U2.2")
    add("3V3", "U2.3"); add("GND", "U2.4")

    # U3 SGP40
    add("I2C_SDA", "U3.1"); add("I2C_SCL", "U3.2")
    add("3V3", "U3.3"); add("GND", "U3.4")

    # J2 OLED
    add("3V3", "J2.1"); add("I2C_SCL", "J2.2")
    add("I2C_SDA", "J2.3"); add("GND", "J2.4")

    # J3 扩展口
    add("VBUS", "J3.1"); add("3V3", "J3.2")
    add("GND", "J3.3"); add("GND", "J3.4")
    add("GPIO0", "J3.5"); add("GPIO1", "J3.6")
    add("I2C_SDA", "J3.7"); add("I2C_SCL", "J3.8")

    # J4 水位
    add("GND", "J4.1"); add("GPIO0", "J4.2")

    # 按键
    add("GPIO0", "SW1.1"); add("GND", "SW1.2")
    add("GPIO1", "SW2.1"); add("GND", "SW2.2")

    # LED
    add("LED_STATUS", "D1.1"); add("GND", "D1.2")
    add("LED_PWR", "D2.1"); add("GND", "D2.2")

    # 无源元件
    add("USB_DM", "R1.1"); add("J1.A7", "R1.2")
    add("USB_DP", "R2.1"); add("J1.A6", "R2.2")
    add("3V3", "R3.1"); add("I2C_SDA", "R3.2")
    add("3V3", "R4.1"); add("I2C_SCL", "R4.2")
    add("LED_STATUS", "R5.1"); add("D1.A", "R5.2")
    add("LED_PWR", "R6.1"); add("D2.A", "R6.2")
    add("CC1", "R7.1"); add("GND", "R7.2")
    add("CC2", "R8.1"); add("GND", "R8.2")
    add("3V3", "R9.1"); add("EN", "R9.2")
    for c in ("C1", "C2"):
        add("VBUS", f"{c}.1"); add("GND", f"{c}.2")
    add("EN", "C4.1"); add("GND", "C4.2")
    for c in ("C3", "C5", "C6", "C7", "C8"):
        add("3V3", f"{c}.1"); add("GND", f"{c}.2")

    return nets


# 线宽要求（PCB 走线用）
TRACE_WIDTH = {
    "VBUS": "0.6mm（峰值 300mA）",
    "3V3": "0.5mm",
    "GND": "铺铜 + 多打过孔",
    "USB_DP": "0.2mm 差分，与 D- 等长 ±2mm",
    "USB_DM": "0.2mm 差分，与 D+ 等长 ±2mm",
    "I2C_SDA": "0.2mm",
    "I2C_SCL": "0.2mm",
    "EN": "0.2mm",
}

# ---------------------------------------------------------------- SVG 绘制
COL = {
    "bg": "#12141a",
    "grid": "#1e222b",
    "wire": "#4a9eff",
    "power": "#ff6b6b",
    "gnd": "#8b9bb4",
    "ic": "#2a2f3a",
    "ic_edge": "#5a6272",
    "text": "#e6e9ef",
    "dim": "#8b9bb4",
    "pin": "#ffd166",
    "title": "#6ccfff",
    "note": "#ffd166",
    "warn": "#ff6b6b",
}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


class SVG:
    """双后端绘图：同时输出 SVG（矢量）和 PNG（位图）。

    为什么两套：Windows 上没有 cairo 动态库，cairosvg 装不了；
    Playwright 也没装。Pillow 是确定可用的，所以 PNG 走 Pillow。
    两套共用同一批 rect/line/text 调用，画出来内容一致。
    """

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.p = [f'<svg xmlns="http://www.w3.org/2000/svg" '
                  f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
                  f'font-family="Segoe UI, Microsoft YaHei, sans-serif">']
        self.p.append(f'<rect width="{w}" height="{h}" fill="{COL["bg"]}"/>')
        # Pillow 后端
        from PIL import Image, ImageDraw
        self.im = Image.new("RGB", (w, h), COL["bg"])
        self.d = ImageDraw.Draw(self.im)
        self._font_cache = {}

    def _font(self, size, weight="normal"):
        key = (int(size), weight)
        if key in self._font_cache:
            return self._font_cache[key]
        from PIL import ImageFont
        cands = (["msyhbd.ttc", "segoeuib.ttf"] if weight == "bold"
                 else ["msyh.ttc", "segoeui.ttf"])
        f = None
        for n in cands:
            fp = os.path.join(r"C:\Windows\Fonts", n)
            if os.path.exists(fp):
                for idx in (0, 1):
                    try:
                        f = ImageFont.truetype(fp, int(size), index=idx)
                        break
                    except Exception:
                        continue
            if f:
                break
        if f is None:
            f = ImageFont.load_default()
        self._font_cache[key] = f
        return f

    @staticmethod
    def _rgb(c):
        """'#rrggbb' -> (r,g,b)；'none' -> None"""
        if not c or c == "none":
            return None
        c = c.lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))

    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1, rx=0, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                      f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                      f'rx="{rx}"{d}/>')
        f, s = self._rgb(fill), self._rgb(stroke)
        box = (x, y, x + w, y + h)
        if rx > 0:
            self.d.rounded_rectangle(box, radius=rx, fill=f,
                                     outline=s, width=max(1, int(sw)))
        else:
            self.d.rectangle(box, fill=f, outline=s, width=max(1, int(sw)))

    def line(self, x1, y1, x2, y2, stroke, sw=1.5, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                      f'stroke="{stroke}" stroke-width="{sw}"{d}/>')
        s = self._rgb(stroke)
        if s:
            self.d.line((x1, y1, x2, y2), fill=s, width=max(1, int(sw)))

    def poly(self, pts, fill="none", stroke="none", sw=1):
        s = " ".join(f"{x},{y}" for x, y in pts)
        self.p.append(f'<polygon points="{s}" fill="{fill}" stroke="{stroke}" '
                      f'stroke-width="{sw}"/>')
        f, st = self._rgb(fill), self._rgb(stroke)
        self.d.polygon(pts, fill=f, outline=st)

    def circle(self, cx, cy, r, fill="none", stroke="none", sw=1):
        self.p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" '
                      f'stroke="{stroke}" stroke-width="{sw}"/>')
        f, s = self._rgb(fill), self._rgb(stroke)
        self.d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=f, outline=s)

    def text(self, x, y, s, fill=None, size=13, anchor="start", weight="normal"):
        self.p.append(f'<text x="{x}" y="{y}" fill="{fill or COL["text"]}" '
                      f'font-size="{size}" text-anchor="{anchor}" '
                      f'font-weight="{weight}">{esc(s)}</text>')
        c = self._rgb(fill or COL["text"])
        if not c:
            return
        fnt = self._font(size, weight)
        # SVG 的 y 是基线，Pillow 的 anchor 需换算
        try:
            if anchor == "middle":
                self.d.text((x, y), str(s), font=fnt, fill=c, anchor="ms")
            elif anchor == "end":
                self.d.text((x, y), str(s), font=fnt, fill=c, anchor="rs")
            else:
                self.d.text((x, y), str(s), font=fnt, fill=c, anchor="ls")
        except Exception:
            self.d.text((x, y - size), str(s), font=fnt, fill=c)

    def path(self, d, stroke, sw=1.5, fill="none"):
        self.p.append(f'<path d="{d}" stroke="{stroke}" stroke-width="{sw}" '
                      f'fill="{fill}"/>')
        # 只支持 M/L 直线段（本项目只用这两种）
        import re as _re
        toks = _re.findall(r"[ML]|-?\d+(?:\.\d+)?", d)
        pts, i = [], 0
        while i < len(toks):
            if toks[i] in ("M", "L"):
                i += 1
                if i + 1 < len(toks):
                    pts.append((float(toks[i]), float(toks[i + 1])))
                    i += 2
            else:
                i += 1
        s = self._rgb(stroke)
        if s and len(pts) >= 2:
            self.d.line(pts, fill=s, width=max(1, int(sw)), joint="curve")

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.p) + "\n</svg>\n")
        # 同时存 PNG
        png = os.path.splitext(path)[0] + ".png"
        self.im.save(png)
        return png


def draw_ic(svg, x, y, w, h, ref, model, pins, pkg):
    """画一个 IC 符号：左侧引脚 + 右侧引脚"""
    svg.rect(x, y, w, h, fill=COL["ic"], stroke=COL["ic_edge"], sw=1.5, rx=4)
    svg.text(x + w / 2, y - 8, f"{ref}  {model}", fill=COL["title"],
             size=13, anchor="middle", weight="bold")
    svg.text(x + w / 2, y + h + 16, pkg, fill=COL["dim"],
             size=11, anchor="middle")
    n = len(pins)
    left = pins[: (n + 1) // 2]
    right = pins[(n + 1) // 2:]
    step_l = h / (len(left) + 1)
    step_r = h / (len(right) + 1)
    coords = {}
    for i, (num, name) in enumerate(left):
        py = y + step_l * (i + 1)
        svg.line(x - 22, py, x, py, COL["pin"], 1.5)
        svg.text(x - 26, py + 4, name, fill=COL["text"], size=11, anchor="end")
        svg.text(x + 6, py + 4, num, fill=COL["dim"], size=10)
        coords[f"{ref}.{num}"] = (x - 22, py)
    for i, (num, name) in enumerate(right):
        py = y + step_r * (i + 1)
        svg.line(x + w, py, x + w + 22, py, COL["pin"], 1.5)
        svg.text(x + w + 26, py + 4, name, fill=COL["text"], size=11)
        svg.text(x + w - 6, py + 4, num, fill=COL["dim"], size=10,
                 anchor="end")
        coords[f"{ref}.{num}"] = (x + w + 22, py)
    return coords


def draw_passive(svg, x, y, ref, val, horizontal=True):
    """画电阻/电容符号"""
    if horizontal:
        svg.rect(x, y - 7, 34, 14, fill="#2a2f3a", stroke=COL["pin"], sw=1.2)
        svg.text(x + 17, y - 12, f"{ref} {val}", fill=COL["text"], size=10,
                 anchor="middle")
        return (x - 16, y), (x + 50, y)
    else:
        svg.rect(x - 7, y, 14, 34, fill="#2a2f3a", stroke=COL["pin"], sw=1.2)
        svg.text(x + 12, y + 20, f"{ref} {val}", fill=COL["text"], size=10)
        return (x, y - 16), (x, y + 50)


def draw_gnd(svg, x, y):
    svg.line(x, y, x, y + 10, COL["gnd"], 1.5)
    svg.line(x - 10, y + 10, x + 10, y + 10, COL["gnd"], 1.5)
    svg.line(x - 6, y + 14, x + 6, y + 14, COL["gnd"], 1.5)
    svg.line(x - 2, y + 18, x + 2, y + 18, COL["gnd"], 1.5)


def draw_vcc(svg, x, y, label="3V3"):
    svg.line(x, y, x, y - 10, COL["power"], 1.5)
    svg.line(x - 8, y - 10, x + 8, y - 10, COL["power"], 1.5)
    svg.text(x, y - 15, label, fill=COL["power"], size=11, anchor="middle")


def main():
    W, H = 1900, 1180
    svg = SVG(W, H)

    # 网格
    for gx in range(0, W, 40):
        svg.line(gx, 0, gx, H, COL["grid"], 0.5)
    for gy in range(0, H, 40):
        svg.line(0, gy, W, gy, COL["grid"], 0.5)

    # 标题
    svg.text(30, 40, "EnvMon v2 · 原理图", fill=COL["title"], size=26,
             weight="bold")
    svg.text(30, 68, "ESP32-C3-MINI-1-N4 + SHT40 + SGP40 · "
             f"{BOARD_MM[0]:.0f}×{BOARD_MM[1]:.0f}mm 双面板 · 嘉立创免费打板",
             fill=COL["dim"], size=14)

    # ---------------- 电源区（左上）
    svg.text(30, 110, "① 电源：USB-C 5V → ESD → LDO → 3V3",
             fill=COL["note"], size=16, weight="bold")
    j1 = draw_ic(svg, 70, 150, 150, 150, "J1", "USB-C 16P",
                 [("A4", "VBUS"), ("A1", "GND"), ("A6", "D+"), ("A7", "D-"),
                  ("A5", "CC1"), ("B5", "CC2")], "SMD（必须16P）")
    svg.line(100, 172, 100, 172, COL["power"])
    # VBUS 走到 LDO
    vbus_x = j1["J1.A4"][0]
    svg.path(f"M {vbus_x} 172 L 260 172 L 260 200", COL["power"], 2.2)
    svg.text(275, 176, "VBUS 5V  线宽 0.6mm", fill=COL["power"], size=11)

    u5 = draw_ic(svg, 300, 210, 130, 110, "U5", "SRV05-4",
                 [("1", "VBUS"), ("2", "GND"), ("3", "D-"), ("4", "D+")],
                 "SOT-23-6 ESD")
    svg.path(f"M 260 200 L 260 250 L 278 250", COL["power"], 2.2)

    u4 = draw_ic(svg, 500, 210, 140, 120, "U4", "ME6211C33",
                 [("1", "VIN"), ("2", "GND"), ("3", "EN"), ("5", "VOUT")],
                 "SOT-23-5 3.3V/500mA")
    # VIN 与 EN 都接 VBUS：走元件下方，不穿符号
    svg.path("M 260 250 L 260 370 L 478 370 L 478 240", COL["power"], 2.2)
    svg.path("M 478 300 L 440 300 L 440 370", COL["power"], 2.2)
    # 3V3 输出
    vout = u4["U4.5"]
    svg.path(f"M {vout[0]} {vout[1]} L {vout[0]+60} {vout[1]} "
             f"L {vout[0]+60} 160", COL["power"], 2.2)
    svg.text(vout[0] + 66, 165, "3V3  线宽 0.5mm", fill=COL["power"], size=11)
    # 去耦电容
    # VBUS 去耦电容：从 J1 的 VBUS 引脚直接往下走，不经过 U5
    vbus_drop = 250
    for i, (ref, val) in enumerate([("C1", "100nF"), ("C2", "1uF")]):
        cx, cy = 90 + i * 100, 440
        a, b = draw_passive(svg, cx, cy, ref, val)
        svg.line(a[0], a[1], a[0] - 16, a[1], COL["power"], 1.5)
        svg.line(a[0] - 16, a[1], a[0] - 16, 400, COL["power"], 1.5)
        svg.line(a[0] - 16, 400, vbus_drop, 400, COL["power"], 1.5)
        svg.line(vbus_drop, 400, vbus_drop, 370, COL["power"], 1.5)
        svg.line(b[0], b[1], b[0] + 16, b[1], COL["gnd"], 1.5)
        draw_gnd(svg, b[0] + 16, b[1])
    for i, (ref, val) in enumerate([("C3", "10uF"), ("C5", "100nF"),
                                    ("C6", "1uF"), ("C7", "100nF"),
                                    ("C8", "10uF")]):
        cx, cy = 660 + i * 88, 420
        a, b = draw_passive(svg, cx, cy, ref, val)
        svg.line(a[0], a[1], a[0] - 18, a[1], COL["power"], 1.5)
        svg.line(a[0] - 18, a[1], a[0] - 18, 380, COL["power"], 1.5)
        svg.line(a[0] - 18, 380, vout[0] + 60, 380, COL["power"], 1.5)
        svg.line(vout[0] + 60, 380, vout[0] + 60, 160, COL["power"], 1.5)
        svg.line(b[0], b[1], b[0] + 16, b[1], COL["gnd"], 1.5)
        draw_gnd(svg, b[0] + 16, b[1])

    # ---------------- 主控区（中）
    svg.text(30, 520, "② 主控：ESP32-C3（Wi-Fi + BLE5 + 原生 USB）",
             fill=COL["note"], size=16, weight="bold")
    u1 = draw_ic(svg, 300, 570, 260, 400, "U1", "ESP32-C3-MINI-1-N4",
                 [("2", "3V3"), ("5", "SDA"), ("6", "SCL"), ("3", "GPIO0"),
                  ("4", "GPIO1"), ("8", "GPIO3"), ("12", "LED_ST"),
                  ("13", "LED_PWR"), ("18", "USB_D-"), ("19", "USB_D+"),
                  ("11", "EN"), ("1", "GND")],
                 "SMD 16.6×13.2（4MB Flash）")
    # 3V3 供电
    svg.path(f"M {u1['U1.2'][0]} {u1['U1.2'][1]} L {u1['U1.2'][0]-40} "
             f"{u1['U1.2'][1]} L {u1['U1.2'][0]-40} 480", COL["power"], 2.2)
    svg.line(u1["U1.2"][0] - 40, 480, vout[0] + 60, 480, COL["power"], 2.2)
    # GND
    svg.line(u1["U1.1"][0], u1["U1.1"][1], u1["U1.1"][0] - 30,
             u1["U1.1"][1], COL["gnd"], 1.5)
    draw_gnd(svg, u1["U1.1"][0] - 30, u1["U1.1"][1])
    # EN 上拉 + 延时电容
    en = u1["U1.11"]
    # R9 上拉：放在 U1 右边界之外，竖直
    rx9, ry9 = en[0] + 110, en[1] - 90
    a, b = draw_passive(svg, rx9, ry9, "R9", "10k", horizontal=False)
    svg.line(en[0], en[1], rx9, en[1], COL["wire"], 1.5)
    svg.line(rx9, en[1], rx9, ry9 + 50, COL["wire"], 1.5)
    svg.line(rx9, ry9 - 16, rx9, ry9 - 30, COL["power"], 1.5)
    draw_vcc(svg, rx9, ry9 - 30)
    # C4 放在 EN 引脚正下方（IC 外侧），不压符号
    cx4, cy4 = en[0] + 110, en[1] + 30
    a2, b2 = draw_passive(svg, cx4, cy4, "C4", "100nF", horizontal=False)
    svg.line(rx9, en[1], cx4, cy4 - 16, COL["wire"], 1.5)
    svg.line(cx4, cy4 + 50, cx4, cy4 + 66, COL["gnd"], 1.5)
    draw_gnd(svg, cx4, cy4 + 66)

    # ---------------- 传感器区（右上）
    svg.text(900, 110, "③ 传感器：I²C 总线（SDA=GPIO4 / SCL=GPIO5）",
             fill=COL["note"], size=16, weight="bold")
    u2 = draw_ic(svg, 960, 170, 170, 120, "U2", "SHT40",
                 [("1", "SDA"), ("2", "SCL"), ("3", "VDD"), ("4", "GND")],
                 "DFN-4 1.5×1.5 · ±0.2℃ / ±1.8%RH")
    u3 = draw_ic(svg, 960, 360, 170, 130, "U3", "SGP40",
                 [("1", "SDA"), ("2", "SCL"), ("3", "VDD"), ("4", "GND")],
                 "DFN-6 2.4×2.4 · VOC Index")
    # I²C 上拉
    a, b = draw_passive(svg, 1270, 200, "R3", "4.7k")
    svg.line(u2["U2.1"][0] - 10, u2["U2.1"][1], u2["U2.1"][0] - 10,
             u2["U2.1"][1], COL["wire"])
    svg.path(f"M {u2['U2.1'][0]} {u2['U2.1'][1]} L {u2['U2.1'][0]-30} "
             f"{u2['U2.1'][1]} L {u2['U2.1'][0]-30} 200 L 1254 200",
             COL["wire"], 1.8)
    svg.line(b[0], b[1], b[0] + 16, b[1], COL["power"], 1.5)
    draw_vcc(svg, b[0] + 16, b[1])
    a, b = draw_passive(svg, 1270, 260, "R4", "4.7k")
    svg.path(f"M {u2['U2.2'][0]} {u2['U2.2'][1]} L {u2['U2.2'][0]-45} "
             f"{u2['U2.2'][1]} L {u2['U2.2'][0]-45} 260 L 1254 260",
             COL["wire"], 1.8)
    svg.line(b[0], b[1], b[0] + 16, b[1], COL["power"], 1.5)
    draw_vcc(svg, b[0] + 16, b[1])
    # SGP40 接同一总线
    svg.path(f"M {u3['U3.1'][0]} {u3['U3.1'][1]} L {u3['U3.1'][0]-30} "
             f"{u3['U3.1'][1]} L {u3['U3.1'][0]-30} 200",
             COL["wire"], 1.8)
    svg.path(f"M {u3['U3.2'][0]} {u3['U3.2'][1]} L {u3['U3.2'][0]-45} "
             f"{u3['U3.2'][1]} L {u3['U3.2'][0]-45} 260",
             COL["wire"], 1.8)
    svg.text(1240, 330, "I2C 地址：SHT40=0x44  SGP40=0x59  OLED=0x3C",
             fill=COL["note"], size=12)
    svg.text(1240, 352, "上拉电阻只装一组（不要每个器件各装）",
             fill=COL["warn"], size=12)
    # 传感器电源
    for u, name in ((u2, "U2"), (u3, "U3")):
        vdd = u[f"{name}.3"]
        svg.line(vdd[0], vdd[1], vdd[0] - 20, vdd[1], COL["power"], 1.5)
        draw_vcc(svg, vdd[0] - 20, vdd[1])
        gnd = u[f"{name}.4"]
        svg.line(gnd[0], gnd[1], gnd[0] - 20, gnd[1], COL["gnd"], 1.5)
        draw_gnd(svg, gnd[0] - 20, gnd[1])

    # ---------------- 接口区（右下）
    svg.text(900, 560, "④ 接口：OLED / 扩展口 / 水位电极",
             fill=COL["note"], size=16, weight="bold")
    j2 = draw_ic(svg, 960, 620, 160, 120, "J2", "OLED 4P",
                 [("1", "3V3"), ("2", "SCL"), ("3", "SDA"), ("4", "GND")],
                 "PZ254V-12-4P · 0.96\" SSD1306")
    j3 = draw_ic(svg, 960, 800, 160, 160, "J3", "扩展口 2×4P",
                 [("1", "VBUS"), ("2", "3V3"), ("3", "GND"), ("4", "GND"),
                  ("5", "GPIO0"), ("6", "GPIO1"), ("7", "SDA"), ("8", "SCL")],
                 "2.54-2*4 · 燃气/CO₂扩展板")
    j4 = draw_ic(svg, 1300, 620, 150, 90, "J4", "水位 2P",
                 [("1", "GND"), ("2", "GPIO0")],
                 "PZ254V-11-02P · 插两根导线")

    # ---------------- 按键/LED 区
    svg.text(30, 1010, "⑤ 按键与指示灯", fill=COL["note"], size=16,
             weight="bold")
    for i, (ref, net, note) in enumerate([("SW1", "GPIO0", "翻页"),
                                          ("SW2", "GPIO1", "配网（长按5s）")]):
        sx, sy = 80 + i * 300, 1050
        svg.rect(sx, sy, 60, 44, fill="#2a2f3a", stroke=COL["pin"], sw=1.5,
                 rx=4)
        svg.text(sx + 30, sy - 8, f"{ref} {note}", fill=COL["text"], size=11,
                 anchor="middle")
        svg.line(sx + 60, sy + 22, sx + 90, sy + 22, COL["wire"], 1.5)
        svg.text(sx + 94, sy + 26, net, fill=COL["text"], size=11)
        svg.line(sx, sy + 22, sx - 24, sy + 22, COL["gnd"], 1.5)
        draw_gnd(svg, sx - 24, sy + 22)
    for i, (ref, val, net, pin) in enumerate([("R5", "1k", "LED_ST", "GPIO6"),
                                              ("R6", "1k", "LED_PWR", "GPIO7")]):
        sx, sy = 760 + i * 300, 1050
        a, b = draw_passive(svg, sx, sy, ref, val)
        svg.text(sx - 14, sy + 4, net, fill=COL["text"], size=10, anchor="end")
        svg.line(b[0], b[1], b[0] + 18, b[1], COL["wire"], 1.5)
        svg.rect(b[0] + 18, b[1] - 10, 22, 20, fill="#2a2f3a",
                 stroke=COL["pin"], sw=1.2)
        svg.text(b[0] + 29, b[1] - 14, f"D{i+1}", fill=COL["text"], size=10,
                 anchor="middle")
        svg.line(b[0] + 40, b[1], b[0] + 56, b[1], COL["gnd"], 1.5)
        draw_gnd(svg, b[0] + 56, b[1])

    # ---------------- 关键提示
    svg.rect(1250, 850, 620, 300, fill="#1a1d24", stroke=COL["warn"], sw=1.5,
             rx=6)
    svg.text(1270, 890, "画板必查 5 项（漏了板子不工作）", fill=COL["warn"], size=16,
             weight="bold")
    notes = [
        "1. USB-C 必须是 16P（C709357）",
        "   6P 没有 D+/D-，插电脑不识别、无法烧录",
        "2. CC1/CC2 各串 5.1k 到 GND（R7/R8）",
        "   漏了 Type-C 充电器不给电，板子不通电",
        "3. EN 上拉 10k + 100nF 延时（R9/C4）",
        "   避免上电抖动导致反复复位",
        "4. 天线 Keep-Out：U1 前方 5mm 无铜无件",
        "   有铜会失谐，Wi-Fi 信号变差",
        "5. U2/U3 离 U1 ≥ 20mm",
        "   太近会测到被主控烤热的空气（虚高 2-3℃）",
    ]
    y = 915
    for n in notes:
        svg.text(1270, y, n, fill=COL["text"] if n[0].isdigit() else COL["dim"],
                 size=12)
        y += 24

    svg.save(os.path.join(OUT, "schematic.svg"))

    # ---------------- 网络表
    nets = build_netlist()
    netlist = {
        "board": "EnvMon v2 基础板",
        "size_mm": list(BOARD_MM),
        "layers": 2,
        "components": [
            {"ref": ref, "model": model, "lcsc": lcsc, "package": pkg,
             "pins": [{"num": n, "name": nm} for n, nm in pins]}
            for ref, model, lcsc, pkg, _t, pins in COMPONENTS
        ],
        "passives": [
            {"ref": ref, "value": val, "package": pkg, "lcsc": lcsc,
             "connect": list(conn)}
            for ref, val, pkg, lcsc, conn in PASSIVES
        ],
        "nets": {k: sorted(set(v)) for k, v in sorted(nets.items())},
        "trace_width": TRACE_WIDTH,
        "i2c_addresses": {"SHT40": "0x44", "SGP40": "0x59", "OLED": "0x3C"},
        "keepout": "U1 前方 5mm 无铜无件无走线",
    }
    with open(os.path.join(OUT, "netlist.json"), "w", encoding="utf-8") as f:
        json.dump(netlist, f, ensure_ascii=False, indent=2)

    # ---------------- 网络表（打印用 markdown）
    # pinmap.md 里那份手写网络表已经删掉，改成指到这里，避免两处不同步。
    md = ["# 网络表 · EnvMon v2 基础板", "",
          "> 由 `hardware/make_schematic.py` 自动生成，**勿手改**。",
          f"> 板框 {BOARD_MM[0]:.0f}×{BOARD_MM[1]:.0f} mm · "
          f"{len(nets)} 个网络 · {len(COMPONENTS)} 元件 + "
          f"{len(PASSIVES)} 无源", "",
          "## 1. 逐网络", "",
          "| 网络 | 连接的焊盘 |", "|---|---|"]
    for k in sorted(nets):
        md.append(f"| `{k}` | {', '.join(sorted(set(nets[k])))} |")
    md += ["", "## 2. 位号 → 型号 / 值", "",
           "| 位号 | 型号或值 | LCSC | 封装 / 连接 |", "|---|---|---|---|"]
    for ref, model, lcsc, pkg, _t, _pins in COMPONENTS:
        md.append(f"| {ref} | {model} | {lcsc} | {pkg} |")
    for ref, val, pkg, lcsc, conn in PASSIVES:
        md.append(f"| {ref} | {val} | {lcsc} | {pkg} · "
                  f"{' / '.join(conn)} |")
    with open(os.path.join(OUT, "netlist.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    print(f"  schematic.svg + schematic.png  {W}x{H}")
    print(f"  netlist.json   {len(nets)} 个网络")
    print(f"  元件 {len(COMPONENTS)} 个 + 无源 {len(PASSIVES)} 个")


if __name__ == "__main__":
    main()
