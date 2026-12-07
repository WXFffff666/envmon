# -*- coding: utf-8 -*-
"""建双面 GND 覆铜并回读真实灌注结果。

判据看 `.epcb2` 里 POURED 记录的 `pourFill` 数组长度：空数组 = 一点铜都没算出来。
API 返回值一律 ok，不能用来判断灌注成功与否。
"""

from __future__ import annotations

import argparse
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

BOARD_W, BOARD_H, CORNER_R, INSET = 61.0, 55.0, 2.0, 0.3


def mm(v):
    return round(v * MM, 3)


def ops(lst, timeout_ms=900000):
    arg = json.dumps({"ops": lst}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def last_fill_sizes(n=4):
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--fill", default="solid", choices=["solid", "45grid", "90grid"])
    ap.add_argument("--keep-silos", default="true", choices=["true", "false"])
    ap.add_argument("--no-clean", action="store_true")
    a = ap.parse_args()

    proj = json.load(open(PROJ, encoding="utf-8"))
    pcb = proj["pcbUuid"]
    tab = pcb + "@" + proj["projectId"]
    keep = a.keep_silos == "true"

    lst = [{"op": "openDoc", "docUuid": pcb},
           {"op": "activateDoc", "tabId": tab}]
    if not a.no_clean:
        lst.append({"op": "cleanPours"})
    for layer, name in ((1, "GND_Top"), (2, "GND_Bottom")):
        lst.append({"op": "pour", "net": "GND", "layer": layer,
                    "fillMethod": a.fill, "preserveSilos": keep,
                    "x": mm(INSET), "y": mm(INSET),
                    "w": mm(BOARD_W - 2 * INSET), "h": mm(BOARD_H - 2 * INSET),
                    "r": mm(CORNER_R), "name": name, "priority": 0, "lineWidth": 8})
    lst += [{"op": "rebuildEachPour"}, {"op": "save"}]

    r = ops(lst)
    print(f"fill={a.fill} keepSilos={keep} → ok={r['okCount']} fail={r['failCount']}")
    for it in r["results"]:
        if not it.get("ok"):
            print("  ✗", it["op"], str(it.get("error"))[:200])
    sizes = last_fill_sizes()
    print("落盘后最后几条 POURED 的 pourFill 长度:", sizes)
    ok = any(sz[1] > 0 for sz in sizes)
    print("灌注结果:", "有铜" if ok else "仍然是空（没算出铜）")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
