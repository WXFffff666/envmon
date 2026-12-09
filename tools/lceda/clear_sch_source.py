# -*- coding: utf-8 -*-
"""
清空原理图图页的源数据：读 .esch2 里的 COMPONENT id，走 sch_SourcePrimitiveComponent.remove 删掉。

为什么这么做
------------
run_plan.py 报 30 条 DUPLICATE_DESIGNATOR —— 页上已有上一轮放好的器件。
而 reset_docs.js 会连 PCB 一起删（这次 PCB 刚恢复，不能再丢）。
画布层 sch_PrimitiveComponent.getAllPrimitiveId 在这个工程里恒返回 []，
所以 id 一律从落盘的 .esch2 里抓。

remove 的 options 必须同时给 primitiveId + projectId + schematicName + pageName，
且**要判断内层 r.ok**（传裸字符串会返回 PARAM_REQUIRED，但对象本身 truthy，
用 `if (r)` 会误判成功 —— 这就是之前「删了但文件没变」的原因）。

用法：
    python tools/lceda/clear_sch_source.py
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ESCH = r"D:\Works\环境监测器 EnvMon-v3\sch\SCH-EnvMon\P1.esch2"

with open(os.path.join(HERE, "project.json"), encoding="utf-8") as _f:
    _proj = json.load(_f)
PROJECT_ID = _proj["projectId"]
SCHEMATIC = _proj["schematicName"]
PAGE = _proj["pageName"]


def component_ids(path: str) -> list[str]:
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"COMPONENT"' not in line:
                continue
            outer = line.split("||", 1)[0]
            m = re.search(r'"id"\s*:\s*"([0-9a-fA-F]+)"', outer)
            if m:
                out.append(m.group(1))
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if not os.path.exists(ESCH):
        print(f"找不到 {ESCH}")
        return 1
    ids = component_ids(ESCH)
    print(f".esch2 里 COMPONENT {len(ids)} 个")
    if not ids:
        print("已经是空的")
        return 0

    arg = json.dumps({"componentIds": ids, "projectId": PROJECT_ID,
                      "schematicName": SCHEMATIC, "pageName": PAGE},
                     ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, "clear_sch_source.js"), "--args", arg, "--timeout", "600000"]
    p = subprocess.run(cmd, capture_output=True, timeout=900)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        print("没拿到 JSON：\n" + out[:1500])
        return 1
    d = json.loads(out[i:])
    v = d.get("value") or d
    if v.get("error"):
        print("失败：", v["error"])
        return 1
    print(f"删除 {v.get('removed')} / 请求 {v.get('requested')}，失败 {v.get('failed')}")
    for e in (v.get("errors") or [])[:10]:
        print("   ", e)
    print("落盘：", json.dumps(v.get("persisted"), ensure_ascii=False),
          v.get("persistError") or "")

    left = component_ids(ESCH)
    print(f"删后 .esch2 里还剩 COMPONENT {len(left)} 个")
    if left:
        print("   剩余：", left[:10])
        return 1
    print("✓ 原理图页已清空")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
