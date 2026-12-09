# -*- coding: utf-8 -*-
"""核对 COST.md 里的元件单价/库存与 bom/_price_cache.json 是否一致。"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
CACHE = os.path.join(ROOT, "bom", "_price_cache.json")
COST = os.path.join(ROOT, "docs", "COST.md")

cache = json.load(open(CACHE, encoding="utf-8"))
text = open(COST, encoding="utf-8").read().splitlines()

# 这些是「被否决方案」的对比参考件，不在 BOM 里，所以没有价格缓存。
# 文档里的价格是当时人工查的，只作对比用，不参与成本计算。
REFERENCE_ONLY = {"C3037696", "C3659421", "C3659294",   # SCD40/SCD41（比 STCC4 贵）
                  "C99296", "C99297", "C242495",         # MQ-2/5/7（缺货）
                  "C9900192117", "C9900008686", "C9900048356"}  # MQ-135 / TGS 系列

bad = 0
checked = 0
skipped = 0
for i, line in enumerate(text, 1):
    # 匹配 | 型号 | C123456 | ¥x.xxxx | 库存 |
    m = re.search(r"\|\s*([^|]*?)\s*\|\s*(C\d{5,10})\s*\|\s*¥?\s*([\d.]+)\s*\|", line)
    if not m:
        continue
    name, code, price = m.group(1).strip(), m.group(2), m.group(3)
    rec = cache.get(code)
    if not rec:
        if code in REFERENCE_ONLY:
            skipped += 1
            continue
        print(f"  L{i}: {code} 不在价格缓存里，也不在对比参考清单（{name}）")
        bad += 1
        continue
    checked += 1
    real = rec.get("price")
    try:
        same = real is not None and abs(float(price) - float(real)) < 0.005
    except (TypeError, ValueError):
        same = False
    if not same:
        print(f"  L{i}: {code} 文档 ¥{price} ≠ 缓存 ¥{real}（{name}）")
        bad += 1

print(f"\n核对了 {checked} 个 BOM 器件，{bad} 处不一致；"
      f"跳过 {skipped} 个对比参考件（无缓存，正常）")
sys.exit(0 if bad == 0 else 1)
