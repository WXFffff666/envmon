# -*- coding: utf-8 -*-
"""
装配接线图 · 输出 SVG + PNG。

为什么需要：原理图讲"电路怎么连"，接线图讲"线插哪个座、哪个孔"。
装配时最常问的是"J2 的 1 号脚在哪边""水位线插哪个孔"。

输出：
  hardware/out/wiring.svg / wiring.png
  hardware/out/wiring.json  （接线表）
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, HERE)
from make_schematic import SVG, COL  # noqa: E402

# 接线表：(名称, 座/位号, 引脚, 接什么, 线色, 备注)
WIRING = [
    ("USB 供电", "J1", "A4/B9/A9/B4 + GND", "USB-C 5V/1A 适配器", "#ff6b6b",
     "必须数据线才能烧录；纯充电线只能供电"),
    ("OLED 模块", "J2", "1=GND 2=3V3 3=SCL 4=SDA", "0.96\" SSD1306（1×4P）",
     "#4a9eff", "正放直插顶沿 J2 排母，免剪脚，插前核对丝印"),
    ("燃气/CO2 扩展板", "J3", "见下方 ③ 详解",
     "exp_gas / exp_co2", "#ff9f43", "两块板共用 J3，务必对准左上 Pin1 方焊盘并加堵孔"),
    ("水位电极", "J4", "1=GND 2=GPIO0", "两根不锈钢丝/镀金排针", "#7bed9f",
     "间距 5-10mm；不要用铜线（会电解）"),
    ("SW1 翻页", "板载", "Pin1,2(GPIO0) <-> Pin3,4(GND)", "板载按键", "#2ed573", "短按翻页（顶盖右下导孔）"),
    ("SW2 配网", "板载", "Pin1,2(GPIO1) <-> Pin3,4(GND)", "板载按键", "#2ed573",
     "长按 5s 清 WiFi 重新配网（含水位版）"),
]

# 外壳开孔对照
CUTOUTS = [
    ("USB-C", "底壳下侧面 (-Y 壁靠左，带外沉台)", "10.6 × 4.4 mm (Z=8.0..12.4)", "正对板上 J1 插口，粗头线可插到底"),
    ("按键导孔", "顶盖右下方 (+Z 顶按针孔+内导柱)", "Ø2.6 × 2 个 (内导柱深 6mm)", "正对 SW1(y=8.22)/SW2(y=16.22)"),
    ("屏幕窗", "顶盖上半部居中 (y=+11.5mm)", "26.0 × 19.0 mm", "正对 PCB 上半部 OLED 模块"),
    ("进气孔", "顶盖右侧", "Ø2 × 10 个", "正对 U2/U3 传感器"),
    ("对流狭缝", "底壳下侧 (-Y 壁板面以上)", "16 × 2.4 mm × 2 条", "与顶盖进气孔形成对流"),
    ("磁铁槽", "底壳背面（完整无螺丝孔）", "Ø6.2 × 2.2 × 4 个", "Ø6×2 钕磁铁"),
]


def main():
    W, H = 1500, 1148
    svg = SVG(W, H)

    svg.text(30, 38, "EnvMon v2 · 装配接线图", fill=COL["title"], size=24,
             weight="bold")
    svg.text(30, 64, "装机时对照这张图：线插哪个座、哪个孔、朝哪边",
             fill=COL["dim"], size=13)

    # ---------------- 接线表
    y = 100
    svg.text(30, y, "① 接线表", fill=COL["note"], size=17, weight="bold")
    y += 18
    # 表头
    svg.rect(30, y, W - 60, 30, fill="#1a1d24", stroke="#3a3f4a", sw=1)
    heads = [("名称", 40), ("位号", 200), ("引脚定义", 300),
             ("接什么", 640), ("备注", 900)]
    for h, x in heads:
        svg.text(x, y + 20, h, fill=COL["title"], size=13, weight="bold")
    y += 30
    for name, ref, pins, what, color, note in WIRING:
        h = 44
        svg.rect(30, y, W - 60, h, fill="#16181d", stroke="#2a2f3a", sw=1)
        svg.rect(30, y, 5, h, fill=color)
        svg.text(40, y + 18, name, fill=COL["text"], size=13, weight="bold")
        svg.text(200, y + 18, ref, fill=COL["pin"], size=13, weight="bold")
        svg.text(300, y + 18, pins, fill=COL["text"], size=12)
        svg.text(640, y + 18, what, fill=COL["text"], size=12)
        svg.text(900, y + 18, note[:42], fill=COL["dim"], size=11)
        y += h

    # ---------------- J2 引脚特写
    y += 30
    svg.text(30, y, "② J2（OLED 排母）引脚顺序 —— 最容易插反",
             fill=COL["note"], size=17, weight="bold")
    y += 22
    bx, by = 60, y
    svg.rect(bx, by, 420, 90, fill="#0d3b2a", stroke="#2f8f5f", sw=1.5, rx=4)
    svg.text(bx + 210, by + 20, "J2  2.54-1*4PFemale（俯视，Pin1 在左）",
             fill=COL["text"], size=12, anchor="middle")
    pins = [("1", "GND", "#8b9bb4"), ("2", "3V3", "#ff9f43"),
            ("3", "SCL", "#5fd3ff"), ("4", "SDA", "#4a9eff")]
    for i, (num, nm, c) in enumerate(pins):
        px = bx + 40 + i * 95
        svg.rect(px - 22, by + 40, 44, 34, fill="#2a2f3a", stroke=c, sw=1.5,
                 rx=3)
        svg.text(px, by + 55, num, fill=COL["dim"], size=10, anchor="middle")
        svg.text(px, by + 70, nm, fill=c, size=12, anchor="middle",
                 weight="bold")
    svg.rect(bx + 16, by + 34, 6, 6, fill=COL["pin"])   # Pin1 标记
    svg.text(bx + 16, by + 30, "Pin1", fill=COL["pin"], size=9, anchor="middle")

    svg.rect(bx + 450, by, 500, 90, fill="#1a1d24", stroke=COL["warn"],
             sw=1.5, rx=6)
    svg.text(bx + 466, by + 24, "已改为 1×4P 单排母座 C2718488（位于模块顶沿）",
             fill=COL["warn"], size=12)
    svg.text(bx + 466, by + 46, "线序：1=GND 2=3V3 3=SCL 4=SDA（与主流模块一致）",
             fill=COL["text"], size=12)
    svg.text(bx + 466, by + 68, "[注意] 极少数模块把 GND/VCC 对调，插前务必核对丝印！",
             fill=COL["text"], size=12)

    # ---------------- J3 引脚特写
    y += 120
    svg.text(30, y, "③ J3（2×4P 扩展口）引脚 —— 燃气板与 CO2 板共用",
             fill=COL["note"], size=17, weight="bold")
    y += 22
    bx, by = 60, y
    svg.rect(bx, by, 420, 120, fill="#0d3b2a", stroke="#2f8f5f", sw=1.5, rx=4)
    svg.text(bx + 210, by + 20, "J3  2.54-2*4（俯视）", fill=COL["text"],
             size=12, anchor="middle")
    j3 = [("1", "VBUS", "#ff6b6b"), ("2", "3V3", "#ff9f43"),
          ("3", "GND", "#8b9bb4"), ("4", "GND", "#8b9bb4"),
          ("5", "GPIO0", "#7bed9f"), ("6", "GPIO1", "#2ed573"),
          ("7", "SDA", "#4a9eff"), ("8", "SCL", "#5fd3ff")]
    for i, (num, nm, c) in enumerate(j3):
        row, col = divmod(i, 4)
        px = bx + 60 + col * 95
        py = by + 50 + row * 42
        svg.rect(px - 22, py - 15, 44, 30, fill="#2a2f3a", stroke=c, sw=1.5,
                 rx=3)
        svg.text(px, py - 3, num, fill=COL["dim"], size=10, anchor="middle")
        svg.text(px, py + 11, nm, fill=c, size=11, anchor="middle",
                 weight="bold")
    svg.rect(bx + 35, by + 25, 6, 6, fill=COL["pin"])
    svg.text(bx + 20, by + 32, "Pin1", fill=COL["pin"], size=9, anchor="middle")

    svg.rect(bx + 450, by, 540, 120, fill="#1a1d24", stroke=COL["warn"],
             sw=1.5, rx=6)
    lines = [
        ("燃气板 GAS 用：", "Pin1(VBUS)  Pin5(ADC)  Pin6(MOS)", "#ff9f43"),
        ("CO2 板 用：", "Pin2(3V3)  Pin7(SDA)  Pin8(SCL)", "#5fd3ff"),
        ("防呆：", "燃气板堵 Pin7；CO2 板堵 Pin1/5/6", COL["warn"]),
        ("严禁反插：", "180° 反插会把 5V 灌入 SCL，务必对齐左上 Pin1！", COL["warn"]),
    ]
    ly = by + 28
    for k, v, c in lines:
        svg.text(bx + 466, ly, k, fill=COL["text"], size=12, weight="bold")
        svg.text(bx + 580, ly, v, fill=c, size=12)
        ly += 25

    # ---------------- 外壳开孔对照
    y += 150
    svg.text(30, y, "④ 外壳开孔对照（打好的外壳上的孔）",
             fill=COL["note"], size=17, weight="bold")
    y += 22
    svg.rect(30, y, W - 60, 30, fill="#1a1d24", stroke="#3a3f4a", sw=1)
    for h, x in (("开孔", 40), ("位置", 240), ("尺寸", 560), ("对应元件", 820)):
        svg.text(x, y + 20, h, fill=COL["title"], size=13, weight="bold")
    y += 30
    for name, pos, size, elem in CUTOUTS:
        svg.rect(30, y, W - 60, 32, fill="#16181d", stroke="#2a2f3a", sw=1)
        svg.text(40, y + 21, name, fill=COL["text"], size=12, weight="bold")
        svg.text(240, y + 21, pos, fill=COL["text"], size=12)
        svg.text(560, y + 21, size, fill=COL["pin"], size=12)
        svg.text(820, y + 21, elem, fill=COL["dim"], size=12)
        y += 32

    # ---------------- 装配顺序
    y += 24
    svg.rect(30, y, W - 60, 108, fill="#1a1d24", stroke=COL["power"],
             sw=1.5, rx=6)
    svg.text(46, y + 24, "⑤ 装配顺序（5 分钟）", fill=COL["power"], size=14,
             weight="bold")
    steps = [
        "1. PCB 落入底壳 4 个螺柱，4 颗 M2×5 自攻从板面往下锁入螺柱（正反两面均无外露螺丝孔）",
        "2. 0.96\" OLED 模块核对 GND-VCC-SCL-SDA 丝印后正放直插顶沿 J2 排母（内腔高 20.2mm 免剪脚）",
        "3. 顶盖四边卡扣对准底壳顶部卡槽垂直压下（\"咔哒\"锁紧，磁吸竖挂墙面不会脱落）",
        "4. 4 颗 Ø6×2 磁铁压进背面槽上墙，或掰开 4 颗连体脚垫贴底桌面平放",
    ]
    for i, st in enumerate(steps):
        svg.text(46, y + 46 + i * 17, st, fill=COL["text"], size=11)

    svg.save(os.path.join(OUT, "wiring.svg"))

    with open(os.path.join(OUT, "wiring.json"), "w", encoding="utf-8") as f:
        json.dump({
            "wiring": [{"name": n, "ref": r, "pins": p, "connect": w,
                        "color": c, "note": nt}
                       for n, r, p, w, c, nt in WIRING],
            "cutouts": [{"name": n, "position": p, "size": s, "element": e}
                        for n, p, s, e in CUTOUTS],
        }, f, ensure_ascii=False, indent=2)

    print(f"  wiring.svg + .png  {W}x{H}")
    print(f"  接线 {len(WIRING)} 项，开孔 {len(CUTOUTS)} 项")


if __name__ == "__main__":
    main()
