# -*- coding: utf-8 -*-
"""诊断：为什么 CC1 / USB_DM 这种 2 焊盘网络布不通。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import route_grid as R  # noqa: E402

inv = json.load(open(os.path.join(HERE, "pad_inventory.json"), encoding="utf-8"))
board = (float(inv["boardLine"]["src"][3]), float(inv["boardLine"]["src"][4]))
pads = inv["pads"]
g = R.build_grid(pads, board)

_pad = R.DEFAULT_WIDTH / 2 + R.CLEAR
print(f"CELL={R.CELL:.3f}  CLEAR={R.CLEAR:.3f}  EPS={R.EPS}  "
      f"DEFAULT_WIDTH={R.DEFAULT_WIDTH}")
print(f"线中心到焊盘最小距离 {_pad:.2f} mil = {_pad / 39.3701:.3f} mm")
print(f"栅格 {g.nx}×{g.ny}")

for net in ("CC1", "CC2", "USB_DM", "USB_DP", "LED_STATUS", "I2C_SDA"):
    ps = [p for p in pads if (p.get("net") or "").strip() == net]
    print(f"\n--- {net}（{len(ps)} 焊盘）")
    for p in ps:
        ci, cj = g.cell_of(float(p["x"]), float(p["y"]))
        L = int(p.get("layer") or 1) if p.get("layer") != 12 else 1
        ok = R.free_for(g, L, ci, cj, net)
        hw, hh = R.pad_rect(p)
        near = sorted(g.near.get((L, ci, cj)) or [])
        print(f"  {p.get('componentRef')}.{p['number']}  ({p['x']:.1f},{p['y']:.1f}) "
              f"L={p.get('layer')} cell=({ci},{cj}) free={ok} hw={hw:.1f} hh={hh:.1f}")
        print(f"      near={near}")
        ring = []
        for dj in (-1, 0, 1):
            row = []
            for di in (-1, 0, 1):
                row.append("1" if R.free_for(g, L, ci + di, cj + dj, net) else "0")
            ring.append("".join(row))
        print("      3x3:", " / ".join(ring))
