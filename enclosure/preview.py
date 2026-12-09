# -*- coding: utf-8 -*-
"""STL 正交投影预览渲染（numpy + Pillow 光栅化，不依赖任何 CAD/OpenGL）。
输出 3 视图合成图：前视 / 顶视 / 等轴测，用于下单前肉眼核对尺寸关系。
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(HERE, "out")
FONT_DIR = r"C:\Windows\Fonts"


def _font(size, bold=False):
    size = max(10, int(size))
    cands = (["msyhbd.ttc", "simhei.ttf", "arialbd.ttf"] if bold
             else ["msyh.ttc", "simhei.ttf", "arial.ttf"])
    for name in cands:
        p = os.path.join(FONT_DIR, name)
        if not os.path.exists(p):
            continue
        for idx in (0, 1):
            try:
                return ImageFont.truetype(p, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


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
    elif view == "back":                    # 看背面（磁铁槽/沉头孔在这一面）
        R = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]], float)
    elif view == "bottom":
        # 从下往上看：绕Y转180°（让-Z朝观察者），再绕Z转180°（图像不上下颠倒）
        # det 必须为 +1，否则背面剔除会把该显示的面剔掉
        Ry180 = np.array([[-1, 0, 0], [0, 1, 0], [0, 0, -1]], float)
        Rz180 = np.array([[-1, 0, 0], [0, -1, 0], [0, 0, 1]], float)
        R = Rz180 @ Ry180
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
    zlo, zhi = float(z.min()), float(z.max())
    zspan = (zhi - zlo) or 1.0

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
        # 深度着色：越靠近观察者越亮。
        # 没有这一项时，槽底面和外壳表面法线朝向相同、明暗一样，
        # 孔洞会被"同色"掩盖，底面视图看起来和顶面一模一样。
        depth = (zs[fi] - zlo) / zspan        # 0=最远 1=最近
        shade = (0.22 + 0.50 * lam ** 0.8) * (0.55 + 0.45 * depth)
        base = np.array([110, 160, 220]) if view != "top" else np.array([150, 190, 140])
        col = tuple(int(min(255, v * shade)) for v in base)
        pts = [((a[0] - cx) * scale + size / 2, size / 2 - (a[1] - cy) * scale),
               ((b[0] - cx) * scale + size / 2, size / 2 - (b[1] - cy) * scale),
               ((c[0] - cx) * scale + size / 2, size / 2 - (c[1] - cy) * scale)]
        dr.polygon(pts, fill=col, outline=None)

    dr.text((10, 8), view.upper(), font=_font(15, True), fill=(230, 230, 230))
    return img


def composite(parts, name):
    tiles = []
    for label, verts, faces in parts:
        row = [render(verts, faces, v) for v in ("top", "bottom", "iso")]
        tiles.append((label, row))
    W = 520 * 3
    H = 520 * len(tiles)
    canvas = Image.new("RGB", (W, H + 34 * len(tiles)), (18, 19, 22))
    dr = ImageDraw.Draw(canvas)
    f_lbl = _font(18, True)
    y = 0
    for label, row in tiles:
        dr.text((12, y + 6), label, font=f_lbl, fill=(120, 220, 200))
        y += 34
        for i, im in enumerate(row):
            canvas.paste(im, (i * 520, y))
        y += 520
    path = os.path.join(OUT, name)
    canvas.save(path)
    print("  preview ->", path, canvas.size)
    return path


def main():
    targets = [
        ("A_shell_bottom.stl", "A/B 通用底壳 · 内部隐藏螺柱 + 背面 4 磁铁槽 + USB-C 外沉台"),
        ("A_cover_oled.stl", "A 版带屏顶盖 · 四边卡扣 + 上半部屏幕窗 + 10 进气孔 + 2 按键导筒"),
        ("B_cover_grille.stl", "B 版无屏顶盖 · 四边卡扣 + 23 孔蜂窝进气格栅 + 2 按键导筒"),
        ("panel_acrylic.stl", "亚克力装饰面板（可选 ¥20 定制，上半部屏幕窗对齐）"),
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
