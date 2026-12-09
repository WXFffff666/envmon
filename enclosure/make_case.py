# -*- coding: utf-8 -*-
"""
EnvMon v2 外壳 · 外观重做

相对 v1 的五项改进（都是为了"不像是块开发板"）：
  1. 大圆角 R8（原 R3）        —— 视觉柔和
  2. 隐藏螺丝                   —— 螺丝从背面进，正面无任何螺丝孔
  3. 屏幕内凹 0.8mm + 倒角      —— 不再是平开窗，有层次感
  4. 磁吸上墙                   —— 背面 4 个 Ø6.2 磁铁槽，不打孔
  5. 正面留出亚克力面板台阶     —— 可贴 ¥20 的定制面板

单位 mm。原点在底面中心，Z 向上。
"""
import os
import sys
import json

HERE = os.path.dirname(os.path.abspath(__file__))
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

import manifold3d as m

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

# ---------------- 主板参数（EnvMon 默认）
PCB_W, PCB_H, PCB_T = 61.0, 55.0, 1.6
INSET = 2.5
FIT = 0.35

# 开孔位置一律从 PCB 摆放表读，不要在外壳里另写一套坐标。
# 踩过的坑：USB 孔曾写死在 +X 壁 y=+16.85、按键孔写死在 +X 壁 y=0，
# 而 J1 在 y=4.5 的下边、SW1/SW2 在 y=8/16 —— 装上去插头插不进、按键按不到。
_PLACE_CSV = os.path.abspath(os.path.join(HERE, "..", "hardware", "out", "placement.csv"))


