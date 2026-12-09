# -*- coding: utf-8 -*-
"""
从实测截图里裁出「只含关键内容」的图，输出到仓库 docs/img/order/。

用**相对坐标**（0~1），因为这批截图来源不同：
  · MCP 截的图是 1728x1080
  · 自己用 .NET 截的是 2560x1600
绝对像素在两套图之间不通用，相对坐标不会错。
"""
import os
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit("需要 Pillow：pip install pillow")

SRC = r"D:\Works\envmon_shots"
DST = os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "docs", "img", "order"))
os.makedirs(DST, exist_ok=True)

# (源文件, (l,t,r,b 相对坐标), 输出名, 说明)
JOBS = [
    ("09_drc_result.png", (0.000, 0.598, 0.892, 0.872),
     "drc-4-errors.png", "DRC 报 4 条 GND 连接性错误"),
    ("12_after_alttab.png", (0.030, 0.238, 0.700, 0.672),
     "ratline-warning.png", "未连接网络(飞线)拦截 + 左侧飞线列表"),
    ("33_zero_after_repour.png", (0.000, 0.038, 0.640, 0.140),
     "order-entry-button.png", "EDA 起始页顶部「PCB/FPC下单」入口"),
    ("41_coupon_list.png", (0.078, 0.372, 0.878, 0.832),
     "coupon-osp.png", "OSP 专区 4 张券（1 已领 / 1 可领 / 2 需满20）"),
    ("57_coupon_picker.png", (0.196, 0.248, 0.804, 0.572),
     "coupon-picker.png", "可用券：1-6层板OSP EDA专用券"),
    ("58_coupon_applied.png", (0.332, 0.248, 0.668, 0.470),
     "coupon-needs-helper.png", "免费券必须在下单小助手/APP 使用"),
    ("66_check_result.png", (0.678, 0.122, 1.000, 0.995),
     "order-check.png", "订单检查：全部参数确认"),
]

MAXW = 1400


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    for src_name, rel, out_name, desc in JOBS:
        sp = os.path.join(SRC, src_name)
        if not os.path.exists(sp):
            print("MISS", src_name)
            continue
        im = Image.open(sp).convert("RGB")
        W, H = im.size
        box = (int(rel[0] * W), int(rel[1] * H),
               int(rel[2] * W), int(rel[3] * H))
        crop = im.crop(box)
        if crop.width > MAXW:
            crop = crop.resize(
                (MAXW, int(crop.height * MAXW / crop.width)), Image.LANCZOS)
        framed = Image.new("RGB", (crop.width + 4, crop.height + 4),
                           (208, 213, 221))
        framed.paste(crop, (2, 2))
        out = os.path.join(DST, out_name)
        framed.save(out, "PNG", optimize=True)
        print("  {:<26} {:>4}x{:<4} {:>5} KB   {}".format(
            out_name, framed.width, framed.height,
            os.path.getsize(out) // 1024, desc))

    print("\n输出目录:", DST)


if __name__ == "__main__":
    main()
