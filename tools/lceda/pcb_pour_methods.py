# -*- coding: utf-8 -*-
"""分别用 45grid / 90grid / solid 三种填充方式建覆铜，落盘后读 pourFill 长度。

判据不是 API 返回值（都返回 ok），而是 .epcb2 里 POURED 记录的 `pourFill` 数组长度。
空数组 = 一点铜都没算出来。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")
PCB_FILE = r"D:\Works\环境监测器 EnvMon-v3\pcb\PCB-EnvMon.epcb2"
MM = 39.3701


def mm(v):
    return round(v * MM, 3)


def ops(lst, timeout_ms=600000):
    arg = json.dumps({"ops": lst}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def last_poured_fill_sizes(n=4):
    """读文件里最后 n 条 POURED 的 pourFill 长度。"""
    sizes = []
    for raw in open(PCB_FILE, encoding="utf-8").read().splitlines():
        if "||" not in raw:
            continue
        o, i = raw.split("||", 1)
        try:
            o = json.loads(o)
            i = json.loads(i.rstrip("|")) if i.strip("|") else None
        except Exception:
            continue
        if o.get("type") != "POURED" or not isinstance(i, dict):
            continue
        pf = i.get("pourFill")
        sizes.append((o.get("ticket"), len(pf) if isinstance(pf, list) else -1))
    return sizes[-n:]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    proj = json.load(open(PROJ, encoding="utf-8"))
    pcb = proj["pcbUuid"]
    tab = pcb + "@" + proj["projectId"]

    for method in ("45grid", "90grid", "solid"):
        print(f"\n=== 填充方式 {method} ===")
        r = ops([{"op": "openDoc", "docUuid": pcb},
                 {"op": "activateDoc", "tabId": tab},
                 {"op": "cleanPours"},
                 {"op": "pour", "net": "GND", "layer": 1, "fillMethod": method,
                  "x": mm(0.3), "y": mm(0.3), "w": mm(60.4), "h": mm(54.4),
                  "r": mm(2.0), "name": "GND_Top", "priority": 0, "lineWidth": 8},
                 {"op": "pour", "net": "GND", "layer": 2, "fillMethod": method,
                  "x": mm(0.3), "y": mm(0.3), "w": mm(60.4), "h": mm(54.4),
                  "r": mm(2.0), "name": "GND_Bottom", "priority": 0, "lineWidth": 8},
                 {"op": "rebuildEachPour"},
                 {"op": "save"}], 900000)
        bad = [it for it in r["results"] if not it.get("ok")]
        print(f"  ok={r['okCount']} fail={r['failCount']}")
        for it in bad:
            print("   ✗", it["op"], str(it.get("error"))[:160])
        print("  落盘后最后几条 POURED 的 pourFill 长度:", last_poured_fill_sizes())


if __name__ == "__main__":
    main()
