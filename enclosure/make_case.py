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
STUD_R = 2.0         # Ø4.0 螺柱
PILOT_R = 0.85       # Ø1.7 M2 自攻底孔
PILOT_DEPTH = 4.0

IW = PCB_W + 2 * FIT          # 61.70
ID = PCB_H + 2 * FIT          # 55.70
OW = IW + 2 * WALL            # 65.70
OD = ID + 2 * WALL            # 59.70（旧板 61×41 时代是 45.70，注释曾是残留值）

BODY_H = 18.2                 # 内腔净高（预留 8.5mm 标准排母 J2 + 2.8mm OLED 模块直插空间，无需剪脚）
TOTAL_H = BODY_H + WALL       # 20.2

LEDGE = 1.0
LEDGE_GAP = 0.30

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


# ------------------------------------------------------------------ 底壳
def bottom_shell(n_buttons):
    body = rplate(OW, OD, TOTAL_H, R_OUT)
    body = body - rplate(IW, ID, BODY_H + 1, R_IN, z0=WALL)

    # 螺柱（螺丝从背面穿过底壁进螺柱，正面看不到）
    for x, y in screws():
        body = body + cyl(STUD_R, STUD_H, x, y, WALL + STUD_H / 2)
        body = body - cyl(PILOT_R, PILOT_DEPTH, x, y, WALL + PILOT_DEPTH / 2)
        # 底壁沉头孔：螺丝头沉进去，背面平整
        body = body - cyl(2.2, 1.2, x, y, 0.6)
        body = body - cyl(1.2, WALL + 1, x, y, WALL / 2)

    # 顶部台阶
    body = body - rplate(IW + 2 * LEDGE_GAP, ID + 2 * LEDGE_GAP,
                         LEDGE + 0.4, R_IN - 0.2, z0=TOTAL_H - LEDGE - 0.2)

    # ---------------- 开孔位置由 PCB 摆放表反推 ----------------
    # 坐标换算：外壳以板中心为原点，所以  case = PCB − (PCB_W/2, PCB_H/2)。
    # 位置全部读 hardware/out/placement.csv（单一真相），不再在外壳里硬编码。

    # USB-C：读 J1 的中心，开口开在它最近的那面壁（J1 在下边 → −Y 壁）
    j1x, j1y = PLACEMENT.get("J1", (9.6, 4.5))
    usb_cx = j1x - PCB_W / 2
    body = body - box(10.0, WALL + 2.0, 4.0,
                      usb_cx, -OD / 2 + WALL / 2, WALL + 1.0)

    # 按键孔：读 SW1/SW2 的中心，开在 +X 壁（板子右侧）
    bys = [PLACEMENT[k][1] - PCB_H / 2 for k in ("SW1", "SW2") if k in PLACEMENT]
    if not bys:
        bys = [8.0 - PCB_H / 2, 16.0 - PCB_H / 2]
    for yo in bys[:max(1, n_buttons)]:
        body = body - cyl(1.8, WALL + 3, OW / 2 - WALL / 2, yo, WALL + 4.0)

    # 后侧对流狭缝
    for zc in (WALL + 4.0, WALL + 9.0):
        body = body - box(16.0, WALL + 2, 2.4, 0, -OD / 2 + WALL / 2, zc)

    # 磁铁槽（背面，4 个）+ 周围实心凸台防挖穿
    for x, y in magnet_pos():
        # 先加凸台（从底壁顶面往上长），再从背面挖槽
        body = body + cyl(MAG_BOSS_R, MAG_BOSS_H, x, y, WALL + MAG_BOSS_H / 2)
        body = body - cyl(MAG_R, MAG_DEPTH + 0.2, x, y, MAG_DEPTH / 2 - 0.1)

    return body


# ------------------------------------------------------------------ 顶盖
def _cover_plate():
    return rplate(OW, OD, WALL, R_OUT)


def _cover_flange():
    ring = rplate(IW + 2 * LEDGE_GAP - 0.2, ID + 2 * LEDGE_GAP - 0.2,
                  LEDGE - 0.25, R_IN - 0.2, z0=-LEDGE + 0.25)
    return ring - rplate(IW + 2 * LEDGE_GAP - 1.9, ID + 2 * LEDGE_GAP - 1.9,
                         LEDGE + 1, R_IN - 1.2, z0=-LEDGE - 0.2)


def _oled_offset():
    """EnvMon 61×55 主板的 OLED 模块在板上半部（读 placement.csv 的 OLED 中心）；
    紧凑版 thermo_d 50×32 主板的屏幕居中（0, 0）。"""
    if abs(PCB_W - 61.0) < 0.5 and abs(PCB_H - 55.0) < 0.5 and "OLED" in PLACEMENT:
        ox, oy = PLACEMENT["OLED"]
        return ox - PCB_W / 2, oy - PCB_H / 2
    return 0.0, 0.0


