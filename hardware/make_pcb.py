# -*- coding: utf-8 -*-
"""
PCB 布局图生成器 · 输出 SVG + PNG + 坐标表。

为什么需要：原理图说明"怎么连"，但画板还需要知道"元件放哪、朝哪"。
仓库里只有板框 DXF，没有布局图，用户照着画板会不知道元件坐标。

输出：
  hardware/out/pcb_layout.svg     PCB 布局图（矢量）
  hardware/out/pcb_layout.png     位图
  hardware/out/placement.json     坐标表（可直接在 EDA 里核对）
  hardware/out/placement.csv      坐标表（嘉立创 SMT 格式）

坐标原点在板左下角，X 向右，Y 向上，单位 mm。
"""
import os
import sys
import json
import csv

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

# 导入 SVG 双后端绘图类
sys.path.insert(0, HERE)
from make_schematic import SVG, COL, esc  # noqa: E402

# ---------------------------------------------------------------- 板框
PCB_W, PCB_H = 61.0, 55.0
R_CORNER = 2.0
HOLES = [(2.5, 2.5), (58.5, 2.5), (2.5, 52.5), (58.5, 52.5)]
HOLE_R = 1.6

# 天线 Keep-Out（实测 U1 封装在 rot=90° 时 PCB 天线朝 -X 左板边）
KEEPOUT = (0.0, 10.0, 5.8, 25.0)

# ---------------------------------------------------------------- 元件布局
# (位号, 型号, x, y, 旋转, 封装尺寸w×h, 层, 说明)
# 坐标是元件真实包围盒中心点（单位 mm，原点在板左下角）
# OLED 模块占位（不贴片，插在顶沿 J2 1x4P 排母上，占板上半部）
OLED_MOD = (30.5, 39.0, 27.3, 27.3)   # 中心x, 中心y, 宽, 高

