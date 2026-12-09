# -*- coding: utf-8 -*-
"""
机电配合检查：PCB ↔ 外壳 ↔ 元件。

这三个东西任何一处对不上，做出来就装不进去。
本脚本从 DXF / STL / BOM 三处独立读取数据再交叉验证：

  1) PCB 板框 61x55 vs 外壳内腔 61.70x55.70 → 间隙是否合理
  2) PCB 安装孔位置 vs 外壳螺柱位置
  3) 安装孔 Ø3.2 vs 螺柱 Ø2.2 底孔（M2 自攻）
  4) 板厚 1.6 + 螺柱高 5.0 vs 内腔净高 18.0（元件是否顶到顶盖）
  5) USB-C 座高度 vs 侧壁开孔位置
  6) OLED 模块厚度 vs 顶盖内腔余量

输出 HUMAN READABLE 报告 + 硬性 PASS/FAIL。
"""
import os
import sys
import json
import math

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEPS = os.path.join(ROOT, "..", ".deps")
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

OUT = os.path.join(HERE, "out")
DXF = os.path.join(ROOT, "hardware", "board_outline.dxf")

# 从 STL 生成脚本同步过来的设计参数（单一可信源在 make_case.py）
PCB_W, PCB_H, PCB_T = 61.0, 55.0, 1.6
FIT = 0.35
WALL = 2.0
IW, ID_ = PCB_W + 2 * FIT, PCB_H + 2 * FIT
STUD_H = 5.0
STUD_R = 2.2          # 螺柱外径 Ø4.4
PILOT_R = 0.85        # M2 自攻底孔 Ø1.7（螺纹芯径附近，不是外径）
PILOT_DEPTH = 4.2     # 从螺柱顶面往下深 4.2mm
INSET = 2.5
BODY_H = 20.2
LEDGE = 2.0
GLASS_W, GLASS_H = 26.0, 19.0
MOD_W = 27.3

# v2 新增：磁吸
MAG_X = 16.0
MAG_R = 3.1
MAG_DEPTH = 2.2
MAG_BOSS_R = MAG_R + 2.0
MAG_BOSS_H = MAG_DEPTH + 1.2 - WALL

# 元件实际高度（数据手册 / 常见模块实测）
H_ESP32C3 = 2.5      # 模组含屏蔽罩
H_SHT40 = 0.6        # DFN-4
H_SGP40 = 0.6        # DFN-6
H_USBC = 3.3         # 16P 母座总高（含沉板）
H_LDO = 1.2          # SOT-23-5
H_OLED_MODULE = 4.0  # 模块 PCB + 玻璃 + 排针(可弯或直插)
H_OLED_PIN = 11.5    # 直插排针可从模块背面伸出约 11mm（4P 2.54）


def read_dxf():
    """读回 DXF，独立获取板框尺寸与孔位"""
    import ezdxf
    doc = ezdxf.readfile(DXF)
    msp = doc.modelspace()
    poly = None
    holes = []
    for e in msp:
        t = e.dxftype()
        if t == "LWPOLYLINE" and poly is None and e.closed:
            pts = list(e.get_points("xy"))
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            # 过滤掉 Keep-Out 小框（面积明显更小）
            if (max(xs) - min(xs)) > 50:
                poly = (min(xs), min(ys), max(xs), max(ys))
        elif t == "CIRCLE" and abs(e.dxf.radius - 1.6) < 0.01:
            holes.append((e.dxf.center.x, e.dxf.center.y, e.dxf.radius))
    return poly, holes


def check(name, value, lo, hi, unit="mm", hard=True):
    ok = lo <= value <= hi
    tag = "PASS" if ok else ("FAIL" if hard else "WARN")
    return (tag, name, value, lo, hi, unit)


