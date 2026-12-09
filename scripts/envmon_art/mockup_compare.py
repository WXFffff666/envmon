# -*- coding: utf-8 -*-
"""
mockup-compare.webp 1560×1180 —— 左右对比带屏版/无屏版 + 下方三种 OLED 空气状态。

OLED 一律**纯黑底白字单色**（SSD1306 是单色屏）。
POOR / BAD 用**反色徽标**（白底黑字），对应固件里空气变差时的反白高亮角标。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402

from common import (BODY_H_MM, BODY_W_MM, draw_body, font, oled_screen,  # noqa: E402
                    save_webp, text_w)

W, H = 1560, 1180
OUT = os.path.join(HERE, "..", "..", "public", "img", "posts", "envmon-guide",
                   "mockup-compare.webp")

BG = (13, 17, 23)
CARD = (20, 26, 33)
LINE = (44, 54, 66)
TITLE = (236, 242, 248)
SUB = (140, 154, 170)
ACCENT = (94, 234, 212)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    f_h = font(40, bold=True)
    f_sub = font(23)
    f_lab = font(27, bold=True)
    f_cap = font(22)

    # ================= 上半：带屏版 vs 无屏版 =================
    d.text((70, 48), "带屏版", font=f_h, fill=TITLE)
    d.text((70, 100), "SHT40 + SGP40 · 0.96\" 单色 OLED", font=f_sub, fill=SUB)

    d.text((W // 2 + 40, 48), "无屏版", font=f_h, fill=TITLE)
    d.text((W // 2 + 40, 100), "SHT40 + SGP40 · 23 孔蜂窝格栅", font=f_sub, fill=SUB)

    px = 7.6
    bw = int(BODY_W_MM * px)
    bh = int(BODY_H_MM * px)
    top = 164

    # 带屏版（左侧）
    ox1 = 70 + (W // 2 - 70 - bw) // 2
    scr = oled_screen(temp="25.3", humi="48", voc=86, label="GOOD")
    draw_body(im, px, ox1, top, with_screen=True, screen=scr)

    # 无屏版（右侧）
    ox2 = W // 2 + 40 + (W // 2 - 40 - 70 - bw) // 2
    draw_body(im, px, ox2, top, with_screen=False, grille=True)

    # 中缝分隔线
    d.line([(W // 2, 48), (W // 2, top + bh + 16)], fill=LINE, width=2)

    # ================= 分隔 =================
    y_div = top + bh + 52
    d.line([(70, y_div), (W - 70, y_div)], fill=LINE, width=2)
    # ⚠️ 固件 display_oled.yaml 里 VOC 分级是**四档**，不是三档：
    #   v<=0 WARMUP / v<150 GOOD / v<250 POOR / v<400 BAD / v>=400 VERY BAD
    # 早先这张图只画了三档，漏了 VERY BAD，会让读者以为只有三档。
    d.text((70, y_div + 22),
           "VOC Index 四种状态（SSD1306 128×64 单色屏 · 纯黑底白字 · 无彩色）",
           font=f_lab, fill=TITLE)

    # ================= 下半：四种状态 =================
    # 阈值与固件逐档对应：86<150 GOOD、150<=180<250 POOR、250<=320<400 BAD、420>=400 VERY BAD
    states = [
        ("VOC 86 · 良好", dict(temp="25.3", humi="48", voc=86, label="GOOD",
                               invert_badge=False)),
        ("VOC 180 · 变差", dict(temp="27.8", humi="52", voc=180, label="POOR",
                                invert_badge=True)),
        ("VOC 320 · 很差", dict(temp="29.2", humi="46", voc=320, label="BAD",
                                invert_badge=True)),
        ("VOC 420 · 极差", dict(temp="30.4", humi="44", voc=420, label="VERY BAD",
                                invert_badge=True)),
    ]

    n = len(states)
    col_w = (W - 140) // n
    px2 = 4.6
    bw2 = int(BODY_W_MM * px2)
    bh2 = int(BODY_H_MM * px2)
    y2 = y_div + 84

    # 4 列时机身变窄，标签字号跟着缩一档，否则 "VOC 420 · 极差" 会压到邻列
    f_cap4 = font(20)
    f_note4 = font(17)

    for i, (cap, kw) in enumerate(states):
        cx = 70 + i * col_w + col_w // 2
        ox = cx - bw2 // 2
        s = oled_screen(**kw)
        draw_body(im, px2, ox, y2, with_screen=True, screen=s)
        # 标题
        cw = text_w(d, cap, f_cap4)
        d.text((cx - cw // 2, y2 + bh2 + 18), cap, font=f_cap4, fill=TITLE)
        # 反色徽标说明
        note = "反色徽标高亮" if kw["invert_badge"] else "正常显示"
        nw = text_w(d, note, f_note4)
        d.text((cx - nw // 2, y2 + bh2 + 50), note, font=f_note4, fill=SUB)

    q = save_webp(im, os.path.normpath(OUT), quality=85, limit_kb=250)
    print(f"mockup-compare.webp  {W}x{H}  q={q}  "
          f"{os.path.getsize(os.path.normpath(OUT)) // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