PLACEMENT = [
    # ---- OLED 模块（插接件，插在 J2 排母上方 8.5mm 处，占板上半部）
    ("OLED", "0.96\" SSD1306 模块", 30.5, 39.0, 0, (27.3, 27.3), "top",
     "插在 J2 1x4P 排母上，占板上半部 27.3×27.3mm"),
    # ---- 主控（实测封装 rot=0° 天线朝 +Y；rot=90° 逆时针旋转后天线朝 -X 左板边！）
    #      注意 make_pcb 按 rot==90 自动交换 (pw, ph)，因此这里填 rot=0 时的 (14.33, 16.85)，交换后为 16.85×14.33
    ("U1", "ESP32-C3-MINI-1-N4", 9.2, 17.5, 90, (14.33, 16.85), "top",
     "rot=90° 天线朝 -X 左板边，左侧 0..5.8mm 双面禁铜净空"),
    # ---- 传感器：右侧，离 U1 >45mm（正对外壳右侧进气孔）
    ("U2", "SHT40-AD1B-R2", 54.0, 32.0, 0, (2.06, 1.80), "top",
     "离 U1 中心 47mm，测环境温湿度不受主控发热影响"),
    ("U3", "SGP40-D-R4", 54.0, 27.0, 0, (3.28, 2.74), "top",
     "离 U1 中心 46mm，右侧局部配有就近去耦电容"),
    # ---- 电源：左下角（J1 位置锁死，正对底壳 -Y 壁 USB-C 开孔）
    ("J1", "KH-TYPE-C-16P", 9.6, 4.5, 0, (9.65, 8.27), "top",
     "板左下角贴边，插口朝 -Y 正对底壳 USB 开孔"),
    ("U5", "SRV05-4.TCT", 19.5, 5.0, 0, (3.80, 3.58), "top",
     "紧邻 USB 入口，ESD 先于后级器件泄放"),
    ("U4", "ME6211C33M5G-N", 26.0, 4.8, 0, (3.55, 3.70), "top",
     "3.3V LDO，输入输出电容就近布置"),
    # ---- 接口
    ("J2", "2.54-1*4PFemale", 30.5, 51.0, 0, (10.83, 2.79), "top",
     "1x4P OLED 排母（左起 1=GND 2=3V3 3=SCL 4=SDA），位于 OLED 模块上沿直插即用"),
    ("J3", "2.54-2*4", 43.0, 12.0, 0, (10.92, 5.33), "top",
     "2x4P 扩展排母，燃气/CO2 子板插此接口"),
    ("J4", "PZ254V-11-02P", 54.0, 42.0, 0, (2.74, 5.28), "top",
     "1x2P 水位电极针座（GND + GPIO0）"),
    # ---- 按键：右侧一列（与立创 EDA 实际封装中心 Mid X/Y 对齐，保证焊盘距板边 1.0mm 安全间距且外壳顶按导孔零偏差）
    ("SW1", "TS-1187B-C", 56.0, 8.22, 0, (8.00, 5.63), "top", "翻页键（GPIO0）"),
    ("SW2", "TS-1187B-C", 56.0, 16.22, 0, (8.00, 5.63), "top", "配网键（GPIO1，长按5s）"),
    # ---- 状态与电源指示灯
    ("D1", "KT-0603B", 48.5, 23.0, 0, (3.03, 1.65), "top", "状态蓝灯"),
    ("D2", "KT-0603G", 48.5, 19.8, 0, (3.03, 1.65), "top", "电源绿灯"),
    # ---- 电阻与就近去耦电容（全部按 EDA 实测封装含焊盘尺寸留足 ≥1.5mm 走线走廊）
    ("R1", "22R", 21.0, 12.2, 0, (2.92, 1.47), "top", "USB D- 串阻"),
    ("R2", "22R", 21.0, 15.2, 0, (2.92, 1.47), "top", "USB D+ 串阻"),
    ("R3", "4.7k", 49.5, 35.5, 0, (2.92, 1.47), "top", "I2C SDA 上拉"),
    ("R4", "4.7k", 49.5, 38.5, 0, (2.92, 1.47), "top", "I2C SCL 上拉"),
    ("R5", "1k", 43.5, 23.0, 0, (2.92, 1.47), "top", "D1 限流"),
    ("R6", "1k", 43.5, 19.8, 0, (2.92, 1.47), "top", "D2 限流"),
    ("R7", "5.1k", 19.5, 8.8, 0, (2.92, 1.47), "top", "CC1 下拉"),
    ("R8", "5.1k", 24.5, 8.8, 0, (2.92, 1.47), "top", "CC2 下拉"),
    ("R9", "10k", 26.5, 18.5, 0, (2.92, 1.47), "top", "EN 上拉"),
    ("C1", "100nF", 31.2, 3.8, 0, (3.03, 1.67), "top", "VBUS 高频去耦"),
    ("C2", "1uF", 31.2, 6.8, 0, (3.03, 1.67), "top", "LDO 输入去耦"),
    ("C3", "10uF", 36.0, 3.8, 0, (3.03, 1.67), "top", "LDO 输出 3V3 储能"),
    ("C4", "100nF", 26.5, 21.5, 0, (3.03, 1.67), "top", "EN 复位延时"),
    ("C5", "100nF", 49.5, 32.0, 0, (3.03, 1.67), "top", "U2 SHT40 就近去耦"),
    ("C6", "1uF", 49.5, 27.0, 0, (3.03, 1.67), "top", "U3 SGP40 就近去耦"),
    ("C7", "100nF", 21.5, 21.5, 0, (3.03, 1.67), "top", "U1 3V3 就近高频去耦"),
    ("C8", "10uF", 21.5, 18.5, 0, (3.03, 1.67), "top", "U1 3V3 就近储能去耦"),
]

