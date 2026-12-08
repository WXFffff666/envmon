# -*- coding: utf-8 -*-
"""
在嘉立创 EDA 专业版里把 EnvMon 的 PCB 做出来：板框 → 安装孔 → 摆放 → 铺铜 → DRC。

坐标一致性
----------
摆放坐标**必须**沿用 `hardware/out/placement.csv`（单位 mm，原点在板左下角），
因为外壳 STL 就是按这份坐标设计的——改了 PCB 位置，壳就装不上。
PCB 接口要 mil，所以统一乘 MM=39.3701。

摆放为什么要迭代
----------------
`placement.csv` 给的是器件**中心**（Mid X/Y），而 `pcb_PrimitiveComponent.modify`
设的是**锚点**。锚点偏哪取决于封装原点，不能硬编码。
所以先按中心放一次，回读器件真实 BBox 求中心，再补一次差值；两轮足够收敛。

用法：
    python tools/lceda/pcb_build.py --dry      # 只打印计划
    python tools/lceda/pcb_build.py            # 真做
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
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")
EXPORT_DIR = os.path.join(ROOT, "hardware", "out")

MM = 39.3701


def mm(v: float) -> float:
    return round(v * MM, 3)


# ---------------------------------------------------------------- 板级参数
BOARD_W = 61.0
BOARD_H = 55.0
CORNER_R = 2.0
HOLE_D = 3.2
HOLE_INSET = 2.5
POUR_INSET = 0.3        # 铺铜比板框内缩，避免贴边

BATCH_CHARS = 3500


# ---------------------------------------------------------------- CLI
def invoke(ops: list[dict], timeout_ms: int = 240000) -> dict:
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 120)
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"CLI 没返回 JSON\nstdout:\n{out[:1200]}\nstderr:\n{err[:800]}")
    return json.loads(out[i:])


def batched(ops: list[dict]):
    cur, size = [], 0
    for op in ops:
        n = len(json.dumps(op, ensure_ascii=False, separators=(",", ":"))) + 1
        if cur and size + n > BATCH_CHARS:
            yield cur
            cur, size = [], 0
        cur.append(op)
        size += n
    if cur:
        yield cur


def run(ops: list[dict], label: str, timeout_ms: int = 240000) -> list[dict]:
    res_all, fails = [], []
    for k, batch in enumerate(batched(ops), 1):
        r = invoke(batch, timeout_ms)
        res_all.extend(r["results"])
        for item in r["results"]:
            if not item.get("ok"):
                fails.append(f"  · {item['op']} {item.get('tag')} → {item.get('error')}")
        print(f"  [{label}] 批 {k}: {r['okCount']} 成功 / {r['failCount']} 失败")
    if fails:
        raise RuntimeError(f"[{label}] {len(fails)} 条失败：\n" + "\n".join(fails[:30]))
    return res_all


# ---------------------------------------------------------------- 摆放表
def load_placement() -> dict[str, tuple[float, float, float]]:
    rows = {}
    # placement.csv 带 UTF-8 BOM（Excel 友好），必须用 utf-8-sig 否则表头键名带 \ufeff
    with open(PLACE_CSV, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            des = row["Designator"].strip()
            rows[des] = (float(row["Mid X"]), float(row["Mid Y"]),
                         float(row.get("Rotation") or 0))
    return rows


# ---------------------------------------------------------------- 主流程
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--skip-pour", action="store_true")
    ap.add_argument("--skip-drc", action="store_true")
    a = ap.parse_args()

    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)
    place = load_placement()
    targets = {k: v for k, v in place.items() if k != "OLED"}   # OLED 是插在 J2 上的模块
    print(f"PCB {proj['pcbName']} · 板框 {BOARD_W}×{BOARD_H} R{CORNER_R} · "
          f"摆放 {len(targets)} 个器件（沿用 placement.csv，与外壳一致）")

    if a.dry:
        for k, (x, y, r) in sorted(targets.items()):
            print(f"  {k:<4} ({x:5.1f},{y:5.1f}) mm  rot={r:g}")
        return 0

    print("\n[1/7] 打开 PCB，设为双面")
    run([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
         {"op": "copperLayers", "layers": 2}], "open")

    print("[1b] 清理上一轮的板框 / 安装孔 / 禁布区 / 铺铜（保证可重复构建）")
    run([{"op": "cleanPours"}, {"op": "cleanKeepouts"}, {"op": "cleanOutline"}, {"op": "cleanHoles"}], "clean")

    print("[2/7] 画板框（圆角矩形，BOARD_OUTLINE 层）+ U1 天线双面禁铜禁布线区")
    run([
        {"op": "outline", "tag": "board", "x": 0, "y": 0,
         "w": mm(BOARD_W), "h": mm(BOARD_H), "r": mm(CORNER_R), "layer": 11},
        {"op": "keepout", "tag": "u1_ant", "x": 0, "y": mm(10.0),
         "w": mm(5.8), "h": mm(15.0), "r": 0, "layer": 12,
         "rules": [5, 6, 7], "name": "U1_Antenna_Keepout"},
    ], "outline")

    print(f"[3/7] 打 {4} 个 Ø{HOLE_D} 安装孔（非金属化，孔心距边 {HOLE_INSET}mm）")
    xs = (HOLE_INSET, BOARD_W - HOLE_INSET)
    ys = (HOLE_INSET, BOARD_H - HOLE_INSET)
    run([{"op": "hole", "tag": f"H{i}", "x": mm(x), "y": mm(y), "d": mm(HOLE_D)}
         for i, (x, y) in enumerate([(x, y) for x in xs for y in ys], 1)], "holes")

    print("[4/7] 摆放器件（第 1 轮：按中心目标当锚点）")
    run([{"op": "move", "tag": ref, "designator": ref,
          "x": mm(x), "y": mm(y), "rotation": r}
         for ref, (x, y, r) in targets.items()], "move1")

    # ---- 回读真实中心与当前锚点，按「锚点 += 目标 - 实测中心」逐步收敛
    for it in (1, 2, 3):
        print(f"[5/7] 中心校正 第 {it} 轮")
        res_b = run([{"op": "bbox", "tag": ref, "refs": [ref]} for ref in targets], f"bbox{it}")
        res_a = run([{"op": "anchors", "tag": "all", "refs": list(targets)}], f"anchor{it}")
        centers = {r["tag"]: r["value"] for r in res_b}
        anchors = (res_a[0]["value"] or {})
        fix, worst = [], 0.0
        for ref, (tx, ty, _r) in targets.items():
            bb = centers.get(ref)
            an = anchors.get(ref)
            if not bb or not an:
                continue
            cx = (bb["minX"] + bb["maxX"]) / 2
            cy = (bb["minY"] + bb["maxY"]) / 2
            dx, dy = mm(tx) - cx, mm(ty) - cy      # 中心还差多少
            worst = max(worst, abs(dx), abs(dy))
            if abs(dx) > 2 or abs(dy) > 2:         # 2 mil 以内收工
                fix.append({"op": "move", "tag": ref, "designator": ref,
                            "x": round(an["x"] + dx, 3), "y": round(an["y"] + dy, 3),
                            "rotation": an.get("rotation")})
        print(f"  最大偏差 {worst:.1f} mil，需修正 {len(fix)} 个")
        if not fix:
            break
        run(fix, f"fix{it}")

    if not a.skip_pour:
        print("[6/7] 双面 GND 铺铜")
        run([
            {"op": "pour", "tag": "top", "net": "GND", "layer": 1,
             "x": mm(POUR_INSET), "y": mm(POUR_INSET),
             "w": mm(BOARD_W - 2 * POUR_INSET), "h": mm(BOARD_H - 2 * POUR_INSET),
             "r": mm(CORNER_R), "name": "GND_Top", "priority": 0, "preserveSilos": False},
            {"op": "pour", "tag": "bottom", "net": "GND", "layer": 2,
             "x": mm(POUR_INSET), "y": mm(POUR_INSET),
             "w": mm(BOARD_W - 2 * POUR_INSET), "h": mm(BOARD_H - 2 * POUR_INSET),
             "r": mm(CORNER_R), "name": "GND_Bottom", "priority": 0, "preserveSilos": False},
            {"op": "rebuildPour", "tag": "rebuild"},
        ], "pour", timeout_ms=600000)

    print("[7/7] 保存 + DRC + 截图")
    run([{"op": "save"}], "save")
    drc_ok = True
    drc_n = 0
    if not a.skip_drc:
        res = run([{"op": "drc", "verbose": True}], "drc", timeout_ms=600000)
        v = res[0]["value"]
        if isinstance(v, dict):
            drc_n = int(v.get("totalCount") or 0)
            drc_ok = (v.get("state") != "failed") and drc_n == 0
            print(f"  DRC state={v.get('state')} totalCount={drc_n}")
            from collections import Counter
            for k, n in Counter(x.get("errorType") for x in (v.get("violations") or [])).most_common():
                print(f"    {k:<18} {n}")
            with open(os.path.join(HERE, "drc_last.json"), "w", encoding="utf-8") as f:
                json.dump(v, f, ensure_ascii=False, indent=1)
        else:
            drc_ok = False
            print("  DRC 返回形状异常:", json.dumps(v, ensure_ascii=False)[:400])

    run([{"op": "snapshot", "tag": "canvas",
          "uri": "D:/Works/envmon_pcb_canvas.png"}], "snapshot")
    if not drc_ok:
        # 以前这里无论 DRC 怎样都 print("✓ 构建完成") 并 return 0，
        # 于是"PCB 构建成功"和"DRC failed / 132 条违规"能同时出现，下游会当真。
        print(f"\n✗ PCB 构建完成但 DRC 未通过（{drc_n} 条违规），不能视为可用")
        print("  加 --skip-drc 只跳过检查，不会把这块板变成可下单状态")
        return 1
    print("\n✓ PCB 构建完成，DRC 通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
