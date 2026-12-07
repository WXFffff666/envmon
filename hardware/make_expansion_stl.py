# -*- coding: utf-8 -*-
"""
扩展板 3D 模型（燃气板 / CO₂ 板）。

为什么做这个：
  1. 能看到插上主板后的样子（样板图要用）
  2. 能验证会不会顶到外壳顶盖（配合检查要用）

模型包含：PCB 板 + 排针 + 传感器占位 + 主芯片占位。
单位 mm。原点在板中心，Z=0 是板底面。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

import manifold3d as m

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

PCB_T = 1.6
PIN_PITCH = 2.54
PIN_H = 8.5          # 2.54 排针长度（含塑料座）
PIN_R = 0.32


def box(x, y, z, cx=0.0, cy=0.0, cz=0.0):
    return m.Manifold.cube([x, y, z], True).translate([cx, cy, cz])


def cyl(r, h, cx=0.0, cy=0.0, cz=0.0, seg=32):
    return m.Manifold.cylinder(h, r, r, seg, True).translate([cx, cy, cz])


def rplate(w, d, h, r, z0=0.0):
    cs = (m.CrossSection.square([w - 2 * r, d], True)
          + m.CrossSection.square([w, d - 2 * r], True))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cs = cs + m.CrossSection.circle(r, 24).translate(
                [sx * (w / 2 - r), sy * (d / 2 - r)])
    return m.Manifold.extrude(cs, h).translate([0, 0, z0])


def save(man, name):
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
            f.write(" facet normal %.6e %.6e %.6e\n  outer loop\n"
                    % (nx / ln, ny / ln, nz / ln))
            for p in (a, b, c):
                f.write("   vertex %.6f %.6f %.6f\n" % (p[0], p[1], p[2]))
            f.write("  endloop\n endfacet\n")
        f.write("endsolid\n")
    bb = man.bounding_box()
    print("  %-24s vol=%8.1f tri=%5d bbox=%.1fx%.1fx%.1f"
          % (name, man.volume(), man.num_tri(),
             bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]))


def pin_header_2x4(cx, cy, z0):
    """2x4P 排针：8 根针 + 塑料座"""
    parts = []
    for row in range(2):
        for col in range(4):
            px = cx + (col - 1.5) * PIN_PITCH
            py = cy + (row - 0.5) * PIN_PITCH
            parts.append(cyl(PIN_R, PIN_H, px, py, z0 + PIN_H / 2))
    # 塑料座（2.5mm 高）
    parts.append(box(4 * PIN_PITCH + 0.6, 2 * PIN_PITCH + 0.6, 2.5,
                     cx, cy, z0 + 1.25))
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def exp_gas():
    """燃气扩展板 30x25：MiCS-5524 (7x5x1.25) + SI2302 (SOT-23) + 分压电阻"""
    p = rplate(30.0, 25.0, PCB_T, 2.0)
    # J1 排针（靠下边，插主板 J3）
    p = p + pin_header_2x4(-6.0, -8.0, PCB_T)
    # MiCS-5524：SMD-10P 7x5x1.25
    p = p + box(7.0, 5.0, 1.25, 5.0, 6.0, PCB_T + 0.625)
    # SI2302：SOT-23 3x1.4x1.1
    p = p + box(3.0, 1.4, 1.1, -3.0, 7.0, PCB_T + 0.55)
    # 分压电阻 0603 x2
    p = p + box(1.6, 0.8, 0.45, 0.5, 2.5, PCB_T + 0.225)
    p = p + box(1.6, 0.8, 0.45, 0.5, 4.0, PCB_T + 0.225)
    # 2 个安装孔
    p = p - cyl(1.3, PCB_T + 1, -12.5, -10.0, PCB_T / 2)
    p = p - cyl(1.3, PCB_T + 1, 12.5, -10.0, PCB_T / 2)
    return p


def exp_co2():
    """CO₂ 扩展板 25x20：STCC4 + 2x4P 排针

    STCC4 真实规格（嘉立创 attributes 字段核实）：
      Length 4mm / Width 3mm / Height 1.2mm
      2.7-5.5V / 950uA / I2C / 380-32000 ppm
    注意：不是 SCD40 的 10.1x10.1 大封装，STCC4 小得多。
    """
    p = rplate(20.0, 16.0, PCB_T, 2.0)     # 缩到 20x16（STCC4 很小）
    # J1 排针
    p = p + pin_header_2x4(-3.5, -4.5, PCB_T)
    # STCC4：4 x 3 x 1.2 mm（真实规格，非 SCD40 的 10.1 大封装）
    p = p + box(4.0, 3.0, 1.2, 3.0, 2.5, PCB_T + 0.6)
    # 上拉电阻 0603 x2 + 去耦电容 0603 x2
    p = p + box(1.6, 0.8, 0.45, -5.5, 2.0, PCB_T + 0.225)
    p = p + box(1.6, 0.8, 0.45, -5.5, 3.5, PCB_T + 0.225)
    p = p + box(1.6, 0.8, 0.45, -7.5, 2.0, PCB_T + 0.225)
    p = p + box(1.6, 0.8, 0.45, -7.5, 3.5, PCB_T + 0.225)
    # 2 个安装孔
    p = p - cyl(1.3, PCB_T + 1, -8.0, -6.0, PCB_T / 2)
    p = p - cyl(1.3, PCB_T + 1, 8.0, -6.0, PCB_T / 2)
    return p


def main():
    print("building expansion board models (mm)")
    save(exp_gas(), "exp_gas.stl")
    save(exp_co2(), "exp_co2.stl")

    # 装配高度：排针插进主板 J3 后，扩展板底面离主板上表面的高度
    print("\n装配后高度（关键：不能顶到外壳顶盖）")
    print(f"  排针长 {PIN_H}mm，插入主板 J3 约 6mm")
    print(f"  扩展板底面高出主板上表面 ≈ {PIN_H - 6.0:.1f}mm")
    lift = PIN_H - 6.0
    co2_top = lift + PCB_T + 1.2       # STCC4 高 1.2mm（真实规格）
    gas_top = lift + PCB_T + 1.25      # MiCS-5524 高 1.25mm
    clear = 7.1                        # 主板上方净空（check_fit 实测）
    print(f"  CO₂ 板顶面 {co2_top:.1f}mm（STCC4 1.2mm）  余量 {clear-co2_top:.1f}mm "
          f"{'OK' if co2_top < clear else '会顶到!'}")
    print(f"  燃气板顶面 {gas_top:.1f}mm（MiCS 1.25mm）  余量 {clear-gas_top:.1f}mm "
          f"{'OK' if gas_top < clear else '会顶到!'}")
    print(f"  主板上方净空 {clear}mm → 两个板都能装进现有外壳，不需要加高")
    print("done ->", OUT)


if __name__ == "__main__":
    main()
