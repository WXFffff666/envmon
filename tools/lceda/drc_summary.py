# -*- coding: utf-8 -*-
"""按类型/网络汇总 drc_last.json 的违规，定位是哪一步引入的。"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRC = os.path.join(HERE, "drc_last.json")

d = json.load(open(DRC, encoding="utf-8"))
print(f"state={d.get('state')} total={d.get('totalCount')}")
v = d.get("violations") or []
print(f"violations {len(v)}")
if v:
    print("\n样例字段：", json.dumps(v[0], ensure_ascii=False)[:600])

by_type = collections.Counter(x.get("errorType") or x.get("type") for x in v)
print("\n按类型：")
for k, n in by_type.most_common():
    print(f"  {k:<20} {n}")

# 间距违规按涉及的网络对汇总
pairs = collections.Counter()
for x in v:
    t = x.get("errorType") or x.get("type") or ""
    if "Spacing" not in t:
        continue
    a = x.get("netA") or x.get("net") or x.get("ruleName") or "?"
    b = x.get("netB") or ""
    pairs[(a, b)] += 1
if pairs:
    print("\n间距违规按网络对（前 15）：")
    for (a, b), n in pairs.most_common(15):
        print(f"  {a} × {b}: {n}")

# 位置分布
print("\n违规位置分布（x 分 8 段）：")
buckets = collections.Counter()
for x in v:
    pos = x.get("position") or x.get("pos") or {}
    xx = pos.get("x") if isinstance(pos, dict) else x.get("x")
    if xx is None:
        continue
    buckets[int(float(xx) / 300)] += 1
for k in sorted(buckets):
    print(f"  x {k * 300:>5}..{k * 300 + 300:<5} {buckets[k]}")