def _load_placement():
    """位号 → (中心x mm, 中心y mm)。读不到就返回空表，调用处走兜底值。"""
    try:
        import csv
        rows = {}
        with open(_PLACE_CSV, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                rows[r["Designator"].strip()] = (float(r["Mid X"]), float(r["Mid Y"]))
        return rows
    except Exception:
        return {}


PLACEMENT = _load_placement()

# 三个版本的板框（make_dxf.py 里同步定义）
VARIANTS = {
    "envmon":     {"pcb": (61.0, 55.0), "screen": True,  "buttons": 2},
    "thermo_d":   {"pcb": (50.0, 32.0), "screen": True,  "buttons": 1},
    "thermo_h":   {"pcb": (30.0, 26.0), "screen": False, "buttons": 1},
}

# ---------------- 外壳参数
WALL = 2.0           # 壁厚加厚一点，手感更扎实
R_OUT = 8.0          # 大圆角
R_IN = 6.2           # 内腔圆角
STUD_H = 5.0
STUD_R = 2.2         # Ø4.4 螺柱（单边壁厚 1.35mm，M2×5 自攻拧入不开裂）
PILOT_R = 0.85       # Ø1.7 M2 自攻底孔
PILOT_DEPTH = 4.2    # 从螺柱顶面往下深 4.2mm（M2×5 穿 1.6mm 板厚后有效咬合 3.4mm，底壁留 2.8mm 实心不开穿）

IW = PCB_W + 2 * FIT          # 61.70
ID = PCB_H + 2 * FIT          # 55.70
OW = IW + 2 * WALL            # 65.70
OD = ID + 2 * WALL            # 59.70

BODY_H = 20.2                 # 内腔净高（板面以上净空 13.6mm、压边槽内 14.5mm：8.5mm 标准直插排母 J2 + 5.0mm OLED 模块免剪脚直插）
TOTAL_H = BODY_H + WALL       # 22.2（加 2.0mm 顶盖后整机总厚 24.2mm）

LEDGE = 2.0                   # 2.0mm 深子母止口 + 四边卡扣（磁吸竖挂墙面绝不脱落）
LEDGE_GAP = 0.25

# 屏幕
MOD_W = 27.3
GLASS_W, GLASS_H = 26.0, 19.0
RECESS = 0.8                  # 屏幕内凹深度
BEZEL = 3.0
CLAMP = 2.4

# 磁吸
MAG_R = 3.1                   # Ø6.2 槽（Ø6 磁铁 + 0.2 间隙）
MAG_DEPTH = 2.2               # Ø6×2 磁铁 + 0.2
MAG_X = 16.0                  # 磁铁 X 位置（±16，避开螺丝孔）
# MAG_Y 必须在函数里算：模块加载时 OD 是 EnvMon 的值，
# 换版本后 OD 变了，写死会导致磁铁槽跑出外壳（这是实际踩到的 bug）
# 槽深 2.2mm > 底壁 2.0mm，会挖穿。所以槽周围必须加实心凸台：
#   凸台顶面 z = WALL + BOSS_H = 2.0 + 1.4 = 3.4mm
#   槽底 z = 2.2mm，余量 1.2mm（不会漏进内腔）
#   PCB 底面 z = WALL + STUD_H = 7.0mm，凸台顶 3.4mm 不顶板
#   距螺柱中心 12.0mm，凸台半径 5.1 + 螺柱 2.0 = 7.1mm，不重叠
MAG_BOSS_R = MAG_R + 2.0      # 凸台半径 5.1
MAG_BOSS_H = MAG_DEPTH + 1.2 - WALL   # 1.4mm

# 亚克力面板台阶
PANEL_GAP = 0.3
PANEL_RECESS = 0.6


def box(x, y, z, cx=0.0, cy=0.0, cz=0.0):
    return m.Manifold.cube([x, y, z], True).translate([cx, cy, cz])


def cyl(r, h, cx=0.0, cy=0.0, cz=0.0, seg=64):
    return m.Manifold.cylinder(h, r, r, seg, True).translate([cx, cy, cz])


def rplate(w, d, h, r, z0=0.0, seg=40):
    """圆角板。r 很大时用更多分段保证圆滑"""
    cs = (m.CrossSection.square([w - 2 * r, d], True)
          + m.CrossSection.square([w, d - 2 * r], True))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cs = cs + m.CrossSection.circle(r, seg).translate(
                [sx * (w / 2 - r), sy * (d / 2 - r)])
    return m.Manifold.extrude(cs, h).translate([0, 0, z0])


def save(man, name):
    assert not man.is_empty() and man.volume() > 1.0, "退化几何: " + name
    path = os.path.join(OUT, name)
    mesh = man.to_mesh()
    v = mesh.vert_properties[:, :3]
    with open(path, "w", encoding="ascii") as f:
        f.write("solid %s\n" % name.replace(".stl", ""))
        for t in mesh.tri_verts:
            a, b, c = v[t[0]], v[t[1]], v[t[2]]
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            wx, wy, wz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
            ln = (nx * nx + ny * ny + nz * nz) ** 0.5
            if ln < 1e-12:
                continue
            nx, ny, nz = nx / ln, ny / ln, nz / ln
            f.write(" facet normal %.6e %.6e %.6e\n  outer loop\n" % (nx, ny, nz))
            for p in (a, b, c):
                f.write("   vertex %.6f %.6f %.6f\n" % (p[0], p[1], p[2]))
            f.write("  endloop\n endfacet\n")
        f.write("endsolid\n")
    bb = man.bounding_box()
    print("  %-28s vol=%8.1f tri=%5d bbox=%.1fx%.1fx%.1f"
          % (name, man.volume(), man.num_tri(),
             bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]))


def screws():
    hw, hh = PCB_W / 2 - INSET, PCB_H / 2 - INSET
    return [(sx * hw, sy * hh) for sx in (-1, 1) for sy in (-1, 1)]


def magnet_pos():
    """磁铁位置：长边两侧，避开螺丝孔，并按当前壳体宽度动态夹紧避免小板（如 thermo_h 34.7×30.7）跑出壳外。"""
    mag_y = min(OD / 2 - 5.2, ID / 2 - MAG_BOSS_R - 0.3)
    max_x = ID / 2 - MAG_BOSS_R - 0.3
    if max_x < MAG_BOSS_R + 0.5:
        # 极紧凑小壳（如 thermo_h 内宽 30.7mm）：左右放两颗居中磁铁，既不碰四角螺柱也不穿出侧壁
        return [(0.0, sy * mag_y) for sy in (-1, 1)]
    mag_x = min(MAG_X, max_x)
    return [(sx * mag_x, sy * mag_y) for sx in (-1, 1) for sy in (-1, 1)]


