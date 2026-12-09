# -*- coding: utf-8 -*-
"""
生成可打印的《EnvMon 硬件手册》PDF（A4 · 150dpi · 图文混排）。

为什么不用浏览器 Ctrl+P：
  Markdown 里的表格和代码块打印时经常被截断、跨页断裂，
  图也不会自动缩放。这里直接排 A4 页面，图按内容区等比缩放，
  表格自己算行高，目录页码是算出来的，不是手写。

为什么用 Pillow 而不是 reportlab/weasyprint：
  Pillow 已经是依赖（画图和缩略图都用它），而且
  `Image.save(..., save_all=True)` 直接出多页 PDF，
  不用再装一个渲染引擎（还要往 C 盘塞东西）。

三个排版上的坑，都踩过：
  1. 微软雅黑没有 U+2082（下标 ₂），CO₂ 会渲染成方块 —— 正文一律写 CO2。
  2. Consolas 没有中文字形，代码块里的中文全是方块 —— 改成
     ASCII 用等宽、非 ASCII 用雅黑的逐字混排。
  3. 原理图 1900×1180 塞进 A4 竖版宽度只剩 55%，打印出来看不清 ——
     图纸单独出横向整页，可用宽度接近 100%。

用法：
    python docs/make_handbook.py                 # -> docs/HANDBOOK.pdf
    python docs/make_handbook.py --dpi 120       # 文件更小
"""
import os
import sys
import csv
import json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEPS = os.path.abspath(os.path.join(ROOT, "..", ".deps"))

# 先试系统装的 Pillow，不行再退回 .deps。
# 为什么：.deps 里的 Pillow 是 cp312 二进制，Python 3.13 下 import 会报
# `cannot import name '_imaging'`。以前插到 sys.path 最前面，把系统那个能用的
# 覆盖掉了，脚本直接崩。
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    if os.path.isdir(DEPS) and DEPS not in sys.path:
        sys.path.append(DEPS)
    from PIL import Image, ImageDraw, ImageFont
OUT_DIR = os.path.join(ROOT, "hardware", "out")
BOM_DIR = os.path.join(ROOT, "bom")

# ---------------- 版面（A4 竖版 @150dpi）
DPI = 150
PW, PH = 1240, 1754
PAD_L, PAD_R = 96, 96
PAD_T, PAD_B = 116, 132

# ---------------- 字体
WIN_FONTS = "C:\\Windows\\Fonts"
F_REG = os.path.join(WIN_FONTS, "msyh.ttc")
F_BOLD = os.path.join(WIN_FONTS, "msyhbd.ttc")
F_MONO = os.path.join(WIN_FONTS, "consola.ttf")

INK = (26, 32, 38)
DIM = (96, 106, 118)
ACC = (18, 92, 168)
RULE = (208, 214, 222)
BG = (243, 246, 249)
WHITE = (255, 255, 255)

_font_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def clean(s):
    """去掉 Markdown 记号——这里不做 Markdown 渲染。

    反引号：正文里写 `hardware/` 会原样印出来，很丑。
    星号：加粗只让整条的第一个 `**` 生效，句子中间的 `**背面**`
    必须一起去掉，否则会印出字面量。
    """
    return str(s).replace("`", "").replace("**", "")


