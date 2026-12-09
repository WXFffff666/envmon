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


def pin_header_2x4_bottom(cx, cy):
    """底装 2x4P 排针（C192300）：从扩展板底面(Z=0)朝下(-Z)伸出插入主板 J3 排母，
    使扩展板顶面(+Z)贴片传感器朝上正对无屏顶盖进气格栅，彻底纠正原先针与芯片同面的反装问题。"""
    parts = []
    for row in range(2):
        for col in range(4):
            px = cx + (col - 1.5) * PIN_PITCH
            py = cy + (row - 0.5) * PIN_PITCH
            parts.append(cyl(PIN_R, PIN_H, px, py, -PIN_H / 2))
    # 底面塑胶底座（2.5mm 厚，贴合 Z=0..-2.5）
    parts.append(box(4 * PIN_PITCH + 0.6, 2 * PIN_PITCH + 0.6, 2.5,
                     cx, cy, -1.25))
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def exp_gas():
    """燃气扩展板 30x25：底面右下装 J1(+8.0,-8.0) 插主板 J3(43,12)，板体向左上方空腔(X=20..50, Y=7.5..32.5)延伸，
    完全避开右侧 SW1/SW2 6mm 按键导筒(X=53.5..58.5)、U2/U3(X=54) 与左侧 U1(X<=18.2)。"""
    p = rplate(30.0, 25.0, PCB_T, 2.0)
    # J1 底装排针（靠右下角，对插主板 J3）
    p = p + pin_header_2x4_bottom(8.0, -8.0)
    # MiCS-5524：顶面居中偏左上 SMD-10P 7x5x1.25（正对顶盖中央进气格栅）
    p = p + box(7.0, 5.0, 1.25, -4.0, 3.0, PCB_T + 0.625)
    # R4 82Ω 加热丝限流电阻：0805 2.0x1.25x0.55
    p = p + box(2.0, 1.25, 0.55, 4.0, 4.5, PCB_T + 0.275)
    # Q1 SI2302：SOT-23 3x1.4x1.1
    p = p + box(3.0, 1.4, 1.1, 4.0, 1.5, PCB_T + 0.55)
    # 分压与下拉阻容 0603 x5（R1/R2/R3/C1/C2）
    for idx, yy in enumerate((-2.0, -0.2, 1.6, 3.4, 5.2)):
        p = p + box(1.6, 0.8, 0.45, -10.5, yy, PCB_T + 0.225)
    # 2 个顶部定位孔（远离右下 J1 焊盘）
    p = p - cyl(1.3, PCB_T + 1, -12.5, 10.0, PCB_T / 2)
    p = p - cyl(1.3, PCB_T + 1, 12.5, 10.0, PCB_T / 2)
    return p


def exp_co2():
    """CO₂ 扩展板 20x16：底面右下装 J1(+3.5,-4.5) 插主板 J3(43,12)，板体占主板 X=29.5..49.5, Y=8.5..24.5，
    与右侧 SW1/SW2 6mm 按键导筒保留 4.0mm 安全间隙。"""
    p = rplate(20.0, 16.0, PCB_T, 2.0)
    # J1 底装排针（靠右下角，对插主板 J3）
    p = p + pin_header_2x4_bottom(3.5, -4.5)
    # STCC4：顶面 4 x 3 x 1.2 mm（真实规格）
    p = p + box(4.0, 3.0, 1.2, -3.5, 1.5, PCB_T + 0.6)
    # 备用上拉电阻 0603 x2 + 去耦电容 0603 x2
    for yy in (-2.5, -0.8, 0.9, 2.6):
        p = p + box(1.6, 0.8, 0.45, -7.5, yy, PCB_T + 0.225)
    # 2 个顶部定位孔（远离底部 J1 焊盘）
    p = p - cyl(1.3, PCB_T + 1, -8.0, 6.0, PCB_T / 2)
    p = p - cyl(1.3, PCB_T + 1, 8.0, 6.0, PCB_T / 2)
    return p


def main():
    print("building expansion board models (mm)")
    save(exp_gas(), "exp_gas.stl")
    save(exp_co2(), "exp_co2.stl")

    # 装配高度：底装排针插进主板 J3 8.5mm 排母后，扩展板底面位于主板上表面 +8.5mm
    j3_socket_h = 8.5
    co2_top = j3_socket_h + PCB_T + 1.2       # 11.30 mm
    gas_top = j3_socket_h + PCB_T + 1.25      # 11.35 mm
    clear = 13.6                              # 主板上方真实净空（20.2mm 内腔 - 6.6mm）
    print("\n装配后三维防干涉验算（主板 J3 排母高 8.5mm，内腔板面净空 13.6mm）")
    print(f"  CO₂ 板最高点 {co2_top:.2f}mm（X=29.5..49.5, Y=8.5..24.5） 顶部余量 {clear-co2_top:.2f}mm "
          f"{'OK' if co2_top < clear else '会顶到!'}")
    print(f"  燃气板最高点 {gas_top:.2f}mm（X=20.0..50.0, Y=7.5..32.5） 顶部余量 {clear-gas_top:.2f}mm "
          f"{'OK' if gas_top < clear else '会顶到!'}")
    print("done ->", OUT)


if __name__ == "__main__":
    main()
