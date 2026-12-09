# -*- coding: utf-8 -*-
"""
生成板框 DXF（R2000，mm 单位）。用 ezdxf 生成，避免手写 DXF 的子类标记缺失。

输出：
  board_outline.dxf     板框 61x55 R2 + 4 个 Ø3.2 安装孔 + 天线 Keep-Out
  board_panel.dxf       2x2 拼板（仅作可视化参考，下单用免费的 5 片单片出货，不要用这个）
"""
import os
import sys
import math

HERE = os.path.dirname(os.path.abspath(__file__))
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

import ezdxf
from ezdxf.enums import TextEntityAlignment

# 板框定义：EnvMon（61x55）+ Thermo 带屏（50x32）+ Thermo 无屏（30x26）
# 尺寸依据见 hardware/make_pcb.py 的布局自检：
#   EnvMon 61x55 —— OLED 模块 27.3mm + U1 16.6mm 必须能并排放
#   Thermo 50x32 —— OLED 27.3 + U1 16.6 + 边距 3 = 46.9 < 50
#   Thermo 无屏 30x26 —— 不焊 OLED，只需 U1 + SHT40 + USB-C
BOARDS = {
    "board_outline.dxf": {
        "w": 61.0, "h": 55.0, "r": 2.0,
        "holes": [(2.5, 2.5), (58.5, 2.5), (2.5, 52.5), (58.5, 52.5)],
        "keepout": [(0.0, 7.0), (5.0, 7.0), (5.0, 21.0), (0.0, 21.0)],
        "label": "EnvMon 61 x 55 mm",
    },
    "thermo_display_outline.dxf": {
        "w": 50.0, "h": 32.0, "r": 2.0,
        "holes": [(2.5, 2.5), (47.5, 2.5), (2.5, 29.5), (47.5, 29.5)],
        "keepout": [(0.0, 3.0), (5.0, 3.0), (5.0, 17.0), (0.0, 17.0)],
        "label": "Thermo 50 x 32 mm (with OLED)",
    },
    "thermo_headless_outline.dxf": {
        "w": 30.0, "h": 26.0, "r": 2.0,
        "holes": [(2.5, 2.5), (27.5, 2.5), (2.5, 23.5), (27.5, 23.5)],
        "keepout": [(0.0, 3.0), (5.0, 3.0), (5.0, 17.0), (0.0, 17.0)],
        "label": "Thermo 30 x 26 mm (no OLED)",
    },
}
HOLE_R = 1.6


def rounded_outline(w, h, r, seg=20):
    """逆时针圆角矩形点列（不含重复首点）"""
    pts = []
    def arc(cx, cy, a0, a1):
        for i in range(seg + 1):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append((r, 0.0))
    pts.append((w - r, 0.0))
    arc(w - r, r, -90, 0)
    pts.append((w, h - r))
    arc(w - r, h - r, 0, 90)
    pts.append((r, h))
    arc(r, h - r, 90, 180)
    pts.append((0.0, r))
    arc(r, r, 180, 270)
    # 去掉相邻重复
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    return out


def new_doc():
    doc = ezdxf.new("R2000", setup=True)
    doc.header["$INSUNITS"] = 4        # mm
    doc.header["$MEASUREMENT"] = 1     # metric
    doc.layers.add("BOARD", color=3)
    doc.layers.add("DRILL", color=1)
    doc.layers.add("KEEPOUT", color=6, linetype="DASHED")
    doc.layers.add("NOTE", color=7)
    return doc


def build_outline(path, spec):
    w, h, r = spec["w"], spec["h"], spec["r"]
    holes, keepout = spec["holes"], spec["keepout"]
    doc = new_doc()
    msp = doc.modelspace()
    pts = rounded_outline(w, h, r)
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "BOARD"})

    for cx, cy in holes:
        msp.add_circle((cx, cy), HOLE_R, dxfattribs={"layer": "DRILL"})
        msp.add_line((cx - 0.9, cy), (cx + 0.9, cy), dxfattribs={"layer": "DRILL"})
        msp.add_line((cx, cy - 0.9), (cx, cy + 0.9), dxfattribs={"layer": "DRILL"})

    msp.add_lwpolyline(keepout, close=True, dxfattribs={"layer": "KEEPOUT"})
    kx = min(p[0] for p in keepout)
    ky = sum(p[1] for p in keepout) / len(keepout)
    msp.add_text("ANTENNA KEEP-OUT 5mm", height=1.0,
                 dxfattribs={"layer": "NOTE"}).set_placement((kx + 0.3, ky))

    msp.add_text(spec["label"] + "  R2 corners  1.6mm  2-layer",
                 height=1.2, dxfattribs={"layer": "NOTE"}).set_placement((3.0, h / 2))
    msp.add_text("Mount holes 4x D3.2, inset 2.5mm",
                 height=1.2, dxfattribs={"layer": "NOTE"}).set_placement((3.0, h / 2 - 2.5))

    doc.saveas(path)
    return w, h, len(holes)


def build_panel(path):
    """2x2 拼板，仅参考；下单不要用（免费券要求单片出货）"""
    doc = new_doc()
    msp = doc.modelspace()
    GAP = 2.0
    for i in range(2):
        for j in range(2):
            ox, oy = i * (W + GAP), j * (H + GAP)
            pts = [(x + ox, y + oy) for x, y in rounded_outline(W, H, R)]
            msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "BOARD"})
            for cx, cy in HOLES:
                msp.add_circle((cx + ox, cy + oy), HOLE_R, dxfattribs={"layer": "DRILL"})
    msp.add_text("PANEL 2x2 (reference only). Free coupon requires single-piece shipment.",
                 height=1.5, dxfattribs={"layer": "NOTE"}).set_placement((0, 2 * H + GAP + 3))
    doc.saveas(path)
    print("  %-22s panel=%.0fx%.0f" % (os.path.basename(path),
                                       2 * W + GAP, 2 * H + GAP))


def verify(path):
    d = ezdxf.readfile(path)
    msp = d.modelspace()
    types = {}
    for e in msp:
        types[e.dxftype()] = types.get(e.dxftype(), 0) + 1
    print("  verify %-20s %s" % (os.path.basename(path), types))
    return d


def main():
    print("building DXF (R2000, mm)")
    for fname, spec in BOARDS.items():
        p = os.path.join(HERE, fname)
        w, h, nh = build_outline(p, spec)
        d = ezdxf.readfile(p)
        n = len(list(d.modelspace()))
        print(f"  {fname:32s} {w:.0f}x{h:.0f} mm  {nh} holes  {n} entities  OK")
    print("done")


if __name__ == "__main__":
    main()
