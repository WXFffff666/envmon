# -*- coding: utf-8 -*-
"""把 Safe Spacing 违规的 obj1/obj2 解析成「哪条线压了哪个焊盘」，按网络对汇总。

drc_last.json 的违规只有 obj1/obj2 的图元 id，没有网络名。
这里把 id 映射回 pad_inventory.json（焊盘）和已写出的走线。
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRC = os.path.join(HERE, "drc_last.json")
INV = os.path.join(HERE, "pad_inventory.json")

d = json.load(open(DRC, encoding="utf-8"))
inv = json.load(open(INV, encoding="utf-8"))
pads = inv["pads"]

pad_by_id = {}
for p in pads:
    pad_by_id[p["id"]] = p
    # 焊盘 id = 器件id + 2位序号；DRC 里可能带完整形式，两种都登记
    pad_by_id[p["id"][:16]] = p

viol = d.get("violations") or []
print(f"违规 {len(viol)} 条\n")

pairs = collections.Counter()
samples = collections.defaultdict(list)
unknown = collections.Counter()

for x in viol:
    t = x.get("errorType") or ""
    o1, o2 = x.get("obj1"), x.get("obj2")
    t1, t2 = x.get("obj1Type"), x.get("obj2Type")

    def net_of(oid, otype):
        if oid in pad_by_id:
            p = pad_by_id[oid]
            return (p.get("net") or "?"), f"{p.get('componentRef')}.{p['number']}"
        return None, None

    n1, p1 = net_of(o1, t1)
    n2, p2 = net_of(o2, t2)
    key = (t, t1, t2, n1 or f"<{t1}>", n2 or f"<{t2}>")
    pairs[key] += 1
    if len(samples[key]) < 3:
        pos = x.get("position") or {}
        samples[key].append({
            "pos": (round(pos.get("x", 0), 1), round(pos.get("y", 0), 1)),
            "minDistance": x.get("minDistance"),
            "clearance": x.get("clearance"),
            "pads": (p1, p2),
        })

print("按（类型, obj1类型, obj2类型, 网络1, 网络2）汇总：")
for key, n in pairs.most_common(30):
    t, t1, t2, n1, n2 = key
    print(f"  {n:>3}  {t:<16} {t1 or '?':<10}×{t2 or '?':<10} {n1} ↔ {n2}")
    for s in samples[key]:
        print(f"         pos={s['pos']} minDist={s['minDistance']} "
              f"clearance={s['clearance']} pads={s['pads']}")

print("\nminDistance 分布：")
md = collections.Counter(x.get("minDistance") for x in viol)
for k, n in md.most_common(10):
    print(f"  minDistance={k}: {n}")

print("\nclearance 分布：")
cl = collections.Counter(x.get("clearance") for x in viol)
for k, n in cl.most_common(10):
    print(f"  clearance={k}: {n}")
