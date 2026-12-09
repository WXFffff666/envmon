# -*- coding: utf-8 -*-
"""
成品效果图 · 屏幕点亮 + 装机 + 上墙。

修掉上一版的 4 个问题：
  1. 比例错乱：手机用 3.2px/mm、设备用 12px/mm，设备被放大 3.8 倍
     → 全部统一用同一个 PX_PER_MM
  2. 屏幕内容溢出：字体按 sx 缩放、位置按 sy 缩放，sx≠sy 差 32%
     → 字体和位置都用同一个基准（按屏幕宽度）
  3. 阴影是黑方块：投影层没做圆角
     → 用圆角矩形 + 高斯模糊
  4. 中文变方块：msyh.ttc 是 TTC 集合，PIL 需要指定 index
     → 用 ImageFont.truetype(path, size, index=0)，并准备回退

屏幕内容按 firmware/display.yaml 的真实布局画：
  顶栏时间 + 日期，大字温度，湿度 + 进度条，VOC 分级
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ---------------- 比例（与 make_case.py 65.7 × 59.7 × 24.2 mm 真实几何严格一致）
PX_PER_MM = 10.0
WALL_PX_PER_MM = 4.0

OW, OD = 65.7, 59.7            # 外壳真实外形 mm（61×55 主板 + FIT + WALL）
OH = 24.2                      # 整机组装总厚 mm（底壳 22.2 + 顶盖 2.0）
W, H = int(OW * PX_PER_MM), int(OD * PX_PER_MM)
R = int(8.0 * PX_PER_MM)       # 圆角 R8

GLASS_W, GLASS_H = 26.0, 19.0  # OLED 玻璃 mm
OLED_OY_MM = 11.5              # OLED 中心位于板上半部 (39.0 - 27.5 = +11.5 mm)
GX, GY = int(GLASS_W * PX_PER_MM), int(GLASS_H * PX_PER_MM)

FONT_DIR = r"C:\Windows\Fonts"


def font(size, bold=False):
    """加载字体。中文用 msyh.ttc（TTC 集合，必须指定 index）。"""
    size = max(6, int(size))
    cands = []
    if bold:
        cands += ["msyhbd.ttc", "segoeuib.ttf", "arialbd.ttf"]
    else:
        cands += ["msyh.ttc", "segoeui.ttf", "arial.ttf"]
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


def mono(size):
    size = max(6, int(size))
    for name in ("consola.ttf", "cour.ttf", "arial.ttf"):
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def draw_oled(d, x, y, t="26.5", h=58, voc=112,
              time_str="14:01:22", date_str="12/07", voc_label="GOOD",
              show_voc=True):
    """按 display.yaml 的真实布局画 OLED。

    关键：字体大小和坐标都用同一个基准 U（按屏幕宽度算），
    不能字体用 sx、坐标用 sy —— 上一版就是这样导致文字溢出屏幕。
    """
    U = GX / 128.0            # 统一单位：1 个屏幕像素 = U 个画布像素
    d.rectangle((x, y, x + GX, y + GY), fill=(6, 8, 10))

    def P(px, py):
        return (x + px * U, y + py * U)

    # 顶栏时间（0.96" SSD1306 为单色冰蓝白 OLED，全屏统一单色发光，无伪彩色）
    OLED_BRIGHT = (232, 246, 255)
    OLED_MID = (190, 220, 242)
    OLED_DIM = (110, 140, 165)
    d.text(P(2, 1), time_str, font=mono(19 * U), fill=OLED_BRIGHT)
    d.text(P(88, 5), date_str, font=font(10 * U), fill=OLED_MID)
    d.line((P(2, 24), P(126, 24)), fill=OLED_DIM, width=1)

    # 大字温度
    d.text(P(2, 26), t, font=font(24 * U, bold=True), fill=OLED_BRIGHT)
    d.text(P(58, 38), "C", font=font(10 * U), fill=OLED_MID)

    # 湿度 + 进度条（单色高亮实心条）
    d.text(P(84, 27), f"{h}%RH", font=font(10 * U), fill=OLED_MID)
    bx, by = P(84, 41)
    bw, bh = 42 * U, 6 * U
    d.rectangle((bx, by, bx + bw, by + bh), outline=OLED_MID, width=1)
    fw = max(0, min(bw - 2, (h / 100.0) * (bw - 2)))
    if fw > 0:
        d.rectangle((bx + 1, by + 1, bx + 1 + fw, by + bh - 1),
                    fill=OLED_BRIGHT)

    # VOC 分级（单色 OLED：空气变差时以反白高亮角标提醒，符合真实单色硬件显示）
    if show_voc:
        if voc_label in ("POOR", "BAD", "VERY BAD"):
            d.text(P(2, 51), f"VOC {voc}", font=font(10 * U), fill=OLED_BRIGHT)
            tag_x, tag_y = P(52, 50)
            tag_str = f"! {voc_label}"
            tag_w = (len(tag_str) * 6.4 + 8) * U
            d.rectangle((tag_x, tag_y, tag_x + tag_w, tag_y + 12 * U), fill=OLED_BRIGHT)
            d.text((tag_x + 4 * U, tag_y + 0.5 * U), tag_str, font=font(9.5 * U, bold=True), fill=(6, 8, 10))
        else:
            d.text(P(2, 51), f"VOC {voc} {voc_label}", font=font(10 * U), fill=OLED_BRIGHT)
    else:
        d.text(P(2, 51), "WiFi OK", font=font(10 * U), fill=OLED_BRIGHT)


def render_device(with_panel=False, with_screen=True,
                  t="26.5", h=58, voc=112, voc_label="GOOD",
                  show_voc=True,
                  body=(244, 244, 242), edge=(205, 205, 202),
                  panel=(250, 250, 248)):
    """单个设备正面图（透明底，便于合成）"""
    pad = 30
    img = Image.new("RGBA", (W + pad * 2, H + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 外壳本体
    d.rounded_rectangle((pad, pad, pad + W, pad + H), radius=R,
                        fill=body + (255,), outline=edge + (255,), width=2)

    if with_panel:
        g = max(1, int(0.3 * PX_PER_MM))
        d.rounded_rectangle((pad + g, pad + g, pad + W - g, pad + H - g),
                            radius=R - g, fill=panel + (255,),
                            outline=(228, 228, 224, 255), width=1)
        # 面板斜向反光 —— 必须用面板形状做遮罩，
        # 否则多边形会画出圆角之外（上一版左上角就是这个问题）
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.polygon([(pad + g, pad + g),
                    (pad + W * 0.42, pad + g),
                    (pad + W * 0.18, pad + H - g),
                    (pad + g, pad + H - g)], fill=(255, 255, 255, 30))
        # 遮罩：只有面板圆角矩形内的反光才保留
        mask = Image.new("L", img.size, 0)
        md = ImageDraw.Draw(mask)
        md.rounded_rectangle((pad + g, pad + g, pad + W - g, pad + H - g),
                             radius=R - g, fill=255)
        ov.putalpha(Image.composite(ov.getchannel("A"),
                                    Image.new("L", img.size, 0), mask))
        img = Image.alpha_composite(img, ov)
        d = ImageDraw.Draw(img)

    if with_screen:
        gx0 = pad + (W - GX) // 2
        gy0 = pad + int((OD / 2 - OLED_OY_MM) * PX_PER_MM) - GY // 2
        st = max(2, int(1.2 * PX_PER_MM))      # 内凹台阶
        # 台阶面（比玻璃大 2.4mm）
        d.rectangle((gx0 - st, gy0 - st, gx0 + GX + st, gy0 + GY + st),
                    fill=(218, 218, 214, 255))
        # 台阶内阴影（上/左更暗，模拟内凹）
        d.line((gx0 - st, gy0 - st, gx0 + GX + st, gy0 - st),
               fill=(175, 175, 170, 255), width=2)
        d.line((gx0 - st, gy0 - st, gx0 - st, gy0 + GY + st),
               fill=(175, 175, 170, 255), width=2)
        d.line((gx0 - st, gy0 + GY + st, gx0 + GX + st, gy0 + GY + st),
               fill=(240, 240, 236, 255), width=1)
        d.line((gx0 + GX + st, gy0 - st, gx0 + GX + st, gy0 + GY + st),
               fill=(240, 240, 236, 255), width=1)
        draw_oled(d, gx0, gy0, t=t, h=h, voc=voc, voc_label=voc_label,
                  show_voc=show_voc)
    else:
        # 无屏：进气格栅
        for cx in range(-3, 4):
            for cy in range(-2, 3):
                if cx * cx + cy * cy > 13 or (cx == 0 and cy == 0):
                    continue
                px = pad + W / 2 + cx * 4.6 * PX_PER_MM
                py = pad + H / 2 + cy * 4.6 * PX_PER_MM
                rr = 1.0 * PX_PER_MM
                d.ellipse((px - rr, py - rr, px + rr, py + rr),
                          fill=(40, 42, 46, 255))
        # 中心电源指示
        px, py = pad + W / 2, pad + H / 2
        rr = 1.6 * PX_PER_MM
        d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(90, 220, 130, 255))

    # 传感器进气孔（带屏版右侧 2x5，与 make_case.py y=+3.5mm 对齐正对 U2/U3）
    if with_screen:
        for cx in range(2):
            for cy in range(-2, 3):
                px = pad + W / 2 + (21.5 + cx * 4.2) * PX_PER_MM
                py = pad + H / 2 - (3.5 + cy * 4.2) * PX_PER_MM
                rr = 1.0 * PX_PER_MM
                d.ellipse((px - rr, py - rr, px + rr, py + rr),
                          fill=(40, 42, 46, 255))

    # 右下角 2 个顶按导孔（正对 SW2 y=16.22 与 SW1 y=8.22）
    for sw_y in (16.22 - 27.5, 8.22 - 27.5):
        px = pad + W / 2 + (56.0 - 30.5) * PX_PER_MM
        py = pad + H / 2 - sw_y * PX_PER_MM
        rr = 1.3 * PX_PER_MM
        d.ellipse((px - rr, py - rr, px + rr, py + rr),
                  fill=(55, 58, 64, 255), outline=(195, 195, 190, 255), width=1)
    return img


def render_thermo_device(t="26.5", h=58,
                         body=(244, 244, 242), edge=(205, 205, 202)):
    """独立迷你温湿度计带屏版（54.7 × 36.7 mm 紧凑横版外壳：居中屏幕 + 右侧 5 进气孔 + 右下 1 配网孔）"""
    tw, th = int(54.7 * PX_PER_MM), int(36.7 * PX_PER_MM)
    pad = 30
    # 保持与主设备相同的外画布高度以便在 variant_card 中居中对齐且真实体现更小体积
    cw, ch = W + pad * 2, H + pad * 2
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0 = (cw - tw) // 2
    y0 = (ch - th) // 2
    d.rounded_rectangle((x0, y0, x0 + tw, y0 + th), radius=R,
                        fill=body + (255,), outline=edge + (255,), width=2)
    gx0 = x0 + (tw - GX) // 2
    gy0 = y0 + (th - GY) // 2
    st = max(2, int(1.2 * PX_PER_MM))
    d.rectangle((gx0 - st, gy0 - st, gx0 + GX + st, gy0 + GY + st),
                fill=(218, 218, 214, 255))
    draw_oled(d, gx0, gy0, t=t, h=h, show_voc=False)
    # 右侧上半 4 进气孔 + 右下角单颗配网针孔（与 make_case.py IW < 58 分支严格一致，留足 5.8mm 间距）
    vx = x0 + tw / 2 + (50.7 / 2 - 5.2) * PX_PER_MM
    for cy in range(-1, 3):
        vy = y0 + th / 2 - (2.2 + cy * 3.6) * PX_PER_MM
        rr = 1.0 * PX_PER_MM
        d.ellipse((vx - rr, vy - rr, vx + rr, vy + rr), fill=(40, 42, 46, 255))
    bx = x0 + tw / 2 + (25.0 - 5.2) * PX_PER_MM
    by = y0 + th / 2 + (16.0 - 6.5) * PX_PER_MM
    rr = 1.3 * PX_PER_MM
    d.ellipse((bx - rr, by - rr, bx + rr, by + rr),
              fill=(55, 58, 64, 255), outline=(195, 195, 190, 255), width=1)
    return img


def shadow_of(dev, blur=12, offset=(10, 14), alpha=95):
    """设备的柔和投影（圆角，不是黑方块）。

    按传入图的实际尺寸画，不写死 W/H —— 上墙图里设备是缩放过的。
    """
    sh = Image.new("RGBA", (dev.width + 40, dev.height + 40), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    pad = 20
    # 从透明边缘算出设备本体范围（去掉四周 pad）
    sd.rounded_rectangle((pad, pad, dev.width - pad, dev.height - pad),
                         radius=int(R * dev.width / (W + 60)),
                         fill=(0, 0, 0, alpha))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def render_wall():
    """上墙效果，比例正确（设备 65.7mm vs 手机 72mm）"""
    W_IMG, H_IMG = 1400, 960
    img = Image.new("RGB", (W_IMG, H_IMG), (228, 230, 232))
    d = ImageDraw.Draw(img)
    # 墙面轻微渐变
    for i in range(0, H_IMG, 4):
        c = 228 - int(i / H_IMG * 10)
        d.line((0, i, W_IMG, i), fill=(c, c + 2, c + 4))

    dev = render_device(with_panel=True)
    # 缩放到墙图比例（手机参照物也用 WALL_PX_PER_MM，两者同比例）
    k = WALL_PX_PER_MM / PX_PER_MM
    dev = dev.resize((int(dev.width * k), int(dev.height * k)), Image.LANCZOS)
    # 尺寸线用墙图比例的设备尺寸
    dev_w, dev_h = int(OW * WALL_PX_PER_MM), int(OD * WALL_PX_PER_MM)
    mx, my = 760, 450

    # 手机参照（同一比例！）
    # 150mm * 4px/mm = 600px，画布高 860，起点要留出标签位置
    ph_w, ph_h = int(72 * WALL_PX_PER_MM), int(150 * WALL_PX_PER_MM)
    px0, py0 = 150, 150
    for k in range(0, ph_h, 14):
        d.line((px0, py0 + k, px0, py0 + k + 7), fill=(160, 164, 170), width=2)
        d.line((px0 + ph_w, py0 + k, px0 + ph_w, py0 + k + 7),
               fill=(160, 164, 170), width=2)
    for k in range(0, ph_w, 14):
        d.line((px0 + k, py0, px0 + k + 7, py0), fill=(160, 164, 170), width=2)
        d.line((px0 + k, py0 + ph_h, px0 + k + 7, py0 + ph_h),
               fill=(160, 164, 170), width=2)

    # 设备 + 投影
    sh = shadow_of(dev, blur=10, offset=(8, 12))
    img.paste(sh, (mx - dev.width // 2 - 20 + 8, my - dev.height // 2 - 20 + 12),
              sh)
    img.paste(dev, (mx - dev.width // 2, my - dev.height // 2), dev)
    d = ImageDraw.Draw(img)

    # 标注
    f1 = font(30, bold=True)
    f2 = font(20)
    f3 = font(17)
    d.text((60, 48), "上墙效果 · 磁吸（不打孔，可逆）", font=f1, fill=(48, 52, 58))
    d.text((60, 96), "4 颗 Ø6×2 钕磁铁 · 拉力 1.6 kg >> 整机 120 g",
           font=f2, fill=(110, 114, 120))

    # 尺寸线（用墙图比例的设备尺寸）
    y = my + dev_h // 2 + 46
    d.line((mx - dev_w // 2, y, mx + dev_w // 2, y), fill=(90, 94, 100), width=2)
    for xx in (mx - dev_w // 2, mx + dev_w // 2):
        d.line((xx, y - 7, xx, y + 7), fill=(90, 94, 100), width=2)
    d.text((mx - 44, y + 10), "65.7 mm", font=f2, fill=(70, 74, 80))

    x = mx + dev_w // 2 + 46
    d.line((x, my - dev_h // 2, x, my + dev_h // 2), fill=(90, 94, 100), width=2)
    for yy in (my - dev_h // 2, my + dev_h // 2):
        d.line((x - 7, yy, x + 7, yy), fill=(90, 94, 100), width=2)
    d.text((x + 14, my - 26), f"{OD:.1f} mm", font=f2, fill=(70, 74, 80))
    d.text((x + 14, my + 6), f"厚 {OH:.1f} mm", font=f3, fill=(110, 114, 120))

    d.text((px0 + 18, py0 + ph_h + 14), "手机 6.7\"（72 mm 宽）",
           font=f3, fill=(110, 114, 120))
    d.text((60, 890), "墙面贴 4 片 Ø6×1 金属片（3M 背胶），或直接吸在铁质表面",
           font=f3, fill=(110, 114, 120))
    return img


def render_compare():
    """带屏 / 无屏并排 + 三种空气状态。

    上行：两个版本并排（缩小到 0.55）
    下行：三种 VOC 状态（缩小到 0.42），互不重叠
    """
    W_IMG, H_IMG = 1560, 1180
    img = Image.new("RGB", (W_IMG, H_IMG), (38, 40, 44))
    d = ImageDraw.Draw(img)

    f1 = font(30, bold=True)
    f2 = font(19)
    f3 = font(17)

    # ---------- 上行：两个版本
    k1 = 0.52
    a = render_device(with_panel=False, with_screen=True)
    b = render_device(with_panel=False, with_screen=False)
    a = a.resize((int(a.width * k1), int(a.height * k1)), Image.LANCZOS)
    b = b.resize((int(b.width * k1), int(b.height * k1)), Image.LANCZOS)

    xa, xb = 60, 60 + a.width + 80
    y1 = 150
    d.text((xa, 50), "带屏版", font=f1, fill=(236, 239, 243))
    d.text((xa, 98), "SHT40 + SGP40 · 0.96\" OLED",
           font=f2, fill=(150, 156, 164))
    d.text((xb, 50), "无屏版", font=f1, fill=(236, 239, 243))
    d.text((xb, 98), "SHT40 + SGP40 · 进气格栅",
           font=f2, fill=(150, 156, 164))
    img.paste(a, (xa, y1), a)
    img.paste(b, (xb, y1), b)

    # ---------- 下行：三种空气状态
    d.line((60, y1 + a.height + 40, W_IMG - 60, y1 + a.height + 40),
           fill=(70, 74, 80), width=1)
    y2 = y1 + a.height + 90
    d.text((60, y2 - 40), "VOC Index 三种状态（单色 OLED 分级提示自动切换）",
           font=f2, fill=(190, 196, 204))

    k2 = 0.42
    states = [("GOOD", 86, "良好", "26.5", 58),
              ("POOR", 180, "变差", "27.8", 52),
              ("BAD", 320, "很差", "29.2", 46)]
    x = 60
    for label, v, cn, tt, hh in states:
        s = render_device(with_panel=False, with_screen=True,
                          voc=v, voc_label=label, t=tt, h=hh)
        s = s.resize((int(s.width * k2), int(s.height * k2)), Image.LANCZOS)
        d.text((x + 14, y2), f"VOC {v} · {cn}", font=f3, fill=(212, 216, 222))
        img.paste(s, (x, y2 + 30), s)
        x += s.width + 40
    return img


def main():
    print("rendering product mockups...")
    paths = []
    for name, im in (("mockup_front.png", render_device()),
                     ("mockup_panel.png", render_device(with_panel=True)),
                     ("mockup_wall.png", render_wall()),
                     ("mockup_compare.png", render_compare())):
        p = os.path.join(OUT, name)
        im.save(p)
        paths.append(p)
        print("  ->", name, im.size)
    print("done")


if __name__ == "__main__":
    main()