# 走线（简化的主要电源/信号线，x1,y1,x2,y2,线宽mm,网络名）
TRACES = [
    # VBUS 0.6mm：J1 → U5 → U4
    (9.0, 8.3, 9.0, 10.0, 0.6, "VBUS"),
    (9.0, 10.0, 19.0, 10.0, 0.6, "VBUS"),
    (19.0, 10.0, 19.0, 7.0, 0.6, "VBUS"),
    (19.0, 10.0, 26.0, 10.0, 0.6, "VBUS"),
    (26.0, 10.0, 26.0, 7.0, 0.6, "VBUS"),
    # 3V3 0.5mm：U4 → U1 和传感器
    (26.0, 5.0, 26.0, 3.5, 0.5, "3V3"),
    (26.0, 3.5, 32.0, 3.5, 0.5, "3V3"),
    (32.0, 3.5, 32.0, 8.0, 0.5, "3V3"),
    (32.0, 3.5, 22.0, 3.5, 0.5, "3V3"),
    (22.0, 3.5, 22.0, 10.0, 0.5, "3V3"),
    # I2C 0.2mm：U1 → J2 → 传感器
    (20.0, 16.0, 30.5, 16.0, 0.2, "I2C_SDA"),
    (30.5, 16.0, 30.5, 24.0, 0.2, "I2C_SDA"),
    (30.5, 24.0, 46.0, 24.0, 0.2, "I2C_SDA"),
    (46.0, 24.0, 46.0, 30.0, 0.2, "I2C_SDA"),
    (46.0, 30.0, 54.0, 30.0, 0.2, "I2C_SDA"),
    (54.0, 30.0, 54.0, 32.0, 0.2, "I2C_SDA"),
    (20.0, 18.0, 33.0, 18.0, 0.2, "I2C_SCL"),
    (33.0, 18.0, 33.0, 24.0, 0.2, "I2C_SCL"),
    (33.0, 24.0, 48.0, 24.0, 0.2, "I2C_SCL"),
    (48.0, 24.0, 48.0, 32.0, 0.2, "I2C_SCL"),
    (48.0, 32.0, 54.0, 32.0, 0.2, "I2C_SCL"),
    (54.0, 32.0, 54.0, 27.0, 0.2, "I2C_SCL"),
    # USB 差分 0.2mm：J1 → R1/R2 → U1
    (9.0, 6.5, 16.0, 6.5, 0.2, "USB_DM"),
    (16.0, 6.5, 16.0, 10.0, 0.2, "USB_DM"),
    (16.0, 10.0, 13.5, 10.0, 0.2, "USB_DM"),
    (13.5, 10.0, 13.5, 14.0, 0.2, "USB_DM"),
    (9.0, 7.5, 18.0, 7.5, 0.2, "USB_DP"),
    (18.0, 7.5, 18.0, 12.0, 0.2, "USB_DP"),
    (18.0, 12.0, 15.5, 12.0, 0.2, "USB_DP"),
    (15.5, 12.0, 15.5, 14.0, 0.2, "USB_DP"),
    # GPIO 0.2mm
    (13.5, 16.0, 13.5, 19.0, 0.2, "GPIO0"),
    (13.5, 19.0, 55.0, 19.0, 0.2, "GPIO0"),
    (55.0, 19.0, 55.0, 20.0, 0.2, "GPIO0"),
    (15.5, 16.0, 15.5, 21.0, 0.2, "GPIO1"),
    (15.5, 21.0, 57.0, 21.0, 0.2, "GPIO1"),
    (57.0, 21.0, 57.0, 16.0, 0.2, "GPIO1"),
    # LED 0.2mm
    (20.0, 14.0, 44.0, 14.0, 0.2, "LED_PWR"),
    (44.0, 14.0, 44.0, 22.0, 0.2, "LED_PWR"),
    (20.0, 12.0, 42.0, 12.0, 0.2, "LED_STATUS"),
    (42.0, 12.0, 42.0, 24.0, 0.2, "LED_STATUS"),
    # EN 0.2mm
    (20.0, 20.0, 22.0, 20.0, 0.2, "EN"),
]

SCALE = 22.0     # px per mm
MARGIN = 60


