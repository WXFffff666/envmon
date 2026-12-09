# -*- coding: utf-8 -*-
"""
enclosure-3d.webp 2304×1120 —— 2×2 网格展示 4 个 3D 打印外壳件。

统一浅灰背景，每格下方有中文标签。
4 件：底壳、带屏盖、无屏盖、气体扩展盒。

用等轴测投影画 3D 感的壳体（顶面 + 两个侧面 + 厚度边），
带屏盖画出屏幕窗 + 进气孔，无屏盖画蜂窝格栅，扩展盒画传感器开孔。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from common import font, save_webp, text_w  # noqa: E402

W, H = 2304, 1120
OUT = os.path.join(HERE, "..", "..", "public", "img", "posts", "envmon-guide",
                   "enclosure-3d.webp")

BG = (232, 234, 237)          # 统一浅灰背景
CARD = (243, 244, 246)
CARD_EDGE = (205, 208, 213)
TITLE = (28, 33, 41)
SUB = (96, 105, 118)
SHELL_TOP = (250, 250, 248)
SHELL_LEFT = (226, 228, 232)
SHELL_RIGHT = (208, 211, 217)
SHELL_EDGE = (150, 156, 166)
DARK = (34, 37, 42)


def iso_box(d: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int, depth: int,
            top=SHELL_TOP, left=SHELL_LEFT, right=SHELL_RIGHT, edge=SHELL_EDGE,
            radius: int = 0):
    """等轴测盒子：顶面是圆角矩形（压扁），下面露出左前、右前两个侧面。

    cx/cy 是顶面中心，w/h 是顶面宽高，depth 是侧面厚度（向下）。
    """
    # 侧面：顶面左下角 -> 右下角的梯形
    x0, y0 = cx - w // 2, cy - h // 2
    x1, y1 = cx + w // 2, cy + h // 2

    # 左前侧面
    d.polygon([(x0, y1 - radius), (x1 - radius, y1), (x1 - radius, y1 + depth),
               (x0, y1 - radius + depth)], fill=left, outline=edge)
    # 右前侧面
    d.polygon([(x1 - radius, y1), (x1, y1 - radius), (x1, y1 - radius + depth),
               (x1 - radius, y1 + depth)], fill=right, outline=edge)
    # 顶面
    d.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=top, outline=edge, width=2)


def shade(im: Image.Image, box, strength: float = 0.10):
    """给整个图叠一层极淡的阴影层，让壳体有立体感。"""
    layer = Image.new("L", im.size, 0)
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle(box, radius=24, fill=int(255 * strength))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    dark = Image.eval(im, lambda v: int(v * 0.55))
    return Image.composite(dark, im, layer)


def draw_bottom_shell(d: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int):
    """底壳：开口朝上的盒体，能看到内腔和 4 根螺柱 + USB 沉台。"""
    iso_box(d, cx, cy, w, h, int(h * 0.16), radius=int(h * 0.10))
    x0, y0 = cx - w // 2, cy - h // 2
    # 内腔（比外沿内缩一圈，颜色深一点）
    inset = int(w * 0.07)
    d.rounded_rectangle([x0 + inset, y0 + inset, cx + w // 2 - inset, cy + h // 2 - inset],
                        radius=int(h * 0.06), fill=(214, 217, 222),
                        outline=SHELL_EDGE, width=2)
    # 4 根 M2 螺柱
    for fx, fy in ((0.17, 0.20), (0.83, 0.20), (0.17, 0.80), (0.83, 0.80)):
        px, py = cx - w // 2 + int(w * fx), cy - h // 2 + int(h * fy)
        r = int(w * 0.022)
        d.ellipse([px - r, py - r, px + r, py + r], fill=(196, 200, 206),
                  outline=SHELL_EDGE, width=2)
        d.ellipse([px - r // 2, py - r // 2, px + r // 2, py + r // 2], fill=DARK)
    # USB-C 沉台（底壳下侧）
    ux0 = cx - int(w * 0.30)
    ux1 = cx - int(w * 0.10)
    uy = cy + h // 2 - int(h * 0.02)
    d.rounded_rectangle([ux0, uy, ux1, uy + int(h * 0.06)], radius=int(h * 0.02),
                        fill=(188, 192, 198), outline=SHELL_EDGE, width=2)


def draw_oled_cover(d: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int):
    """带屏盖：屏幕窗 + 10 个进气孔 + 2 个按键导向孔。"""
    iso_box(d, cx, cy, w, h, int(h * 0.10), radius=int(h * 0.10))
    x0, y0 = cx - w // 2, cy - h // 2
    # 屏幕窗
    gx0, gy0 = x0 + int(w * 0.12), y0 + int(h * 0.16)
    gx1, gy1 = x0 + int(w * 0.58), y0 + int(h * 0.66)
    d.rounded_rectangle([gx0, gy0, gx1, gy1], radius=int(h * 0.04),
                        fill=(26, 28, 32), outline=SHELL_EDGE, width=3)
    # 屏幕玻璃反光
    d.polygon([(gx0 + 8, gy0 + 8), (gx0 + int((gx1 - gx0) * 0.45), gy0 + 8),
               (gx0 + int((gx1 - gx0) * 0.25), gy1 - 8), (gx0 + 8, gy1 - 8)],
              fill=(44, 48, 56))
    # 10 个进气孔（2 列 × 5 行）
    for row in range(5):
        for col in range(2):
            px = x0 + int(w * (0.70 + col * 0.09))
            py = y0 + int(h * (0.20 + row * 0.11))
            r = int(w * 0.018)
            d.ellipse([px - r, py - r, px + r, py + r], fill=DARK)
    # 2 个按键导向孔
    for fy in (0.78, 0.90):
        px = x0 + int(w * 0.86)
        py = y0 + int(h * fy)
        r = int(w * 0.020)
        d.ellipse([px - r, py - r, px + r, py + r], fill=DARK)


def draw_grille_cover(d: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int):
    """无屏盖：23 孔蜂窝格栅 + 2 个按键导向孔。"""
    iso_box(d, cx, cy, w, h, int(h * 0.10), radius=int(h * 0.10))
    x0, y0 = cx - w // 2, cy - h // 2
    # 蜂窝格栅 7 列 × 5 行（去掉四角 = 23 孔），中间一个是状态灯孔
    cols, rows = 7, 5
    gx0 = x0 + int(w * 0.20)
    gy0 = y0 + int(h * 0.20)
    step_x = int(w * 0.088)
    step_y = int(h * 0.125)
    for rr in range(rows):
        for cc in range(cols):
            if (rr, cc) in ((0, 0), (0, cols - 1), (rows - 1, 0), (rows - 1, cols - 1)):
                continue                      # 四角不开孔 → 23 孔
            px = gx0 + cc * step_x
            py = gy0 + rr * step_y
            r = int(w * 0.022)
            d.ellipse([px - r, py - r, px + r, py + r], fill=DARK)
    # 2 个按键导向孔
    for fy in (0.78, 0.90):
        px = x0 + int(w * 0.86)
        py = y0 + int(h * fy)
        r = int(w * 0.020)
        d.ellipse([px - r, py - r, px + r, py + r], fill=DARK)


def draw_gas_box(d: ImageDraw.ImageDraw, cx: int, cy: int, w: int, h: int):
    """气体扩展盒：比主板小得多的小盒，顶部有传感器开孔 + 排针缺口。"""
    iso_box(d, cx, cy, w, h, int(h * 0.30), radius=int(h * 0.08))
    x0, y0 = cx - w // 2, cy - h // 2
    # 传感器开孔（MiCS-5524 的探测窗，圆形）
    px, py = cx - int(w * 0.12), cy - int(h * 0.06)
    r = int(w * 0.13)
    d.ellipse([px - r, py - r, px + r, py + r], fill=(188, 192, 198),
              outline=SHELL_EDGE, width=2)
    # 探测窗里的金属网（细密网格）
    for k in range(-3, 4):
        d.line([(px + k * r // 4, py - r + 4), (px + k * r // 4, py + r - 4)],
               fill=(120, 126, 136), width=1)
    for k in range(-3, 4):
        d.line([(px - r + 4, py + k * r // 4), (px + r - 4, py + k * r // 4)],
               fill=(120, 126, 136), width=1)
    # 2×4P 排针缺口（右侧）
    bx0 = x0 + int(w * 0.52)
    bx1 = x0 + int(w * 0.88)
    by0 = y0 + int(h * 0.20)
    by1 = y0 + int(h * 0.72)
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=int(h * 0.05),
                        fill=(210, 213, 218), outline=SHELL_EDGE, width=2)
    # 2×4 个针孔
    for rr in range(2):
        for cc in range(4):
            px2 = bx0 + int((bx1 - bx0) * (0.18 + cc * 0.22))
            py2 = by0 + int((by1 - by0) * (0.30 + rr * 0.40))
            r2 = int(w * 0.018)
            d.ellipse([px2 - r2, py2 - r2, px2 + r2, py2 + r2], fill=DARK)
    # 侧面透气缝
    for k in range(4):
        sx = x0 + int(w * (0.20 + k * 0.10))
        sy = cy + h // 2 + int(h * 0.06)
        d.rounded_rectangle([sx, sy, sx + int(w * 0.06), sy + int(h * 0.05)],
                            radius=2, fill=(176, 180, 188))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    f_title = font(40, bold=True)
    f_lab = font(38, bold=True)
    f_sub = font(25)
    f_dim = font(23)

    # 顶部标题
    d.text((72, 40), "3D 打印外壳零件", font=f_title, fill=TITLE)
    d.text((72, 92), "PETG 哑光 · 全部水密无孤岛 · 正反面零外露螺丝孔",
           font=f_sub, fill=SUB)

    gap = 40
    top0 = 152
    cw = (W - 72 * 2 - gap) // 2
    ch = (H - top0 - 48 - gap) // 2

    cells = [
        ("底壳", "A_shell_bottom.stl", "65.7 × 59.7 × 22.2 mm · 装主板 + 4 颗磁铁",
         draw_bottom_shell, 1.00),
        ("带屏盖", "A_cover_oled.stl", "65.7 × 59.7 × 8.0 mm · 屏幕窗 + 10 进气孔",
         draw_oled_cover, 1.00),
        ("无屏盖", "B_cover_grille.stl", "65.7 × 59.7 × 8.0 mm · 23 孔蜂窝格栅",
         draw_grille_cover, 1.00),
        ("气体扩展盒", "exp_gas.stl", "30 × 25 mm · MiCS-5524 探测窗 + 2×4P 排针",
         draw_gas_box, 0.56),
    ]

    for i, (name, fn, spec, drawer, scale) in enumerate(cells):
        col, row = i % 2, i // 2
        x0 = 72 + col * (cw + gap)
        y0 = top0 + row * (ch + gap)

        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=28,
                            fill=CARD, outline=CARD_EDGE, width=2)

        # 壳体必须完全落在卡片内、且在标签上方。
        # 卡片高 ch，底部 118px 留给标签；壳体占上面 62%。
        label_h = 118
        avail_h = ch - label_h - 40
        bw = int(cw * 0.46 * scale)
        bh = int(bw * 59.7 / 65.7)
        # 侧面厚度（底壳 16%，盖 10%，扩展盒 30%）也算进高度
        side = int(bh * (0.30 if drawer is draw_gas_box else 0.16))
        if bh + side > avail_h:
            bh = int(avail_h / (1 + (0.30 if drawer is draw_gas_box else 0.16)))
            bw = int(bh * 65.7 / 59.7)
            side = avail_h - bh
        cx = x0 + cw // 2
        cy = y0 + 24 + bh // 2

        # 底部投影
        sh = Image.new("L", im.size, 0)
        sd = ImageDraw.Draw(sh)
        sd.ellipse([cx - bw // 2, cy + bh // 2 + int(bh * 0.06),
                    cx + bw // 2, cy + bh // 2 + int(bh * 0.22)], fill=64)
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        dark = Image.eval(im, lambda v: int(v * 0.6))
        im = Image.composite(dark, im, sh)
        d = ImageDraw.Draw(im)

        drawer(d, cx, cy, bw, bh)

        # 标签（卡片下方，固定高度区）
        ly = y0 + ch - label_h + 12
        d.text((x0 + 36, ly), name, font=f_lab, fill=TITLE)
        nw = text_w(d, name, f_lab)
        d.text((x0 + 36 + nw + 18, ly + 12), fn, font=f_dim, fill=(150, 158, 170))
        d.text((x0 + 36, ly + 56), spec, font=f_sub, fill=SUB)

    q = save_webp(im, os.path.normpath(OUT), quality=85, limit_kb=250)
    print(f"enclosure-3d.webp  {W}x{H}  q={q}  "
          f"{os.path.getsize(os.path.normpath(OUT)) // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
