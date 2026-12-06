# -*- coding: utf-8 -*-
"""
生成板框 DXF（R2000，mm 单位）。用 ezdxf 生成，避免手写 DXF 的子类标记缺失。

输出：
  board_outline.dxf     板框 61x41 R2 + 4 个 Ø3.2 安装孔 + 天线 Keep-Out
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

W, H, R = 61.0, 41.0, 2.0
HOLES = [(2.5, 2.5), (58.5, 2.5), (2.5, 38.5), (58.5, 38.5)]
HOLE_R = 1.6
KEEP_OUT = [(9.0, 33.5), (36.0, 33.5), (36.0, 41.0), (9.0, 41.0)]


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


def build_outline(path):
    doc = new_doc()
    msp = doc.modelspace()
    pts = rounded_outline(W, H, R)
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "BOARD"})

    for cx, cy in HOLES:
        msp.add_circle((cx, cy), HOLE_R, dxfattribs={"layer": "DRILL"})
        msp.add_line((cx - 0.9, cy), (cx + 0.9, cy), dxfattribs={"layer": "DRILL"})
        msp.add_line((cx, cy - 0.9), (cx, cy + 0.9), dxfattribs={"layer": "DRILL"})

    msp.add_lwpolyline(KEEP_OUT, close=True, dxfattribs={"layer": "KEEPOUT"})
    msp.add_text("ANTENNA KEEP-OUT: no copper, no parts, 5mm clearance",
                 height=1.2, dxfattribs={"layer": "NOTE"}).set_placement((9.5, 35.0))

    msp.add_text("EnvMon 61 x 41 mm  R2 corners  1.6mm  2-layer",
                 height=1.2, dxfattribs={"layer": "NOTE"}).set_placement((3.0, 20.0))
    msp.add_text("Mount holes 4x D3.2, inset 2.5mm",
                 height=1.2, dxfattribs={"layer": "NOTE"}).set_placement((3.0, 17.5))

    doc.saveas(path)
    print("  %-22s entities=%d  bbox=%.1fx%.1f"
          % (os.path.basename(path), len(msp), W, H))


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
    p1 = os.path.join(HERE, "board_outline.dxf")
    p2 = os.path.join(HERE, "board_panel.dxf")
    print("building DXF (R2000, mm)")
    build_outline(p1)
    build_panel(p2)
    verify(p1)
    verify(p2)
    print("done")


if __name__ == "__main__":
    main()
