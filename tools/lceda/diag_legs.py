# -*- coding: utf-8 -*-
"""诊断：布不通的 5 个网络具体卡在哪条腿、为什么。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import route_grid as R  # noqa: E402

inv = json.load(open(os.path.join(HERE, "pad_inventory.json"), encoding="utf-8"))
board = (float(inv["boardLine"]["src"][3]), float(inv["boardLine"]["src"][4]))
pads = inv["pads"]

NETS = ("USB_DM_C", "USB_DP_C", "I2C_SDA", "VBUS", "3V3")

for net in NETS:
    g = R.build_grid(pads, board)
    ps = [p for p in pads if (p.get("net") or "").strip() == net]
    cells = [(g.cell_of(float(p["x"]), float(p["y"])),
              int(p.get("layer") if p.get("layer") != 12 else 1)) for p in ps]
    pts = [(c[0][0], c[0][1]) for c in cells]
    order = R.mst_order(pts)
    width = R.WIDTH.get(net, R.DEFAULT_WIDTH)
    print(f"\n=== {net}（{len(ps)} 焊盘，线宽 {width} mil）")
    for ai, bi in order:
        s_i, s_j = cells[ai][0]
        e_i, e_j = cells[bi][0]
        sl, el = cells[ai][1], cells[bi][1]
        path = R.astar(g, (s_i, s_j, sl), (e_i, e_j, el), net)
        a, b = ps[ai], ps[bi]
        tag = f"{a.get('componentRef')}.{a['number']}→{b.get('componentRef')}.{b['number']}"
        if path:
            print(f"  ✓ {tag:22} {len(path)} 格")
            g.block_own(net, path,
                        ring=max(1, int((width / 2 + R.CLEAR + R.EPS) / R.CELL) + 1))
            continue
        why = []
        if not R.free_for(g, sl, s_i, s_j, net):
            why.append("起点被封")
        if not R.free_for(g, el, e_i, e_j, net):
            why.append("终点被封")
        if not why:
            why.append("起终点都空但搜不到通路（中间被堵）")
        print(f"  ✗ {tag:22} {'；'.join(why)}")
        print(f"      起点 ({a['x']:.1f},{a['y']:.1f}) L{a.get('layer')} cell=({s_i},{s_j})")
        print(f"      终点 ({b['x']:.1f},{b['y']:.1f}) L{b.get('layer')} cell=({e_i},{e_j})")
        # 起终点周围 5x5
        for label, (ci, cj, L) in (("起点", (s_i, s_j, sl)), ("终点", (e_i, e_j, el))):
            rows = []
            for dj in range(-2, 3):
                row = []
                for di in range(-2, 3):
                    row.append("1" if R.free_for(g, L, ci + di, cj + dj, net) else "0")
                rows.append("".join(row))
            print(f"      {label} 5x5: {' / '.join(rows)}")
