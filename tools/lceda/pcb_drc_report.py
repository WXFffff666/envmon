# -*- coding: utf-8 -*-
"""
取 PCB 的 DRC 详细结果，按「器件对」归类，找出到底是哪几对挨得太近。

为什么要归类：DRC 详细结果是逐违规项平铺的，161 条里往往只有十几对器件在互相压。
先把同类归到一起，才知道该挪谁，而不是一条条看。

用法：
    python tools/lceda/pcb_drc_report.py            # 取最新 DRC（会真跑一次）
    python tools/lceda/pcb_drc_report.py --file x.json
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
DUMP = os.path.join(HERE, "drc_last.json")


def fetch() -> dict:
    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)
    ops = [{"op": "openDoc", "docUuid": proj["pcbUuid"]},
           {"op": "drc", "verbose": True}]
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, "apply_pcb.js"), "--args", arg, "--timeout", "600000"]
    p = subprocess.run(cmd, capture_output=True, timeout=900)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    data = json.loads(out[i:])
    for r in data["results"]:
        if r["op"] == "drc":
            if not r.get("ok"):
                raise RuntimeError(str(r.get("error")))
            with open(DUMP, "w", encoding="utf-8") as f:
                json.dump(r["value"], f, ensure_ascii=False, indent=1)
            return r["value"]
    raise RuntimeError("没有 drc 结果")


def designator_map() -> dict[str, str]:
    """componentPrimitiveId → 位号。"""
    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)
    ops = [{"op": "openDoc", "docUuid": proj["pcbUuid"]},
           {"op": "anchors", "tag": "all", "refs": []}]
    # anchors 只按位号回读；这里需要反向表，改用 getAll 一次性
    code = '''
const all = await eda.pcb_PrimitiveComponent.getAll();
const out = {};
for (const c of all || []) {
  const id = c.getState_PrimitiveId ? c.getState_PrimitiveId() : null;
  const des = c.getState_Designator ? c.getState_Designator() : null;
  if (id && des) out[id] = des;
}
return out;
'''
    tmp = os.path.join(HERE, "_desmap.js")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(code)
    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js", tmp, "--timeout", "120000"]
    p = subprocess.run(cmd, capture_output=True, timeout=300)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    return json.loads(out[i:]) if i >= 0 else {}


def owner(obj_id: str, desmap: dict[str, str]) -> str:
    if not obj_id:
        return "?"
    # 焊盘图元 id = 器件图元 id(16) + 局部 id
    head = obj_id[:16]
    if head in desmap:
        return desmap[head]
    return obj_id[:8]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if "--file" in sys.argv:
        d = json.load(open(sys.argv[sys.argv.index("--file") + 1], encoding="utf-8"))
    else:
        d = fetch()

    viol = d.get("violations") or []
    print(f"DRC 状态 {d.get('state')} · 违规 {d.get('totalCount')} 条")

    desmap = designator_map()
    print(f"器件表 {len(desmap)} 条")

    by_pair: Counter = Counter()
    by_rule: Counter = Counter()
    detail: dict[tuple[str, str], list] = defaultdict(list)

    for v in viol:
        a = owner(v.get("obj1"), desmap)
        b = owner(v.get("obj2"), desmap)
        pair = tuple(sorted((a, b)))
        by_pair[pair] += 1
        by_rule[v.get("errorType") or v.get("ruleName")] += 1
        detail[pair].append({
            "pos": v.get("position"),
            "min": v.get("minDistance"),
            "need": v.get("clearance"),
            "t1": v.get("obj1Type"),
            "t2": v.get("obj2Type"),
        })

    print("\n按规则：")
    for k, n in by_rule.most_common():
        print(f"  {k:<18} {n}")

    print(f"\n按器件对（共 {len(by_pair)} 对）：")
    for (a, b), n in by_pair.most_common(40):
        sample = detail[(a, b)][0]
        print(f"  {a:>4} ↔ {b:<4} {n:>3} 条   min={sample['min']} need={sample['need']} "
              f"@({sample['pos']['x']:.0f},{sample['pos']['y']:.0f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
