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
    # --- Col 1 (x=125)：USB-C 输入 + CC/USB 串联电阻 + 水浸接口
    "J1": (125, 670, 0),
    "R7": (125, 480, 0),
    "R8": (125, 415, 0),
    "R1": (125, 340, 0),
    "R2": (125, 275, 0),
    "J4": (125, 185, 0),
    # --- Col 2 (x=315)：I2C 上拉 + 按键 + 限流电阻 + 状态 LED（全部位于 x<460 标题栏左侧）
    "R3": (315, 690, 0),
    "R4": (315, 625, 0),
    "SW1": (315, 535, 0),
    "SW2": (315, 455, 0),
    "R5": (315, 370, 0),
    "R6": (315, 305, 0),
    "D1": (315, 225, 0),
    "D2": (315, 145, 0),
    # --- Col 3 (x=535，y>230)：TVS + LDO + 电源去耦 + 复位上拉
    "U5": (535, 675, 0),
    "U4": (535, 520, 0),
    "C1": (535, 435, 0),
    "C2": (535, 370, 0),
    "C3": (535, 305, 0),
    "R9": (535, 245, 0),
    # --- Col 4 (x=705，y>350)：复位滤波与传感器/模组去耦电容列
    "C4": (705, 690, 0),
    "C5": (705, 620, 0),
    "C6": (705, 550, 0),
    "C7": (705, 480, 0),
    "C8": (705, 410, 0),
    # --- Col 5 (x=870，y=470)：ESP32-C3-MINI-1-N4 主控
    "U1": (870, 470, 0),
    # --- Col 6 (x=1060，y>280)：OLED 排母 + 温湿度/VOC 传感器 + 2x4P 扩展排母
    "J2": (1060, 715, 0),
    "U2": (1060, 605, 0),
    "U3": (1060, 455, 0),
    "J3": (1060, 315, 0),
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

    # ---- 几何自检：引线与器件本体（含上方文字余量）、图框、标题栏、其它引线均不重叠
    warnings = []
    boxes = []
    padded_boxes = []
    for c in comps:
        sym = syms.get(c["lcsc"])
        b = sym["fullBBox"]
        x0, y0, x1, y1 = b["minX"] + c["x"], b["minY"] + c["y"], b["maxX"] + c["x"], b["maxY"] + c["y"]
        boxes.append((c["ref"], x0, y0, x1, y1))
        # 器件上方预留 22 单位（220 mil）给自动位号与型号文本
        padded_boxes.append((c["ref"], x0 - 4, y0 - 6, x1 + 4, y1 + 22))

    def seg_hits_box(ln: list[float], bx0: float, by0: float, bx1: float, by1: float) -> bool:
        sx0, sx1 = min(ln[0], ln[2]), max(ln[0], ln[2])
        sy0, sy1 = min(ln[1], ln[3]), max(ln[1], ln[3])
        return sx0 <= bx1 and bx0 <= sx1 and sy0 <= by1 and by0 <= sy1

    for w in wires:
        ln = w["line"]
        if len(ln) != 4:
            continue
        wref = w["ref"].split(".")[0]
        for ref, x0, y0, x1, y1 in padded_boxes:
            if ref == wref:
                continue
            if seg_hits_box(ln, x0, y0, x1, y1):
                warnings.append(f"引线 {w['ref']}({w['net']}) 侵入 {ref} 区域")
        # 引线端点图框/标题栏检查
        for px, py in ((ln[0], ln[1]), (ln[2], ln[3])):
            if px < SHEET[0] + 10 or py < SHEET[1] + 10 or px > SHEET[2] - 10 or py > SHEET[3] - 10:
                warnings.append(f"引线 {w['ref']} 端点 ({px:.0f},{py:.0f}) 贴近或超出图框 {SHEET}")
            if px > TITLE_BLOCK[0] and py < TITLE_BLOCK[3] + 10:
                warnings.append(f"引线 {w['ref']} 端点 ({px:.0f},{py:.0f}) 压到标题栏")

    # ---- 不同器件的引线互相碰撞检查
    for i in range(len(wires)):
        la = wires[i]["line"]
        ra = wires[i]["ref"].split(".")[0]
        ax0, ax1 = min(la[0], la[2]) - 5, max(la[0], la[2]) + 5
        ay0, ay1 = min(la[1], la[3]) - 2, max(la[1], la[3]) + 2
        for j in range(i + 1, len(wires)):
            rb = wires[j]["ref"].split(".")[0]
            if ra == rb:
                continue
            lb = wires[j]["line"]
            if seg_hits_box(lb, ax0, ay0, ax1, ay1):
                warnings.append(f"不同器件引线过近/相交：{wires[i]['ref']} 与 {wires[j]['ref']}")

    # ---- 图框自检：器件（含上方文字余量）必须落在 A4 图框内、且压不到标题栏
    for ref, x0, y0, x1, y1 in padded_boxes:
        if x0 < SHEET[0] or y0 < SHEET[1] or x1 > SHEET[2] or y1 > SHEET[3]:
            warnings.append(
                f"{ref} 超出图框：含字区域 ({x0:.0f},{y0:.0f})–({x1:.0f},{y1:.0f})，"
                f"图框 {SHEET}")
        if x1 > TITLE_BLOCK[0] and y0 < TITLE_BLOCK[3]:
            warnings.append(f"{ref} 压到标题栏（禁区 x>{TITLE_BLOCK[0]:.0f} 且 "
                            f"y<{TITLE_BLOCK[3]:.0f}）")

    # ---- 器件（含上方文字余量）互相重叠检测
    for i in range(len(padded_boxes)):
        ra, ax0, ay0, ax1, ay1 = padded_boxes[i]
        for j in range(i + 1, len(padded_boxes)):
            rb, bx0, by0, bx1, by1 = padded_boxes[j]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                warnings.append(f"器件或文字区重叠：{ra} 与 {rb}")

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
