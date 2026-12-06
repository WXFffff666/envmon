# -*- coding: utf-8 -*-
"""生成三份 BOM + 成本核算表（Excel）。仅使用已安装在 D 盘依赖目录的 openpyxl。"""
import os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "BOM_EnvMonitor.xlsx")

HDR_FILL = PatternFill("solid", fgColor="1F4E79")
HDR_FONT = Font(color="FFFFFF", bold=True, size=11)
SUB_FILL = PatternFill("solid", fgColor="DDEBF7")
TITLE_FONT = Font(bold=True, size=14, color="1F4E79")
THIN = Side(style="thin", color="B0B0B0")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

# ---------------------------------------------------------------- 标准版 BOM
# (位号, 型号, LCSC编号, 封装, 数量/板, 单价, 库类型, 说明)
STD = [
    ("U1", "ESP32-C3-MINI-1-N4", "C2838502", "SMD 16.6x13.2mm", 1, 3.1285, "扩展库", "主控 Wi-Fi/BLE5，内置4MB Flash，原生USB"),
    ("U2", "SHT40-AD1B-R2",      "C2909890", "DFN-4 1.5x1.5", 1, 1.6560, "扩展库", "温湿度 ±0.2C/±1.8%RH，I2C 0x44"),
    ("U3", "SGP40-D-R4",         "C2874215", "DFN-6 2.4x2.4", 1, 7.4984, "扩展库", "VOC 传感器，I2C 0x59，出 VOC Index"),
    ("U4", "ME6211C33M5G-N",     "C82942",   "SOT-23-5",      1, 0.0541, "扩展库", "3.3V/500mA LDO"),
    ("U5", "SRV05-4.TCT",        "C13612",   "SOT-23-6",      1, 0.1561, "扩展库", "USB D+/D- ESD 保护"),
    ("J1", "KH-TYPE-C-16P",      "C709357",  "SMD 16P",       1, 0.0738, "扩展库", "USB-C 母座，供电+烧录"),
    ("J2", "PZ254V-12-4P",       "C492419",  "P=2.54mm 4P",   1, 0.0338, "扩展库", "OLED 模块插接座（A版必装）"),
    ("SW1","TS-1187B-C",         "C405945",  "SMD 4.8x4.8",   3, 0.0353, "扩展库", "轻触按键：翻页/配网/备用"),
    ("D1", "KT-0603B 蓝光",       "C2288",    "0603",          1, 0.0106, "扩展库", "状态 LED"),
    ("D2", "KT-0603G 绿光",       "C12624",   "0603",          1, 0.0119, "扩展库", "电源 LED"),
    ("R1", "5.1k 1% 1/10W",       "基础库自选", "0603",        2, 0.0040, "基础库", "USB-C CC1/CC2 下拉"),
    ("R2", "22R 1% 1/10W",        "基础库自选", "0603",        2, 0.0040, "基础库", "USB D+/D- 串阻"),
    ("R3", "10k 1% 1/10W",        "基础库自选", "0603",        2, 0.0040, "基础库", "I2C 上拉（SDA/SCL）"),
    ("R4", "1k 1% 1/10W",         "基础库自选", "0603",        2, 0.0040, "基础库", "LED 限流"),
    ("R5", "10k 1% 1/10W",        "基础库自选", "0603",        3, 0.0040, "基础库", "按键上拉"),
    ("C1", "100nF 50V X7R",       "基础库自选", "0603",        4, 0.0050, "基础库", "去耦"),
    ("C2", "1uF 25V X7R",         "基础库自选", "0603",        2, 0.0080, "基础库", "LDO 输入/输出"),
    ("C3", "10uF 16V X5R",        "基础库自选", "0603",        2, 0.0300, "基础库", "电源储能"),
]

# 极限降本替换
CHEAP_SWAP = {
    "U2": [("AHT20", "C2757850", "SMD 3x3", 1, 0.7895, "扩展库", "温湿度 ±0.3C/±2%RH，省 0.87 元"),
           ("SHT40-AD1B-R2", "C2909890", "DFN-4 1.5x1.5", 1, 1.6560, "扩展库", "原方案（对照）")],
    "U3": [("（不装，仅预留焊盘）", "-", "DFN-6", 0, 0.0, "-", "省 7.50 元；空气质量功能缺失，只测温湿度"),
           ("SGP40-D-R4", "C2874215", "DFN-6 2.4x2.4", 1, 7.4984, "扩展库", "原方案（对照）")],
}

