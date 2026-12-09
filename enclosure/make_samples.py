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
DEPS = os.path.abspath(os.path.join(HERE, "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)
OUT = os.path.join(HERE, "out")
HW_OUT = os.path.abspath(os.path.join(HERE, "..", "hardware", "out"))
PARTS_DIR = os.path.join(OUT, "parts_preview")
VAR_DIR = os.path.join(OUT, "variant_preview")
os.makedirs(PARTS_DIR, exist_ok=True)
os.makedirs(VAR_DIR, exist_ok=True)

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = r"C:\Windows\Fonts"

# 全部 12 个 3D 模型的分类与说明（10 个外壳/配件 STL + 2 个扩展子板 3D 装配参考 STL，0 漏件）
PART_INFO = {
    "A_shell_bottom.stl": {
        "cat": "① 主机外壳 · 带屏版 (A)",
        "title": "带屏版底壳",
        "use": "装 61×55 主板 + 背面 4 颗磁铁",
        "orient": "底面贴热床，无需旋转",
        "support": "局部支撑（USB 沉台孔 + 背面磁铁槽）",
        "note": "4 颗 M2×5 从壳内锁入螺柱，正反面均无外露螺丝孔",
    },
    "A_cover_oled.stl": {
        "cat": "① 主机外壳 · 带屏版 (A)",
        "title": "带屏版顶盖（四边卡扣）",
        "use": "上半部 26×19 屏幕窗 + 10 进气孔 + 2 按键导筒",
        "orient": "已翻面导出，光滑外表面贴热床",
        "support": "不需要（凸缘与按键导筒朝上生长）",
        "note": "OLED 免剪脚直插主板 J2，顶盖四边卡扣压入锁紧",
    },
    "B_shell_bottom.stl": {
        "cat": "② 主机外壳 · 无屏版 (B)",
        "title": "无屏版底壳",
        "use": "与 A 版底壳完全通用（61×55 主板）",
        "orient": "底面贴热床，无需旋转",
        "support": "局部支撑（USB 沉台孔 + 背面磁铁槽）",
        "note": "带 USB-C 粗线头护套外沉台，插头直插到底",
    },
    "B_cover_grille.stl": {
        "cat": "② 主机外壳 · 无屏版 (B)",
        "title": "无屏版顶盖（四边卡扣）",
        "use": "23 孔蜂窝进气格栅 + 2 按键导筒",
        "orient": "已翻面导出，光滑外表面贴热床",
        "support": "不需要",
        "note": "适用无屏/燃气/CO2/水位版，竖挂墙面稳固不掉",
    },
    "panel_acrylic.stl": {
        "cat": "③ 通用配件 · 面板与脚垫",
        "title": "亚克力面板（定制参考件）",
        "use": "正面装饰面板，立创面板 ¥20 起定制",
        "orient": "非 3D 打印件（面板厂激光切割）",
        "support": "—",
        "note": "窗口已对齐上半部 OLED，下单上传至 szlcmb.com",
    },
    "feet_x4.stl": {
        "cat": "③ 通用配件 · 面板与脚垫",
        "title": "连体防滑脚垫 ×4",
        "use": "桌面平放时贴于底壳四角",
        "orient": "平底贴热床，无需旋转",
        "support": "不需要",
        "note": "井字细筋连成单件（0 孤岛），到货手掰即分 4 颗",
    },
    "thermo_d_shell.stl": {
        "cat": "④ 独立温湿度计 · 紧凑外壳",
        "title": "温湿度计带屏底壳",
        "use": "装 50×32 紧凑温湿度计板 + 磁铁",
        "orient": "底面贴热床，无需旋转",
        "support": "局部支撑（USB 孔 + 磁铁槽）",
        "note": "独立小板方案（需单独绘制 50×32 PCB）",
    },
    "thermo_d_cover.stl": {
        "cat": "④ 独立温湿度计 · 紧凑外壳",
        "title": "温湿度计带屏顶盖",
        "use": "居中 26×19 屏幕窗 + 右侧 4 进气孔 + 配网孔",
        "orient": "已翻面导出，外表面贴热床",
        "support": "不需要",
        "note": "四边卡扣结构 + 右下角配网针孔，0 非流形边水密网格",
    },
    "thermo_h_shell.stl": {
        "cat": "④ 独立温湿度计 · 紧凑外壳",
        "title": "温湿度计无屏迷你底壳",
        "use": "装 30×26 迷你温湿度计板 + 双磁铁",
        "orient": "底面贴热床，无需旋转",
        "support": "局部支撑（USB 孔 + 磁铁槽）",
        "note": "最小体积方案（需单独绘制 30×26 PCB）",
    },
    "thermo_h_cover.stl": {
        "cat": "④ 独立温湿度计 · 紧凑外壳",
        "title": "温湿度计无屏迷你顶盖",
        "use": "多孔进气格栅 + 四边卡扣 + 配网孔",
        "orient": "已翻面导出，外表面贴热床",
        "support": "不需要",
        "note": "格栅严格收束于卡扣内壁净区，无切边瑕疵",
    },
    "exp_gas.stl": {
        "cat": "⑤ 扩展子板 · 3D 装配参考",
        "title": "燃气扩展板 3D 模型",
        "use": "MiCS-5524 + 82Ω 加热限流（CO/H2/乙醇）",
        "orient": "非 3D 打印件（底装排针朝下、传感器朝上）",
        "support": "—",
        "note": "底面右下 J1 排针插主板 J3 排母，向左上空腔延伸不挡按键",
    },
    "exp_co2.stl": {
        "cat": "⑤ 扩展子板 · 3D 装配参考",
        "title": "真 CO2 扩展板 3D 模型",
        "use": "STCC4（真 CO2 ppm 直读）",
        "orient": "非 3D 打印件（底装排针朝下、传感器朝上）",
        "support": "—",
        "note": "底面右下 J1 排针插主板 J3 排母，与按键导筒留 4mm 安全距",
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
    v, f = load_stl(stl_path)
    iso = render_iso(v, f)

    x0 = 510
    W, H = 1140, 548
    img = Image.new("RGB", (W, H), (24, 26, 30))
    d = ImageDraw.Draw(img)
    img.paste(iso, (24, 44))

    cat = info.get("cat", "")
    if cat:
        d.text((x0, 20), cat, font=font(15, True), fill=(110, 200, 240))
    d.text((x0, 44), info["title"], font=font(32, True), fill=(238, 241, 245))
    d.text((x0, 88), os.path.basename(stl_path),
           font=font(17), fill=(130, 138, 148))
    d.line((x0, 118, W - 30, 118), fill=(60, 64, 70), width=1)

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

    # ---------- 版本样板图（动态读取 bom/costs.json 真实价格，杜绝手抄旧价与 CO□ 方块字）
    sys.path.insert(0, HERE)
    try:
        import make_mockup as mk
    except Exception as e:
        print("  [warn] 无法导入 make_mockup:", e)
        return

    costs_p = os.path.abspath(os.path.join(HERE, "..", "bom", "costs.json"))
    boards = json.load(open(costs_p, encoding="utf-8"))["boards"]
    b_u, b_p = boards["base"]["per_unit"], boards["base"]["per_board"]
    g_u, g_p = boards["gas"]["per_unit"], boards["gas"]["per_board"]
    c_u, c_p = boards["co2"]["per_unit"], boards["co2"]["per_board"]
    t_u, t_p = boards["thermo"]["per_unit"], boards["thermo"]["per_board"]

    variants = [
        ("display", "带屏主力版", "display.yaml / envmon_display.yaml · SHT40 + SGP40 + OLED",
         mk.render_device(with_screen=True),
         ["显示屏：0.96\" SSD1306 OLED（直插板顶 J2，免剪脚）",
          "显示：SNTP 时间日期 / 温湿度 / VOC 分级",
          "按键：SW1 翻页(GPIO0) · SW2 长按5s清配网(GPIO1)",
          "米家：envmon004 同步温湿度，envvoc 看 VOC 曲线",
          f"PCBA：SMT ¥{b_u:.2f}/套（自焊纯元件 ¥{b_p:.2f}/片）"]),
        ("headless", "无屏主力版", "headless.yaml / envmon_headless.yaml · SHT40 + SGP40",
         mk.render_device(with_screen=False),
         ["无显示屏（与带屏版共用同一块 61×55 PCB，免焊 J2）",
          "交互：状态蓝灯 + 本地网页 + 米家 App / 小爱语音",
          "按键：SW2 长按 5s 清 WiFi 重新配网(GPIO1)",
          "外壳：B 版 23 孔蜂窝格栅四边卡扣顶盖",
          f"PCBA：SMT ¥{b_u:.2f}/套（自焊纯元件 ¥{b_p:.2f}/片）"]),
        ("gas", "厨房燃气版", "gas.yaml / envmon_gas.yaml · 主板 + MiCS-5524 扩展板",
         mk.render_device(with_screen=False),
         ["扩展：燃气子板插 J3（用 Pin1/5/6，堵 Pin7 防反插）",
          "检测：CO / H2 / 乙醇 / 甲烷相对浓度趋势",
          "引脚：GPIO0 读传感器 AO · GPIO1 控 MOS 加热",
          "配网复位：Web 网页或 Home Assistant 软按钮复位",
          f"PCBA：主板 + 燃气子板 ¥{g_u:.2f}/套（子板元件 ¥{g_p:.2f}）"]),
        ("co2", "卧室真 CO2 版", "co2.yaml / envmon_co2.yaml · 主板 + STCC4 扩展板",
         mk.render_device(with_screen=False),
         ["扩展：CO2 子板插 J3（用 Pin2/7/8，堵 Pin1/5/6 防反插）",
          "检测：STCC4 真 CO2 ppm（380-32000 ppm 直读）",
          "按键：GPIO0/1 物理按键功能与基础版完全一致",
          "云端：温湿度进米家 004，CO2 ppm 进巴法曲线/HA/看板",
          f"PCBA：主板 + CO2子板 ¥{c_u:.2f}/套（子板元件 ¥{c_p:.2f}）"]),
        ("water", "水槽漏水检测版", "water.yaml / envmon_water.yaml · 主板 J4 接不锈钢电极",
         mk.render_device(with_screen=False),
         ["扩展：无需额外打扩展板，J4 引出两根不锈钢探针",
          "检测：GPIO0 内部上拉检测水浸导通 + 温湿度 + VOC",
          "按键：SW2(GPIO1) 长按 5s 清配网正常可用",
          "告警：envleak016 推送巴法云 / HA / 本地看板告警",
          f"PCBA：仅主板 SMT ¥{b_u:.2f}/套 + ¥3 电极线"]),
        ("thermo", "独立迷你温湿度计", "thermo_display / thermo_headless.yaml · 仅 SHT40",
         mk.render_thermo_device(),
         ["定位：去掉 SGP40 与扩展口的超紧凑独立小板方案",
          "尺寸：带屏 50×32mm（壳 54.7×36.7）/ 无屏 30×26mm",
          "功能：SHT40 高精温湿度 + SNTP 时钟 + 米家 004",
          "提示：仓库含完整 DXF/STL/BOM/固件（PCB 需单独布线）",
          f"PCBA：SMT ¥{t_u:.2f}/套（自焊纯元件仅 ¥{t_p:.2f}/片）"]),
    ]
    for key, title, sub, dev, lines in variants:
        card = variant_card(title, sub, dev, lines)
        out = os.path.join(VAR_DIR, "variant_" + key + ".png")
        card.save(out)
        made.append(out)
        print("  ->", os.path.basename(out))

    print(f"\n共生成 {len(made)} 张样板图")
    print("  零件样板图 ->", PARTS_DIR)
    print("  版本样板图 ->", VAR_DIR)


if __name__ == "__main__":
    main()
