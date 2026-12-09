# -*- coding: utf-8 -*-
"""
扩展板板框 DXF（燃气板 / CO₂ 板）。

两个板子外形不同、接口键位不同，防止插错：
  燃气板 GAS  : 30 x 25 mm，2x4P 排针，Pin1 方焊盘
  CO₂ 板 CO2  : 25 x 20 mm，1x4P 排针

用 ezdxf 生成 R2000，单位 mm，和主板 board_outline.dxf 同一套规范。
"""
import os
import sys
import math

HERE = os.path.dirname(os.path.abspath(__file__))
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

import ezdxf

BOARDS = {
    "exp_co2.dxf": {
        # STCC4 真实规格 4x3x1.2mm，J1 置右下(中心 13.5, 3.5)，插主板 J3(43,12) 后向左上方延伸不挡按键导筒
        "w": 20.0, "h": 16.0, "r": 2.0,
        "holes": [(2.0, 14.0), (18.0, 14.0)],
        "hole_r": 1.3,
        "label": "EXP-CO2 20x16 STCC4 3V3",
        "header": "2x4P 2.54 (J1 Bottom)",
        "header_at": (9.69, 2.23),
    },
    "exp_gas.dxf": {
        # MiCS-5524 30x25，J1 置右下(中心 23.0, 4.5)，插主板 J3(43,12) 后占主板 X=20..50, Y=7.5..32.5 零干涉
        "w": 30.0, "h": 25.0, "r": 2.0,
        "holes": [(2.5, 22.5), (27.5, 22.5)],
        "hole_r": 1.3,
        "label": "EXP-GAS 30x25 MiCS-5524 5V",
        "header": "2x4P 2.54 (J1 Bottom)",
        "header_at": (19.19, 3.23),
    },

}


def rounded(w, h, r, seg=20):
    pts = []

    def arc(cx, cy, a0, a1):
        for i in range(seg + 1):
            a = math.radians(a0 + (a1 - a0) * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))

    pts.append((r, 0.0)); pts.append((w - r, 0.0))
    arc(w - r, r, -90, 0)
    pts.append((w, h - r))
    arc(w - r, h - r, 0, 90)
    pts.append((r, h))
    arc(r, h - r, 90, 180)
    pts.append((0.0, r))
    arc(r, r, 180, 270)
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-9 or abs(p[1] - out[-1][1]) > 1e-9:
            out.append(p)
    return out


def build(fname, spec):
    doc = ezdxf.new("R2000", setup=True)
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.layers.add("BOARD", color=3)
    doc.layers.add("DRILL", color=1)
    doc.layers.add("NOTE", color=7)
    msp = doc.modelspace()

    w, h, r = spec["w"], spec["h"], spec["r"]
    msp.add_lwpolyline(rounded(w, h, r), close=True,
                       dxfattribs={"layer": "BOARD"})

    for cx, cy in spec["holes"]:
        msp.add_circle((cx, cy), spec["hole_r"], dxfattribs={"layer": "DRILL"})
        msp.add_line((cx - 0.7, cy), (cx + 0.7, cy), dxfattribs={"layer": "DRILL"})
        msp.add_line((cx, cy - 0.7), (cx, cy + 0.7), dxfattribs={"layer": "DRILL"})

    # 排针焊盘示意（Pin1 用方框标记）
    hx, hy = spec["header_at"]
    n = 8 if "2x4" in spec["header"] else 4
    if "2x4" in spec["header"]:
        for row in range(2):
            for col in range(4):
                px, py = hx + col * 2.54, hy + row * 2.54
                if row == 0 and col == 0:
                    msp.add_lwpolyline(
                        [(px - 1.0, py - 1.0), (px + 1.0, py - 1.0),
                         (px + 1.0, py + 1.0), (px - 1.0, py + 1.0)],
                        close=True, dxfattribs={"layer": "DRILL"})
                else:
                    msp.add_circle((px, py), 1.0, dxfattribs={"layer": "DRILL"})
    else:
        for col in range(4):
            px = hx + col * 2.54
            if col == 0:
                msp.add_lwpolyline(
                    [(px - 1.0, hy - 1.0), (px + 1.0, hy - 1.0),
                     (px + 1.0, hy + 1.0), (px - 1.0, hy + 1.0)],
                    close=True, dxfattribs={"layer": "DRILL"})
            else:
                msp.add_circle((px, hy), 1.0, dxfattribs={"layer": "DRILL"})

    msp.add_text(spec["label"], height=1.2,
                 dxfattribs={"layer": "NOTE"}).set_placement((2.0, h - 4.0))
    msp.add_text(spec["header"], height=1.0,
                 dxfattribs={"layer": "NOTE"}).set_placement((2.0, h - 6.0))

    path = os.path.join(HERE, fname)
    doc.saveas(path)
    return path, w, h, len(spec["holes"])


def main():
    print("building expansion board DXFs")
    for fname, spec in BOARDS.items():
        path, w, h, nh = build(fname, spec)
        d = ezdxf.readfile(path)
        n = len(list(d.modelspace()))
        print(f"  {fname:16s} {w:.0f}x{h:.0f} mm  {nh} holes  {n} entities  OK")


if __name__ == "__main__":
    main()
