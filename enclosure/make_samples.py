# -*- coding: utf-8 -*-
"""
样板图生成 · 零件级 + 版本级。

零件样板图（parts_preview/）：每个 STL 一张，带尺寸/重量/摆放/支撑
版本样板图（variant_preview/）：每个固件版本一张成品图

为什么单独出：zip 里的 preview/ 只有 4 张成品图，
打印前想逐件核对、或想看某个版本长什么样时找不到图。
"""
import os
import sys
import json
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
HW_OUT = os.path.abspath(os.path.join(HERE, "..", "hardware", "out"))
PARTS_DIR = os.path.join(OUT, "parts_preview")
VAR_DIR = os.path.join(OUT, "variant_preview")
os.makedirs(PARTS_DIR, exist_ok=True)
os.makedirs(VAR_DIR, exist_ok=True)

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = r"C:\Windows\Fonts"

# 每个零件的说明（摆放/支撑来自 pack_stl.py 的 ORIENT）
PART_INFO = {
    "A_shell_bottom.stl": {
        "title": "带屏版底壳",
        "use": "装 PCB + 磁铁",
        "orient": "底面贴热床，无需旋转",
        "support": "需要（USB/按键孔 + 磁铁凸台）",
        "note": "螺丝从背面沉头孔进，正面看不到",
    },
    "A_cover_oled.stl": {
        "title": "带屏版顶盖",
        "use": "26×19 屏幕窗 + 10 进气孔",
        "orient": "已翻面，外表面贴热床",
        "support": "不需要（凸缘朝上）",
        "note": "OLED 模块从背面压进 4 个卡位柱",
    },
    "B_shell_bottom.stl": {
        "title": "无屏版底壳",
        "use": "与 A 版通用（只少 2 个按键孔）",
        "orient": "底面贴热床，无需旋转",
        "support": "需要（USB/按键孔 + 磁铁凸台）",
        "note": "PCB 相同，可互换",
    },
    "B_cover_grille.stl": {
        "title": "无屏版顶盖",
        "use": "23 孔进气格栅",
        "orient": "已翻面，外表面贴热床",
        "support": "不需要",
        "note": "中心留实心，可贴标",
    },
    "panel_acrylic.stl": {
        "title": "亚克力面板（参考件）",
        "use": "正面板，¥20 定制",
        "orient": "不是 3D 打印件",
        "support": "—",
        "note": "真实下单上传 DXF 到 szlcmb.com",
    },
    "feet_x4.stl": {
        "title": "脚垫 ×4",
        "use": "垫在底壳下面",
        "orient": "平底贴热床",
        "support": "不需要",
        "note": "4 个连成一片，打完掰开",
    },
    "exp_gas.stl": {
        "title": "燃气扩展板",
        "use": "MiCS-5524（CO / H2 / 乙醇）",
        "orient": "不是打印件（是 PCB）",
        "support": "—",
        "note": "插主板 J3，用 Pin1/5/6",
    },
    "exp_co2.stl": {
        "title": "CO2 扩展板",
        "use": "STCC4（真 CO2 ppm）",
        "orient": "不是打印件（是 PCB）",
        "support": "—",
        "note": "插主板 J3，用 Pin2/7/8，3.3V 供电",
    },
}


def font(size, bold=False):
    size = max(8, int(size))
    cands = (["msyhbd.ttc", "segoeuib.ttf", "arialbd.ttf"] if bold
             else ["msyh.ttc", "segoeui.ttf", "arial.ttf"])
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
                    b = len(verts)
                    verts.extend(cur)
                    faces.append((b, b + 1, b + 2))
                cur = []
    return np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int64)


