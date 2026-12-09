# -*- coding: utf-8 -*-
"""
variants-grid.webp 2358×1988 —— 3×2 网格，6 个硬件/固件版本卡片。

每张卡：图标 + 名称 + 一句话说明，风格统一。
6 个版本：基础、温湿度、CO2、燃气、水位、扩展。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402

from common import (BODY_H_MM, BODY_W_MM, draw_body, font, oled_screen,  # noqa: E402
                    save_webp, text_w)

W, H = 2358, 1988
OUT = os.path.join(HERE, "..", "..", "public", "img", "posts", "envmon-guide",
                   "variants-grid.webp")

BG = (13, 17, 23)
CARD = (20, 26, 33)
CARD_EDGE = (44, 54, 66)
TITLE = (236, 242, 248)
SUB = (140, 154, 170)
DIM = (104, 116, 132)
ACCENT = (94, 234, 212)


# ---------------------------------------------------------------- 图标
def icon_sensor(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color):
    """温湿度：温度计 + 水滴。"""
    # 温度计
    tx = cx - s // 4
    d.rounded_rectangle([tx - s // 10, cy - s // 2, tx + s // 10, cy + s // 5],
                        radius=s // 10, outline=color, width=max(2, s // 22))
    d.ellipse([tx - s // 6, cy + s // 8, tx + s // 6, cy + s // 2],
              outline=color, width=max(2, s // 22))
    d.line([(tx, cy - s // 6), (tx, cy + s // 4)], fill=color,
           width=max(3, s // 14))
    # 水滴
    wx = cx + s // 4
    d.polygon([(wx, cy - s // 3), (wx - s // 5, cy + s // 8), (wx + s // 5, cy + s // 8)],
              fill=color)
    d.ellipse([wx - s // 5, cy, wx + s // 5, cy + s // 5], fill=color)


def icon_chip(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color):
    """基础版：MCU 芯片。"""
    r = s // 3
    d.rounded_rectangle([cx - r, cy - r, cx + r, cy + r], radius=s // 12,
                        outline=color, width=max(2, s // 20))
    d.rectangle([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2],
                outline=color, width=max(2, s // 26))
    # 四边引脚
    for k in (-1, 0, 1):
        o = k * r // 2
        d.line([(cx + o, cy - r), (cx + o, cy - r - s // 7)], fill=color,
               width=max(2, s // 24))
        d.line([(cx + o, cy + r), (cx + o, cy + r + s // 7)], fill=color,
               width=max(2, s // 24))
        d.line([(cx - r, cy + o), (cx - r - s // 7, cy + o)], fill=color,
               width=max(2, s // 24))
        d.line([(cx + r, cy + o), (cx + r + s // 7, cy + o)], fill=color,
               width=max(2, s // 24))


def icon_co2(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color):
    """CO2：分子式字样 + 三个圆。

    ⚠️ 不用 "CO₂" 的 Unicode 下标 —— 微软雅黑没有 U+2082 字形，
    画出来是方框（实测过）。改成主字号 "CO" + 小字号 "2" 手动排。
    """
    f = font(s * 0.42, bold=True)
    f2 = font(s * 0.28, bold=True)
    t = "CO"
    tw = text_w(d, t, f)
    tw2 = text_w(d, "2", f2)
    total = tw + tw2 + 2
    x = cx - total // 2
    d.text((x, cy - s // 3), t, font=f, fill=color)
    d.text((x + tw + 2, cy - s // 3 + int(s * 0.14)), "2", font=f2, fill=color)
    # 三个原子
    for k, (ax, ay) in enumerate(((-0.28, 0.30), (0.0, 0.38), (0.28, 0.30))):
        px, py = cx + int(s * ax), cy + int(s * ay)
        rr = s // 9
        d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=color)
    d.line([(cx - int(s * 0.28), cy + int(s * 0.30)),
            (cx, cy + int(s * 0.38)),
            (cx + int(s * 0.28), cy + int(s * 0.30))], fill=color,
           width=max(2, s // 26))


def icon_flame(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color):
    """燃气：火苗。"""
    pts = [(cx, cy - s // 2), (cx + s // 4, cy - s // 8),
           (cx + s // 3, cy + s // 6), (cx + s // 5, cy + s // 2),
           (cx - s // 5, cy + s // 2), (cx - s // 3, cy + s // 6),
           (cx - s // 5, cy - s // 10)]
    d.polygon(pts, fill=color)
    # 内焰镂空
    inner = [(cx, cy - s // 10), (cx + s // 8, cy + s // 6),
             (cx, cy + s // 3), (cx - s // 8, cy + s // 6)]
    d.polygon(inner, fill=CARD)


def icon_water(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color):
    """水位：水面波纹 + 探针。"""
    # 两根探针
    for k in (-1, 1):
        px = cx + k * s // 5
        d.line([(px, cy - s // 2), (px, cy + s // 6)], fill=color,
               width=max(3, s // 16))
        d.ellipse([px - s // 20, cy + s // 6 - s // 20,
                   px + s // 20, cy + s // 6 + s // 20], fill=color)
    # 水面波纹
    for row in range(2):
        yy = cy + s // 5 + row * s // 6
        pts = []
        for k in range(13):
            xx = cx - s // 2 + k * (s // 12)
            pts.append((xx, yy + (s // 22 if k % 2 else -s // 22)))
        d.line(pts, fill=color, width=max(2, s // 24), joint="curve")


def icon_plug(d: ImageDraw.ImageDraw, cx: int, cy: int, s: int, color):
    """扩展：排母插座 + 插上去的子板。"""
    # 插座
    d.rounded_rectangle([cx - s // 2, cy - s // 10, cx + s // 2, cy + s // 5],
                        radius=s // 20, outline=color, width=max(2, s // 20))
    for k in range(4):
        px = cx - s // 2 + int(s * (0.14 + k * 0.24))
        rr = s // 22
        d.ellipse([px - rr, cy + s // 40 - rr, px + rr, cy + s // 40 + rr],
                  fill=color)
    # 子板
    d.rounded_rectangle([cx - s // 3, cy - s // 2, cx + s // 3, cy - s // 8],
                        radius=s // 20, outline=color, width=max(2, s // 20))
    d.rectangle([cx - s // 6, cy - s // 3, cx + s // 6, cy - s // 5],
                outline=color, width=max(2, s // 26))


# ---------------------------------------------------------------- 卡片
CARDS = [
    ("基础", "envmon_display", "SHT40 + SGP40 + 0.96\" OLED",
     "温湿度 + VOC 指数 + 时钟，插上就能用", icon_chip, ACCENT),
    ("温湿度", "thermo_display", "仅 SHT40 · 50×32 mm",
     "去掉 VOC 与扩展口，成本降到 ¥21.11", icon_sensor, (125, 211, 252)),
    ("CO2", "envmon_co2", "主板 + STCC4 子板",
     "光声式真 CO2 ppm 读数，插 J3 不用改外壳", icon_co2, (167, 243, 208)),
    ("燃气", "envmon_gas", "主板 + MiCS-5524 子板",
     "CO / H2 / 乙醇 / 甲烷相对浓度趋势", icon_flame, (253, 186, 116)),
    ("水位", "envmon_water", "主板 J4 接两根探针",
     "水浸导通即告警，无需额外打扩展板", icon_water, (147, 197, 253)),
    ("扩展", "J3 2×4P 排母", "CO2 / 燃气 / 自定义子板",
     "同一块主板插不同子板，一板多用", icon_plug, (196, 181, 253)),
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    f_title = font(52, bold=True)
    f_sub = font(30)
    f_name = font(50, bold=True)
    f_file = font(28)
    f_spec = font(31)
    f_desc = font(29)

    d.text((80, 60), "六个硬件与固件版本", font=f_title, fill=TITLE)
    d.text((80, 132), "同一块 61 × 55 mm 主板 · 按房间需求自由混搭",
           font=f_sub, fill=SUB)

    gap = 44
    top0 = 216
    cw = (W - 80 * 2 - gap * 2) // 3
    ch = (H - top0 - 72 - gap) // 2

    for i, (name, fname, spec, desc, icon, color) in enumerate(CARDS):
        col, row = i % 3, i // 3
        x0 = 80 + col * (cw + gap)
        y0 = top0 + row * (ch + gap)

        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=34,
                            fill=CARD, outline=CARD_EDGE, width=2)

        # 顶部强调线
        d.rounded_rectangle([x0 + 44, y0 + 40, x0 + 44 + 92, y0 + 46],
                            radius=3, fill=color)

        # 图标（右上角圆底）
        icx, icy = x0 + cw - 118, y0 + 128
        d.ellipse([icx - 72, icy - 72, icx + 72, icy + 72],
                  fill=(26, 33, 42), outline=CARD_EDGE, width=2)
        icon(d, icx, icy, 96, color)

        # 名称
        d.text((x0 + 44, y0 + 78), name, font=f_name, fill=TITLE)
        nw = text_w(d, name, f_name)
        d.text((x0 + 44, y0 + 148), fname, font=f_file, fill=color)

        # 机身示意（中间）
        px = 5.4
        bw = int(BODY_W_MM * px)
        bh = int(BODY_H_MM * px)
        ox = x0 + (cw - bw) // 2
        oy = y0 + 232
        scr = oled_screen(temp="25.3", humi="48", voc=86, label="GOOD")
        if name == "基础":
            draw_body(im, px, ox, oy, with_screen=True, screen=scr)
        elif name == "温湿度":
            draw_body(im, px, ox, oy, with_screen=True, screen=scr)
        else:
            draw_body(im, px, ox, oy, with_screen=False, grille=True)
        d = ImageDraw.Draw(im)

        # 说明（底部）
        ly = y0 + ch - 190
        d.line([(x0 + 44, ly - 24), (x0 + cw - 44, ly - 24)], fill=CARD_EDGE, width=2)
        d.text((x0 + 44, ly), spec, font=f_spec, fill=TITLE)
        # 描述自动换行
        words = desc
        maxw = cw - 88
        lines, cur = [], ""
        for chx in words:
            if text_w(d, cur + chx, f_desc) > maxw:
                lines.append(cur)
                cur = chx
            else:
                cur += chx
        if cur:
            lines.append(cur)
        for k, ln in enumerate(lines[:3]):
            d.text((x0 + 44, ly + 52 + k * 42), ln, font=f_desc, fill=SUB)

    q = save_webp(im, os.path.normpath(OUT), quality=85, limit_kb=250)
    print(f"variants-grid.webp  {W}x{H}  q={q}  "
          f"{os.path.getsize(os.path.normpath(OUT)) // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
