# -*- coding: utf-8 -*-
"""用一块 5×5mm 的小覆铜定位「灌不出铜」的原因。

判据：读 .epcb2 里 POURED 的 pourFill 长度。
- 小覆铜也空 → API 建覆铜这条路本身不产出铜，别再调参数；
- 小覆铜有铜、大覆铜空 → 是被间距/轮廓切没了，问题在几何或间距规则。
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
        raise RuntimeError(out[:600])
    return json.loads(out[i:])


def last_fill_sizes(n=3):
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


def first_fill_bbox(n=1):
    """把最后 n 条 pourFill 的 path 坐标范围算出来，看这块铜到底在哪。"""
    recs = []
    for raw in open(PCB_FILE, encoding="utf-8").read().splitlines():
        if "||" not in raw:
            continue
        o, i = raw.split("||", 1)
        try:
            o = json.loads(o)
            i = json.loads(i.rstrip("|")) if i.strip("|") else None
        except Exception:
            continue
        if o.get("type") == "POURED" and isinstance(i, dict):
            recs.append(i)
    out = []
    for it in recs[-n:]:
        pf = it.get("pourFill") or []
        if not pf:
            out.append(None)
            continue
        path = pf[0].get("path") if isinstance(pf[0], dict) else None
        if not isinstance(path, list):
            out.append(None)
            continue
        xs, ys = [], []
        for k, v in enumerate(path):
            if isinstance(v, (int, float)) and k % 2 == 0:
                xs.append(v)
            elif isinstance(v, (int, float)) and k % 2 == 1:
                ys.append(v)
        if xs and ys:
            out.append({"x": (round(min(xs), 1), round(max(xs), 1)),
                        "y": (round(min(ys), 1), round(max(ys), 1))})
        else:
            out.append(None)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    proj = json.load(open(PROJ, encoding="utf-8"))
    pcb = proj["pcbUuid"]
    tab = pcb + "@" + proj["projectId"]

    # 板子是 61×55mm。挑一块大概率空旷的地方：左下角内侧一块 6×6mm。
    # 先跑一次「大覆铜」，再跑一次「小覆铜」，两者对比。
    cases = [
        ("大覆铜 60.4×54.4", mm(0.3), mm(0.3), mm(60.4), mm(54.4)),
        ("小覆铜 6×6 @(3,3)mm", mm(3.0), mm(3.0), mm(6.0), mm(6.0)),
        ("小覆铜 6×6 @(28,25)mm 板中心", mm(28.0), mm(25.0), mm(6.0), mm(6.0)),
    ]
    for label, x, y, w, h in cases:
        for keep in (True, False):
            ops([{"op": "openDoc", "docUuid": pcb},
                 {"op": "activateDoc", "tabId": tab},
                 {"op": "cleanPours"},
                 {"op": "pour", "net": "GND", "layer": 1, "fillMethod": "solid",
                  "preserveSilos": keep, "x": x, "y": y, "w": w, "h": h,
                  "r": mm(0.5), "name": "T", "priority": 0, "lineWidth": 8},
                 {"op": "rebuildEachPour"},
                 {"op": "save"}])
            sizes = last_fill_sizes(1)
            bbox = first_fill_bbox(1)
            print(f"{label:<28} keepSilos={str(keep):<5} "
                  f"pourFill={sizes[-1][1] if sizes else '?'} 铜皮范围={bbox}")
    # 收尾：清干净
    ops([{"op": "openDoc", "docUuid": pcb},
         {"op": "activateDoc", "tabId": tab},
         {"op": "cleanPours"}, {"op": "save"}])
    print("\n已清理测试覆铜")
    return 0


if __name__ == "__main__":
    sys.exit(main())