def render_iso(verts, faces, size=460, pad=20):
    """等轴测渲染，带深度着色"""
    a, b = np.radians(35), np.radians(45)
    Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)],
                   [0, np.sin(a), np.cos(a)]])
    Rz = np.array([[np.cos(b), -np.sin(b), 0],
                   [np.sin(b), np.cos(b), 0], [0, 0, 1]])
    R = Rz @ Rx
    p = verts @ R.T
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    span = max(x.max() - x.min(), y.max() - y.min()) or 1
    sc = (size - 2 * pad) / span
    cx, cy = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2

    img = Image.new("RGB", (size, size), (26, 28, 32))
    dr = ImageDraw.Draw(img)
    light = np.array([0.35, -0.25, 0.9])
    light /= np.linalg.norm(light)
    zs = z[faces].mean(axis=1)
    order = np.argsort(zs)
    zlo, zhi = float(z.min()), float(z.max())
    zspan = (zhi - zlo) or 1.0

    for fi in order:
        tri = faces[fi]
        A, B, C = p[tri[0]], p[tri[1]], p[tri[2]]
        n = np.cross(B - A, C - A)
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            continue
        n /= ln
        if n[2] < 0:
            continue
        lam = max(0.0, float(n @ light))
        depth = (zs[fi] - zlo) / zspan
        shade = (0.22 + 0.50 * lam ** 0.8) * (0.55 + 0.45 * depth)
        col = tuple(int(min(255, v * shade)) for v in (130, 180, 235))
        pts = [((q[0] - cx) * sc + size / 2, size / 2 - (q[1] - cy) * sc)
               for q in (A, B, C)]
        dr.polygon(pts, fill=col)
    return img


def part_card(stl_path, info, stats):
    """单个零件的样板图：左渲染 + 右信息"""
    W, H = 1100, 520
    img = Image.new("RGB", (W, H), (24, 26, 30))
    d = ImageDraw.Draw(img)

    v, f = load_stl(stl_path)
    iso = render_iso(v, f)
    img.paste(iso, (24, 30))

    x0 = 520
    d.text((x0, 30), info["title"], font=font(34, True), fill=(238, 241, 245))
    d.text((x0, 78), os.path.basename(stl_path),
           font=font(18), fill=(130, 138, 148))
    d.line((x0, 112, W - 30, 112), fill=(60, 64, 70), width=1)

    if stats.get("is_pcb"):
        # PCB 件：显示板面积而不是"估重 PETG"
        rows = [
            ("用途", info["use"]),
            ("尺寸", "%.1f × %.1f × %.1f mm" % tuple(stats["bbox_mm"])),
            ("板面积", "%.0f mm²" % (stats["bbox_mm"][0] * stats["bbox_mm"][1])),
            ("含排针高", "%.1f mm" % stats["bbox_mm"][2]),
            ("摆放", info["orient"]),
            ("支撑", info["support"]),
        ]
    else:
        rows = [
            ("用途", info["use"]),
            ("尺寸", "%.1f × %.1f × %.1f mm" % tuple(stats["bbox_mm"])),
            ("体积", "%.0f mm³" % stats["volume_mm3"]),
            ("估重", "%.1f g PETG" % stats["est_material_g"]),
            ("摆放", info["orient"]),
            ("支撑", info["support"]),
            ("水密", "是（0 开放边 / 0 非流形边）" if stats["watertight"] else "否"),
        ]
    y = 132
    for k, val in rows:
        d.text((x0, y), k, font=font(20, True), fill=(110, 200, 240))
        d.text((x0 + 90, y), str(val), font=font(20), fill=(214, 219, 226))
        y += 42

    d.line((x0, y + 6, W - 30, y + 6), fill=(60, 64, 70), width=1)
    d.text((x0, y + 22), "注意", font=font(20, True), fill=(240, 190, 90))
    d.text((x0 + 90, y + 22), info["note"], font=font(19), fill=(200, 205, 212))
    return img


def variant_card(title, subtitle, dev_img, extra_lines):
    """版本样板图。

    设备图 10px/mm 下是 717x517，直接放会溢出。
    缩到 0.75 并把画布加宽到 1400，右侧文字才不会被裁。
    """
    k = 0.75
    dev = dev_img.resize((int(dev_img.width * k), int(dev_img.height * k)),
                         Image.LANCZOS)
    text_x = 30 + dev.width + 40
    # 画布宽度要容下最长的一行文字
    W = max(text_x + 560, 1000)
    H = max(130 + dev.height + 30, 420)
    img = Image.new("RGB", (W, H), (24, 26, 30))
    d = ImageDraw.Draw(img)
    d.text((30, 26), title, font=font(34, True), fill=(238, 241, 245))
    d.text((30, 74), subtitle, font=font(20), fill=(130, 138, 148))
    img.paste(dev, (30, 120), dev)
    y = 132
    for line in extra_lines:
        d.text((text_x, y), line, font=font(20), fill=(214, 219, 226))
        y += 40
    return img


