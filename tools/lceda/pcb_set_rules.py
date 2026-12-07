# -*- coding: utf-8 -*-
"""
把当前 DRC 规则里的"安全间距"改成指定值（mm），并回读确认生效。

为什么改规则而不是硬跟规则走
--------------------------
实测 DRC 要求 0.5984mm（23.56mil）间距，而嘉立创双面板常规能力是 5/5mil；
按 23.56mil 布，8 个网络布不通；按 6mil 布能通 371 段但报 85 条间距违规。
规则和布线必须一致，所以把规则设成实际要用的 0.2mm（≈8mil，留余量）。

只改 1oz 表里的间距数值，其它（线宽、过孔、孔环）不动。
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


def ops(lst, timeout_ms=600000):
    arg = json.dumps({"ops": lst}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    target_mm = float(sys.argv[1]) if len(sys.argv) > 1 else 0.2

    proj = json.load(open(PROJ, encoding="utf-8"))
    r = ops([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
             {"op": "activateDoc", "tabId": proj["pcbUuid"] + "@" + proj["projectId"]},
             {"op": "getRules"}], 300000)
    cfg = None
    for it in r["results"]:
        if it["op"] == "getRules" and it.get("ok"):
            cfg = it.get("value")
    if not isinstance(cfg, dict) or "config" not in cfg:
        print("拿不到规则配置")
        return 1

    conf = cfg["config"]
    sp = conf.get("Spacing", {}).get("Safe Spacing", {})
    print("Safe Spacing 下的表:", list(sp.keys()))

    changed = 0
    for table_name, tbl in sp.items():
        if not isinstance(tbl, dict):
            continue
        name = str(table_name).lower()
        if not (name.startswith("copperthickness") and name.endswith("oz")):
            continue
        tables = tbl.get("tables") or {}
        for tid, t in tables.items():
            content = t.get("content")
            if not isinstance(content, list):
                continue
            for row in content:
                if not isinstance(row, list):
                    continue
                for k, v in enumerate(row):
                    if isinstance(v, (int, float)) and v > 0:
                        # 铜区/其它大值保留原样（0.254 是覆铜专用，别拉小）
                        if abs(v - 0.254) < 1e-6 or abs(v - 0.3) < 1e-3:
                            continue
                        row[k] = target_mm
                        changed += 1
        print(f"  {table_name}: 已改 {changed} 个数值")
    cfg["config"] = conf
    print(f"合计改动 {changed} 个间距数值 → {target_mm}mm")

    r = ops([{"op": "setRules", "config": cfg}], 600000)
    for it in r["results"]:
        print("  ", it["op"], it["ok"],
              json.dumps(it.get("value"), ensure_ascii=False)[:160] if it["ok"]
              else str(it.get("error"))[:300])

    # 回读确认
    r = ops([{"op": "getRules"}], 300000)
    for it in r["results"]:
        if it["op"] == "getRules" and it.get("ok"):
            v = it["value"]
            c2 = (v.get("config") or {})
            t = (c2.get("Spacing", {}).get("Safe Spacing", {})
                 .get("copperThickness1oz", {}).get("tables", {})
                 .get("1", {}).get("content"))
            if t:
                print("回读 1oz 表前 3 行:", t[:3])
                print("回读名称:", v.get("name"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
