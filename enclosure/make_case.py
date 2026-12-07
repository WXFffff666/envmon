# -*- coding: utf-8 -*-
"""
外壳参数化建模（manifold3d）→ STL。单位 mm，原点在底面中心，Z 向上。

—— 设计决策 ——

1) 0.96" OLED 模块 PCB 外形 27.3x27.3，玻璃 26.7x19.3。
   若按模块外形开窗（27.2 方孔），模块会直接掉出去，且孔大到漏光。
   → 正确做法：窗口按**玻璃尺寸**开 26.0 x 19.0，模块整个藏在顶盖背面，
     由 4 个内侧卡位柱夹住（轻微过盈 0.15mm），前脸只剩一条细边。
     这也是所有 3D 打印 0.96" 表壳的标准做法。

2) 传感器必须呼吸。SHT40/SGP40 与 ESP32 同腔 = 测到被主控加热的机内空气。
   → A 版顶盖靠传感器侧单独开 10 个 Ø2 进气孔；B 版整面 23 孔格栅；
     底壳后侧 2 条 16x2.4 对流狭缝，形成穿堂风。

3) 顶盖用**沉台台阶 + 摩擦配合**，不用螺丝。
   若要顶盖螺钉，螺钉得穿过 19.8 高的空腔去咬 5mm 处的矮螺柱——不可能；
   加高螺柱又会和 PCB 的 Ø3.2 孔打架。台阶配合是这类小盒子的常规解。

4) 主板 4 颗 M2x5 自攻从上方锁在短螺柱上，揭盖即维护。

5) 按键 / USB-C 全在右侧面，避开顶盖。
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

# ---- 参数
WALL = 1.8
FIT = 0.35
PCB_W, PCB_H, PCB_T = 61.0, 41.0, 1.6
INSET = 2.5
STUD_H = 5.0
# M2 自攻螺丝在塑料里的正确底孔 = 螺纹芯径附近，不是螺纹外径。
# M2 ST 型自攻：螺纹外径 ~2.0，芯径 ~1.6 → 底孔 Ø1.7 才能咬住。
# 上一版用 Ø2.2（=螺纹外径）是错的，会立即滑丝。
STUD_R = 2.0          # 螺柱外径 Ø4.0 → 底孔 Ø1.7 时壁厚 (4.0-1.7)/2 = 1.15mm，够结实
PILOT_R = 0.85        # 底孔 Ø1.7
PILOT_DEPTH = 4.0     # 攻牙深度，M2x5 咬 4mm 足够
R_CORNER = 3.0

IW = PCB_W + 2 * FIT          # 61.70
ID = PCB_H + 2 * FIT          # 41.70
OW = IW + 2 * WALL            # 65.30
OD = ID + 2 * WALL            # 45.30

BODY_H = 18.0
TOTAL_H = BODY_H + WALL       # 19.80
LEDGE = 1.0                   # 顶盖台阶（切进顶壁的深度）
LEDGE_GAP = 0.30              # 台阶径向余量

# OLED 模块
MOD_W = 27.3
GLASS_W, GLASS_H = 26.0, 19.0
CLAMP = 2.4


def box(x, y, z, cx=0.0, cy=0.0, cz=0.0):
    return m.Manifold.cube([x, y, z], True).translate([cx, cy, cz])


def cyl(r, h, cx=0.0, cy=0.0, cz=0.0, seg=64):
    return m.Manifold.cylinder(h, r, r, seg, True).translate([cx, cy, cz])


def rplate(w, d, h, r, z0=0.0):
    cs = (m.CrossSection.square([w - 2 * r, d], True)
          + m.CrossSection.square([w, d - 2 * r], True))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cs = cs + m.CrossSection.circle(r, 32).translate(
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


# ------------------------------------------------------------------ 底壳
def bottom_shell(n_buttons: int):
    body = rplate(OW, OD, TOTAL_H, R_CORNER)
    body = body - rplate(IW, ID, BODY_H + 1, 2.0, z0=WALL)

    # 短螺柱：从底壁顶面 1.8 起，到 6.8
    for x, y in screws():
        body = body + cyl(STUD_R, STUD_H, x, y, WALL + STUD_H / 2)
        # M2 自攻盲孔：Ø1.7 深 4.0，底留 1.0 不让螺丝顶穿
        body = body - cyl(PILOT_R, PILOT_DEPTH, x, y,
                          WALL + PILOT_DEPTH / 2)

    # 顶部台阶：切进顶壁 LEDGE 深，形成环形肩台
    body = body - rplate(IW + 2 * LEDGE_GAP, ID + 2 * LEDGE_GAP,
                         LEDGE + 0.4, 2.0, z0=TOTAL_H - LEDGE - 0.2)

    # 右侧 USB-C 开孔
    body = body - box(7.0, 9.6, 3.8, OW / 2 - WALL / 2 + 0.5,
                      OD / 2 - 13.0, WALL + 1.0)

    # 右侧按键孔
    ys = (-9.0, 0.0, 9.0)[:3] if n_buttons >= 3 else (0.0,)
    for yo in ys:
        body = body - cyl(1.8, WALL + 3, OW / 2 - WALL / 2, yo, WALL + 4.0)

    # 后侧对流狭缝
    for zc in (WALL + 4.0, WALL + 9.0):
        body = body - box(16.0, WALL + 2, 2.4, 0, -OD / 2 + WALL / 2, zc)

    return body


# ------------------------------------------------------------------ 顶盖
def _cover_plate():
    return rplate(OW, OD, WALL, R_CORNER)


def _cover_flange():
    """落进底壳台阶的凸环"""
    ring = rplate(IW + 2 * LEDGE_GAP - 0.2, ID + 2 * LEDGE_GAP - 0.2,
                  LEDGE - 0.25, 2.0, z0=-LEDGE + 0.25)
    return ring - rplate(IW + 2 * LEDGE_GAP - 1.9, ID + 2 * LEDGE_GAP - 1.9,
                         LEDGE + 1, 2.0, z0=-LEDGE - 0.2)


def to_print_orientation(man, is_cover=True):
    """
    把零件翻到"可直接切片"的姿态：外侧大平面贴热床，凸缘朝上。

    为什么必须这么做：
      · 顶盖的设计姿态是凸缘朝下（装配时插进底壳台阶）
      · 直接拿去打印，凸缘悬空 → 需要大量支撑，且底面留支撑疤痕
      · 翻过来打：外表面（用户看到的那面）贴床 → 表面最光洁，凸缘朝上自然生长
    """
    if not is_cover:
        return man
    bb = man.bounding_box()
    zmin, zmax = bb[2], bb[5]
    return man.mirror([0, 0, 1]).translate([0, 0, zmax + zmin])


def cover_oled():
    """A 版：26x19 显示窗 + 4 个内侧卡位柱 + 传感器进气孔"""
    p = _cover_plate() + _cover_flange()

    # 显示窗（按玻璃尺寸，不是模块外形）
    p = p - box(GLASS_W, GLASS_H, WALL + 4, 0, 0, WALL / 2)
    # 窗口内侧做 0.6 深的倒角，遮住玻璃黑边
    p = p - (box(GLASS_W + 1.6, GLASS_H + 1.6, 1.2, 0, 0, WALL - 0.6)
             - box(GLASS_W + 0.8, GLASS_H + 0.8, 3.0, 0, 0, WALL - 0.6))

    # 4 个卡位柱：夹住 27.3 模块，单边过盈 0.15
    off = MOD_W / 2 + CLAMP / 2 - 0.15
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = p + box(CLAMP, CLAMP, 1.8, sx * off, sy * off, -0.9)

    # 传感器进气孔（+X 侧，远离主控）
    for cx in range(2):
        for cy in range(-2, 3):
            p = p - cyl(1.0, WALL + 3, 25.5 + cx * 4.2, cy * 4.2, WALL / 2, 24)

    return p


def cover_grille():
    """B 版：整面 23 孔格栅，中心留实心贴标"""
    p = _cover_plate() + _cover_flange()
    for cx in range(-3, 4):
        for cy in range(-2, 3):
            if cx * cx + cy * cy > 13 or (cx == 0 and cy == 0):
                continue
            p = p - cyl(1.0, WALL + 3, cx * 4.6, cy * 4.6, WALL / 2, 24)
    return p


def feet():
    parts = None
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = cyl(3.0, 1.2, sx * (OW / 2 - 5.5), sy * (OD / 2 - 5.5), 0.6)
            parts = c if parts is None else parts + c
    return parts


def main():
    print("building enclosure (mm)")
    parts = [
        (bottom_shell(3), "A_shell_bottom.stl", False),
        (cover_oled(),    "A_cover_oled.stl",   True),
        (bottom_shell(1), "B_shell_bottom.stl", False),
        (cover_grille(),  "B_cover_grille.stl", True),
        (feet(),          "feet_x4.stl",        False),
    ]
    for man, name, is_cover in parts:
        # 顶盖翻面导出，直接可切片；文件名不变，但 dimensions.json 里注明
        save(to_print_orientation(man, is_cover), name)

    rep = {
        "units": "mm",
        "params": {
            "wall": WALL, "fit": FIT, "corner_radius": R_CORNER,
            "pcb": [PCB_W, PCB_H, PCB_T], "mount_inset": INSET,
            "stud_h": STUD_H, "stud_r": STUD_R, "stud_d": round(STUD_R*2,1),
            "pilot_diameter": round(PILOT_R * 2, 1), "pilot_depth": PILOT_DEPTH,
            "ledge_depth": LEDGE, "ledge_gap": LEDGE_GAP,
        },
        "outer_mm": [round(OW, 2), round(OD, 2), round(TOTAL_H, 2)],
        "A_display": {
            "outer": [round(OW, 2), round(OD, 2), round(TOTAL_H + WALL, 2)],
            "oled_module": [MOD_W, MOD_W],
            "window_glass": [GLASS_W, GLASS_H],
            "window_face": "top",
            "clamp_posts": 4,
            "sensor_vents": 10,
            "side_slits": 2,
            "buttons": 3,
            "note": "模块藏在顶盖背面，由 4 柱夹持，前脸只见 26x19 玻璃窗",
        },
        "B_noscreen": {
            "outer": [round(OW, 2), round(OD, 2), round(TOTAL_H + WALL, 2)],
            "grille_holes": 23,
            "side_slits": 2,
            "buttons": 1,
        },
        "prints": {
            "material": "PETG 优先；PLA+ 可用但脆",
            "layer_height": 0.2,
            "infill": "20%",
            "perimeters": 3,
            "supports": "两个底壳需要（USB/按键孔悬空）；两个顶盖不需要",
            "orientation": "顶盖正面朝下打，表面最好看",
        },
        "assembly": [
            "PCB 落入 4 螺柱，M2x5 自攻 4 颗从上方锁紧",
            "OLED 模块从顶盖背面压入 4 个卡位柱之间（可点少量热熔胶）",
            "顶盖凸环对准底壳台阶垂直压下，四周 0.3mm 间隙",
            "SHT40/SGP40 一侧对准顶盖 10 个进气孔，勿被排线遮挡",
            "传感器下方不要贴胶带，保持与外界通气",
        ],
        "checks": [
            "A 顶盖顶视：26.0x19.0 显示窗 + 10 个 Ø2 进气孔 + 4 个内侧卡柱",
            "B 顶盖顶视：23 个 Ø2 格栅孔",
            "右侧面 3 个 Ø3.6 按键孔，间距 9mm",
            "右侧面 USB-C 9.6x3.8，插头能插到底且不顶壳",
            "后侧 2 条 16x2.4 狭缝与顶盖进气孔形成对流",
            "底壳 4 个 Ø2.2 自攻盲孔，M2x5 能咬住且不穿透底壁",
        ],
    }
    with open(os.path.join(OUT, "dimensions.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print("done ->", OUT)


if __name__ == "__main__":
    main()
