# -*- coding: utf-8 -*-
"""STL 正交投影预览渲染（numpy + Pillow 光栅化，不依赖任何 CAD/OpenGL）。
输出 3 视图合成图：前视 / 顶视 / 等轴测，用于下单前肉眼核对尺寸关系。
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def load_stl(path):
    verts, faces, cur = [], [], []
    with open(path, "r", encoding="ascii", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if s.startswith("vertex"):
                cur.append([float(x) for x in s.split()[1:4]])
            elif s.startswith("endfacet"):
                if len(cur) == 3:
                    base = len(verts)
                    verts.extend(cur)
                    faces.append((base, base + 1, base + 2))
                cur = []
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int64)


def render(verts, faces, view, size=520, pad=26):
    """view in {'front','top','iso'}；右手系正交投影 + 平面着色"""
    if view == "front":                     # 看 -Y 方向
        R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    elif view == "top":                     # 看 +Z 方向
        R = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], float)
    else:                                   # 等轴测
        a, b = math.radians(35), math.radians(45)
        Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)],
                       [0, math.sin(a), math.cos(a)]])
        Rz = np.array([[math.cos(b), -math.sin(b), 0],
                       [math.sin(b), math.cos(b), 0], [0, 0, 1]])
        R = Rz @ Rx
    p = verts @ R.T
    x, y, z = p[:, 0], p[:, 1], p[:, 2]

    span = max(x.max() - x.min(), y.max() - y.min())
    scale = (size - 2 * pad) / span
    cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2

    img = Image.new("RGB", (size, size), (24, 26, 30))
    dr = ImageDraw.Draw(img)

    light = np.array([0.35, -0.25, 0.9])
    light /= np.linalg.norm(light)

    zs = z[faces].mean(axis=1)
    order = np.argsort(zs)                   # 远到近

    for fi in order:
        tri = faces[fi]
        a, b, c = p[tri[0]], p[tri[1]], p[tri[2]]
        n = np.cross(b - a, c - a)
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            continue
        n = n / ln
        if n[2] < 0:                         # 背面剔除（法线朝观察者）
            continue
        lam = max(0.0, float(n @ light))
        shade = 0.30 + 0.70 * lam ** 0.8
        base = np.array([110, 160, 220]) if view != "top" else np.array([150, 190, 140])
        col = tuple(int(v * shade) for v in base)
        pts = [((a[0] - cx) * scale + size / 2, size / 2 - (a[1] - cy) * scale),
               ((b[0] - cx) * scale + size / 2, size / 2 - (b[1] - cy) * scale),
               ((c[0] - cx) * scale + size / 2, size / 2 - (c[1] - cy) * scale)]
        dr.polygon(pts, fill=col, outline=None)

    dr.text((10, 8), view.upper(), fill=(230, 230, 230))
    return img


def composite(parts, name):
    tiles = []
    for label, verts, faces in parts:
        row = [render(verts, faces, v) for v in ("front", "top", "iso")]
        tiles.append((label, row))
    W = 520 * 3
    H = 520 * len(tiles)
    canvas = Image.new("RGB", (W, H + 26 * len(tiles)), (18, 19, 22))
    dr = ImageDraw.Draw(canvas)
    y = 0
    for label, row in tiles:
        dr.text((8, y + 6), label, fill=(120, 220, 200))
        y += 26
        for i, im in enumerate(row):
            canvas.paste(im, (i * 520, y))
        y += 520
    path = os.path.join(OUT, name)
    canvas.save(path)
    print("  preview ->", path, canvas.size)
    return path


def main():
    targets = [
        ("A_shell_bottom.stl", "A 版底壳 (65.3 x 45.3 x 19.8 mm)"),
        ("A_cover_oled.stl", "A 版顶盖 · OLED 开窗 27.2mm"),
        ("B_shell_bottom.stl", "B 版底壳（与 A 共用）"),
        ("B_cover_grille.stl", "B 版顶盖 · 进气格栅 21 孔"),
    ]
    parts = []
    for fn, label in targets:
        p = os.path.join(OUT, fn)
        if not os.path.exists(p):
            print("skip (missing):", fn)
            continue
        v, f = load_stl(p)
        parts.append((label, v, f))
    if parts:
        composite(parts, "preview_all.png")


if __name__ == "__main__":
    main()
