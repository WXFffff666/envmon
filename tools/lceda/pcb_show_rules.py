# -*- coding: utf-8 -*-
"""打印当前 DRC 规则里 Safe Spacing 的完整矩阵（带行列表头含义）。

为什么要看：DRC 报 Track↔SMD Pad 的 need=0.7874mm（31mil），
而嘉立创常规能力是 6/6mil。要么表读错了格，要么某个格子被改成了 31mil。
矩阵是三角表：row0 = Track，row1 = SMD Pad，row2 = TH Pad …
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")

ROWS = ["Track", "SMD Pad", "TH Pad", "Via", "Hole", "Slot Region",
        "Copper Region", "Board Outline"]


def ops(lst, timeout_ms=300000):
    arg = json.dumps({"ops": lst}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 120)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:600])
    return json.loads(out[i:])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    proj = json.load(open(PROJ, encoding="utf-8"))
    r = ops([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
             {"op": "activateDoc", "tabId": proj["pcbUuid"] + "@" + proj["projectId"]},
             {"op": "getRules"}])
    cfg = None
    for it in r["results"]:
        if it["op"] == "getRules" and it.get("ok"):
            cfg = it["value"]
    if not cfg:
        print("拿不到规则")
        return 1
    print("当前规则名:", cfg.get("name"))

    sp = (cfg.get("config") or {}).get("Spacing", {}).get("Safe Spacing", {})
    for table_name in sp:
        tbl = sp[table_name]
        if not isinstance(tbl, dict):
            continue
        print(f"\n=== {table_name} ===")
        print("  单位提示:", json.dumps({k: v for k, v in tbl.items()
                                        if k != "tables"}, ensure_ascii=False)[:200])
        for tid, t in (tbl.get("tables") or {}).items():
            content = t.get("content")
            if not isinstance(content, list):
                continue
            print(f"  表 {tid}: {len(content)} 行")
            for ri, row in enumerate(content):
                if not isinstance(row, list):
                    continue
                label = ROWS[ri] if ri < len(ROWS) else f"row{ri}"
                cells = []
                for ci, v in enumerate(row):
                    col = ROWS[ci] if ci < len(ROWS) else f"c{ci}"
                    cells.append(f"{col}={v}" if isinstance(v, (int, float)) else f"{col}=?")
                print(f"    [{label}] " + "  ".join(cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