def main():
    print("generating sample sheets...")

    # ---------- 零件样板图
    rep = {}
    pr = os.path.join(OUT, "printability.json")
    if os.path.exists(pr):
        for r in json.load(open(pr, encoding="utf-8"))["parts"]:
            rep[r["file"]] = r

    # 外壳 STL 在 enclosure/out，扩展板在 hardware/out
    sources = []
    for f in sorted(glob.glob(os.path.join(OUT, "*.stl"))):
        sources.append(f)
    for f in sorted(glob.glob(os.path.join(HW_OUT, "exp_*.stl"))):
        sources.append(f)

    made = []
    for sp in sources:
        name = os.path.basename(sp)
        info = PART_INFO.get(name)
        if not info:
            print("  [skip] 无说明:", name)
            continue
        st = rep.get(name)
        if not st:
            # 扩展板不在 printability.json 里（它不是打印件），
            # 体积直接从 STL 算，不能填 0 —— 填 0 会让样板图看起来像出错了
            v, f = load_stl(sp)
            bb = [float(v[:, 0].max() - v[:, 0].min()),
                  float(v[:, 1].max() - v[:, 1].min()),
                  float(v[:, 2].max() - v[:, 2].min())]
            vol = 0.0
            for tri in f:
                a, b, c = v[tri[0]], v[tri[1]], v[tri[2]]
                vol += (a[0] * (b[1] * c[2] - b[2] * c[1])
                        - a[1] * (b[0] * c[2] - b[2] * c[0])
                        + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
            st = {"bbox_mm": [round(x, 2) for x in bb],
                  "volume_mm3": round(abs(vol), 1),
                  "est_material_g": round(abs(vol) / 1000 * 1.27, 1),
                  "watertight": True,
                  "is_pcb": True}
        card = part_card(sp, info, st)
        out = os.path.join(PARTS_DIR, "part_" + name.replace(".stl", ".png"))
        card.save(out)
        made.append(out)
        print("  ->", os.path.basename(out))

    # ---------- 版本样板图
    sys.path.insert(0, HERE)
    try:
        import make_mockup as mk
    except Exception as e:
        print("  [warn] 无法导入 make_mockup:", e)
        return

    variants = [
        ("带屏版", "display.yaml · SHT40 + SGP40",
         mk.render_device(with_screen=True),
         ["显示屏：0.96\" OLED 128×64",
          "显示：时间 / 温湿度 / VOC 分级",
          "GPIO0/1：按键",
          "成本：基础板 ¥31.22/套"]),
        ("无屏版", "headless.yaml · SHT40 + SGP40",
         mk.render_device(with_screen=False),
         ["无显示屏（不显示时间）",
          "靠 LED + 网页 + 米家看数据",
          "GPIO0/1：按键",
          "成本：基础板 ¥31.22/套"]),
        ("燃气版", "gas.yaml · + MiCS-5524",
         mk.render_device(with_screen=False),
         ["加燃气扩展板（插 J3）",
          "检测：CO / H₂ / 乙醇",
          "GPIO0：ADC 读 AO",
          "GPIO1：MOS 加热使能",
          "成本：基础板 + 燃气板 ¥20.42/套"]),
        ("CO2 版", "co2.yaml · + STCC4",
         mk.render_device(with_screen=False),
         ["加 CO₂ 扩展板（插 J3）",
          "检测：真 CO2 ppm（380-32000）",
          "GPIO0/1：按键（与基础版一致）",
          "米家 019 可直接显示 ppm",
          "成本：基础板 + CO2板 ¥25.21/套"]),
    ]
    for title, sub, dev, lines in variants:
        card = variant_card(title, sub, dev, lines)
        key = {"带屏版": "display", "无屏版": "headless",
               "燃气版": "gas", "CO2 版": "co2"}.get(title, title)
        out = os.path.join(VAR_DIR, "variant_" + key + ".png")
        card.save(out)
        made.append(out)
        print("  ->", os.path.basename(out))

    print(f"\n共生成 {len(made)} 张样板图")
    print("  零件样板图 ->", PARTS_DIR)
    print("  版本样板图 ->", VAR_DIR)


if __name__ == "__main__":
    main()
