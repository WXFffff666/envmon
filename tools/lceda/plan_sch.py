# -*- coding: utf-8 -*-
"""
原理图布局规划器：读硬件设计定义 + 立创库符号几何，算出「放哪、连哪」，输出 JSON 计划。

为什么要拆成"Python 算 + JS 写"
------------------------------
* 布局是纯几何计算，用 Python 写可读、可单测、可复现；
* 写入编辑器只能走 JS（`eda.*` 扩展 API），而且要处理异步落盘；
* 两边用一份 JSON 计划交接，出问题时能直接看计划，不用重跑整条链。

坐标与单位
----------
原理图坐标单位 = 10 mil（`easyeda-format.md`），JS API 用 Y 向上的笛卡尔坐标。
`lib_Symbol.getGeometry` 给的引脚坐标是符号自身坐标系、同为 10 mil、原点在锚点，
所以器件放在 (X, Y)、旋转 0° 时：

    引脚绝对坐标 = (X + pin.x, Y + pin.y)

旋转按逆时针为正（格式规范），这里只实现 0/90/180/270。

连线策略
--------
每个有网络的引脚，从引脚连接点往外拉一小段**水平/垂直短线**，把网络名写在导线上
（`sch_SourcePrimitiveWire.add` 的 `net` 参数会在首段中点生成网名）。
这样一次调用同时完成「导线 + 网标」，连通性由几何端点重合保证。

U1 右侧 18 个 GND 焊盘特殊处理：拉一根竖直汇流排，各脚短接线端点正好落在
汇流排的折点上（折点 = 导线端点，才连得上；穿过不算连接），网络名只写一次。

用法：
    python tools/lceda/plan_sch.py                 # 生成 plan_sch.json
    python tools/lceda/plan_sch.py --check         # 只做几何自检，不写文件
"""

from __future__ import annotations

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SYM = os.path.join(ROOT, ".lceda_symbols.json")
OUT = os.path.join(HERE, "plan_sch.json")

sys.path.insert(0, os.path.join(ROOT, "hardware"))
import design  # noqa: E402

# --------------------------------------------------------------- 版面参数
# 工程/文档 id 一律从 project.json 读（重建文档后 id 会变，硬编码必然过期）
PROJ = os.path.join(HERE, "project.json")
with open(PROJ, encoding="utf-8") as _f:
    _proj = json.load(_f)
PROJECT_UUID = _proj["projectId"]
SCHEMATIC = _proj["schematicName"]
PAGE = _proj["pageName"]

STUB = 40          # 引脚引线长度（10 mil 单位 = 400 mil）
SIGNAL_DX = 50     # U1 信号脚引线长度

# ref -> (x, y, rotation)
# 版面约束（实测标定，不是猜的）：
#   · A4 横版图框（10 mil 单位）：x ≈ 0..1169，y ≈ -28..800；
#   · 右下角标题栏实际占 x > 467 且 y < 96 的区域 —— 从导出图反推出来的。
# 之前把传感器列放在 x=1300（整列出框）、把人机件放在 y=10..60（压标题栏），
# 都是先画后看才发现的。现在这两条写进 check_frame()，排版阶段就报出来。
PLACE: dict[str, tuple[float, float, int]] = {
    # --- Z1 左区（x 20..450）：电源输入 + 人机
    "J1": (110, 520, 0),
    "R7": (110, 420, 0),
    "R8": (110, 370, 0),
    "R1": (110, 290, 0),
    "R2": (110, 240, 0),
    "J4": (110, 150, 0),
    "R3": (250, 520, 0),
    "R4": (250, 470, 0),
    "SW1": (250, 380, 0),
    "SW2": (250, 330, 0),
    "R5": (250, 260, 0),
    "R6": (250, 210, 0),
    # --- Z2 主区（x 470..1160，y > 200）：电源变换 / 去耦 / 主控 / 传感器
    "U5": (560, 700, 0),
    "U4": (560, 560, 0),
    "C1": (560, 440, 0),
    "C2": (560, 390, 0),
    "C3": (700, 700, 0),
    "R9": (700, 560, 0),
    "C4": (700, 500, 0),
    "D1": (620, 260, 0),
    "D2": (620, 225, 0),
    "U1": (900, 400, 0),
    "J2": (1100, 720, 0),
    "C6": (1100, 660, 0),
    "C5": (1100, 615, 0),
    "U2": (1100, 520, 0),
    "U3": (1100, 420, 0),
    "C7": (1100, 320, 0),
    "C8": (1100, 275, 0),
    "J3": (1100, 240, 0),
}

