# -*- coding: utf-8 -*-
"""
重建工程文档并刷新 project.json。

为什么需要它：`deleteBoard` 不删文档、`remove component` 默认不删走线，
所以"局部清理 → 重画"会留下上一轮的导线；那些导线和新线坐标重合，
源数据层判定网络名冲突，引脚最后落到自动网名上（实测坑，见 plan_sch.py 注释）。
每次要干净重画就走这个脚本：删干净 → 重建 → 改名 → 写回 id 表。

用法：
    python tools/lceda/reset_project.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    mode = "full"
    if "--stage-old" in sys.argv:
        mode = "stage"
    elif "--purge-old" in sys.argv:
        mode = "purge"

    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, "reset_docs.js"),
           "--args", json.dumps({"mode": mode}),
           "--timeout", "300000"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        print(f"reset_docs 失败：\n{out[:1500]}")
        return 1
    res = json.loads(out[i:])

    if res.get("error"):
        print("重置失败：", res["error"])
        return 1
    for s in res.get("steps") or []:
        if not s.get("ok"):
            print(f"  步骤失败 {s['name']}: {s.get('error')}")
            return 1

    if not res.get("pageUuid"):
        print("没有拿到新图页 UUID：", json.dumps(res, ensure_ascii=False)[:800])
        return 1

    old = {}
    if os.path.exists(PROJ):
        with open(PROJ, encoding="utf-8") as f:
            old = json.load(f)

    new = {
        "note": old.get("note", ""),
        "projectId": old["projectId"],
        "projectFriendlyName": old.get("projectFriendlyName"),
        "projectDir": old.get("projectDir"),
        "boardName": res["boardName"],
        "schematicName": res["schematicName"],
        "schematicUuid": res["schematicUuid"],
        "pageName": res["pageName"],
        "pageUuid": res["pageUuid"],
        "pcbName": res["pcbName"],
        "pcbUuid": res["pcbUuid"],
    }
    # boardUuid 只在 final 里，能取到就写上
    final = res.get("final") or {}
    if final.get("boards"):
        new["boardUuid"] = final["boards"][0]["uuid"]

    with open(PROJ, "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False, indent=1)

    print("重建完成：")
    print(f"  板子   {new['boardName']}")
    print(f"  原理图 {new['schematicName']} / 图页 {new['pageName']}  uuid={new['pageUuid']}")
    print(f"  PCB    {new['pcbName']}  uuid={new['pcbUuid']}")
    print(f"  已写回 {PROJ}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