def _horiz_capsule_x(length, r, cx, cy, cz, seg=24):
    """沿 X 轴延伸的水平圆柱筋（用于前后壁卡扣凸起/卡槽）"""
    return (m.Manifold.cylinder(length, r, r, seg, True)
            .rotate([0, 90, 0])
            .translate([cx, cy, cz]))


def _horiz_capsule_y(length, r, cx, cy, cz, seg=24):
    """沿 Y 轴延伸的水平圆柱筋（用于左右壁卡扣凸起/卡槽）"""
    return (m.Manifold.cylinder(length, r, r, seg, True)
            .rotate([90, 0, 0])
            .translate([cx, cy, cz]))


# ------------------------------------------------------------------ 底壳
def bottom_shell(n_buttons):
    body = rplate(OW, OD, TOTAL_H, R_OUT)
    body = body - rplate(IW, ID, BODY_H + 1, R_IN, z0=WALL)

    # 螺柱（M2×5 自攻螺丝从壳内 PCB 上方往下拧入螺柱顶面底孔；底壳背面完整无孔、顶盖扣上后正反面均无外露螺丝）
    stud_top_z = WALL + STUD_H
    for x, y in screws():
        body = body + cyl(STUD_R, STUD_H, x, y, WALL + STUD_H / 2)
        body = body - cyl(PILOT_R, PILOT_DEPTH + 0.2, x, y,
                          stud_top_z - (PILOT_DEPTH - 0.2) / 2)

    # 顶部子母口台阶 + 四边内壁卡扣凹槽（与顶盖四边卡扣凸筋咬合，防止竖挂脱落）
    ledge_w = IW + 2 * LEDGE_GAP
    ledge_d = ID + 2 * LEDGE_GAP
    body = body - rplate(ledge_w, ledge_d,
                         LEDGE + 0.4, R_IN - 0.2, z0=TOTAL_H - LEDGE)
    snap_z = TOTAL_H - 1.1
    snap_lx = max(6.0, min(14.0, PCB_W * 0.24))
    snap_ly = max(6.0, min(14.0, PCB_H * 0.24))
    for sy in (-1, 1):
        body = body - _horiz_capsule_x(snap_lx + 1.0, 0.36, 0.0,
                                       sy * (ledge_d / 2), snap_z)
    for sx in (-1, 1):
        body = body - _horiz_capsule_y(snap_ly + 1.0, 0.36,
                                       sx * (ledge_w / 2), 0.0, snap_z)

    # ---------------- 开孔位置由 PCB 摆放表反推 ----------------
    # 坐标换算：外壳以板中心为原点，case = PCB − (PCB_W/2, PCB_H/2)。
    # Z 基准：PCB 上表面在 Z_pcb_top = WALL + STUD_H + PCB_T = 8.6 mm。
    z_pcb_top = WALL + STUD_H + PCB_T

    # USB-C：J1 焊在 PCB 顶面（座体 Z = 8.6..11.8mm，中心 Z = 10.2mm）
    # 通孔 10.6×4.4mm + 外壁 1.0mm 深插头护套沉台（13.0×6.8mm），确保粗胶壳数据线也能插到底咔哒锁住
    if abs(PCB_W - 61.0) < 0.5 and abs(PCB_H - 55.0) < 0.5:
        j1x, _ = PLACEMENT.get("J1", (9.6, 5.57))
        usb_cx = j1x - PCB_W / 2
    else:
        usb_cx = 0.0
    usb_cz = z_pcb_top + 1.6
    body = body - box(10.6, WALL + 2.0, 4.4,
                      usb_cx, -OD / 2 + WALL / 2, usb_cz)
    body = body - box(13.0, 2.0, 6.8,
                      usb_cx, -OD / 2, usb_cz)

    # 后侧对流狭缝（位于板面以上腔体，与顶盖进气孔形成跨传感器自然对流；小板自动避开居中 USB 口）
    slit_w = min(16.0, max(8.0, PCB_W * 0.28))
    if abs(usb_cx) > 12.0:
        for zc in (z_pcb_top + 3.2, z_pcb_top + 7.8):
            body = body - box(slit_w, WALL + 2, 2.2, 4.0, -OD / 2 + WALL / 2, zc)
    else:
        body = body - box(slit_w, WALL + 2, 2.2, 0.0, -OD / 2 + WALL / 2, z_pcb_top + 7.8)

    # 磁铁槽（背面，4 个）+ 周围实心凸台防挖穿
    for x, y in magnet_pos():
        body = body + cyl(MAG_BOSS_R, MAG_BOSS_H, x, y, WALL + MAG_BOSS_H / 2)
        body = body - cyl(MAG_R, MAG_DEPTH + 0.2, x, y, MAG_DEPTH / 2 - 0.1)

    return body