# 图纸边界与标题栏禁区（10 mil 单位）
# 标定方式：看导出 PNG 里标题栏上沿与已知器件（J2 y=600 / C2 y=195）的像素位置反推，
# 得到标题栏真实上沿在 y≈190、图框下沿在 y≈30。注意 `lib_Symbol.getGeometry` 给的
# 符号局部盒与这里不是同一套 Y 约定，别拿它直接算标题栏绝对位置。
SHEET = (0.0, 15.0, 1169.0, 800.0)      # minX, minY, maxX, maxY
TITLE_BLOCK = (460.0, 15.0, 1170.0, 200.0)


def rot(px: float, py: float, deg: int) -> tuple[float, float]:
    """逆时针旋转（格式规范：rotation 逆时针为正）。"""
    if deg % 360 == 0:
        return px, py
    a = math.radians(deg % 360)
    c, s = math.cos(a), math.sin(a)
    return px * c - py * s, px * s + py * c


class Symbols:
    def __init__(self, path: str):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.parts = data["parts"]

    def get(self, lcsc: str) -> dict:
        p = self.parts.get(lcsc)
        if not p:
            raise KeyError(f"符号表里没有 {lcsc}，先跑 dump_symbols.js")
        if "error" in p or "geometryError" in p:
            raise ValueError(f"{lcsc} 几何获取失败：{p.get('error') or p.get('geometryError')}")
        return p

    def pin(self, lcsc: str, pad: str) -> dict:
        for q in self.get(lcsc)["pins"]:
            if str(q["num"]) == str(pad):
                return q
        raise KeyError(f"{lcsc} 上没有焊盘 {pad}")