class Doc:
    def __init__(self, dpi=DPI):
        self.dpi = dpi
        self.scale = dpi / DPI
        self.pages = []
        self.img = None
        self.d = None
        self.y = PAD_T
        self.toc = []
        self.pw, self.ph = PW, PH
        self._new_page()

    # ---------------- 基本
    def px(self, v):
        return int(round(v * self.scale))

    def _new_page(self, landscape=False):
        self.pw, self.ph = (PH, PW) if landscape else (PW, PH)
        self.cw = self.pw - PAD_L - PAD_R
        self.img = Image.new("RGB", (self.pw, self.ph), WHITE)
        self.d = ImageDraw.Draw(self.img)
        self.pages.append(self.img)
        self.y = PAD_T

    @property
    def page_no(self):
        return len(self.pages)

    def space(self):
        return self.ph - PAD_B - self.y

    def ensure(self, h):
        if self.y + h > self.ph - PAD_B:
            self._new_page()
            return True
        return False

    def gap(self, h):
        self.y += self.px(h)

    def pagebreak(self):
        self._new_page()

    # ---------------- 文本排版
    def _units(self, text):
        out, buf = [], ""
        for ch in text:
            if ch.isascii() and not ch.isspace():
                buf += ch
            else:
                if buf:
                    out.append(buf)
                    buf = ""
                out.append(ch)
        if buf:
            out.append(buf)
        return out

    def wrap(self, text, fnt, width):
        text = clean(text)
        lines, cur = [], ""
        for u in self._units(text):
            if u == "\n":
                lines.append(cur)
                cur = ""
                continue
            trial = cur + u
            if fnt.getlength(trial) <= width or not cur:
                cur = trial
            else:
                if u in "，。、；：！？）】》”’,.;:!?)]}\"'":
                    lines.append(cur + u)
                    cur = ""
                else:
                    lines.append(cur)
                    cur = u.lstrip() if u.isspace() else u
        if cur:
            lines.append(cur)
        return lines or [""]

    def _mixed(self, x, y, text, size, color=INK):
        """ASCII 用 Consolas，非 ASCII 用微软雅黑，逐字前进。

        坑：Consolas 没有中文字形，整行用它画中文就是一片方块。
        """
        fa = font(F_MONO, self.px(size))
        fc = font(F_REG, self.px(size))
        for ch in text:
            f = fa if ch.isascii() else fc
            self.d.text((x, y), ch, font=f, fill=color)
            x += f.getlength(ch)
        return x

    def para(self, text, size=16, color=INK, lh=1.62):
        fnt = font(F_REG, self.px(size))
        step = int(self.px(size) * lh)
        for ln in self.wrap(text, fnt, self.cw):
            self.ensure(step)
            self.d.text((PAD_L, self.y), ln, font=fnt, fill=color)
            self.y += step

    def h1(self, text, new_page=True):
        """每章另起一页。

        不这么做的话，横向图纸页会把上一章的最后半页留成空白
        （见第 3、6 章的图纸页），打印出来很难看。
        """
        if self.y <= PAD_T:
            pass                    # 已经在页首，不用再翻
        elif new_page or self.space() < self.px(220):
            self._new_page()
        else:
            self.gap(14)
        self.toc.append((1, clean(text), self.page_no))
        fnt = font(F_BOLD, self.px(30))
        self.d.text((PAD_L, self.y), clean(text), font=fnt, fill=INK)
        self.y += int(self.px(30) * 1.42)
        self.d.line([(PAD_L, self.y), (self.pw - PAD_R, self.y)], fill=ACC,
                    width=max(1, self.px(2)))
        self.y += self.px(16)

    def h2(self, text):
        if self.space() < self.px(78):
            self._new_page()
        else:
            self.gap(9)
        self.toc.append((2, clean(text), self.page_no))
        fnt = font(F_BOLD, self.px(21))
        self.d.text((PAD_L, self.y), clean(text), font=fnt, fill=ACC)
        self.y += int(self.px(21) * 1.5) + self.px(4)

    def h3(self, text):
        if self.space() < self.px(56):
            self._new_page()
        else:
            self.gap(5)
        fnt = font(F_BOLD, self.px(17))
        self.d.text((PAD_L, self.y), clean(text), font=fnt, fill=INK)
        self.y += int(self.px(17) * 1.55)

    def bullets(self, items, size=16, mark="·"):
        fnt = font(F_REG, self.px(size))
        step = int(self.px(size) * 1.6)
        for it in items:
            bold = it.startswith("**")
            body = it[2:].rstrip("*") if bold else it
            ff = font(F_BOLD if bold else F_REG, self.px(size))
            for i, ln in enumerate(self.wrap(body, ff, self.cw - self.px(24))):
                self.ensure(step)
                if i == 0:
                    self.d.text((PAD_L + self.px(4), self.y), mark, font=fnt,
                                fill=ACC)
                self.d.text((PAD_L + self.px(24), self.y), ln, font=ff,
                            fill=INK)
                self.y += step
            self.gap(1)
        self.gap(3)

    def code(self, lines, size=13):
        step = int(self.px(size) * 1.55)
        pad = self.px(10)
        box_h = step * len(lines) + pad * 2
        if self.space() < box_h + self.px(10):
            self._new_page()
        x0, y0 = PAD_L, self.y
        self.d.rectangle([x0, y0, self.pw - PAD_R, y0 + box_h], fill=BG,
                         outline=RULE, width=1)
        yy = y0 + pad
        for ln in lines:
            self._mixed(x0 + pad, yy, ln, size)
            yy += step
        self.y = y0 + box_h + self.px(9)

    def quote(self, text, size=15):
        fnt = font(F_REG, self.px(size))
        lines = self.wrap(text, fnt, self.cw - self.px(30))
        step = int(self.px(size) * 1.58)
        h = step * len(lines) + self.px(16)
        if self.space() < h + self.px(8):
            self._new_page()
        x0, y0 = PAD_L, self.y
        self.d.rectangle([x0, y0, x0 + self.px(4), y0 + h],
                         fill=(224, 168, 92))
        yy = y0 + self.px(8)
        for ln in lines:
            self.d.text((x0 + self.px(20), yy), ln, font=fnt, fill=DIM)
            yy += step
        self.y = y0 + h + self.px(8)

    def table(self, headers, rows, widths, size=13.5, head_bg=BG):
        fnt_h = font(F_BOLD, self.px(size))
        fnt_b = font(F_REG, self.px(size))
        tot = sum(widths)
        cols = [int(self.cw * w / tot) for w in widths]
        cols[-1] = self.cw - sum(cols[:-1])
        pad = self.px(7)
        lh = int(self.px(size) * 1.5)

        def row_h(cells, fnt):
            hmax = 1
            for c, w in zip(cells, cols):
                n = len(self.wrap(str(c), fnt, w - pad * 2))
                hmax = max(hmax, n)
            return hmax * lh + pad * 2

        hh = row_h(headers, fnt_h)

        def draw_head():
            y0 = self.y
            self.d.rectangle([PAD_L, y0, PAD_L + self.cw, y0 + hh],
                             fill=head_bg, outline=RULE, width=1)
            x = PAD_L
            for c, w in zip(headers, cols):
                self.d.text((x + pad, y0 + pad), clean(c), font=fnt_h,
                            fill=INK)
                x += w
            self.y = y0 + hh

        if self.space() < hh + lh * 3:
            self._new_page()
        draw_head()

        for r in rows:
            rh = row_h(r, fnt_b)
            if self.space() < rh:
                self._new_page()
                draw_head()
            y0 = self.y
            x = PAD_L
            self.d.line([(PAD_L, y0), (PAD_L + self.cw, y0)], fill=RULE,
                        width=1)
            for c, w in zip(r, cols):
                yy = y0 + pad
                for ln in self.wrap(str(c), fnt_b, w - pad * 2):
                    self.d.text((x + pad, yy), ln, font=fnt_b, fill=INK)
                    yy += lh
                x += w
            self.y = y0 + rh
        self.d.line([(PAD_L, self.y), (PAD_L + self.cw, self.y)], fill=RULE,
                    width=1)
        self.gap(10)

    def figure(self, path, caption, max_h=None):
        if not os.path.exists(os.path.join(ROOT, path)):
            self.quote(f"[缺图] {path}")
            return
        im = Image.open(os.path.join(ROOT, path)).convert("RGB")
        avail_h = max_h or (self.ph - PAD_B - PAD_T - self.px(60))
        sc = min(self.cw / im.width, avail_h / im.height)
        w, h = max(1, int(im.width * sc)), max(1, int(im.height * sc))
        capf = font(F_REG, self.px(13))
        cap_lines = self.wrap(caption, capf, self.cw)
        cap_h = int(self.px(13) * 1.5) * len(cap_lines)
        block = h + cap_h + self.px(22)
        if self.space() < block:
            # 剩下 55% 以上就缩一点塞进去，不足才换页。
            # 否则标题会被孤零零留在上一页页底。
            room = self.space() - cap_h - self.px(14)
            if room >= block * 0.55:
                sc2 = min(self.cw / im.width, room / im.height)
                w, h = int(im.width * sc2), int(im.height * sc2)
                block = h + cap_h + self.px(18)
            else:
                self._new_page()
        im = im.resize((w, h), Image.LANCZOS)
        x = PAD_L + (self.cw - w) // 2
        self.img.paste(im, (x, self.y))
        self.d.rectangle([x - 1, self.y - 1, x + w, self.y + h],
                         outline=RULE, width=1)
        self.y += h + self.px(8)
        for ln in cap_lines:
            self.d.text((PAD_L, self.y), ln, font=capf, fill=DIM)
            self.y += int(self.px(13) * 1.5)
        self.gap(10)

    def figure_page(self, path, caption, title, toc=False):
        """图纸单独出一页横向 A4。

        竖版 A4 内容宽只有 1048px，原理图 1900px 宽只能缩到 55%，
        打印出来字看不清。横向页可用宽 1562px，能到 82%。
        """
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            self.quote(f"[缺图] {path}")
            return
        # 如果当前页还是空白（比如紧跟 h1），直接丢掉，别留一页白纸
        if self.y <= PAD_T and len(self.pages) > 1:
            self.pages.pop()
        if toc:
            # 目录要指向这张横向页，不是上一页
            self.toc.append((1, clean(title), len(self.pages) + 1))
        lw, lh = PH, PW
        page = Image.new("RGB", (lw, lh), WHITE)
        d = ImageDraw.Draw(page)
        ft = font(F_BOLD, self.px(24))
        d.text((PAD_L, self.px(48)), clean(title), font=ft, fill=INK)
        d.line([(PAD_L, self.px(48) + self.px(40)),
                (lw - PAD_R, self.px(48) + self.px(40))],
               fill=ACC, width=max(1, self.px(2)))

        top = self.px(108)
        capf = font(F_REG, self.px(13))
        cap_lines = self.wrap(caption, capf, lw - 2 * PAD_L)
        cap_h = int(self.px(13) * 1.5) * len(cap_lines)
        box_w = lw - 2 * PAD_L
        box_h = lh - top - self.px(76) - cap_h

        im = Image.open(full).convert("RGB")
        sc = min(box_w / im.width, box_h / im.height)
        w, h = max(1, int(im.width * sc)), max(1, int(im.height * sc))
        im = im.resize((w, h), Image.LANCZOS)
        x = PAD_L + (box_w - w) // 2
        page.paste(im, (x, top))
        d.rectangle([x - 1, top - 1, x + w, top + h], outline=RULE, width=1)

        yy = top + h + self.px(8)
        for ln in cap_lines:
            d.text((PAD_L, yy), ln, font=capf, fill=DIM)
            yy += int(self.px(13) * 1.5)
        self.pages.append(page)
        # 后续正文回到新的竖版页
        self._new_page()

    # ---------------- 系统框图
    def draw_blockdiagram(self):
        W, H = self.cw, 600
        if self.space() < H + self.px(40):
            self._new_page()
        cv = Image.new("RGB", (W, H), WHITE)
        d = ImageDraw.Draw(cv)
        f1 = font(F_BOLD, self.px(15))
        f2 = font(F_REG, self.px(12.5))

        def box(x, y, w, h, title, sub, fill, edge):
            d.rounded_rectangle([x, y, x + w, y + h], radius=8, fill=fill,
                                outline=edge, width=2)
            d.text((x + 10, y + 8), title, font=f1, fill=edge)
            yy = y + 8 + int(self.px(15) * 1.55)
            for ln in str(sub).split("\n"):
                d.text((x + 10, yy), ln, font=f2, fill=DIM)
                yy += int(self.px(12.5) * 1.45)

        def arrow(x1, y1, x2, y2, color=DIM):
            import math
            d.line([(x1, y1), (x2, y2)], fill=color, width=2)
            ang = math.atan2(y2 - y1, x2 - x1)
            for s in (+0.42, -0.42):
                d.line([(x2, y2),
                        (x2 - 9 * math.cos(ang - s),
                         y2 - 9 * math.sin(ang - s))], fill=color, width=2)

        BW, BH = 250, 92
        cx = W / 2
        col_x = cx - BW / 2
        box(col_x, 20, BW, BH, "USB-C 5V 输入",
            "J1 16P · CC1/CC2 各 5.1k\nC1 100nF + C2 1uF", (255, 246, 240),
            (176, 96, 40))
        box(col_x, 146, BW, BH, "ESD 保护 U5",
            "SRV05-4：VBUS / D+ / D-\n必须先于被保护器件", (255, 246, 240),
            (176, 96, 40))
        box(col_x, 272, BW, BH, "LDO U4 ME6211C33",
            "5V → 3.3V / 500mA\nC3 · C8 10uF 储能", (255, 246, 240),
            (176, 96, 40))
        box(col_x, 398, BW, BH, "主控 U1 ESP32-C3 / C6",
            "MINI-1-N4 · 天线朝板边\n原生 USB · Wi-Fi", (240, 246, 255),
            (30, 74, 148))
        arrow(cx, 112, cx, 146)
        arrow(cx, 238, cx, 272)
        arrow(cx, 364, cx, 398)

        # 右列：I2C 传感器
        SX = W - 300
        r_items = [("U2 SHT40 · 0x44", "温湿度 ±0.2C / ±1.8%RH", 86),
                   ("U3 SGP40 · 0x59", "VOC Index 0-500", 190),
                   ("OLED 0x3C（可选）", "0.96 寸 SSD1306 · J2", 294),
                   ("J3 扩展口", "燃气 / 真 CO2 扩展板", 398)]
        for t, s, yy in r_items:
            box(SX, yy, 300, 88,
                t, s, (240, 250, 244), (26, 108, 68))
        trunk_r = SX - 26
        arrow(cx + BW / 2, 444, trunk_r, 444)
        for t, s, yy in r_items:
            arrow(trunk_r, 444, trunk_r, yy + 44)
            arrow(trunk_r, yy + 44, SX - 2, yy + 44, (26, 108, 68))
        d.text((trunk_r - 118, 452), "I2C：SDA/GPIO4 · SCL/GPIO5",
               font=f2, fill=DIM)

        # 左列：外设
        LX = 20
        l_items = [("J4 水位电极（可选）", "两根不锈钢丝 → GPIO 上拉", 86),
                   ("SW1 / SW2", "翻页 · 长按 5s 清配网", 190),
                   ("D1 / D2", "状态蓝灯 · 电源绿灯", 294)]
        for t, s, yy in l_items:
            box(LX, yy, 280, 88, t, s, (250, 250, 236), (128, 108, 20))
        trunk_l = LX + 280 + 26
        arrow(cx - BW / 2, 444, trunk_l, 444)
        for t, s, yy in l_items:
            arrow(trunk_l, 444, trunk_l, yy + 44)
            arrow(trunk_l, yy + 44, LX + 282, yy + 44, (128, 108, 20))

        # 云
        box(LX, 452, 280, 88, "巴法云 MQTT → 米家",
            "bemfa.com:9501\n主题后缀决定米家品类", (255, 244, 246),
            (168, 40, 76))
        arrow(trunk_l, 508, LX + 282, 508, (168, 40, 76))

        d.text((LX + 280 + 40, 560),
               "Wi-Fi 2.4G → 米家 App / 小程序看曲线",
               font=f2, fill=DIM)

        self.img.paste(cv, (PAD_L, self.y))
        self.y += H + self.px(4)
        capf = font(F_REG, self.px(13))
        self.d.text((PAD_L, self.y), "图 0 · 系统框图：电源与信号走向",
                    font=capf, fill=DIM)
        self.y += int(self.px(13) * 1.7)

    # ---------------- 输出
    def build_front(self, cover_fn):
        body = self.pages[:]
        n_front = 2
        cover, toc_pages = None, []
        for _ in range(6):
            cover = Image.new("RGB", (PW, PH), WHITE)
            cover_fn(cover, ImageDraw.Draw(cover))

            f1 = font(F_BOLD, self.px(19))
            f2 = font(F_REG, self.px(15))
            step = int(self.px(15) * 1.85)
            rows = [(lvl, txt, pg + n_front) for lvl, txt, pg in self.toc]
            per = (PH - PAD_T - PAD_B - self.px(90)) // step
            chunks = [rows[i:i + per] for i in range(0, len(rows), per)] \
                or [[]]
            toc_pages = []
            for ci, chunk in enumerate(chunks):
                pg = Image.new("RGB", (PW, PH), WHITE)
                dd = ImageDraw.Draw(pg)
                if ci == 0:
                    dd.text((PAD_L, PAD_T), "目录",
                            font=font(F_BOLD, self.px(30)), fill=INK)
                    dd.line([(PAD_L, PAD_T + self.px(52)),
                             (PW - PAD_R, PAD_T + self.px(52))],
                            fill=ACC, width=max(1, self.px(2)))
                yy = PAD_T + self.px(80)
                for lvl, txt, p in chunk:
                    ff = f1 if lvl == 1 else f2
                    x = PAD_L + (0 if lvl == 1 else self.px(28))
                    dd.text((x, yy), txt, font=ff,
                            fill=INK if lvl == 1 else DIM)
                    num = str(p)
                    wnum = ff.getlength(num)
                    dd.text((PW - PAD_R - wnum, yy), num, font=ff,
                            fill=INK if lvl == 1 else DIM)
                    lx = x + ff.getlength(txt) + self.px(8)
                    rx = PW - PAD_R - wnum - self.px(8)
                    xx = lx
                    while xx < rx:
                        dd.ellipse([xx, yy + self.px(13), xx + 2,
                                    yy + self.px(15)], fill=RULE)
                        xx += self.px(9)
                    yy += step
                toc_pages.append(pg)
            nf = 1 + len(toc_pages)
            if nf == n_front:
                break
            n_front = nf
        self.pages = [cover] + toc_pages + body
        self._decorate(n_front)

    def _decorate(self, n_front):
        total = len(self.pages)
        fh = font(F_REG, self.px(11.5))
        for i, pg in enumerate(self.pages):
            if i == 0:
                continue
            w, h = pg.size
            dd = ImageDraw.Draw(pg)
            if i >= n_front and w < h:
                dd.line([(PAD_L, PAD_T - self.px(30)),
                         (w - PAD_R, PAD_T - self.px(30))], fill=RULE,
                        width=1)
                dd.text((PAD_L, PAD_T - self.px(26)), "EnvMon v2 · 硬件手册",
                        font=fh, fill=DIM)
                dd.text((PAD_L, h - PAD_B + self.px(46)), "hardware/out/ · bom/",
                        font=fh, fill=DIM)
                rev = "REV 2.1"
                dd.text((w - PAD_R - fh.getlength(rev),
                         h - PAD_B + self.px(46)), rev, font=fh, fill=DIM)
            s = f"{i + 1} / {total}"
            dd.text(((w - fh.getlength(s)) / 2, h - PAD_B + self.px(46)),
                    s, font=fh, fill=DIM)

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.pages[0].save(path, "PDF", save_all=True,
                           append_images=self.pages[1:],
                           resolution=float(self.dpi))
        return path, len(self.pages)