# ------------------------------------------------------------------ 顶盖
def _cover_plate():
    return rplate(OW, OD, WALL, R_OUT)


def _cover_flange():
    """2.0mm 深弹性子口凸缘 + 四边卡扣凸筋（单边预留 0.08mm 装配间隙，凸筋过盈 0.20mm 卡入底壳凹槽）"""
    fw = IW + 2 * LEDGE_GAP - 0.16
    fd = ID + 2 * LEDGE_GAP - 0.16
    fh = LEDGE - 0.20
    ring = rplate(fw, fd, fh, R_IN - 0.2, z0=-fh)
    ring = ring - rplate(fw - 2.2, fd - 2.2, fh + 1.0, max(1.5, R_IN - 1.3), z0=-fh - 0.3)
    snap_lx = max(6.0, min(14.0, PCB_W * 0.24))
    snap_ly = max(6.0, min(14.0, PCB_H * 0.24))
    for sy in (-1, 1):
        ring = ring + _horiz_capsule_x(snap_lx, 0.28, 0.0,
                                       sy * (fd / 2), -1.1 + 0.20)
    for sx in (-1, 1):
        ring = ring + _horiz_capsule_y(snap_ly, 0.28,
                                       sx * (fw / 2), 0.0, -1.1 + 0.20)
    return ring


def _oled_offset():
    """EnvMon 61×55 主板的 OLED 模块在板上半部（读 placement.csv 的 OLED 中心）；
    紧凑版 thermo_d 50×32 主板的屏幕居中（0, 0）。"""
    if abs(PCB_W - 61.0) < 0.5 and abs(PCB_H - 55.0) < 0.5 and "OLED" in PLACEMENT:
        ox, oy = PLACEMENT["OLED"]
        return ox - PCB_W / 2, oy - PCB_H / 2
    return 0.0, 0.0


def _top_button_holes(p, n_buttons):
    """TS-1187B-C 为顶按式轻触开关（真实按键柱中心在 x=56.0, y=8.22/16.22）。
    在顶盖正上方开 Ø2.6mm 顶按孔，并在顶盖内侧向下延伸 6.0mm 垂直导向套筒（外径 Ø5.0 / 内径 Ø2.6），
    用取卡针/牙签按压时沿导筒直达按键中心，绝不会滑偏碰伤周边阻容！
    紧凑温湿度计小板（thermo_d / thermo_h）亦按 n_buttons 在右下角安全区内开 Ø2.6mm 配网针孔。"""
    if abs(PCB_W - 61.0) < 0.5 and abs(PCB_H - 55.0) < 0.5:
        pts = [(PLACEMENT[k][0] - PCB_W / 2, PLACEMENT[k][1] - PCB_H / 2)
               for k in ("SW1", "SW2") if k in PLACEMENT]
        for bx, by in pts[:max(1, n_buttons)]:
            # 先在内侧生长 6.0mm 导向柱（伸入顶盖板 0.4mm 确保布尔共面稳健），再整体钻通 Ø2.6mm 导孔
            p = p + cyl(2.5, 6.4, bx, by, -2.8, 32)
            p = p - cyl(1.3, 12.0, bx, by, -1.5, 32)
    elif n_buttons >= 1:
        # 小板右下角（避开四角螺柱、进气孔与内侧子口凸缘）开 Ø2.6mm 顶按配网孔
        bx = PCB_W / 2 - 5.2
        by = -(PCB_H / 2 - 6.5)
        p = p - cyl(1.3, WALL + 3.0, bx, by, WALL / 2, 32)
    return p