# 增强版
PREMIUM_SWAP = {
    "U2": ("U2", "SHT45-AD1B-R2", "C5221601", "DFN-4 1.5x1.5", 1, 5.7229, "扩展库", "±0.1C/±1%RH 旗舰精度"),
    "U3": ("U3", "SCD40-D-R1",    "C3037696", "SMD 10.1x10.1", 1, 15.6733, "扩展库", "真 CO2 NDIR ±(50ppm+5%)，可填米家 019"),
}

ONBOARD = [  # 不走 SMT、需外购
    ("0.96\" SSD1306 OLED I2C 模块 4Pin", "淘宝/立创商城", "", 2, 7.00, "A 版必配，J2 插接"),
    ("USB-C 5V/1A 电源适配器", "淘宝", "", 1, 12.00, "整机供电"),
    ("USB-C to USB-C 数据线 0.5m", "淘宝", "", 1, 6.00, "烧录+供电"),
    ("3D 打印外壳 PETG（A版/B版各一）", "嘉立创3D/淘宝", "", 2, 15.00, "见 enclosure/out/*.stl"),
    ("M2x6 自攻螺丝 + M2 铜柱套装", "淘宝", "", 1, 3.00, "外壳固定"),
]

SMT_ENG = 50.0
SOLDER_PER_POINT = 0.01
PTS_PER_BOARD = 150  # 53(模组)+4+6+5+6+16+4+12(键)+4(LED)+22(R)+16(C) ≈ 148，向上取 150

def style_sheet(ws, widths, header_row=1):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in ws[header_row]:
        c.fill = HDR_FILL
        c.font = HDR_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in ws.iter_rows(min_row=header_row):
        for c in row:
            c.border = BORDER
            if c.row > header_row:
                c.alignment = Alignment(vertical="center", wrap_text=True)

def build_bom_sheet(wb, title, rows, note):
    ws = wb.create_sheet(title)
    ws["A1"] = f"BOM · {title}"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:H1")
    ws["A2"] = note
    ws["A2"].font = Font(size=10, color="595959")
    ws.merge_cells("A2:H2")

    hdr = ["位号", "型号", "LCSC 编号", "封装", "数量/板", "单价(元)", "小计(元)", "库类型/说明"]
    for i, h in enumerate(hdr, start=1):
        ws.cell(row=4, column=i, value=h)

    r = 5
    total = 0.0
    for bo, model, lcsc, pkg, qty, price, libtype, comment in rows:
        sub = qty * price
        total += sub
        ws.cell(row=r, column=1, value=bo)
        ws.cell(row=r, column=2, value=model)
        ws.cell(row=r, column=3, value=lcsc)
        ws.cell(row=r, column=4, value=pkg)
        ws.cell(row=r, column=5, value=qty)
        ws.cell(row=r, column=6, value=round(price, 4))
        ws.cell(row=r, column=7, value=round(sub, 4))
        ws.cell(row=r, column=8, value=f"{libtype} · {comment}")
        r += 1

    ws.cell(row=r, column=2, value="元件合计 / 每块板").font = Font(bold=True)
    ws.cell(row=r, column=7, value=round(total, 2)).font = Font(bold=True, color="C00000")
    for c in ws[r]:
        c.fill = SUB_FILL

    style_sheet(ws, [8, 24, 14, 18, 9, 10, 10, 46], header_row=4)
    ws.freeze_panes = "A5"
    return total