def build(syms: Symbols) -> dict:
    owner = design.pin_owner()

    # ---- 器件
    comps = []
    used_pins: dict[tuple[str, str], tuple[float, float, str]] = {}
    for ref in design.refs_sorted():
        if ref not in PLACE:
            raise KeyError(f"{ref} 没有摆位坐标，补进 PLACE")
        model, lcsc, pkg, pads = design.DEVICES[ref]
        x, y, r = PLACE[ref]
        sym = syms.get(lcsc)
        comps.append({
            "ref": ref,
            "lcsc": lcsc,
            "name": sym["name"],
            "libraryUuid": sym["libraryUuid"],
            "x": x,
            "y": y,
            "rotation": r,
            "package": pkg,
        })
        for pad in pads:
            p = syms.pin(lcsc, pad)
            dx, dy = rot(p["x"], p["y"], r)
            used_pins[(ref, str(pad))] = (round(x + dx, 3), round(y + dy, 3), p["side"])

    # ---- 引脚引线
    wires: list[dict] = []
    bus_wires: list[dict] = []
    gnd_bus_pins: list[tuple[str, float, float, str]] = []   # (pad, absX, absY, side)

    for net, pins in design.NETS.items():
        for refpin in pins:
            ref, _, pad = refpin.partition(".")
            if (ref, pad) not in used_pins:
                raise KeyError(f"{refpin} 不在几何表里")
            ax, ay, side = used_pins[(ref, pad)]

            # 方向：从引脚往外
            if side == "left":
                length, dx, dy = (SIGNAL_DX if ref == "U1" else STUB), -1, 0
            elif side == "right":
                length, dx, dy = (SIGNAL_DX if ref == "U1" else STUB), 1, 0
            elif side == "top":
                length, dx, dy = STUB, 0, 1
            elif side == "bottom":
                length, dx, dy = STUB, 0, -1
            else:
                raise ValueError(f"{refpin} 引脚朝向未知：{side}")

            ex, ey = ax + dx * length, ay + dy * length
            wires.append({
                "net": net,
                "ref": refpin,
                "line": [ax, ay, ex, ey],
            })

    # ---- 取消"竖直汇流排"的写法
    # 实测结论（有据可查，别再试）：把 U1 右侧 18 个 GND 脚用短接线接到一根
    # 18 折点的竖直导线上，并把网络名写在导线上 —— 落盘后 LINE 顶点与短接线端点
    # 完全重合（实测 start/end 都是 (1140, yi)），但 EDA 算出的网表里这 18 个脚
    # 各自成了 $1N115…$1N132 的孤立网络，说明**折线中间顶点不作为连接点参与并网**。
    # 所以这里改成"每个脚各自一段带网名的引线"——这是 114 条信号引线已经验证可行的机制，
    # 连通性由同名网络保证，不依赖几何并点。

    # ---- No-Connect
    ncs = design.no_connect_pins()

    # ---- 几何自检：引线不能压在别的器件本体上（粗筛）
    warnings = []
    boxes = []
    for c in comps:
        sym = syms.get(c["lcsc"])
        b = sym["fullBBox"]
        boxes.append((c["ref"], b["minX"] + c["x"], b["minY"] + c["y"],
                      b["maxX"] + c["x"], b["maxY"] + c["y"]))
    for w in wires:
        ln = w["line"]
        if len(ln) != 4:
            continue
        mx, my = (ln[0] + ln[2]) / 2, (ln[1] + ln[3]) / 2
        for ref, x0, y0, x1, y1 in boxes:
            if ref == w["ref"].split(".")[0]:
                continue
            if x0 <= mx <= x1 and y0 <= my <= y1:
                warnings.append(f"引线 {w['ref']}({w['net']}) 中点落在 {ref} 本体上")

    # ---- 图框自检：器件必须落在 A4 图框内、且压不到标题栏
    for ref, x0, y0, x1, y1 in boxes:
        if x0 < SHEET[0] or y0 < SHEET[1] or x1 > SHEET[2] or y1 > SHEET[3]:
            warnings.append(
                f"{ref} 超出图框：本体 ({x0:.0f},{y0:.0f})–({x1:.0f},{y1:.0f})，"
                f"图框 {SHEET}")
        if x1 > TITLE_BLOCK[0] and y0 < TITLE_BLOCK[3]:
            warnings.append(f"{ref} 压到标题栏（禁区 x>{TITLE_BLOCK[0]:.0f} 且 "
                            f"y<{TITLE_BLOCK[3]:.0f}）")

    # ---- 器件互相重叠检测
    for i in range(len(boxes)):
        ra, ax0, ay0, ax1, ay1 = boxes[i]
        for j in range(i + 1, len(boxes)):
            rb, bx0, by0, bx1, by1 = boxes[j]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                warnings.append(f"器件重叠：{ra} 与 {rb}")

    return {
        "version": "plan-sch-1",
        "projectId": PROJECT_UUID,
        "schematicName": SCHEMATIC,
        "pageName": PAGE,
        "components": comps,
        "wires": wires,
        "busWires": bus_wires,
        "noConnects": ncs,
        "stats": {
            "components": len(comps),
            "nets": len(design.NETS),
            "wires": len(wires) + len(bus_wires),
            "noConnects": len(ncs),
            "connPoints": sum(len(v) for v in design.NETS.values()),
        },
        "warnings": warnings,
    }


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    probs = design.validate()
    if probs:
        for p in probs:
            print("✗", p)
        return 1

    if not os.path.exists(SYM):
        print(f"缺符号几何表 {SYM}，先跑 dump_symbols.js")
        return 2

    plan = build(Symbols(SYM))
    s = plan["stats"]
    print(f"器件 {s['components']} · 网络 {s['nets']} · 引线 {s['wires']} · "
          f"NC {s['noConnects']} · 连接点 {s['connPoints']}")
    if plan["warnings"]:
        print(f"\n几何提醒 {len(plan['warnings'])} 条：")
        for w in plan["warnings"]:
            print("  !", w)

    if "--check" in sys.argv:
        print("\n（--check：只自检，不写文件）")
        return 0

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print(f"\n已写出 {OUT}（{os.path.getsize(OUT)} B）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