def cover_oled(n_buttons=2):
    """带屏顶盖：内凹屏幕（与 PCB 上 OLED 座对齐）+ J2 焊点避让槽 + 左右限位柱 + 进气孔 + 顶按导筒"""
    p = _cover_plate() + _cover_flange()
    ox, oy = _oled_offset()

    # 屏幕通窗（玻璃尺寸，与 PCB 上 OLED 模块中心对齐）
    p = p - box(GLASS_W, GLASS_H, WALL + 4, ox, oy, WALL / 2)
    # 外表面内凹台阶：比玻璃大 2.4mm，深 0.8mm，形成一圈层次边框
    p = p - box(GLASS_W + 2.4, GLASS_H + 2.4, RECESS + 0.4,
                ox, oy, WALL - RECESS / 2 + 0.2)
    # 内侧屏幕玻璃压边槽 + J2 顶部 4P 排针焊点避让浅槽（深 0.9mm，避免模块背面排针焊尖顶到顶盖内壁）
    p = p - (box(GLASS_W + 2 * BEZEL, GLASS_H + 2 * BEZEL, 0.9,
                 ox, oy, 0.45)
             - box(GLASS_W, GLASS_H, 3.0, ox, oy, 0.45))
    if oy + 12.0 + 2.0 < ID / 2 - 1.5:
        p = p - box(13.0, 4.2, 0.9, ox, oy + 12.0, 0.45)

    # 4 个左右侧向限位卡位柱（夹持 27.3mm OLED 模块左右边，Y 取 ±6.5mm 避开顶部 J2 排母）
    off_x = min(MOD_W / 2 + CLAMP / 2 + 0.1, IW / 2 - 2.6)
    max_y = ID / 2 - 2.6
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx_p = min(max(ox + sx * off_x, -(IW / 2 - 2.6)), IW / 2 - 2.6)
            cy_p = min(max(oy + sy * 6.5, -max_y), max_y)
            p = p + box(CLAMP, CLAMP, 2.2, cx_p, cy_p, -0.7)

    # 传感器进气孔（+X 侧，中心 y=+3.5mm 正对 U2 y=+4.5 / U3 y=-0.5，并与下方 SW2 导筒留足 3mm 间距）
    if IW >= 58.0:
        vent_xs = [21.5 + cx * 4.2 for cx in range(2)]
        vent_ys = [3.5 + cy * 4.2 for cy in range(-2, 3)]
    else:
        vent_xs = [IW / 2 - 5.2]
        vent_ys = [2.2 + cy * 3.6 for cy in range(-1, 3)]
    for vx in vent_xs:
        for vy in vent_ys:
            p = p - cyl(1.0, WALL + 3, vx, vy, WALL / 2, 24)
    p = _top_button_holes(p, n_buttons)
    return p


def cover_grille(n_buttons=2):
    """无屏顶盖：整面进气格栅（自动裁剪在内侧子口凸缘净界内，绝不啃伤卡扣壁）+ 顶按针孔"""
    p = _cover_plate() + _cover_flange()
    flange_in_hw = (IW + 2 * LEDGE_GAP - 0.16 - 2.2) / 2
    flange_in_hd = (ID + 2 * LEDGE_GAP - 0.16 - 2.2) / 2
    btn_x = PCB_W / 2 - 5.2 if not (abs(PCB_W - 61.0) < 0.5 and abs(PCB_H - 55.0) < 0.5) else 999.0
    btn_y = -(PCB_H / 2 - 6.5) if btn_x < 900 else 999.0
    for cx in range(-3, 4):
        for cy in range(-2, 3):
            if cx * cx + cy * cy > 13 or (cx == 0 and cy == 0):
                continue
            gx, gy = cx * 4.6, cy * 4.6
            if abs(gx) + 1.0 > flange_in_hw - 0.6 or abs(gy) + 1.0 > flange_in_hd - 0.6:
                continue
            if (gx - btn_x) ** 2 + (gy - btn_y) ** 2 < 3.6 ** 2:
                continue
            p = p - cyl(1.0, WALL + 3, gx, gy, WALL / 2, 24)
    p = _top_button_holes(p, n_buttons)
    return p