def main():
    W = int(PCB_W * SCALE + MARGIN * 2)
    H = int(PCB_H * SCALE + MARGIN * 2 + 220)
    svg = SVG(W, H)

    def X(mm):
        return MARGIN + mm * SCALE

    def Y(mm):
        return MARGIN + (PCB_H - mm) * SCALE     # Y 轴翻转

    # 标题
    svg.text(MARGIN, 30, "EnvMon v2 · PCB 布局图（顶层）", fill=COL["title"],
             size=22, weight="bold")
    svg.text(MARGIN, 54, f"{PCB_W}×{PCB_H} mm · 双面 1.6mm · 绿油 OSP · "
             f"坐标原点=板左下角",
             fill=COL["dim"], size=13)

    # 板框
    svg.rect(X(0), Y(PCB_H), PCB_W * SCALE, PCB_H * SCALE,
             fill="#0d3b2a", stroke="#2f8f5f", sw=2, rx=int(R_CORNER * SCALE))

    # 网格（每 5mm）
    for gx in range(0, int(PCB_W) + 1, 5):
        svg.line(X(gx), Y(0), X(gx), Y(PCB_H), "#17503a", 0.5)
    for gy in range(0, int(PCB_H) + 1, 5):
        svg.line(X(0), Y(gy), X(PCB_W), Y(gy), "#17503a", 0.5)

    # 坐标刻度
    for gx in range(0, int(PCB_W) + 1, 10):
        svg.text(X(gx), Y(0) + 16, str(gx), fill=COL["dim"], size=10,
                 anchor="middle")
    for gy in range(0, int(PCB_H) + 1, 10):
        svg.text(X(0) - 8, Y(gy) + 4, str(gy), fill=COL["dim"], size=10,
                 anchor="end")

    # 天线 Keep-Out
    kx1, ky1, kx2, ky2 = KEEPOUT
    svg.rect(X(kx1), Y(ky2), (kx2 - kx1) * SCALE, (ky2 - ky1) * SCALE,
             fill="#3a2a12", stroke=COL["warn"], sw=1.5, dash="6,4")
    svg.text(X(0.6), Y(ky2) - 8,
             "天线 Keep-Out (0..5.8mm 禁铜)", fill=COL["warn"], size=11,
             anchor="start")

    # 安装孔
    for hx, hy in HOLES:
        svg.circle(X(hx), Y(hy), HOLE_R * SCALE, fill="#0a0a0a",
                   stroke="#c0c0c0", sw=1.5)
        svg.line(X(hx - 1), Y(hy), X(hx + 1), Y(hy), "#c0c0c0", 1)
        svg.line(X(hx), Y(hy - 1), X(hx), Y(hy + 1), "#c0c0c0", 1)

    # 走线
    net_col = {
        "VBUS": "#ff6b6b", "3V3": "#ff9f43", "GND": "#8b9bb4",
        "I2C_SDA": "#4a9eff", "I2C_SCL": "#5fd3ff",
        "USB_DM": "#c56cf0", "USB_DP": "#e056fd",
        "GPIO0": "#7bed9f", "GPIO1": "#2ed573",
        "LED_PWR": "#ffd166", "LED_STATUS": "#ffa502",
    }
    for x1, y1, x2, y2, w, net in TRACES:
        svg.line(X(x1), Y(y1), X(x2), Y(y2), net_col.get(net, "#4a9eff"),
                 max(1.5, w * SCALE * 0.55))

    # 元件
    for ref, model, x, y, rot, (pw, ph), layer, note in PLACEMENT:
        if rot == 90:
            pw, ph = ph, pw
        w, h = pw * SCALE, ph * SCALE
        is_ic = ref.startswith("U") or ref.startswith("J")
        fill = "#2a2f3a" if is_ic else "#3a3520"
        edge = "#8fa3bf" if is_ic else "#d4c08a"
        svg.rect(X(x) - w / 2, Y(y) - h / 2, w, h, fill=fill, stroke=edge,
                 sw=1.5, rx=2 if is_ic else 1)
        # 位号
        fs = 11 if is_ic else 9
        svg.text(X(x), Y(y) + fs / 2 - 1, ref, fill=COL["text"], size=fs,
                 anchor="middle", weight="bold")
        # Pin1 标记（IC 和连接器）
        if is_ic:
            svg.circle(X(x) - w / 2 + 4, Y(y) + h / 2 - 4, 2.5,
                       fill=COL["pin"])

    # 图例
    ly = Y(0) + 40
    svg.text(MARGIN, ly, "图例", fill=COL["title"], size=15, weight="bold")
    legend = [
        ("VBUS 5V", "#ff6b6b", "0.6mm"),
        ("3V3", "#ff9f43", "0.5mm"),
        ("I2C SDA", "#4a9eff", "0.2mm"),
        ("I2C SCL", "#5fd3ff", "0.2mm"),
        ("USB D-", "#c56cf0", "0.2mm 差分"),
        ("USB D+", "#e056fd", "0.2mm 差分"),
        ("GPIO0", "#7bed9f", "0.2mm"),
        ("GPIO1", "#2ed573", "0.2mm"),
        ("GND", "#8b9bb4", "铺铜+过孔"),
    ]
    for i, (name, c, wtxt) in enumerate(legend):
        lx = MARGIN + (i % 5) * 230
        lyy = ly + 26 + (i // 5) * 26
        svg.line(lx, lyy - 4, lx + 40, lyy - 4, c, 3)
        svg.text(lx + 48, lyy, f"{name}  {wtxt}", fill=COL["text"], size=12)

    # 布局要点
    ny = ly + 90
    svg.rect(MARGIN, ny, W - MARGIN * 2, 130, fill="#1a1d24",
             stroke=COL["warn"], sw=1.5, rx=6)
    svg.text(MARGIN + 16, ny + 26, "布局要点（照着摆）", fill=COL["warn"],
             size=14, weight="bold")
    pts = [
        "1. 板框 61×55mm（不是 61×41）—— 0.96\" OLED 模块 27.3mm 加上 U1 放不下 41mm 高的板",
        "2. OLED 模块占上半部居中，J2（1×4P 排母 C2718488）位于模块上沿 (30.5, 51.0) 正放直插",
        "3. U1 在左下 (rot=90°)，天线朝左板边，左侧 0..5.8mm 双面禁铜净空（图中虚线框）",
        "4. U2/U3 在右侧，离 U1 中心 >42mm（要求 ≥20mm）并配 C5/C6 就近去耦，避免主控发热干扰",
        "5. J1 贴左下底边正对底壳 USB-C 沉台开孔；SW1/SW2 在右侧正对顶盖 Ø2.6mm 顶按导孔",
    ]
    for i, p in enumerate(pts):
        svg.text(MARGIN + 16, ny + 48 + i * 19, p, fill=COL["text"], size=11)

    svg.save(os.path.join(OUT, "pcb_layout.svg"))

    # ---------------- 坐标表
    rows = []
    for ref, model, x, y, rot, (pw, ph), layer, note in PLACEMENT:
        rows.append({"designator": ref, "model": model,
                     "mid_x": round(x, 2), "mid_y": round(y, 2),
                     "rotation": rot, "layer": layer,
                     "size_mm": f"{pw}x{ph}", "note": note})
    with open(os.path.join(OUT, "placement.json"), "w", encoding="utf-8") as f:
        json.dump({
            "board": "EnvMon v2 基础板",
            "size_mm": [PCB_W, PCB_H],
            "origin": "板左下角，X向右，Y向上",
            "holes": [{"x": hx, "y": hy, "d": HOLE_R * 2} for hx, hy in HOLES],
            "keepout": {"x1": kx1, "y1": ky1, "x2": kx2, "y2": ky2,
                        "rule": "无铜/无件/无走线"},
            "components": rows,
            "traces": [{"x1": t[0], "y1": t[1], "x2": t[2], "y2": t[3],
                        "width_mm": t[4], "net": t[5]} for t in TRACES],
        }, f, ensure_ascii=False, indent=2)

    # 嘉立创 SMT 坐标格式
    with open(os.path.join(OUT, "placement.csv"), "w", newline="",
              encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["designator"], r["mid_x"], r["mid_y"],
                        r["layer"], r["rotation"]])

    # ---------------- 自检：关键间距
    print("PCB 布局自检")
    problems = []          # 收集所有 FAIL，最后统一定退出码
    u1 = next(r for r in rows if r["designator"] == "U1")
    for tgt, need in (("U2", 20.0), ("U3", 20.0)):
        t = next(r for r in rows if r["designator"] == tgt)
        d = ((u1["mid_x"] - t["mid_x"]) ** 2
             + (u1["mid_y"] - t["mid_y"]) ** 2) ** 0.5
        st = "OK" if d >= need else "FAIL"
        print(f"  U1-{tgt} 中心距 {d:.1f}mm（要求 ≥{need}） {st}")
        if d < need:
            problems.append(f"U1-{tgt} 中心距只有 {d:.1f}mm")
    # 板内检查
    for r in rows:
        pw, ph = [float(v) for v in r["size_mm"].split("x")]
        if r["rotation"] == 90:
            pw, ph = ph, pw
        x1, y1 = r["mid_x"] - pw / 2, r["mid_y"] - ph / 2
        x2, y2 = r["mid_x"] + pw / 2, r["mid_y"] + ph / 2
        if x1 < 0 or y1 < 0 or x2 > PCB_W or y2 > PCB_H:
            print(f"  FAIL {r['designator']} 超出板框: "
                  f"({x1:.1f},{y1:.1f})-({x2:.1f},{y2:.1f})")
    # OLED 模块与其它贴片元件的重叠检查（J2 是 OLED 自身的安装排母，位于模块顶沿，豁免）
    ox, oy, ow, oh = OLED_MOD
    ov = []
    for r in rows:
        if r["designator"] in ("OLED", "J2"):
            continue
        pw, ph = [float(v) for v in r["size_mm"].split("x")]
        if r["rotation"] == 90:
            pw, ph = ph, pw
        if (abs(r["mid_x"] - ox) < (ow + pw) / 2
                and abs(r["mid_y"] - oy) < (oh + ph) / 2):
            ov.append(r["designator"])
    if ov:
        print(f"  FAIL OLED 模块与这些元件重叠: {ov}")
        problems.append(f"OLED 与 {ov} 重叠")
    else:
        print(f"  OLED 模块（{ow}x{oh}mm）不与任何贴片元件重叠  OK")
    # 天线净空检查：U1(rot=90) 左侧焊盘起于 mid_x - 2.25 ≈ 6.95mm，0..5.8mm 区域内无其它任何元件
    kx1, ky1, kx2, ky2 = KEEPOUT
    ko_hit = []
    for r in rows:
        if r["designator"] in ("OLED", "U1"):
            continue
        pw, ph = [float(v) for v in r["size_mm"].split("x")]
        if r["rotation"] == 90:
            pw, ph = ph, pw
        if (r["mid_x"] - pw / 2 < kx2 and r["mid_x"] + pw / 2 > kx1
                and r["mid_y"] - ph / 2 < ky2 and r["mid_y"] + ph / 2 > ky1):
            ko_hit.append(r["designator"])
    print(f"  U1 天线净空区 ({kx1}..{kx2} × {ky1}..{ky2}mm) 其它元件冲突: {len(ko_hit)} {'OK' if not ko_hit else 'FAIL ' + str(ko_hit)}")
    if ko_hit:
        problems.append(f"天线净空区有元件: {ko_hit}")
    out_of_board = [r["designator"] for r in rows
                    if not (0 <= r["mid_x"] <= PCB_W and 0 <= r["mid_y"] <= PCB_H)]
    if out_of_board:
        print(f"  FAIL 有元件超出板框: {out_of_board}")
        problems.append(f"超出板框: {out_of_board}")
    else:
        print(f"  元件 {len(rows)} 个，全部在板内")
    print(f"  走线 {len(TRACES)} 条")
    print(f"  pcb_layout.svg + .png  {W}x{H}")
    print(f"  placement.json / .csv  {len(rows)} 个元件")

    # 自检必须能拦住人：以前只 print FAIL、照样写 placement.csv 并返回 0，
    # 越界的坐标会被下游（外壳开孔、SMT 坐标）照单全收。
    if problems:
        print(f"\n✗ 布局自检未通过（{len(problems)} 项），已写出的坐标不可直接使用：")
        for p in problems:
            print("   ·", p)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
