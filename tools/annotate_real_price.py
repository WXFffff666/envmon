# -*- coding: utf-8 -*-
"""把文档里所有「理论核算值」标注清楚，并补上实测报价 ¥800 多。

背景：2026-12-10 在嘉立创 SMT 匹配页实测，5 片 base 板显示 ¥800 多。
而 COST.md 等文档按立创商城**批量单价**核算只有 ¥305.41，
差额主要来自嘉立创按**样品价**卖元件（批量价 100nF 仅 ¥0.0051）。
本脚本给所有残留的旧价加上「理论 / 实测」双标注，避免再误导读者。
"""
import io
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(ROOT, ".."))

EDITS = [
    ("docs/ORDER_SOP.md",
     "| **省心（嘉立创 SMT，单摊 1 台）** | 1 套 SMT PCBA（¥61.08）+ 外壳 + 电源线 + 磁铁 |",
     "| **省心（嘉立创 SMT，单摊 1 台）** | 1 套 SMT PCBA（**实测约 ¥160**）+ 外壳 + 电源线 + 磁铁 |"),

    ("docs/ORDER_SOP.md",
     "| **推荐整单（5 片 SMT + 1 带屏 + 1 无屏）** | 5 片 PCBA（¥305.41）+ OLED + 2 外壳 + 电源线",
     "| **推荐整单（5 片 SMT + 1 带屏 + 1 无屏）** | 5 片 PCBA（**实测 ¥800 多**）+ OLED + 2 外壳 + 电源线"),

    ("docs/HARDWARE_MANUAL.md",
     "| base | ¥12.92 | ¥305.41 | ¥61.08 |",
     "| base | ¥12.92 | ¥305.41（理论）/ **¥800 多（实测）** | ¥61.08（理论）/ **约 ¥160（实测）** |"),

    ("docs/WIFI_COMPAT.md",
     "| C3 + 改路由器 | ¥61.08 | ¥12.92 | ✅ 要 | ⭐⭐⭐ |",
     "| C3 + 改路由器 | ¥61.08（理论）/ 实测约 ¥160 | ¥12.92 | ✅ 要 | ⭐⭐⭐ |"),

    ("docs/COMPETITOR.md",
     "| **价格** | **¥100** | — | **¥61.08/套 PCBA（纯元件 ¥12.92）** | — |",
     "| **价格** | **¥100** | — | 理论 ¥61.08/套；**实测 ¥800 多/5片（约 ¥160/套）**；纯元件 ¥12.92 | — |"),

    ("docs/COMPETITOR.md",
     "| 主机 | ¥80 | ¥61.08（手焊约 ¥15） | ¥61.95（手焊约 ¥16） |",
     "| 主机 | ¥80 | 理论 ¥61.08 / 实测约 ¥160（手焊约 ¥15） | 理论 ¥61.95（手焊约 ¥16） |"),

    ("README.md",
     "| **单套 PCBA（含换料费）** | **¥49.11**（纯元件 ¥5.27） | ¥61.08（纯元件 ¥12.92）",
     "| **单套 PCBA（理论含换料费）** | **¥49.11**（纯元件 ¥5.27） | ¥61.08 / **实测约 ¥160**（纯元件 ¥12.92）"),

    ("README.md",
     "（`C5736265`，单套 ¥61.95 vs C3 ¥61.08）",
     "（`C5736265`，理论单套 ¥61.95 vs C3 ¥61.08）"),

    ("README.md",
     "下 PCB(¥0)+SMT（5片 ¥305.41，",
     "下 PCB(¥0)+SMT（5片 **实测 ¥800 多**，理论 ¥305.41，"),
]


def main():
    ok = miss = 0
    for rel, old, new in EDITS:
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        if not os.path.exists(p):
            print("MISS", rel)
            miss += 1
            continue
        s = io.open(p, encoding="utf-8").read()
        if old not in s:
            print("NOT FOUND:", rel, "|", old[:55].replace("\n", " "))
            miss += 1
            continue
        s = s.replace(old, new, 1)
        io.open(p, "w", encoding="utf-8", newline="\n").write(s)
        print("OK  ", rel, "|", old[:45].replace("\n", " "))
        ok += 1
    print()
    print("完成 %d 处，未命中 %d 处" % (ok, miss))


if __name__ == "__main__":
    main()