# ============================================================ 数据
def load():
    def rj(*p):
        with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
            return json.load(f)

    def rc(*p):
        with open(os.path.join(ROOT, *p), encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    return (rj("hardware", "out", "netlist.json"),
            rc("hardware", "out", "placement.csv"),
            rj("hardware", "out", "wiring.json"),
            rc("bom", "BOM_JLC_base.csv"),
            rj("bom", "costs.json"))


# ============================================================ 封面
def make_cover(doc):
    def cover(img, d):
        p = doc.px
        d.rectangle([0, 0, PW, p(300)], fill=(20, 58, 104))
        d.rectangle([0, p(300), PW, p(306)], fill=(224, 168, 92))
        d.text((PAD_L, p(96)), "EnvMon v2", font=font(F_BOLD, p(58)),
               fill=(255, 255, 255))
        d.text((PAD_L, p(170)), "环境监测器 · 硬件手册",
               font=font(F_BOLD, p(34)), fill=(214, 226, 240))
        d.text((PAD_L, p(226)),
               "原理图 · PCB 布局 · 网络表 · 装配 · 验收",
               font=font(F_REG, p(17)), fill=(168, 190, 214))

        y = p(392)
        d.text((PAD_L, y), "这一册包含什么", font=font(F_BOLD, p(22)),
               fill=INK)
        y += p(52)
        items = [
            ("第 1 章", "这块板解决什么问题：系统框图 + 九个版本怎么选"),
            ("第 2 章", "怎么读这套图纸：四张图各看什么、图例"),
            ("第 3–4 章", "原理图横向整页 + 分块精讲：每个电阻为什么是这个值"),
            ("第 5–6 章", "网络表（21 个网络）+ PCB 布局横向整页"),
            ("第 7–9 章", "热设计铁律、走线宽度计算、30 个位号坐标"),
            ("第 10–12 章", "接线图、BOM、逐项成本（实时抓价）"),
            ("第 13–14 章", "装配顺序、上电前必做、15 条验收清单"),
            ("附录 A–C", "固件引脚矩阵、打印说明、下单与免费券地址"),
        ]
        for tag, txt in items:
            d.text((PAD_L, y), tag, font=font(F_BOLD, p(15)), fill=ACC)
            d.text((PAD_L + p(160), y), txt, font=font(F_REG, p(15)),
                   fill=INK)
            y += p(40)

        y = p(760)
        d.line([(PAD_L, y), (PW - PAD_R, y)], fill=RULE, width=max(1, p(2)))
        y += p(34)
        spec = [
            ("主控", "ESP32-C3-MINI-1-N4（当前原生 PCB 专用；C6 焊盘号不同需改线）"),
            ("板框", "61.0 × 55.0 mm · 双面 1.6mm · 绿油 OSP · 四角 R2"),
            ("传感器", "SHT40 温湿度 · SGP40 VOC · 扩展板挂 STCC4 真 CO2 / "
                       "MiCS-5524 燃气"),
            ("接入", "巴法云 MQTT（004 品类温湿度同步米家 App，多参数进看板/HA）"),
            ("制造", "嘉立创免费打板（每月 2 张券）+ 经济型 SMT（5 片起）或自焊"),
            ("成本", "基础板 ¥61.08/套 SMT PCBA（含 ¥180 换料费），纯元件仅 ¥12.92/片"),
        ]
        for k, v in spec:
            d.text((PAD_L, y), k, font=font(F_BOLD, p(15)), fill=DIM)
            yy = y
            for ln in doc.wrap(v, font(F_REG, p(15)), CW_W - p(110)):
                d.text((PAD_L + p(110), yy), ln, font=font(F_REG, p(15)),
                       fill=INK)
                yy += int(p(15) * 1.5)
            y = yy + p(14)

        d.text((PAD_L, PH - p(150)), "github.com/WXFffff666/envmon",
               font=font(F_MONO, p(14)), fill=ACC)
        d.text((PAD_L, PH - p(120)),
               "所有图纸由脚本生成：hardware/make_schematic.py · "
               "make_pcb.py · make_wiring.py",
               font=font(F_REG, p(12.5)), fill=DIM)
        d.text((PAD_L, PH - p(96)),
               "本册由 docs/make_handbook.py 排版，改数据后重跑即可",
               font=font(F_REG, p(12.5)), fill=DIM)

    return cover


CW_W = PW - PAD_L - PAD_R


# ============================================================ main
def main():
    dpi = DPI
    if "--dpi" in sys.argv:
        i = sys.argv.index("--dpi")
        if i + 1 < len(sys.argv):
            dpi = int(sys.argv[i + 1])

    sys.path.insert(0, HERE)
    import handbook_chapters as ch

    missing = [p for p in ("hardware/out/schematic.png",
                           "hardware/out/pcb_layout.png",
                           "hardware/out/wiring.png")
               if not os.path.exists(os.path.join(ROOT, p))]
    if missing:
        print("缺图，先跑生成脚本：")
        for m in missing:
            print("  ", m)
        print("  python hardware/make_schematic.py")
        print("  python hardware/make_pcb.py")
        print("  python hardware/make_wiring.py")
        return 1

    doc = Doc(dpi)
    nl, pl, wr, bom, cost = load()
    ch.build(doc, nl, pl, wr, bom, cost)
    doc.build_front(make_cover(doc))

    out = os.path.join(HERE, "HANDBOOK.pdf")
    path, n = doc.save(out)
    size = os.path.getsize(path) / 1e6
    print(f"目录 {len(doc.toc)} 条 · 共 {n} 页")
    print(f"-> {os.path.relpath(path, ROOT)}  {size:.1f} MB  @{dpi}dpi")
    return 0


if __name__ == "__main__":
    sys.exit(main())