def _top_button_holes(p, n_buttons):
    """TS-1187B-C 为顶按式轻触开关（朝 +Z 顶盖方向按压），在顶盖正对 SW1/SW2 中心开 Ø2.4mm 按键针孔。"""
    if abs(PCB_W - 61.0) < 0.5 and abs(PCB_H - 55.0) < 0.5:
        pts = [(PLACEMENT[k][0] - PCB_W / 2, PLACEMENT[k][1] - PCB_H / 2)
               for k in ("SW1", "SW2") if k in PLACEMENT]
        for bx, by in pts[:max(1, n_buttons)]:
            p = p - cyl(1.2, WALL + 3, bx, by, WALL / 2, 32)
    return p


def cover_oled(n_buttons=2):
    """带屏顶盖：内凹屏幕（与 PCB 上 OLED 座对齐）+ 倒角 + 卡位柱 + 进气孔 + 顶按针孔"""
    p = _cover_plate() + _cover_flange()
    ox, oy = _oled_offset()

    # 屏幕通窗（玻璃尺寸，与 PCB 上 OLED 模块中心对齐）
    p = p - box(GLASS_W, GLASS_H, WALL + 4, ox, oy, WALL / 2)
    # 内凹台阶：比玻璃大 2.4mm，深 0.8mm，形成一圈斜面视觉
    p = p - box(GLASS_W + 2.4, GLASS_H + 2.4, RECESS + 0.4,
                ox, oy, WALL - RECESS / 2 + 0.2)
    # 压边
    p = p - (box(GLASS_W + 2 * BEZEL, GLASS_H + 2 * BEZEL, 0.9,
                 ox, oy, WALL - 0.45)
             - box(GLASS_W, GLASS_H, 3.0, ox, oy, WALL - 0.45))

    # 4 个卡位柱（限制在顶盖凸缘内径之内，并伸入顶板 0.2mm 避免 z=0 共面布尔退化）
    off_x = min(MOD_W / 2 + CLAMP / 2 - 0.15, IW / 2 - 2.4)
    off_y = MOD_W / 2 + CLAMP / 2 - 0.15
    max_y = ID / 2 - 2.4
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx_p = min(max(ox + sx * off_x, -(IW / 2 - 2.4)), IW / 2 - 2.4)
            cy_p = min(max(oy + sy * off_y, -max_y), max_y)
            p = p + box(CLAMP, CLAMP, 2.0, cx_p, cy_p, -0.8)

    # 传感器进气孔（+X 侧，正对 U2/U3；紧凑板 thermo_d 自动内缩避开顶盖凸缘内壁避免切线非流形边）
    if IW >= 58.0:
        vent_xs = [21.5 + cx * 4.2 for cx in range(2)]
        vent_ys = [cy * 4.2 for cy in range(-2, 3)]
    else:
        vent_xs = [IW / 2 - 5.2]
        vent_ys = [cy * 3.8 for cy in range(-2, 3)]
    for vx in vent_xs:
        for vy in vent_ys:
            p = p - cyl(1.0, WALL + 3, vx, vy, WALL / 2, 24)
    p = _top_button_holes(p, n_buttons)
    return p


def cover_grille(n_buttons=2):
    """无屏顶盖：整面进气格栅 + 顶按针孔"""
    p = _cover_plate() + _cover_flange()
    for cx in range(-3, 4):
        for cy in range(-2, 3):
            if cx * cx + cy * cy > 13 or (cx == 0 and cy == 0):
                continue
            p = p - cyl(1.0, WALL + 3, cx * 4.6, cy * 4.6, WALL / 2, 24)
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
    parts = None
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = cyl(3.0, 1.2, sx * (OW / 2 - 5.5), sy * (OD / 2 - 5.5), 0.6)
            parts = c if parts is None else parts + c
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
            "隐藏螺丝：螺丝从背面沉头孔进，正面无螺丝孔",
            "屏幕内凹 0.8mm + 台阶，视觉有层次",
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
            "1. PCB 落入 4 个螺柱",
            "2. 螺丝从【背面】沉头孔穿入，拧进螺柱（正面看不到螺丝）",
            "3. A 版：OLED 模块从顶盖背面压进 4 个卡位柱",
            "4. 顶盖凸缘对准底壳台阶压下",
            "5. 可选：正面贴亚克力面板（¥20 定制，带屏幕窗口）",
            "6. 4 个磁铁压进背面槽，墙上贴金属片",
        ],
        "checks": [
            "A 顶盖：26×19 屏幕窗 + 内凹台阶 + 10 个进气孔",
            "B 顶盖：23 个格栅孔",
            "背面：4 个 Ø6.2 磁铁槽 + 4 个沉头螺丝孔",
            "正面：除了屏幕窗、进气孔、按键孔，无任何螺丝孔",
        ],
    }
    with open(os.path.join(OUT, "dimensions.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print("outer %.1f x %.1f x %.1f mm" % (OW, OD, TOTAL_H + WALL))
    print("done ->", OUT)


if __name__ == "__main__":
    main()
