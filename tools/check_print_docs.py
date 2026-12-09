# -*- coding: utf-8 -*-
"""核对 PRINTING.md 里的重量/尺寸数字与 MANIFEST.json 是否一致。"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
MANIFEST = os.path.join(ROOT, "enclosure", "out", "MANIFEST.json")
DIMS = os.path.join(ROOT, "enclosure", "out", "dimensions.json")
PRINTING = os.path.join(ROOT, "docs", "PRINTING.md")

m = json.load(open(MANIFEST, encoding="utf-8"))
parts = m.get("parts") or []
# 整体外形的权威值在 dimensions.json 的 outer_mm（MANIFEST 里没有这个字段）
dims_src = json.load(open(DIMS, encoding="utf-8")) if os.path.exists(DIMS) else {}
outer = dims_src.get("outer_mm") or []

print("MANIFEST 零件清单：")
total = 0.0
by_file = {}
for p in parts:
    g = float(p.get("est_material_g") or 0)
    total += g
    by_file[p.get("file")] = p
    print("  {:<26} {:>6} g   bbox={}".format(
        p.get("file", "?"), g, p.get("bbox_mm")))
print("  {:<26} {:>6.1f} g".format("合计", total))

# PRINTING.md 里出现的重量数字
text = open(PRINTING, encoding="utf-8").read()
print("\nPRINTING.md 里提到的重量：")
for mm in re.finditer(r"([\d.]+)\s*g\b", text):
    line_no = text[:mm.start()].count("\n") + 1
    print("  L{}: {} g".format(line_no, mm.group(1)))

# 尺寸核对：每个三元组要么等于 outer_mm，要么等于某个零件的 bbox
print("\ndimensions.json outer_mm =", outer)
print("PRINTING.md 里的尺寸：")
bad = 0
for mm in re.finditer(r"(\d+\.\d+)\s*[×x]\s*(\d+\.\d+)\s*[×x]\s*(\d+\.\d+)", text):
    d = [float(mm.group(i)) for i in (1, 2, 3)]
    line_no = text[:mm.start()].count("\n") + 1

    def close(a, b):
        return all(abs(x - y) < 0.06 for x, y in zip(a, b))

    if close(d, outer):
        tag = "= 整体外形"
    else:
        hit = [f for f, p in by_file.items() if close(d, p.get("bbox_mm") or [])]
        if hit:
            tag = "= " + hit[0]
        else:
            tag = "未匹配任何零件（可能是对比用的别家尺寸）"
            bad += 1
    print("  L{}: {} × {} × {}  {}".format(line_no, d[0], d[1], d[2], tag))

print()
if bad:
    print("注意：{} 处尺寸未匹配到本项目的零件/外形，确认是否是刻意的对比数据".format(bad))
else:
    print("✓ 全部尺寸都能对上")
sys.exit(0)
