# -*- coding: utf-8 -*-
"""跑 probe_rules.js 并把结果打成人能读的表。"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

p = subprocess.run(
    [sys.executable, os.path.join(HERE, "lceda.py"), "js",
     os.path.join(HERE, "probe_rules.js"), "--timeout", "300000"],
    capture_output=True, timeout=600)
out = (p.stdout or b"").decode("utf-8", "replace")
i = out.find("{")
if i < 0:
    print(out[:1500])
    raise SystemExit(1)
d = json.loads(out[i:])
print("name =", d.get("name"))
print("topKeys =", d.get("topKeys"))
print("configKeys =", d.get("configKeys"))
print("hitCount =", d.get("hitCount"))
print()
for h in (d.get("hits") or [])[:45]:
    path = str(h.get("path"))[:72]
    val = str(h.get("value"))[:120]
    print(f"  {path:<74} = {val}")