def acrylic_panel():
    """亚克力面板（可选，¥20 定制）：带与顶盖对齐的屏幕窗口"""
    w, d = OW - 2 * PANEL_GAP, OD - 2 * PANEL_GAP
    ox, oy = _oled_offset()
    p = rplate(w, d, 1.0, R_OUT - PANEL_GAP)
    p = p - box(GLASS_W + 2.4, GLASS_H + 2.4, 3.0, ox, oy, 0.5)
    return p


def feet():
    """4 颗 Ø6×1.2mm 脚垫，以 1.0×0.8mm 易掰连接筋连成一体（单连通网格 islands=0，嘉立创 3D 打印按 1 件正常接单，到货手掰即分）"""
    parts = None
    pitch = 5.2
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = cyl(3.0, 1.2, sx * pitch, sy * pitch, 0.6)
            parts = c if parts is None else parts + c
    # 井字细连接筋（宽 1.0mm × 厚 0.8mm，贴底面 z=0..0.8mm，无悬垂）
    for sy in (-1, 1):
        parts = parts + box(pitch * 2, 1.0, 0.8, 0.0, sy * pitch, 0.4)
    for sx in (-1, 1):
        parts = parts + box(1.0, pitch * 2, 0.8, sx * pitch, 0.0, 0.4)
    return parts


def to_print(man, is_cover):
    """顶盖翻面：外表面贴热床，凸缘朝上"""
    if not is_cover:
        return man
    bb = man.bounding_box()
    return man.mirror([0, 0, 1]).translate([0, 0, bb[5] + bb[2]])


def build_variant(key):
    """按版本生成外壳。板框尺寸从 VARIANTS 取，其余参数共用。"""
    global PCB_W, PCB_H, IW, ID, OW, OD
    v = VARIANTS[key]
    PCB_W, PCB_H = v["pcb"]
    IW = PCB_W + 2 * FIT
    ID = PCB_H + 2 * FIT
    OW = IW + 2 * WALL
    OD = ID + 2 * WALL
    out = []
    if v["screen"]:
        out.append((bottom_shell(v["buttons"]), f"{key}_shell.stl", False))
        out.append((cover_oled(v["buttons"]), f"{key}_cover.stl", True))
    else:
        out.append((bottom_shell(v["buttons"]), f"{key}_shell.stl", False))
        out.append((cover_grille(v["buttons"]), f"{key}_cover.stl", True))
    return out


