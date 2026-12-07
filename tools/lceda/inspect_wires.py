# -*- coding: utf-8 -*-
"""看 .esch2 里 WIRE/LINE 的实际落盘坐标，用来定位"线没搭上"这类问题。"""
import json
import sys
from collections import defaultdict

PATH = r"D:\Works\环境监测器 EnvMon-v3\sch\SCH-EnvMon\P1.esch2"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    lines = open(PATH, encoding="utf-8").read().splitlines()
    wires = {}      # id -> net attr
    wire_lines = defaultdict(list)
    netlabels = []

    for raw in lines:
        if "||" not in raw:
            continue
        outer_s, inner_s = raw.split("||", 1)
        inner_s = inner_s.rstrip("|")
        try:
            outer = json.loads(outer_s)
            inner = json.loads(inner_s) if inner_s else None
        except Exception:
            continue
        t = outer.get("type")
        if t == "WIRE" and inner:
            wires[outer.get("id")] = inner
        elif t == "LINE" and inner:
            g = inner.get("lineGroup") or ""
            wire_lines[g].append(inner)
        elif t == "ATTR" and inner and inner.get("key") == "Net":
            netlabels.append(inner)

    print(f"WIRE {len(wires)} 组 · LINE {sum(len(v) for v in wire_lines.values())} 段 · "
          f"Net 属性 {len(netlabels)} 条")

    # 找 x=1140 附近的线
    print("\n--- x≈1140 的线 ---")
    hits = 0
    for gid, segs in wire_lines.items():
        for s in segs:
            xs = {s.get("startX"), s.get("endX")}
            if any(x is not None and abs(x - 1140) < 1.5 for x in xs):
                hits += 1
                if hits <= 24:
                    print(f"  group={gid:<10} start=({s.get('startX')},{s.get('startY')}) "
                          f"end=({s.get('endX')},{s.get('endY')})")
    print(f"  共 {hits} 段")

    # 找 y=630 / 620 附近、跨 1045..1140 的横线
    print("\n--- 跨 x=1045..1140 的横线 ---")
    n = 0
    for gid, segs in wire_lines.items():
        for s in segs:
            x0, x1 = s.get("startX"), s.get("endX")
            if x0 is None or x1 is None:
                continue
            if {round(x0), round(x1)} == {1045, 1140}:
                n += 1
                if n <= 6:
                    print(f"  group={gid:<10} ({x0},{s.get('startY')}) → ({x1},{s.get('endY')})")
    print(f"  共 {n} 段")

    print("\n--- 每组 WIRE 的段数（前 8 组 + 最多段的 3 组）---")
    sizes = sorted(wire_lines.items(), key=lambda kv: -len(kv[1]))
    for gid, segs in sizes[:3]:
        print(f"  group={gid:<10} {len(segs)} 段")
        for s in segs[:3]:
            print(f"      ({s.get('startX')},{s.get('startY')}) → ({s.get('endX')},{s.get('endY')})")
        print("      …")

    print("\n--- Net 属性前几条 ---")
    for a in netlabels[:6]:
        print(f"  net={a.get('value')!r} parentId={a.get('parentId')} "
              f"x={a.get('x')} y={a.get('y')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
