# -*- coding: utf-8 -*-
"""逐条飞线定向补线：读飞线 → 对每一对补一段走线 → 写回 → 重算 → 循环。

为什么这么做：整网 MST 布线时，一个大网络（GND 64 个焊盘）只要有一条腿布不通，
其余部分就可能被牵连；而飞线给出的是**当前真实还差哪几对**，逐条补是收敛的。
每轮补完都重算飞线，直到 0 或不再减少。

用法：
    python tools/lceda/route_close.py --rounds 4
    python tools/lceda/route_close.py --dry       只算不写
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import route_grid as R  # noqa: E402

PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")
RAT = os.path.join(HERE, "pcb_ratlines.js")
INV = os.path.join(HERE, "pad_inventory.json")


def run_js(js, args=None, timeout_ms=600000):
    cmd = [sys.executable, LCEDA, "js", js]
    if args is not None:
        cmd += ["--args", json.dumps(args, ensure_ascii=False, separators=(",", ":"))]
    cmd += ["--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:600])
    return json.loads(out[i:])


def ops(lst, timeout_ms=600000):
    return run_js(APPLY, {"ops": lst}, timeout_ms)


def ratlines():
    """返回 [(net, (x1,y1), (x2,y2)), ...]"""
    proj = json.load(open(PROJ, encoding="utf-8"))
    ops([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
         {"op": "activateDoc", "tabId": proj["pcbUuid"] + "@" + proj["projectId"]},
         {"op": "startRatline"}])
    d = run_js(RAT, None, 300000)
    out = []
    for it in d.get("items") or []:
        s, e = it.get("start"), it.get("end")
        if not s or not e:
            continue
        out.append((it.get("net"), (s["x"], s["y"]), (e["x"], e["y"])))
    return out, d.get("total"), d.get("byNet") or {}


def dump_traces():
    """读回板上已有走线（用来当障碍，避免补的线压到已有线）。"""
    d = run_js(os.path.join(HERE, "pcb_dump_traces.js"), None, 300000)
    return d.get("traces") or [], d.get("vias") or []


def seg_point_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def violates_traces(segs, traces, default_w=R.DEFAULT_WIDTH):
    """新走线是否压到已有走线（不同网络、同层）。

    只校验焊盘是不够的：直连段上线后把 Safe Spacing 从 8 抬到 29，
    全是因为它横穿了别的网络的走线。
    """
    for s in segs:
        net, L = s["net"], int(s["layer"])
        w2 = float(s.get("width") or default_w) / 2.0
        length = math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"])
        steps = max(1, int(length / (R.CELL * 0.5)))
        for t in traces:
            if (t.get("net") or "").strip() == net:
                continue
            if int(t.get("layer") or 0) != L:
                continue
            need = w2 + float(t.get("w") or default_w) / 2.0 + R.CLEAR + R.EPS
            # 粗筛：包围盒相距太远就跳过
            if (min(s["x1"], s["x2"]) - max(t["x1"], t["x2"]) > need
                    or min(t["x1"], t["x2"]) - max(s["x1"], s["x2"]) > need
                    or min(s["y1"], s["y2"]) - max(t["y1"], t["y2"]) > need
                    or min(t["y1"], t["y2"]) - max(s["y1"], s["y2"]) > need):
                continue
            for k in range(steps + 1):
                px = s["x1"] + (s["x2"] - s["x1"]) * k / steps
                py = s["y1"] + (s["y2"] - s["y1"]) * k / steps
                if seg_point_dist(px, py, t["x1"], t["y1"], t["x2"], t["y2"]) < need:
                    return True
    return False


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--max-per-round", type=int, default=30)
    a = ap.parse_args()

    inv = json.load(open(INV, encoding="utf-8"))
    src = inv["boardLine"]["src"]
    board = (float(src[3]), float(src[4]))
    pads = inv["pads"]

    for rnd in range(1, a.rounds + 1):
        items, total, by_net = ratlines()
        print(f"\n=== 第 {rnd} 轮：飞线 {total} 条 ===")
        for n, c in sorted(by_net.items(), key=lambda kv: -kv[1]):
            print(f"   {n:<12} {c}")
        if not items:
            print("飞线为 0，收工")
            return 0

        g = R.build_grid(pads, board)

        # 已有走线当障碍（只封，不重画）
        traces, vias = dump_traces()
        for t in traces:
            net = (t.get("net") or "").strip()
            if not net:
                continue
            w = float(t.get("w") or R.DEFAULT_WIDTH)
            ring = max(1, int(math.ceil((w / 2 + R.CLEAR + R.EPS) / R.CELL)))
            # 用两端点连成的直线封格
            path = [(g.cell_of(t["x1"], t["y1"])[0],
                     g.cell_of(t["x1"], t["y1"])[1], int(t["layer"])),
                    (g.cell_of(t["x2"], t["y2"])[0],
                     g.cell_of(t["x2"], t["y2"])[1], int(t["layer"]))]
            # 沿线取点，逐点封
            (i1, j1, L), (i2, j2, _L2) = path
            steps = max(abs(i2 - i1), abs(j2 - j1), 1)
            pts = [(int(round(i1 + (i2 - i1) * k / steps)),
                    int(round(j1 + (j2 - j1) * k / steps)), L)
                   for k in range(steps + 1)]
            g.block_own(net, pts, ring=ring)
        for v in vias:
            g.block_via((v.get("net") or "").strip() or "?",
                        float(v["x"]), float(v["y"]))
        new_ops, done = [], 0
        for net, p1, p2 in items[: a.max_per_round]:
            n = (net or "").strip()
            if not n:
                continue
            width = R.width_of(n)
            s = (g.cell_of(p1[0], p1[1])[0], g.cell_of(p1[0], p1[1])[1], 1)
            e = (g.cell_of(p2[0], p2[1])[0], g.cell_of(p2[0], p2[1])[1], 1)
            g.leg_ok = set()
            path = R.astar(g, s, e, n)
            if not path:
                s2 = (s[0], s[1], 2)
                e2 = (e[0], e[1], 2)
                path = R.astar(g, s2, e2, n)
            segs, vs = ([], [])
            if path:
                segs, vs = R.path_to_segments(g, path, n, width)

            if not segs:
                # 「同格飞线」：两端落在同一格（或 A* 只走了一步换层），
                # path_to_segments 输出 0 段，于是以前什么都没画，飞线数就不动了。
                # 这里直接在两个真实端点之间补一段 L 形短线 —— 两端都在本网络
                # 焊盘上，属于合法短跳；仍然要过出口校验，压到别人焊盘就换一种 L。
                #
                # ⚠️ 校验要用**真实端点坐标**而不是格中心，并且只查"别的网络的焊盘"：
                # 极短飞线（如 3V3 (2091.5,1097.4)→(2089.5,1094.5)，只差 3mil）的两端
                # 都在本网络自己的焊盘上，按 31mil 间距去查会把本网络焊盘自己判成冲突。
                for swap in (False, True):
                    a1, b1 = (p1, p2) if not swap else (p2, p1)
                    cand = []
                    if abs(a1[1] - b1[1]) > 0.01:
                        cand.append({"net": n, "layer": 1, "x1": a1[0], "y1": a1[1],
                                     "x2": a1[0], "y2": b1[1], "width": width})
                    if abs(a1[0] - b1[0]) > 0.01:
                        cand.append({"net": n, "layer": 1,
                                     "x1": a1[0], "y1": b1[1],
                                     "x2": b1[0], "y2": b1[1], "width": width})
                    if not cand:
                        continue
                    _bad, off2 = R.validate_segments(cand, pads)
                    if off2:
                        continue
                    if violates_traces(cand, traces):
                        continue
                    segs = cand
                    break
                # L 形两个方向都不通时，退一步：直接连直线（两端都在本网络焊盘上，
                # 斜线在 EDA 里合法，只是 DRC 可能报角度；先保证连通）
                if not segs:
                    cand = [{"net": n, "layer": 1, "x1": p1[0], "y1": p1[1],
                             "x2": p2[0], "y2": p2[1], "width": width}]
                    _bad, off2 = R.validate_segments(cand, pads)
                    if not off2 and not violates_traces(cand, traces):
                        segs = cand
            if not segs:
                print(f"   ✗ {n} {p1}→{p2} 补不通")
                # 诊断：为什么 L 形和直线都不通
                cand = [{"net": n, "layer": 1, "x1": p1[0], "y1": p1[1],
                         "x2": p2[0], "y2": p2[1], "width": width}]
                _b, _o = R.validate_segments(cand, pads)
                if _o:
                    print(f"       直线压到: {sorted(_b.get(n, []))}")
                elif violates_traces(cand, traces):
                    print("       直线撞已有走线")
                continue
            ok, offenders = R.validate_segments(segs, pads)
            if offenders:
                print(f"   ✗ {n} {p1}→{p2} 补出来会压到别的焊盘，跳过")
                continue
            for sg in segs:
                new_ops.append({"op": "trace", "net": n, "layer": sg["layer"],
                                "x1": sg["x1"], "y1": sg["y1"],
                                "x2": sg["x2"], "y2": sg["y2"],
                                "width": sg.get("width") or width})
            for v in vs:
                new_ops.append({"op": "via", "net": n, "x": v["x"], "y": v["y"],
                                "hole": R.VIA_HOLE, "dia": R.VIA_DIA})
            ring = max(1, int(math.ceil((width / 2 + R.CLEAR + R.EPS) / R.CELL)))
            if path:
                g.block_own(n, path, ring=ring)
            else:
                # 直接补的 L 形短线也要占位，避免后面的飞线压在它上面
                for sg in segs:
                    c1 = g.cell_of(sg["x1"], sg["y1"])
                    c2 = g.cell_of(sg["x2"], sg["y2"])
                    steps = max(abs(c2[0] - c1[0]), abs(c2[1] - c1[1]), 1)
                    pts = [(int(round(c1[0] + (c2[0] - c1[0]) * k / steps)),
                            int(round(c1[1] + (c2[1] - c1[1]) * k / steps)), 1)
                           for k in range(steps + 1)]
                    g.block_own(n, pts, ring=ring)
            for v in vs:
                g.block_via(n, v["x"], v["y"])
            done += 1

        print(f"   本轮补上 {done} 条连接，产生 {len(new_ops)} 个操作")
        if a.dry or not new_ops:
            if not new_ops:
                print("   没有可补的，停止")
            return 0
        ops([{"op": "openDoc", "docUuid":
              json.load(open(PROJ, encoding="utf-8"))["pcbUuid"]}] + new_ops +
            [{"op": "save"}], 900000)
    return 0


if __name__ == "__main__":
    sys.exit(main())
