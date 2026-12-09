# -*- coding: utf-8 -*-
"""
给还没连通的 GND 焊盘打 GND 过孔，让顶层焊盘能通过过孔接到双面铺铜。

为什么需要
----------
铺铜已经建出来了（`pourFill=1`，有铜），但 DRC 仍报 20 条 GND 焊盘 No Connection。
SMD 焊盘在顶层，铺铜按 keepSilos 建了却没和焊盘建立热焊盘连接。
打一个贯穿两层的 GND 过孔 + 一小段从焊盘到过孔的走线，焊盘→过孔→铺铜就连上了。

过孔位置怎么选
--------------
在焊盘周围一圈候选格里搜，要求：
  · 两层都离所有**其它网络**（含 NC）的焊盘够远（via_fits）
  · 两层都不撞已有走线/过孔
  · 离焊盘最近（减少跳线长度）

用法：
    python tools/lceda/pcb_gnd_vias.py --dry
    python tools/lceda/pcb_gnd_vias.py
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import route_grid as R  # noqa: E402

PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")
INV = os.path.join(HERE, "pad_inventory.json")
DRC = os.path.join(HERE, "drc_last.json")
MM = 39.3701


def ops(lst, timeout_ms=900000):
    arg = json.dumps({"ops": lst}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def dump_traces():
    cmd = [sys.executable, LCEDA, "js", os.path.join(HERE, "pcb_dump_traces.js"),
           "--timeout", "300000"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    d = json.loads(out[i:])
    return d.get("traces") or [], d.get("vias") or []


def gnd_pads_unconnected(pads):
    """DRC 报 No Connection 的 GND 焊盘。"""
    d = json.load(open(DRC, encoding="utf-8"))
    by_pos = {}
    for p in pads:
        if (p.get("net") or "").strip() != "GND":
            continue
        by_pos[(round(float(p["x"]), 1), round(float(p["y"]), 1))] = p
    out = []
    for v in d.get("violations") or []:
        if v.get("errorType") != "No Connection":
            continue
        pos = v.get("position") or {}
        key = (round(float(pos.get("x", 0)), 1), round(float(pos.get("y", 0)), 1))
        p = by_pos.get(key)
        if p and p not in out:
            out.append(p)
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--max", type=int, default=80)
    a = ap.parse_args()

    inv = json.load(open(INV, encoding="utf-8"))
    src = inv["boardLine"]["src"]
    board = (float(src[3]), float(src[4]))
    pads = inv["pads"]

    targets = gnd_pads_unconnected(pads)
    print(f"未连通的 GND 焊盘 {len(targets)} 个")
    if not targets:
        print("没有要处理的")
        return 0

    g = R.build_grid(pads, board)
    traces, vias = dump_traces()
    print(f"板上已有 {len(traces)} 段走线 / {len(vias)} 个过孔，作为障碍")

    import math
    for t in traces:
        net = (t.get("net") or "").strip()
        if not net:
            continue
        w = float(t.get("w") or R.DEFAULT_WIDTH)
        ring = max(1, int(math.ceil((w / 2 + R.CLEAR + R.EPS) / R.CELL)))
        c1 = g.cell_of(float(t["x1"]), float(t["y1"]))
        c2 = g.cell_of(float(t["x2"]), float(t["y2"]))
        steps = max(abs(c2[0] - c1[0]), abs(c2[1] - c1[1]), 1)
        pts = [(int(round(c1[0] + (c2[0] - c1[0]) * k / steps)),
                int(round(c1[1] + (c2[1] - c1[1]) * k / steps)),
                int(t.get("layer") or 1)) for k in range(steps + 1)]
        g.block_own(net, pts, ring=ring)
    for v in vias:
        g.block_via((v.get("net") or "").strip() or "?", float(v["x"]), float(v["y"]))

    plan_vias, plan_traces = [], []
    miss = []
    for p in targets[: a.max]:
        ci, cj = g.cell_of(float(p["x"]), float(p["y"]))
        found = None
        # 由近到远搜一圈候选格
        for radius in range(1, 9):
            for dj in range(-radius, radius + 1):
                for di in range(-radius, radius + 1):
                    if max(abs(di), abs(dj)) != radius:
                        continue
                    ii, jj = ci + di, cj + dj
                    if not (0 <= ii < g.nx and 0 <= jj < g.ny):
                        continue
                    if not R.free_for(g, 1, ii, jj, "GND"):
                        continue
                    if not R.via_fits(g, ii, jj, "GND"):
                        continue
                    found = (ii, jj)
                    break
                if found:
                    break
            if found:
                break
        if not found:
            # 放不下过孔（U1 的 0.8mm GND 焊盘群、J1 的 0.5mm 排针）：
            # 记下来，交给下面的 A* 直接用走线连到最近的已连通 GND 点。
            miss.append(p)
            continue
        vx, vy = g.center(*found)
        plan_vias.append({"net": "GND", "x": round(vx, 3), "y": round(vy, 3),
                          "hole": R.VIA_HOLE, "dia": R.VIA_DIA})
        px, py = float(p["x"]), float(p["y"])
        L = int(p.get("layer") or 1)
        if L == 12:
            L = 1
        plan_traces.append({"net": "GND", "layer": L,
                            "x1": round(px, 3), "y1": round(py, 3),
                            "x2": round(vx, 3), "y2": round(py, 3),
                            "width": R.DEFAULT_WIDTH})
        if abs(vy - py) > 0.01:
            plan_traces.append({"net": "GND", "layer": L,
                                "x1": round(vx, 3), "y1": round(py, 3),
                                "x2": round(vx, 3), "y2": round(vy, 3),
                                "width": R.DEFAULT_WIDTH})
        g.block_via("GND", vx, vy)

    # ---- 放不下过孔的焊盘：用 A* 从焊盘拉线到最近的"已连通 GND 焊盘"
    #
    # U1 的 GND 焊盘群（0.8mm 脚距）和 J1 的 0.5mm 排针周围放不下过孔
    # （via_fits 要求四周 8 格全空），只能走线。
    # 目标点 = 其它已经连通的 GND 焊盘里离它最近的那个。
    connected = [q for q in pads
                 if (q.get("net") or "").strip() == "GND" and q not in targets]
    routed = 0
    for p in miss:
        ci, cj = g.cell_of(float(p["x"]), float(p["y"]))
        L = int(p.get("layer") or 1)
        if L == 12:
            L = 1
        # 找最近的已连通 GND 焊盘当目标
        best, bd = None, 1e18
        for q in connected:
            qi, qj = g.cell_of(float(q["x"]), float(q["y"]))
            d = abs(qi - ci) + abs(qj - cj)
            if d < bd:
                bd, best = d, (qi, qj, int(q.get("layer") or 1))
        if not best:
            continue
        path = R.astar(g, (ci, cj, L), (best[0], best[1], 1 if best[2] == 12 else best[2]),
                       "GND")
        if not path:
            continue
        segs, vs = R.path_to_segments(g, path, "GND", R.DEFAULT_WIDTH)
        if not segs:
            continue
        _bad, off = R.validate_segments(segs, pads)
        if off:
            continue
        plan_traces.extend(segs)
        plan_vias.extend(vs)
        g.block_own("GND", path,
                    ring=max(1, int((R.DEFAULT_WIDTH / 2 + R.CLEAR + R.EPS) / R.CELL)))
        routed += 1
    print(f"  放不下过孔的 {len(miss)} 个里，走线补上 {routed} 个")

    print(f"规划 {len(plan_vias)} 个 GND 过孔 + {len(plan_traces)} 段走线；"
          f"完全补不上 {len(miss) - routed} 个")
    if a.dry:
        for v in plan_vias[:10]:
            print("   via", v)
        return 0

    lst = []
    for t in plan_traces:
        lst.append({"op": "trace", "net": t["net"], "layer": t["layer"],
                    "x1": t["x1"], "y1": t["y1"], "x2": t["x2"], "y2": t["y2"],
                    "width": t["width"]})
    for v in plan_vias:
        lst.append({"op": "via", "net": v["net"], "x": v["x"], "y": v["y"],
                    "hole": v["hole"], "dia": v["dia"]})
    lst.append({"op": "save"})

    proj = json.load(open(PROJ, encoding="utf-8"))
    r = ops([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
             {"op": "activateDoc", "tabId": proj["pcbUuid"] + "@" + proj["projectId"]}] + lst)
    print(f"写入：{r['okCount']} 成功 / {r['failCount']} 失败")
    for it in r["results"]:
        if not it.get("ok"):
            print("  ✗", it.get("op"), str(it.get("error"))[:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
