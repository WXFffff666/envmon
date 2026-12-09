# -*- coding: utf-8 -*-
"""
EnvMon 配图绘制共用库：字体、机身外观、单色 OLED 渲染。

为什么用代码画而不用 AI 生图
----------------------------
这 4 张图要表达的是**准确的技术信息**：屏幕上「25.3°C 48% VOC GOOD」这几个字、
外壳 65.7×59.7×22.2mm 的真实尺寸、六个版本的名称。AI 生图做不到字字准确、
中文不出错、数字不编造。代码绘制每个字符都可控。

所有 OLED 屏一律**纯黑底白字单色**（SSD1306 是单色屏，没有彩色）。
"""
from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = r"C:\Windows\Fonts"


# ---------------------------------------------------------------- 字体
def font(size: float, bold: bool = False) -> ImageFont.FreeTypeFont:
    """中文用微软雅黑（TTC 集合，必须指定 index）。"""
    size = max(6, int(round(size)))
    cands = ["msyhbd.ttc", "segoeuib.ttf", "arialbd.ttf"] if bold else \
            ["msyh.ttc", "segoeui.ttf", "arial.ttf"]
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


def mono(size: float, bold: bool = False) -> ImageFont.FreeTypeFont:
    """等宽字体，OLED 上的数字用（固件里 font_big 是纯数字字型）。"""
    size = max(6, int(round(size)))
    cands = ["consolab.ttf", "consola.ttf"] if bold else ["consola.ttf", "cour.ttf"]
    for name in cands:
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return font(size, bold)


# ---------------------------------------------------------------- 单色 OLED
# SSD1306 128×64。布局坐标取自 firmware/packages/display_oled.yaml：
#   (0,0) 时间   (92,2) 日期   (0,28) 大字温度   (66,38) "C"
#   (86,28) 湿度  (0,55) VOC
OLED_W, OLED_H = 128, 64

OLED_WHITE = (235, 235, 235)
OLED_DIM = (150, 150, 150)
OLED_BLACK = (0, 0, 0)


def oled_screen(temp: str = "25.3", humi: str = "48",
                voc: int | None = 86, label: str = "GOOD",
                time_s: str = "14:01:22", date_s: str = "12/09",
                invert_badge: bool = False) -> Image.Image:
    """画 128×64 原生单色屏。

    invert_badge=True 时 VOC 那一行用**反色徽标**（白底黑字），
    对应固件里空气变差时的「! POOR」/「! BAD」反白高亮角标。
    """
    im = Image.new("RGB", (OLED_W, OLED_H), OLED_BLACK)
    d = ImageDraw.Draw(im)

    f_time = mono(11)
    f_label = font(9)
    f_big = mono(18, bold=True)

    # ---- 顶栏：时间 (0,0) + 日期 (92,2)
    d.text((0, 0), time_s, font=f_time, fill=OLED_WHITE)
    d.text((92, 2), date_s, font=f_label, fill=OLED_DIM)
    d.line([(0, 14), (OLED_W, 14)], fill=(60, 60, 60), width=1)

    # ---- 大字温度 (0,28) + "C" (66,38)
    d.text((0, 19), temp, font=f_big, fill=OLED_WHITE)
    d.text((58, 29), "C", font=f_label, fill=OLED_WHITE)

    # ---- 湿度 (86,28) + 进度条
    # 右对齐到 x=126。字号比温度行小一档 —— NEAREST 放大后 "48%RH" 的 %
    # 会和相邻数字粘在一起（实测过），缩一档就分开了。
    f_humi = font(8)
    humi_txt = f"{humi}%RH"
    hw_txt = int(d.textlength(humi_txt, font=f_humi))
    d.text((126 - hw_txt, 22), humi_txt, font=f_humi, fill=OLED_WHITE)
    bx0, bx1, by0, by1 = 78, 126, 35, 40
    d.rectangle([bx0, by0, bx1, by1], outline=(110, 110, 110), width=1)
    try:
        hw = int((bx1 - bx0 - 2) * min(1.0, float(humi) / 100.0))
    except ValueError:
        hw = 0
    if hw > 0:
        d.rectangle([bx0 + 1, by0 + 1, bx0 + 1 + hw, by1 - 1], fill=OLED_WHITE)

    # ---- VOC (0,55)
    if voc is None:
        d.text((0, 51), "VOC warming up", font=f_label, fill=OLED_DIM)
    elif invert_badge:
        # 反色徽标：白底黑字，前面带 "!"
        #
        # ⚠️ 徽标 + 读数必须整行放得下 128px。"! VERY BAD" 比 "! BAD" 长得多，
        # 用 9 号字会溢出屏幕右边（实测），所以先量再自适应缩字号。
        txt = f"! {label}"
        tail = f"VOC {voc}"
        for size in (9, 8, 7, 6):
            f_b = font(size)
            tw = int(d.textlength(txt, font=f_b))
            tw_tail = int(d.textlength(tail, font=f_b))
            if tw + 5 + 4 + tw_tail <= 126:
                break
        d.rectangle([0, 49, tw + 5, 62], fill=OLED_WHITE)
        d.text((3, 51), txt, font=f_b, fill=OLED_BLACK)
        d.text((tw + 9, 51), tail, font=f_b, fill=OLED_WHITE)
    else:
        d.text((0, 51), f"VOC {voc} {label}", font=f_label, fill=OLED_WHITE)
    return im


