# -*- coding: utf-8 -*-
"""
cover.webp 1600×900 —— 文章封面。

暗色科技风，居中展示带 0.96 寸单色 OLED 的圆角小机身，
屏幕显示「25.3°C 48% VOC GOOD」；右侧一小块绿色 PCB 线稿；
右上角标题「EnvMon」。
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from common import (BODY_H_MM, BODY_W_MM, draw_body, font, mono,  # noqa: E402
                    oled_screen, save_webp, text_w)

W, H = 1600, 900
OUT = os.path.join(HERE, "..", "..", "public", "img", "posts", "envmon-guide", "cover.webp")

BG_TOP = (13, 17, 23)
BG_BOT = (22, 27, 34)
ACCENT = (94, 234, 212)      # 青绿
PCB_GREEN = (52, 168, 83)
PCB_LINE = (120, 220, 140)


def gradient(w: int, h: int, top, bot) -> Image.Image:
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)],
               fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return im


def glow(im: Image.Image, cx: int, cy: int, radius: int, color, strength: float = 0.35):
    """在 im 上叠一团柔光。

    用 ImageChops.screen 而不是 blend —— blend 会把整张图（包括已画好的
    网格、标题）一起冲淡，实测封面第一版就把背景网格和右上角标题洗没了。
    screen 只加亮、不会减暗已有内容。
    """
    from PIL import ImageChops
    layer = Image.new("RGB", im.size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(radius // 2))
    if strength != 1.0:
        layer = Image.eval(layer, lambda v: int(v * strength))
    return ImageChops.screen(im, layer)


def draw_pcb_lineart(im: Image.Image, x: int, y: int, w: int, h: int):
    """一小块绿色 PCB 线稿：板框 + 器件 + 走线 + 安装孔。"""
    d = ImageDraw.Draw(im)
    # 板框
    d.rounded_rectangle([x, y, x + w, y + h], radius=int(h * 0.06),
                        fill=(16, 46, 28), outline=PCB_GREEN, width=3)
    # 安装孔 4 个
    hr = int(h * 0.045)
    for hx, hy in ((0.07, 0.09), (0.93, 0.09), (0.07, 0.91), (0.93, 0.91)):
        cx, cy = x + int(w * hx), y + int(h * hy)
        d.ellipse([cx - hr, cy - hr, cx + hr, cy + hr],
                  fill=(8, 12, 16), outline=PCB_LINE, width=2)
    # 主控（U1）+ 传感器（U2/U3）+ 排母（J2/J3）
    d.rectangle([x + int(w * 0.10), y + int(h * 0.52),
                 x + int(w * 0.34), y + int(h * 0.86)],
                fill=(22, 60, 36), outline=PCB_LINE, width=2)
    d.rectangle([x + int(w * 0.74), y + int(h * 0.20),
                 x + int(w * 0.90), y + int(h * 0.36)],
                fill=(22, 60, 36), outline=PCB_LINE, width=2)
    d.rectangle([x + int(w * 0.74), y + int(h * 0.44),
                 x + int(w * 0.90), y + int(h * 0.60)],
                fill=(22, 60, 36), outline=PCB_LINE, width=2)
    d.rectangle([x + int(w * 0.40), y + int(h * 0.10),
                 x + int(w * 0.62), y + int(h * 0.20)],
                fill=(22, 60, 36), outline=PCB_LINE, width=2)
    # 走线（直角折线）
    lines = [
        [(0.34, 0.60), (0.52, 0.60), (0.52, 0.40), (0.74, 0.40)],
        [(0.34, 0.70), (0.58, 0.70), (0.58, 0.52), (0.74, 0.52)],
        [(0.34, 0.78), (0.64, 0.78), (0.64, 0.66), (0.74, 0.66)],
        [(0.22, 0.52), (0.22, 0.30), (0.40, 0.30), (0.40, 0.20)],
        [(0.51, 0.20), (0.51, 0.34), (0.70, 0.34), (0.70, 0.28)],
        [(0.16, 0.86), (0.16, 0.94), (0.42, 0.94)],
    ]
    for pts in lines:
        px = [(x + int(w * a), y + int(h * b)) for a, b in pts]
        d.line(px, fill=PCB_LINE, width=2, joint="curve")
    # 丝印
    f = font(max(10, h * 0.055), bold=True)
    for label, (lx, ly) in (("U1", (0.17, 0.66)), ("U2", (0.79, 0.26)),
                            ("U3", (0.79, 0.50)), ("J2", (0.47, 0.12))):
        d.text((x + int(w * lx), y + int(h * ly)), label, font=f, fill=PCB_LINE)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    im = gradient(W, H, BG_TOP, BG_BOT)

    # 背景网格（科技感）
    d = ImageDraw.Draw(im)
    for gx in range(0, W, 80):
        d.line([(gx, 0), (gx, H)], fill=(26, 32, 40), width=1)
    for gy in range(0, H, 80):
        d.line([(0, gy), (W, gy)], fill=(26, 32, 40), width=1)

    # 机身底部柔光
    im = glow(im, W // 2, int(H * 0.62), 420, (40, 90, 100), 0.30)
    d = ImageDraw.Draw(im)

    # ---- 右上角标题 EnvMon
    f_title = font(76, bold=True)
    tw = text_w(d, "EnvMon", f_title)
    d.text((W - tw - 70, 54), "EnvMon", font=f_title, fill=(240, 246, 250))
    f_sub = font(24)
    sub = "ESP32-C3 · SHT40 + SGP40 · 米家接入"
    sw = text_w(d, sub, f_sub)
    d.text((W - sw - 72, 146), sub, font=f_sub, fill=(138, 153, 168))
    # 标题下的强调线
    d.rectangle([W - tw - 70, 138, W - tw - 70 + int(tw * 0.34), 142], fill=ACCENT)

    # ---- 机身（居中，右侧留出 PCB 线稿的位置）
    px = 11.0
    bw = int(BODY_W_MM * px)
    bh = int(BODY_H_MM * px)
    # 机身 + PCB 线稿作为一个整体居中
    pcb_w, pcb_gap = 320, 80
    total = bw + pcb_gap + pcb_w
    ox = (W - total) // 2
    oy = (H - bh) // 2 + 20

    # 投影：先画一张纯黑底 + 模糊的机身形状，再用它当 mask 压暗背景。
    # （第一版用 Image.composite(mask=shadow) 把整图替换成黑色了）
    shadow = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([ox + 10, oy + 22, ox + bw + 10, oy + bh + 22],
                         radius=int(8.0 * px), fill=150)
    shadow = shadow.filter(ImageFilter.GaussianBlur(26))
    dark = Image.eval(im, lambda v: int(v * 0.35))
    im = Image.composite(dark, im, shadow)
    d = ImageDraw.Draw(im)

    scr = oled_screen(temp="25.3", humi="48", voc=86, label="GOOD",
                      time_s="14:01:22", date_s="12/09")
    draw_body(im, px, ox, oy, with_screen=True, screen=scr)

    # ---- 右侧绿色 PCB 线稿
    pcb_h = int(pcb_w * 55.0 / 61.0)
    pxx = ox + bw + pcb_gap
    pyy = oy + (bh - pcb_h) // 2
    draw_pcb_lineart(im, pxx, pyy, pcb_w, pcb_h)
    f_cap = font(22)
    cap = "61 × 55 mm 双面板 · 0 飞线 0 DRC"
    cw = text_w(d, cap, f_cap)
    d.text((pxx + (pcb_w - cw) // 2, pyy + pcb_h + 18), cap, font=f_cap,
           fill=(138, 153, 168))

    # ---- 底部特性标签（整体居中）
    tags = ["温湿度 ±0.2℃", "VOC 指数 0–500", "0.96\" 单色 OLED", "嘉立创免费打板"]
    f_tag = font(22)
    gap, padx = 18, 30
    widths = [text_w(d, t, f_tag) + padx for t in tags]
    total_w = sum(widths) + gap * (len(tags) - 1)
    tx = (W - total_w) // 2
    ty = H - 104
    for t, wd in zip(tags, widths):
        d.rounded_rectangle([tx, ty, tx + wd, ty + 44], radius=22,
                            fill=(24, 32, 40), outline=(52, 66, 80), width=1)
        d.text((tx + padx // 2, ty + 8), t, font=f_tag, fill=(176, 190, 204))
        tx += wd + gap

    q = save_webp(im, os.path.normpath(OUT), quality=85, limit_kb=250)
    print(f"cover.webp  {W}x{H}  q={q}  "
          f"{os.path.getsize(os.path.normpath(OUT)) // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
