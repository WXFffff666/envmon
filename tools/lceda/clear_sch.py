# -*- coding: utf-8 -*-
"""
清空原理图页上残留的器件骨架 + 导线。

背景
----
remove 器件（withWires:true）返回内层 ok:true，.esch2 也确实从 1079961 缩到 85844 字节
（99 万字节 ATTR 被清掉），但文件里仍留着 **31 条 COMPONENT 骨架 + 132 条 WIRE/LINE**。
骨架 = 位号仍被占用（run_plan.py 报 DUPLICATE_DESIGNATOR）；
旧 WIRE = 新导线坐标与旧的重合时源数据层判网络名冲突，引脚落到自动网名 $1Nxxx。

所以清空必须分两步：先 remove 器件（连带 ATTR），再 remove 导线。
两边都要判断内层 r.ok —— 传裸字符串会返回 PARAM_REQUIRED，但对象本身 truthy。

用法：
    python tools/lceda/clear_sch.py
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
PAGE_UUID = _proj["pageUuid"]


def ids_of(path: str, kind: str) -> list[str]:
    """从 .esch2 抓某类记录的 id。"""
    out = []
    needle = f'"{kind}"'
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if needle not in line:
                continue
            outer = line.split("||", 1)[0]
            m = re.search(r'"id"\s*:\s*"([0-9a-fA-F]+)"', outer)
            if m:
                out.append(m.group(1))
    return out


def run_js(js: str, payload: dict) -> dict:
    arg = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, js), "--args", arg, "--timeout", "600000"]
    p = subprocess.run(cmd, capture_output=True, timeout=900)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError("没拿到 JSON：\n" + out[:1500])
    d = json.loads(out[i:])
    return d.get("value") or d


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if not os.path.exists(ESCH):
        print(f"找不到 {ESCH}")
        return 1

    base = {"projectId": PROJECT_ID, "schematicName": SCHEMATIC, "pageName": PAGE}

    # ---- 第一步：器件（含 ATTR）
    comps = ids_of(ESCH, "COMPONENT")
    print(f"[1/2] COMPONENT {len(comps)} 个")
    if comps:
        v = run_js("clear_sch_source.js", {**base, "componentIds": comps})
        if v.get("error"):
            print("  失败：", v["error"])
            return 1
        print(f"  删除 {v.get('removed')} / 请求 {v.get('requested')}，失败 {v.get('failed')}")
        for e in (v.get("errors") or [])[:6]:
            print("   ", e)
        print("  落盘：", json.dumps(v.get("persisted"), ensure_ascii=False))

    # ---- 第二步：导线
    wires = ids_of(ESCH, "WIRE")
    print(f"[2/2] WIRE {len(wires)} 个")
    if wires:
        v = run_js("clear_sch_wires.js", {**base, "wireIds": wires})
        if v.get("error"):
            print("  失败：", v["error"])
            return 1
        print(f"  删除 {v.get('removed')} / 请求 {v.get('requested')}，失败 {v.get('failed')}"
              f"  字段名={v.get('keyUsed')}")
        for e in (v.get("errors") or [])[:6]:
            print("   ", e)
        print("  落盘：", json.dumps(v.get("persisted"), ensure_ascii=False))

    # ---- 回读确认：问 EDA 内存，不是读 .esch2
    #
    # ⚠️ .esch2 是**日志**：删除动作不会把历史记录从文件里抹掉，
    # 删完后文件里仍会留着 31 条 COMPONENT / 132 条 WIRE，但它们已经死了
    # （再 remove 一次会报「图元不存在」）。所以判断"清空没有"只能问运行中的编辑器。
    v = run_js("probe_sch_state.js", {"pageUuid": PAGE_UUID})
    ncomp = len(v.get("canvasComponents") or [])
    nwire = len(v.get("canvasWires") or [])
    nnet = ((v.get("netlist") or {}).get("components")) or 0
    print(f"\nEDA 内存：器件 {ncomp} / 导线 {nwire} / 网表器件 {nnet}")
    if v.get("canvasComponents_error") or v.get("canvasWires_error"):
        print("  探针报错：", v.get("canvasComponents_error"),
              v.get("canvasWires_error"))
        return 1
    if ncomp or nwire or nnet:
        print("  ✗ 页上还有活对象")
        return 1
    print("✓ 原理图页已清空（EDA 内存里器件/导线/网表都是 0）")
    print("  注：.esch2 里残留的 COMPONENT/WIRE 行是日志历史，不是活对象")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