def build_cost_sheet(wb, std_per_board):
    ws = wb.create_sheet("成本核算", 0)
    ws["A1"] = "成本核算 · 5 片全贴（嘉立创免费打板 + SMT 经济型）"
    ws["A1"].font = TITLE_FONT
    ws.merge_cells("A1:D1")

    rows = [
        ("项目", "计算口径", "金额(元)", "备注"),
        ("PCB 打样 5 片", "免费券（EDA 专用券 / 通用券）", 0.00, "61x41mm 双面 1.6mm 绿油 OSP"),
        ("SMT 工程费", "经济型固定", SMT_ENG, "单面贴，不收钢网费"),
        ("SMT 焊点费", f"{PTS_PER_BOARD} 点/板 x 5 板 x 0.01", round(PTS_PER_BOARD * 5 * SOLDER_PER_POINT, 2), "嘉立创EDA设计且面积>1m2 可降至 0.005"),
        ("元件费", f"{std_per_board:.2f}/板 x 5", round(std_per_board * 5, 2), "含主控/传感器/连接器/阻容"),
        ("元件损耗", "扩展库低值件加损耗", 4.00, "0.1元以下件 +10，0.5-1元 +2"),
        ("换料费", "扩展库型号数 x 档位（可用减免券）", 30.00, "型号越多越贵，已尽量合并到基础库"),
        ("运费", "样板订单包邮", 0.00, "满额包邮"),
        ("小计：PCBA 5 套", "", None, "=SUM"),
    ]
    for i, row in enumerate(rows, start=3):
        for j, v in enumerate(row, start=1):
            ws.cell(row=i, column=j, value=v)

    ws.cell(row=11, column=3, value="=SUM(C3:C10)").font = Font(bold=True, size=12, color="C00000")
    ws.cell(row=11, column=1, value="PCBA 总计").font = Font(bold=True)
    ws.cell(row=12, column=1, value="单套 PCBA 均价").font = Font(bold=True)
    ws.cell(row=12, column=3, value="=C11/5").font = Font(bold=True, color="C00000")

    # 外购
    ws.cell(row=14, column=1, value="外购件（不走 SMT）").font = Font(bold=True, size=12, color="1F4E79")
    hdr2 = ["件", "渠道", "单价(元)", "数量", "小计"]
    for j, h in enumerate(hdr2, start=1):
        ws.cell(row=15, column=j, value=h)
    r = 16
    for name, chan, _, qty, price, note in ONBOARD:
        ws.cell(row=r, column=1, value=name)
        ws.cell(row=r, column=2, value=chan)
        ws.cell(row=r, column=3, value=price)
        ws.cell(row=r, column=4, value=qty)
        ws.cell(row=r, column=5, value=qty * price)
        r += 1
    ws.cell(row=r, column=1, value="外购小计").font = Font(bold=True)
    ws.cell(row=r, column=5, value=f"=SUM(E16:E{r-1})").font = Font(bold=True, color="C00000")

    r += 2
    ws.cell(row=r, column=1, value="三档总价对比").font = Font(bold=True, size=12, color="1F4E79")
    r += 1
    tiers = [
        ("档位", "配置", "总价(元)", "单套(元)"),
        ("极限档", "1 套板 + AHT20 替 SHT40 + 不装 SGP40 + 裸板无外壳", 118, 118),
        ("推荐档", "5 套板 + SHT40 + SGP40 + 1 块 OLED + 2 个外壳", 213, 43),
        ("增强档", "5 套板 + SHT45 + SCD40 真CO2 + 2 块 OLED + 2 外壳", 352, 70),
    ]
    for row in tiers:
        for j, v in enumerate(row, start=1):
            ws.cell(row=r, column=j, value=v)
        r += 1

    style_sheet(ws, [34, 44, 16, 52], header_row=3)

def main():
    wb = Workbook()
    wb.remove(wb.active)

    total_std = build_bom_sheet(wb, "标准版（推荐）", STD,
        "SHT40 + SGP40，A/B 两版共用同一块 PCB（B 版不装 J2/OLED）")

    cheap = [row for row in STD if row[0] not in ("U2", "U3")]
    cheap.insert(1, ("U2", "AHT20", "C2757850", "SMD 3x3", 1, 0.7895, "扩展库", "替 SHT40，省 0.87"))
    cheap.insert(2, ("U3", "（预留焊盘不装）", "-", "DFN-6", 0, 0.0, "-", "省 7.50，无空气质量"))
    total_cheap = build_bom_sheet(wb, "极限降本版", cheap,
        "AHT20 体温湿度，不装 SGP40；只做温湿度+时间+米家")

    prem = []
    for row in STD:
        if row[0] == "U2":
            prem.append(PREMIUM_SWAP["U2"])
        elif row[0] == "U3":
            prem.append(PREMIUM_SWAP["U3"])
        else:
            prem.append(row)
    total_prem = build_bom_sheet(wb, "增强版（真CO2）", prem,
        "SHT45 + SCD40 NDIR 真 CO2，可完整填米家 019 空气质量字段")

    build_cost_sheet(wb, total_std)

    wb.save(OUT)
    print("saved:", OUT)
    print("std/board  = %.2f" % total_std)
    print("cheap/board= %.2f" % total_cheap)
    print("prem/board = %.2f" % total_prem)
    print("5 boards std  = %.2f" % (total_std * 5))

if __name__ == "__main__":
    main()
