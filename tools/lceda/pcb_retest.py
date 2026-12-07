# -*- coding: utf-8 -*-
"""临时验证脚本：把按键往里挪，再单独跑一次自动布线，看布通率是否变化。"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")


def invoke(ops, timeout_ms=940000):
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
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
    tab = f"{proj['pcbUuid']}@{proj['projectId']}"

    r = invoke([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
                {"op": "activateDoc", "tabId": tab},
                {"op": "move", "designator": "SW1", "x": 2165.4, "y": 314.96, "rotation": 0},
                {"op": "move", "designator": "SW2", "x": 2165.4, "y": 629.92, "rotation": 0},
                {"op": "bbox", "tag": "all", "refs": ["U1", "SW1", "SW2"]}], 240000)
    for it in r["results"]:
        print(it["op"], it["ok"], json.dumps(it.get("value"), ensure_ascii=False)[:200])

    r = invoke([{"op": "autoRoute", "tag": "std4",
                 "props": {"layers": [1, 2], "optimization": 1}}], 940000)
    v = r["results"][0].get("value") or {}
    print("\n布线结果：总数", v.get("totalNetsCount"), "布通", v.get("successNetsCount"),
          "失败", len(v.get("failedNets") or []))


if __name__ == "__main__":
    main()