def main():
    results = []
    print("=" * 76)
    print("机电配合检查  (PCB ↔ 外壳 ↔ 元件)")
    print("=" * 76)

    # ---------- 1. 板框 vs 内腔
    poly, holes = read_dxf()
    if poly:
        bw = poly[2] - poly[0]
        bh = poly[3] - poly[1]
        print(f"\n[1] PCB 板框（从 DXF 独立读取）")
        print(f"    尺寸 {bw:.2f} x {bh:.2f} mm   安装孔 {len(holes)} 个")
        results.append(check("PCB 宽度", bw, PCB_W - 0.05, PCB_W + 0.05))
        results.append(check("PCB 高度", bh, PCB_H - 0.05, PCB_H + 0.05))
        results.append(("PASS" if abs(bw - PCB_W) < 0.05 and abs(bh - PCB_H) < 0.05
                        else "FAIL", "DXF 与外壳参数一致", 0, 0, 0, ""))
    else:
        print("\n[1] 未读到板框")
        results.append(("FAIL", "DXF 板框读取", 0, 0, 0, ""))

    # ---------- 2. 单边装配间隙
    gap_x = (IW - PCB_W) / 2
    gap_y = (ID_ - PCB_H) / 2
    print(f"\n[2] PCB 与内腔间隙")
    print(f"    X 单边 {gap_x:.2f} mm   Y 单边 {gap_y:.2f} mm")
    print(f"    合理范围 0.15–0.60 mm（<0.15 装不进，>0.6 会晃）")
    results.append(check("X 间隙", gap_x, 0.15, 0.60))
    results.append(check("Y 间隙", gap_y, 0.15, 0.60))

    # ---------- 3. 安装孔 vs 螺柱
    if holes and poly:
        # DXF 用绝对坐标（原点在板框左下），期望孔位也按绝对坐标算
        ox, oy = poly[0], poly[1]
        exp = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                exp.append((ox + (PCB_W / 2 + sx * (PCB_W / 2 - INSET)),
                            oy + (PCB_H / 2 + sy * (PCB_H / 2 - INSET))))
        maxerr = 0.0
        detail = []
        for hx, hy, hr in holes:
            best = min(math.hypot(hx - ex, hy - ey) for ex, ey in exp)
            maxerr = max(maxerr, best)
            detail.append((hx, hy, round(best, 3)))
        print(f"\n[3] 安装孔与螺柱对位")
        print(f"    DXF 绝对坐标原点 ({ox:.1f}, {oy:.1f})")
        for hx, hy, err in detail:
            print(f"    孔 ({hx:5.1f}, {hy:5.1f})  偏差 {err:.3f} mm")
        print(f"    最大偏差 {maxerr:.3f} mm（应 < 0.2 mm）")
        results.append(check("孔位偏差", maxerr, 0, 0.2))

        r_ok = all(abs(hr - 1.6) < 0.05 for _, _, hr in holes)
        results.append(("PASS" if r_ok else "FAIL", "安装孔 Ø3.2", 3.2, 3.2, 3.2, "mm"))

        # ---- 螺丝配合：M2 自攻
        m2_major, m2_core = 2.0, 1.6
        wall = STUD_R - PILOT_R                  # 螺柱壁厚（单边）
        print(f"\n    M2 自攻配合")
        print(f"      螺纹外径 {m2_major} / 芯径 {m2_core}")
        print(f"      底孔 Ø{PILOT_R*2:.2f}  深 {PILOT_DEPTH}")
        print(f"      → 咬合量 (外径-底孔)/2 = {(m2_major-PILOT_R*2)/2:.2f} mm 单边"
              f"  {'正常(0.10-0.20)' if 0.10 <= (m2_major-PILOT_R*2)/2 <= 0.20 else '异常'}")
        print(f"      螺柱壁厚 {wall:.2f} mm  "
              f"{'够结实(>0.8)' if wall >= 0.8 else '偏薄，会开裂'}")
        results.append(check("自攻咬合量", (m2_major - PILOT_R * 2) / 2, 0.10, 0.20))
        results.append(check("螺柱壁厚", wall, 0.8, 5.0))
        print(f"      螺丝穿过 PCB Ø3.2 孔，单边余量 {(3.2-m2_major)/2:.2f} mm")

    # ---------- 4. 垂直空间
    pcb_top = WALL_TOP = STUD_H + PCB_T
    clear = BODY_H - pcb_top
    print(f"\n[4] 垂直空间")
    print(f"    螺柱 {STUD_H} + 板厚 {PCB_T} = PCB 上表面在 {pcb_top:.1f} mm")
    print(f"    内腔净高 {BODY_H} → 板上方余量 {clear:.1f} mm")
    tallest = max([("ESP32-C3", H_ESP32C3), ("USB-C 座", H_USBC),
                   ("SGP40", H_SGP40), ("SHT40", H_SHT40), ("LDO", H_LDO)],
                  key=lambda x: x[1])
    print(f"    板上最高元件 {tallest[0]} {tallest[1]} mm → 剩余 {clear - tallest[1]:.1f} mm")
    results.append(check("元件净空", clear - tallest[1], 1.0, 99))

    # ---------- 5. OLED 模块 + J2 8.5mm 标准直插排母全堆叠校验
    print(f"\n[5] OLED 模块与 J2 直插排母堆叠占用")
    j2_socket_h = 8.5
    oled_above_j2 = 5.0   # 2.5mm 排针塑胶底座 + 1.2mm 模块PCB + 1.3mm 屏幕玻璃
    oled_total_stack = j2_socket_h + oled_above_j2   # 13.5 mm（插针 6mm 全进 8.5mm 排母内，无需剪脚）
    bezel_space = clear + 0.9                        # 13.6 + 0.9 = 14.5 mm
    print(f"    J2 排母高 {j2_socket_h} + OLED 模块叠高 {oled_above_j2} = 总高 {oled_total_stack:.1f} mm")
    print(f"    顶盖内壁净空 {clear:.1f} mm / 屏幕压边槽净空 {bezel_space:.1f} mm（余量 {bezel_space - oled_total_stack:.1f} mm，免剪脚直插）")
    results.append(check("OLED+J2 免剪脚直插净空", bezel_space - oled_total_stack, 0.5, 5.0))

    # ---------- 6. USB-C 开孔尺寸与 Z 轴真实对位校验
    print(f"\n[6] USB-C 开孔尺寸与 Z 轴对位")
    z_pcb_top_abs = WALL + STUD_H + PCB_T            # 8.6 mm
    usb_hole_h = 4.4
    usb_cz = z_pcb_top_abs + 1.6                     # 10.2 mm
    usb_zlo, usb_zhi = usb_cz - usb_hole_h / 2, usb_cz + usb_hole_h / 2
    j1_zlo, j1_zhi = z_pcb_top_abs, z_pcb_top_abs + H_USBC
    usb_margin = min(j1_zlo - usb_zlo, usb_zhi - j1_zhi)
    print(f"    J1 母座 Z 范围 [{j1_zlo:.1f}, {j1_zhi:.1f}] mm vs 外壳开孔 Z 范围 [{usb_zlo:.1f}, {usb_zhi:.1f}] mm")
    print(f"    上下单边最小间隙 {usb_margin:.2f} mm + 外壁 1.0mm 插头护套沉台")
    results.append(check("USB 开孔高", usb_hole_h, 3.2, 99))
    results.append(check("USB Z轴对位余量", usb_margin, 0.3, 2.0))

    # ---------- 7. 磁吸槽（v2 新增）
    print(f"\n[7] 磁吸槽")
    mag_y = (PCB_H + 2 * FIT + 2 * WALL) / 2 - 5.2
    import math as _m
    d_screw = _m.hypot(MAG_X - (PCB_W / 2 - INSET), mag_y - (PCB_H / 2 - INSET))
    print(f"    槽 Ø{MAG_R*2:.1f} 深 {MAG_DEPTH}  凸台 Ø{MAG_BOSS_R*2:.1f} 高 {MAG_BOSS_H:.1f}")
    print(f"    槽底余量 {WALL + MAG_BOSS_H - MAG_DEPTH:.2f} mm（必须 > 0.8 才不漏进内腔）")
    print(f"    距螺丝孔中心 {d_screw:.2f} mm  "
          f"间隙 {d_screw - MAG_BOSS_R - 2.2:.2f} mm")
    print(f"    凸台顶 z={WALL + MAG_BOSS_H:.1f} < PCB底 z={WALL + STUD_H:.1f}  "
          f"{'OK 不顶板' if WALL + MAG_BOSS_H < WALL + STUD_H else '顶到PCB!'}")
    results.append(check("槽底余量", WALL + MAG_BOSS_H - MAG_DEPTH, 0.8, 9))
    results.append(check("磁铁-螺柱间隙", d_screw - MAG_BOSS_R - 2.2, 0.5, 99))
    results.append(check("凸台不顶PCB",
                         (WALL + STUD_H) - (WALL + MAG_BOSS_H), 0.5, 99))

    # ---------- 8. 扩展子板（exp_gas 30×25 / exp_co2 20×16）插 J3 三维防撞校核
    print(f"\n[8] 扩展子板插装 J3(43.0, 12.0) 三维防撞校核")
    j3_x, j3_y = 43.0, 12.0
    sw_tube_left_x = 56.0 - 2.5          # 顶盖按键导筒外径 Ø5.0mm 左边缘 = 53.5mm
    exp_specs = [
        ("exp_gas (30×25)", 30.0, 25.0, 8.0, -8.0, 8.5 + 1.6 + 1.25),
        ("exp_co2 (20×16)", 20.0, 16.0, 3.5, -4.5, 8.5 + 1.6 + 1.20),
    ]
    for ename, ew, eh, j1_ox, j1_oy, ez_top in exp_specs:
        cx_pcb, cy_pcb = j3_x - j1_ox, j3_y - j1_oy
        x_lo, x_hi = cx_pcb - ew / 2, cx_pcb + ew / 2
        y_lo, y_hi = cy_pcb - eh / 2, cy_pcb + eh / 2
        wall_gap = min(x_lo, PCB_W - x_hi, y_lo, PCB_H - y_hi)
        tube_gap = sw_tube_left_x - x_hi
        z_gap = clear - ez_top
        print(f"    {ename}: X=[{x_lo:.1f}, {x_hi:.1f}] Y=[{y_lo:.1f}, {y_hi:.1f}] 顶高={ez_top:.2f}mm "
              f"→ 距板边 {wall_gap:.1f}mm / 距按键导筒 {tube_gap:.1f}mm / 距顶盖 {z_gap:.2f}mm")
        results.append(check(f"{ename} 距按键导筒间隙", tube_gap, 1.5, 99))
        results.append(check(f"{ename} 顶部净空", z_gap, 1.0, 99))

    # ---------- 汇总
    print("\n" + "=" * 76)
    fails = [r for r in results if r[0] == "FAIL"]
    warns = [r for r in results if r[0] == "WARN"]
    for tag, name, val, lo, hi, unit in results:
        if tag != "PASS":
            print(f"  [{tag}] {name}: {val} (期望 {lo}–{hi} {unit})")
    if not fails:
        print(f"  全部 {len(results)} 项通过"
              + (f"，{len(warns)} 项警告" if warns else ""))
    else:
        print(f"  {len(fails)} 项失败")
    print("=" * 76)

    rep = {
        "checks": [{"tag": t, "name": n, "value": v, "expect": [lo, hi], "unit": u}
                   for t, n, v, lo, hi, u in results],
        "passed": len(results) - len(fails),
        "failed": len(fails),
        "warned": len(warns),
    }
    with open(os.path.join(OUT, "fits.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print("报告 -> enclosure/out/fits.json")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
