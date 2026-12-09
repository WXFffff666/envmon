# -*- coding: utf-8 -*-
"""定位 Hole×Hole / Track×Slot Region / Track×SMD Pad 违规的具体对象。"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRC = os.path.join(HERE, "drc_last.json")
INV = os.path.join(HERE, "pad_inventory.json")

d = json.load(open(DRC, encoding="utf-8"))
inv = json.load(open(INV, encoding="utf-8"))
pads = inv["pads"]

# 焊盘按位置索引（TH 焊盘的孔也在其中）
by_xy = {}
for p in pads:
    key = (round(float(p["x"]), 0), round(float(p["y"]), 0))
    by_xy.setdefault(key, []).append(p)

viol = d.get("violations") or []

for want in ("Hole", "Slot Region", "SMD Pad"):
    print(f"\n===== 涉及 {want} 的违规 =====")
    n = 0
    for x in viol:
        t1, t2 = x.get("obj1Type"), x.get("obj2Type")
        if want not in (t1, t2):
            continue
        pos = x.get("position") or {}
        px, py = pos.get("x", 0), pos.get("y", 0)
        key = (round(px, 0), round(py, 0))
        near = by_xy.get(key) or []
        desc = "; ".join(
            f"{q.get('componentRef')}.{q['number']}(net={q.get('net') or 'NC'},"
            f"layer={q.get('layer')},hole={q.get('hole')})"
            for q in near[:4])
        print(f"  {x.get('errorType'):<16} {t1}×{t2} "
              f"pos=({px:.1f},{py:.1f}) minDist={x.get('minDistance')} "
              f"clear={x.get('clearance')}")
        if desc:
            print(f"      附近焊盘: {desc}")
        n += 1
        if n >= 22:
            print("  …")
            break
