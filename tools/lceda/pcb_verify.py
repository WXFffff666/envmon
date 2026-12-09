# -*- coding: utf-8 -*-
"""重建画布计算（飞线 + DRC）后，再统计剩余连接与违规。

为什么不信第一次读数：飞线和 DRC 都基于画布计算，写完走线不触发重算就读，
拿到的还是布线前的旧结果 —— 上一轮"124 条飞线"很可能就是这么来的。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")
RAT = os.path.join(HERE, "pcb_ratlines.js")

# 会话选择
# ----------
# 以前这里不传 --session，lceda.py 会挑第一个会话。用户同时开着
# 「嘉立创EDA(专业版)」裸窗口和「环境监测器 EnvMon-v3」工程窗口时，
# 第一个往往是那个空的裸窗口 —— 于是 DRC/飞线读出来全是过期数据，
# 让人误以为「0 飞线 0 DRC」。必须挑标题里带工程名的那个。
_SESSION = None


def pick_session():
    global _SESSION
    if _SESSION:
        return _SESSION
    proj = json.load(open(PROJ, encoding="utf-8"))
    want = (proj.get("projectFriendlyName") or "").split()
    key = want[0] if want else "EnvMon"
    p = subprocess.run([sys.executable, LCEDA, "sessions"],
                       capture_output=True, timeout=120)
    out = (p.stdout or b"").decode("utf-8", "replace")
    cands = []
    for line in out.splitlines():
        m = re.match(r"([0-9a-f-]{36})\s+alive.*?\s{2,}(.+)$", line.strip())
        if m:
            cands.append((m.group(1), m.group(2)))
    # 优先标题含工程名的；否则退而求其次找标题里有 "|" 的（工程窗口带工程名）
    for sid, title in cands:
        if key.lower() in title.lower():
            _SESSION = sid
            print(f"[session] {sid[:8]}  {title[:60]}")
            return sid
    for sid, title in cands:
        if "|" in title:
            _SESSION = sid
            print(f"[session] {sid[:8]}  {title[:60]}")
            return sid
    if cands:
        _SESSION = cands[0][0]
        print(f"[session] {_SESSION[:8]}  {cands[0][1][:60]}  (未匹配到工程名，用第一个)")
        return _SESSION
    raise RuntimeError("没有可用会话，先把嘉立创 EDA 打开并载入工程")


def _cmd(js, arg, timeout_ms):
    # --session 必须放在 js 文件路径之后，放前面 argparse 不认
    return [sys.executable, LCEDA, "js", js,
            "--session", pick_session(),
            "--args", arg, "--timeout", str(timeout_ms)]


def invoke(js, extra=None, timeout_ms=600000, use_file=True):
    arg = json.dumps(extra or {}, ensure_ascii=False, separators=(",", ":"))
    cmd = _cmd(js, arg, timeout_ms)
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


def ops(ops_list, timeout_ms=600000):
    arg = json.dumps({"ops": ops_list}, ensure_ascii=False, separators=(",", ":"))
    cmd = _cmd(APPLY, arg, timeout_ms)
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
