# -*- coding: utf-8 -*-
"""打印 EDA 网表里指定器件的引脚分配，用来和 design.py 对账。"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
NET = os.path.join(ROOT, ".lceda_netlist_j.txt")

want = sys.argv[1:] or ["J2", "SW1", "SW2", "J3", "J4", "U1"]

d = json.load(open(NET, encoding="utf-8"))
comps = d.get("components") or {}

by_des = {}
for uid, c in comps.items():
    props = c.get("props") or {}
    by_des[props.get("Designator") or uid] = c

for des in want:
    c = by_des.get(des)
    if not c:
        print(f"--- {des}: 不在网表里")
        continue
    props = c.get("props") or {}
    print(f"--- {des}  SupplierPart={props.get('Supplier Part')}  "
          f"Name={props.get('Name')}  Footprint={props.get('Footprint')}")
    pins = c.get("pinInfoMap") or {}

    def key(k):
        return (0, int(k)) if k.isdigit() else (1, k)

    for pin, info in sorted(pins.items(), key=lambda kv: key(kv[0])):
        net = info.get("net") or "(NC)"
        print(f"    pin {pin:>3}: {net}")
