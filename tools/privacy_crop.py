# -*- coding: utf-8 -*-
"""
重做 mark-editor.png：只保留「实物图 + 仿真图」两块，去掉标签栏、左侧面板残留，
并对中间那张表格（钻孔图表）做马赛克，确保不泄露任何 BOM 细节。
"""
import os
import sys

try:
    from PIL import Image, ImageFilter, ImageDraw
except ImportError:
    sys.exit("需要 Pillow")

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OUT = os.path.join(ROOT, "docs", "img", "order")
SRC = r"D:\Works\envmon_shots\102_editor.png"


def crop_rel(im, l, t, r, b):
    W, H = im.size
    return im.crop((int(l * W), int(t * H), int(r * W), int(b * H)))


def frame(im, pad=2, color=(208, 213, 221)):
    out = Image.new("RGB", (im.width + pad * 2, im.height + pad * 2), color)
    out.paste(im, (pad, pad))
    return out


im = Image.open(SRC).convert("RGB")
W, H = im.size
d = ImageDraw.Draw(im)

# ① 中间那张表格（钻孔图表 GDD 被渲染出来的样子）→ 整块打码
#    位置：实物图区域内，约 x 0.395~0.61, y 0.30~0.365
tx0, ty0 = int(0.390 * W), int(0.298 * H)
tx1, ty1 = int(0.615 * W), int(0.368 * H)
region = im.crop((tx0, ty0, tx1, ty1))
# 缩小 12 倍再放大 = 马赛克，细文字完全不可读
small = region.resize((max(1, region.width // 12), max(1, region.height // 12)),
                      Image.BILINEAR)
region = small.resize(region.size, Image.NEAREST)
im.paste(region, (tx0, ty0))

# ② 只裁「实物图 + 仿真图」两块，去掉顶部标签栏与左侧面板残留
c = crop_rel(im, 0.283, 0.090, 0.996, 0.845)
if c.width > 1400:
    c = c.resize((1400, int(c.height * 1400 / c.width)), Image.LANCZOS)

p = os.path.join(OUT, "mark-editor.png")
frame(c).save(p, "PNG", optimize=True)
print("  mark-editor.png  {}x{}  {} KB".format(
    c.width, c.height, os.path.getsize(p) // 1024))
print("  （中间表格已马赛克；标签栏与左侧面板已裁掉）")
