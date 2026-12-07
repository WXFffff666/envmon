# -*- coding: utf-8 -*-
"""重建画布计算（飞线 + DRC）后，再统计剩余连接与违规。

为什么不信第一次读数：飞线和 DRC 都基于画布计算，写完走线不触发重算就读，
拿到的还是布线前的旧结果 —— 上一轮"124 条飞线"很可能就是这么来的。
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
RAT = os.path.join(HERE, "pcb_ratlines.js")


def invoke(js, extra=None, timeout_ms=600000, use_file=True):
    arg = json.dumps(extra or {}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", js, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def ops(ops_list, timeout_ms=600000):
    arg = json.dumps({"ops": ops_list}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    proj = json.load(open(PROJ, encoding="utf-8"))
    tab = proj["pcbUuid"] + "@" + proj["projectId"]

    print("[1/4] 打开并激活，触发飞线重算")
    r = ops([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
             {"op": "activateDoc", "tabId": tab},
             {"op": "startRatline"}], 300000)
    for it in r["results"]:
        print("   ", it["op"], it["ok"], json.dumps(it.get("value"), ensure_ascii=False)[:80])

    print("[2/4] 等重算落定")
    import time
    for _ in range(10):
        time.sleep(2)
        st = ops([{"op": "ratlineStatus"}], 120000)["results"][0]
        print("    status:", st.get("value"))
        if st.get("value") == "active":
            break

    print("[3/4] 重新统计飞线")
    d = invoke(RAT, {}, 300000)
    by = d.get("byNet") or {}
    print(f"   总飞线 {d.get('total')}，涉及网络 {d.get('netCount')}")
    for n, c in sorted(by.items(), key=lambda kv: -kv[1]):
        print(f"     {n:<12} {c}")

    print("[4/4] 重新跑 DRC")
    r = ops([{"op": "drc", "verbose": True}], 900000)
    v = r["results"][0].get("value")
    if isinstance(v, dict):
        print("   ", json.dumps({k: v.get(k) for k in ("state", "totalCount", "failedItems")},
                                ensure_ascii=False))
        from collections import Counter
        c = Counter()
        for x in v.get("violations") or []:
            c[x.get("errorType")] += 1
        for k, n in c.most_common():
            print(f"     {k:<18} {n}")
        with open(os.path.join(HERE, "drc_last.json"), "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
