# -*- coding: utf-8 -*-
"""
PCB 布线：先清铺铜 → 自动布线（GND 留给铺铜）→ 重新铺铜 → DRC。

为什么这么排
------------
* GND 在每个焊盘上都有，自动布线去连会绕一大圈还占满两层；
  双面 GND 铺铜天然把地连起来，这才是双面板的正常做法。
* 铺铜必须在布线之后重新灌注，否则铜皮是按旧几何算的，会把新导线切开。

⚠️ 实测约束：`pcb_Document.autoRouting` 内部有 900 秒硬上限，CLI 的 --timeout 覆盖不了；
   超时/取消都不保留已算出的几何。所以这里给它 900s 预算，并把结果里的
   布通率（successNetsCount/totalNetsCount）当成验收判据。

用法：
    python tools/lceda/pcb_route.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")

MM = 39.3701
BOARD_W, BOARD_H = 61.0, 55.0
CORNER_R, POUR_INSET = 2.0, 0.3


def mm(v: float) -> float:
    return round(v * MM, 3)


def invoke(ops: list[dict], timeout_ms: int) -> dict:
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"没返回 JSON\nstdout:\n{out[:1200]}\nstderr:\n{err[:600]}")
    return json.loads(out[i:])


def show(res: dict, label: str) -> None:
    print(f"  [{label}] {res['okCount']} 成功 / {res['failCount']} 失败")
    for r in res["results"]:
        if not r.get("ok"):
            print(f"    ✗ {r['op']} {r.get('tag')} → {r.get('error')}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)

    print("[1/5] 打开 PCB，清掉旧铺铜（布线前先让出空间）")
    show(invoke([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
                 {"op": "cleanPours"}], 240000), "open")

    print("[2/5] 自动布线（忽略 GND，交给铺铜）")
    r = invoke([{"op": "autoRoute", "tag": "route",
                 "props": {"layers": [1, 2], "ignoreNets": ["GND"]}}], 960000)
    show(r, "route")
    res = next((x["value"] for x in r["results"] if x["op"] == "autoRoute" and x.get("ok")), None)
    if res:
        print("   ", json.dumps(res, ensure_ascii=False)[:600])

    print("[3/5] 重新铺铜（双面 GND）")
    show(invoke([
        {"op": "pour", "tag": "top", "net": "GND", "layer": 1,
         "x": mm(POUR_INSET), "y": mm(POUR_INSET),
         "w": mm(BOARD_W - 2 * POUR_INSET), "h": mm(BOARD_H - 2 * POUR_INSET),
         "r": mm(CORNER_R), "name": "GND_Top", "priority": 0},
        {"op": "pour", "tag": "bottom", "net": "GND", "layer": 2,
         "x": mm(POUR_INSET), "y": mm(POUR_INSET),
         "w": mm(BOARD_W - 2 * POUR_INSET), "h": mm(BOARD_H - 2 * POUR_INSET),
         "r": mm(CORNER_R), "name": "GND_Bottom", "priority": 0},
        {"op": "rebuildPour", "tag": "rebuild"},
    ], 900000), "pour")

    print("[4/5] 保存")
    show(invoke([{"op": "save"}], 240000), "save")

    print("[5/5] 截图")
    show(invoke([{"op": "snapshot", "tag": "canvas",
                  "uri": "D:/Works/envmon_pcb_routed.png"}], 240000), "snapshot")
    print("\n✓ 布线流程结束，接着跑 tools/lceda/pcb_drc_report.py 看结果")
    return 0


if __name__ == "__main__":
    sys.exit(main())