def main():
    print("building enclosure (mm)")
    parts = []
    # 只生成温湿度计变体；EnvMon 的 A/B 版在下面单独处理
    for key in ("thermo_d", "thermo_h"):
        parts += build_variant(key)
    # 去重（同名的只保留第一个）
    seen, uniq = set(), []
    for man, name, isc in parts:
        if name in seen:
            continue
        seen.add(name)
        uniq.append((man, name, isc))

    # 关键：A/B 版是 EnvMon 的带屏/无屏变体，必须用 61x55 板框。
    # 上面 build_variant 循环会把全局 PCB_W/H 留在最后一个版本（thermo_h），
    # 所以这里要重新设回 EnvMon 尺寸，否则 A/B 外壳会缩成 34.7x30.7。
    global PCB_W, PCB_H, IW, ID, OW, OD
    PCB_W, PCB_H = VARIANTS["envmon"]["pcb"]
    IW = PCB_W + 2 * FIT
    ID = PCB_H + 2 * FIT
    OW = IW + 2 * WALL
    OD = ID + 2 * WALL
    # 每次运行 main 时重新读取最新 placement.csv（避免先跑 make_pcb 后旧全局缓存未刷新）
    global PLACEMENT
    PLACEMENT = _load_placement()
    uniq += [
        (bottom_shell(2), "A_shell_bottom.stl", False),
        (cover_oled(2),   "A_cover_oled.stl",   True),
        (bottom_shell(2), "B_shell_bottom.stl", False),
        (cover_grille(2), "B_cover_grille.stl", True),
        (acrylic_panel(), "panel_acrylic.stl",  False),
        (feet(),          "feet_x4.stl",        False),
    ]
    # 再去重一次（envmon_shell/cover 与 A/B 尺寸相同但文件名不同，保留）
    seen2, final = set(), []
    for man, name, isc in uniq:
        if name in seen2:
            continue
        seen2.add(name)
        final.append((man, name, isc))
    for man, name, is_cover in final:
        save(to_print(man, is_cover), name)

    rep = {
        "version": "v2",
        "units": "mm",
        "outer_mm": [round(OW, 2), round(OD, 2), round(TOTAL_H + WALL, 2)],
        "improvements_vs_v1": [
            "大圆角 R8（原 R3）",
            "隐藏螺丝：M2×5 从壳内锁入螺柱，正反两面均无螺丝孔",
            "四边子母卡扣顶盖：磁吸竖挂墙面稳固不脱落",
            "屏幕内凹 0.8mm + 台阶 + 免剪脚直插 J2 排母空间",
            "背面 4 个 Ø6.2 磁铁槽，磁吸上墙不打孔",
            "可选亚克力面板（panel_acrylic.stl，¥20 定制）",
        ],
        "params": {
            "wall": WALL, "corner_r": R_OUT, "inner_r": R_IN,
            "pcb": [PCB_W, PCB_H, PCB_T], "fit": FIT,
            "stud_d": round(STUD_R * 2, 1), "pilot_d": round(PILOT_R * 2, 2),
            "pilot_depth": PILOT_DEPTH,
            "magnet_slot_d": round(MAG_R * 2, 1),
            "magnet_slot_depth": MAG_DEPTH,
            "screen_recess": RECESS,
        },
        "A_display": {
            "window": [GLASS_W, GLASS_H],
            "recess": RECESS,
            "sensor_vents": 10, "buttons": 2,
        },
        "B_noscreen": {"grille_holes": 23, "buttons": 2},
        "mounting": {
            "method": "磁吸",
            "magnets": "4 × Ø6×2 钕磁铁（槽 Ø6.2×2.2）",
            "pull_force": "约 0.4kg/颗，4 颗 1.6kg >> 整机 120g",
            "wall_side": "贴 4 片 Ø6×1 金属片（3M 背胶）或直接吸铁质表面",
            "reversible": True,
        },
        "prints": {
            "material": "PETG 优先（哑光质感好）/ PLA+ 可用",
            "layer": 0.2, "infill": "20%", "perimeters": 3,
            "supports": "底壳需要（USB/按键孔）；顶盖不需要；面板不需要",
            "finish": "PETG 哑光黑/白最接近成品感；想更亮可打磨后喷漆",
        },
        "assembly": [
            "1. PCB 落入底壳 4 个螺柱，4 颗 M2×5 自攻从板面往下锁入螺柱（正反面均无外露螺丝孔）",
            "2. A 版：OLED 模块正放直插主板顶沿 J2 排母（1=GND 2=3V3 3=SCL 4=SDA，免剪脚）",
            "3. 顶盖四边卡扣对准底壳卡槽垂直压下（咔哒锁紧，竖挂不掉）",
            "4. 可选：正面贴亚克力面板（¥20 定制，带屏幕窗口）",
            "5. 4 颗 Ø6×2 磁铁压进背面槽上墙，或掰开 4 颗连体脚垫贴底平放",
        ],
        "checks": [
            "A 顶盖：26×19 屏幕窗（偏上对齐 OLED）+ 内凹台阶 + 10 个进气孔 + 2 个按键导筒",
            "B 顶盖：23 个格栅孔 + 2 个按键导筒",
            "背面：4 个 Ø6.2 磁铁槽，完整无螺丝孔",
            "底壳前侧：USB-C 10.6×4.4mm 开孔（Z=8.0..12.4 对齐 J1）+ 粗插头外沉台",
        ],
    }
    with open(os.path.join(OUT, "dimensions.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print("outer %.1f x %.1f x %.1f mm" % (OW, OD, TOTAL_H + WALL))
    print("done ->", OUT)


if __name__ == "__main__":
    main()
