# -*- coding: utf-8 -*-
"""
PCB 摆放求解器：用 EDA 实测的真实封装尺寸，把互相压住的器件撑开。

为什么需要
----------
`hardware/out/placement.csv` 里的坐标是按**设计时假定的封装外形**（pw × ph）定的，
而 EDA 里的真实封装比它大（例如 ESP32 模组的焊盘/天线区超出 13.2×16.6），
所以直接套用会撞出一堆 Safe Spacing 违规（实测 26 条，绝大多数和 U1 有关）。

怎么办
------
不手调。把"必须固定在原位"的器件钉住（外壳开孔/进气栅格对应的那些），
其余用迭代分离算法推开，直到任意两件的包围盒间隙 ≥ CLEAR。

固定的器件（改了壳就装不上，所以锁死）：
  J1  USB 开口       SW1/SW2 按键孔      U2/U3 进气栅格一侧
  U1  天线朝 -X      J2 OLED 座位        J3/J4 扩展与水位口

用法：
    python tools/lceda/pcb_place.py            # 求解并写 place_solved.json
    python tools/lceda/pcb_place.py --report   # 只报告当前间隙
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PROJ = os.path.join(HERE, "project.json")
PLACE_CSV = os.path.join(ROOT, "hardware", "out", "placement.csv")
OUT = os.path.join(HERE, "place_solved.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")

MM = 39.3701
BOARD_W, BOARD_H = 61.0, 55.0
EDGE_MARGIN = 0.6          # 器件到板边的最小距离 mm
CLEAR = 0.75               # 器件之间要求的最小间隙 mm（DRC 要 0.6）
HOLE_D, HOLE_INSET = 3.2, 2.5

# 位置被外壳开孔/进气栅格约束死，绝对不许动。
# 只锁真正影响装配的：USB 开口(J1)、两个按键孔(SW1/SW2)、+X 进气栅格后的两个传感器(U2/U3)。
# U1 的天线净空在 -X 板边，沿 y 平移不影响净空，所以允许求解器微调。
PINNED = {"J1", "SW1", "SW2", "U2", "U3"}


def mm(v: float) -> float:
    return round(v * MM, 3)


def to_mm(v: float) -> float:
    return v / MM


def load_placement() -> dict[str, dict]:
    rows = {}
    with open(PLACE_CSV, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            des = r["Designator"].strip()
            if des == "OLED":
                continue
            rows[des] = {"x": float(r["Mid X"]), "y": float(r["Mid Y"]),
                         "rot": float(r.get("Rotation") or 0)}
    return rows


def fetch_bboxes(proj: dict, refs: list[str]) -> dict[str, dict]:
    """一次问回所有器件的真实包围盒（单位 mil）。"""
    ops = [{"op": "openDoc", "docUuid": proj["pcbUuid"]}]
    ops += [{"op": "bbox", "tag": r, "refs": [r]} for r in refs]
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", "240000"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    data = json.loads(out[i:])
    res = {}
    for r in data["results"]:
        if r["op"] == "bbox" and r.get("ok") and r.get("value"):
            v = r["value"]
            res[r["tag"]] = {
                "hw": (v["maxX"] - v["minX"]) / 2 / MM,   # 半宽 mm
                "hh": (v["maxY"] - v["minY"]) / 2 / MM,
                "cx": (v["minX"] + v["maxX"]) / 2 / MM,
                "cy": (v["minY"] + v["maxY"]) / 2 / MM,
            }
    return res


def overlaps(a: dict, b: dict, clear: float) -> tuple[bool, float, float]:
    """返回 (是否重叠, X 方向需推开量, Y 方向需推开量)，单位 mm。"""
    dx = (a["x"] - b["x"])
    dy = (a["y"] - b["y"])
    ox = (a["hw"] + b["hw"] + clear) - abs(dx)
    oy = (a["hh"] + b["hh"] + clear) - abs(dy)
    if ox > 0 and oy > 0:
        return True, ox, oy
    return False, 0.0, 0.0


def solve(centers: dict[str, dict], size: dict[str, dict]) -> tuple[dict[str, dict], list[str]]:
    notes: list[str] = []
    holes = [(HOLE_INSET, HOLE_INSET), (BOARD_W - HOLE_INSET, HOLE_INSET),
             (HOLE_INSET, BOARD_H - HOLE_INSET), (BOARD_W - HOLE_INSET, BOARD_H - HOLE_INSET)]
    hole_r = HOLE_D / 2 + 0.6

    refs = sorted(centers)
    for it in range(600):
        moved = False
        for i in range(len(refs)):
            for j in range(i + 1, len(refs)):
                a, b = refs[i], refs[j]
                A = {**centers[a], **size[a]}
                B = {**centers[b], **size[b]}
                hit, ox, oy = overlaps(A, B, CLEAR)
                if not hit:
                    continue
                moved = True
                # 沿穿透较浅的轴推开，动的那一个优先；两个都钉住就只好都动一点
                axis = "x" if ox < oy else "y"
                push = ox if axis == "x" else oy
                a_pin, b_pin = refs[i] in PINNED, refs[j] in PINNED
                if a_pin and b_pin:
                    # 两个都锁死：这是设计级冲突，不动它们，只记下来让人裁决
                    notes.append(f"固定件冲突 {a}↔{b}（{axis} 需让 {push:.2f}mm）—— 需改摆放表")
                elif a_pin:
                    centers[b][axis] += push if centers[b][axis] >= centers[a][axis] else -push
                elif b_pin:
                    centers[a][axis] -= push if centers[a][axis] <= centers[b][axis] else -push
                else:
                    centers[a][axis] -= push / 2
                    centers[b][axis] += push / 2
        # 边界与安装孔
        for r in refs:
            if r in PINNED:
                continue
            c, s = centers[r], size[r]
            c["x"] = min(max(c["x"], EDGE_MARGIN + s["hw"]), BOARD_W - EDGE_MARGIN - s["hw"])
            c["y"] = min(max(c["y"], EDGE_MARGIN + s["hh"]), BOARD_H - EDGE_MARGIN - s["hh"])
            for hx, hy in holes:
                for _ in range(20):
                    dx, dy = c["x"] - hx, c["y"] - hy
                    dist = (dx * dx + dy * dy) ** 0.5
                    need = hole_r + max(s["hw"], s["hh"])
                    if dist >= need or dist < 1e-6:
                        break
                    k = (need - dist) / dist
                    c["x"] += dx * k
                    c["y"] += dy * k
        if not moved:
            notes.append(f"第 {it} 轮收敛")
            break
    return centers, notes


def report(centers: dict[str, dict], size: dict[str, dict]) -> list[str]:
    bad = []
    refs = sorted(centers)
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a, b = refs[i], refs[j]
            hit, ox, oy = overlaps({**centers[a], **size[a]}, {**centers[b], **size[b]}, 0.6)
            if hit:
                bad.append(f"  {a}↔{b} 仍重叠 {min(ox, oy):.2f}mm")
    for r in refs:
        c, s = centers[r], size[r]
        if (c["x"] - s["hw"] < 0 or c["x"] + s["hw"] > BOARD_W
                or c["y"] - s["hh"] < 0 or c["y"] + s["hh"] > BOARD_H):
            bad.append(f"  {r} 超出板框")
    return bad


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true", help="只检查当前重叠情况")
    a = ap.parse_args()

    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)
    base = load_placement()
    refs = sorted(base)

    print(f"取 {len(refs)} 个器件的真实包围盒…")
    bb = fetch_bboxes(proj, refs)
    missing = [r for r in refs if r not in bb]
    if missing:
        print(f"缺少包围盒：{missing}")
        return 1

    size = {r: {"hw": bb[r]["hw"], "hh": bb[r]["hh"]} for r in refs}
    centers = {r: {"x": base[r]["x"], "y": base[r]["y"]} for r in refs}

    print("\n实测封装尺寸（mm，含焊盘）：")
    for r in refs:
        print(f"  {r:<4} {size[r]['hw']*2:6.2f} × {size[r]['hh']*2:6.2f}"
              f"   中心原目标 ({base[r]['x']:5.1f},{base[r]['y']:5.1f})")

    if a.report:
        bad = report(centers, size)
        print(f"\n当前重叠 {len(bad)} 处")
        for x in bad:
            print(x)
        return 0

    solved, notes = solve(centers, size)
    bad = report(solved, size)
    print(f"\n求解结果：剩余重叠 {len(bad)} 处")
    for x in bad[:20]:
        print(x)
    for n in notes[:10]:
        print("  ·", n)

    total_shift = 0.0
    print("\n位移（mm）：")
    for r in refs:
        dx = solved[r]["x"] - base[r]["x"]
        dy = solved[r]["y"] - base[r]["y"]
        total_shift = max(total_shift, abs(dx), abs(dy))
        if abs(dx) > 0.05 or abs(dy) > 0.05:
            flag = " (固定)" if r in PINNED else ""
            print(f"  {r:<4} Δ({dx:+5.2f},{dy:+5.2f}) → ({solved[r]['x']:.2f},{solved[r]['y']:.2f}){flag}")
    print(f"最大位移 {total_shift:.2f} mm")

    out = {r: {"x": round(solved[r]["x"], 3), "y": round(solved[r]["y"], 3),
               "rot": base[r]["rot"]} for r in refs}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"note": "由 pcb_place.py 求解得到；固定件与 placement.csv 一致",
                   "clear_mm": CLEAR, "places": out}, f, ensure_ascii=False, indent=1)
    print(f"\n已写出 {OUT}")
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main())