def oled_blank() -> Image.Image:
    """熄屏（无屏版用不到，但带屏版关机态可能用到）。"""
    return Image.new("RGB", (OLED_W, OLED_H), OLED_BLACK)


def paste_oled(im: Image.Image, screen: Image.Image, box: tuple[int, int, int, int],
               bezel: int = 4) -> None:
    """把 128×64 屏按 box（玻璃区域）贴进图里，四周留黑边。

    NEAREST 采样保持像素感，像真实 OLED 的点阵。
    bezel 默认 4px —— 留太多屏幕就显小，看不清读数。
    """
    x0, y0, x1, y1 = box
    gw, gh = x1 - x0, y1 - y0
    sw = gw - bezel * 2
    sh = int(sw * OLED_H / OLED_W)
    if sh > gh - bezel * 2:
        sh = gh - bezel * 2
        sw = int(sh * OLED_W / OLED_H)
    # LANCZOS 而不是 NEAREST：128×64 放大 3 倍后，NEAREST 会让笔画粘在一起
    # （实测 "48%RH" 的 % 和数字糊成一团），LANCZOS 边缘清楚。
    scr = screen.resize((sw, sh), Image.LANCZOS)
    im.paste(scr, (x0 + (gw - sw) // 2, y0 + (gh - sh) // 2))


# ---------------------------------------------------------------- 机身
BODY_W_MM, BODY_H_MM = 65.7, 59.7          # 外壳外廓
BODY_R_MM = 8.0                            # 圆角
GLASS_W_MM, GLASS_H_MM = 30.0, 20.0        # OLED 玻璃（含边框）
GLASS_X_MM, GLASS_Y_MM = 7.5, 9.5          # 玻璃左上角
VENT_X0_MM, VENT_DX_MM = 52.0, 4.6         # 进气孔：2 列
VENT_Y0_MM, VENT_DY_MM = 15.0, 3.6         # 5 行
VENT_R_MM = 1.0
KEY_X_MM, KEY_Y_MM = 58.0, (38.0, 46.0)    # 按键孔（SW2 上 / SW1 下）


def draw_body(im: Image.Image, px_per_mm: float, ox: int, oy: int,
              with_screen: bool = True, screen: Image.Image | None = None,
              grille: bool = False, body_fill=(242, 242, 240),
              body_edge=(205, 205, 202), vent_fill=(34, 34, 36),
              key_fill=(34, 34, 36)) -> tuple[int, int, int, int]:
    """在 im 上画一个 EnvMon 机身。

    返回玻璃区域 box（像素），方便调用方再贴东西。
    with_screen=False 且 grille=True → 无屏版（中间蜂窝格栅 + 状态灯）。
    """
    d = ImageDraw.Draw(im)
    w = int(BODY_W_MM * px_per_mm)
    h = int(BODY_H_MM * px_per_mm)
    r = int(BODY_R_MM * px_per_mm)

    d.rounded_rectangle([ox, oy, ox + w - 1, oy + h - 1], radius=r,
                        fill=body_fill, outline=body_edge, width=max(1, int(px_per_mm * 0.25)))

    glass = (ox + int(GLASS_X_MM * px_per_mm), oy + int(GLASS_Y_MM * px_per_mm),
             ox + int((GLASS_X_MM + GLASS_W_MM) * px_per_mm),
             oy + int((GLASS_Y_MM + GLASS_H_MM) * px_per_mm))

    if with_screen:
        d.rectangle(glass, fill=(14, 14, 16), outline=(140, 140, 140),
                    width=max(1, int(px_per_mm * 0.25)))
        if screen is not None:
            paste_oled(im, screen, glass)

    if grille:
        # 无屏版：23 孔蜂窝格栅（中间一孔是状态灯，绿色）
        cols, rows = 7, 5
        gx0 = ox + int(20.0 * px_per_mm)
        gy0 = oy + int(18.0 * px_per_mm)
        for rr in range(rows):
            for cc in range(cols):
                cx = gx0 + int(cc * 4.2 * px_per_mm)
                cy = gy0 + int(rr * 4.2 * px_per_mm)
                rad = int(1.3 * px_per_mm)
                is_led = (rr == 2 and cc == 3)
                d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad],
                          fill=(74, 222, 128) if is_led else vent_fill)
    else:
        # 带屏版：右侧 10 个 Ø2 进气孔（2 列 × 5 行）
        for row in range(5):
            for col in range(2):
                cx = ox + int((VENT_X0_MM + col * VENT_DX_MM) * px_per_mm)
                cy = oy + int((VENT_Y0_MM + row * VENT_DY_MM) * px_per_mm)
                rad = int(VENT_R_MM * px_per_mm)
                d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=vent_fill)

    # 按键孔（SW2 上 / SW1 下）
    for ky in (KEY_Y_MM[0], KEY_Y_MM[1]):
        cx = ox + int(KEY_X_MM * px_per_mm)
        cy = oy + int(ky * px_per_mm)
        rad = int(1.1 * px_per_mm)
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=key_fill)

    return glass


# ---------------------------------------------------------------- 文字辅助
def text_w(d: ImageDraw.ImageDraw, s: str, f) -> int:
    return int(d.textlength(s, font=f))


def save_webp(im: Image.Image, path: str, quality: int = 85, limit_kb: int = 250) -> int:
    """存 webp，超过 limit_kb 就自动降质量。返回最终质量。"""
    q = quality
    while q >= 50:
        im.save(path, "WEBP", quality=q, method=6)
        if os.path.getsize(path) <= limit_kb * 1024:
            break
        q -= 5
    return q
