# -*- coding: utf-8 -*-
"""生成嘉立创 SMT 可直接上传的 BOM（CSV，UTF-8 BOM 头，Excel/网页都能正确识别中文）。
表头固定四列：Comment, Designator, Footprint, LCSC Part #
价格取自嘉立创 SMT 元件库实时接口（2026-12 抓取）。
"""
import os, csv

BASE = os.path.dirname(os.path.abspath(__file__))

# (Comment, [Designators], Footprint, LCSC, BOM说明)
STD = [
    # ---- 主控 / 传感器
    ("ESP32-C3-MINI-1-N4", ["U1"], "SMD,16.6x13.2mm", "C2838502", "主控，WiFi+BLE5，4MB Flash"),
    ("SHT40-AD1B-R2",      ["U2"], "DFN-4_L1.5-W1.5-P0.8", "C2909890", "温湿度 ±0.2C/±1.8%RH"),
    ("SGP40-D-R4",         ["U3"], "DFN-6_L2.4-W2.4-P0.8", "C2874215", "VOC 传感器"),
    # ---- 电源
    ("ME6211C33M5G-N",     ["U4"], "SOT-23-5_L3.0-W1.6-P0.95", "C82942",  "3.3V/500mA LDO"),
    ("SRV05-4.TCT",        ["U5"], "SOT-23-6_L3.0-W1.6-P0.95", "C13612",  "USB ESD"),
    # ---- 连接器
    ("KH-TYPE-C-16P",      ["J1"], "USB-C-SMD_16P",           "C709357", "USB-C 母座"),
    ("PZ254V-12-4P",       ["J2"], "HDR-TH_4P-P2.54",         "C492419", "OLED 排母座；配弯针模块（B 版不装）"),
    # ---- 按键
    ("TS-1187B-C",         ["SW1","SW2","SW3"], "SW-SMD_4P-L4.8-W4.8", "C405945", "轻触按键"),
    # ---- LED
    ("KT-0603B",           ["D1"], "LED-0603", "C2288",  "蓝灯 状态"),
    ("KT-0603G",           ["D2"], "LED-0603", "C12624", "绿灯 电源"),
    # ---- 电阻（基础库，真实编号）
    ("5.1k",  ["R7","R8"],       "R0603", "C23186", "USB-C CC 下拉，缺了不通电"),
    ("22R",   ["R1","R2"],       "R0603", "C23345", "USB D+/D- 串阻"),
    ("4.7k",  ["R3","R4"],       "R0603", "C23162", "I2C 上拉"),
    ("1k",    ["R5","R6"],       "R0603", "C21190", "LED 限流"),
    ("10k",   ["R9","R10","R11","R12"], "R0603", "C25804", "EN 上拉 + 按键上拉"),
    # ---- 电容
    ("100nF", ["C1","C4","C5","C7"],   "C0603", "C14663", "去耦"),
    ("1uF",   ["C2","C6"],             "C0603", "C15849", "LDO 输入/输出"),
    ("10uF",  ["C3","C8"],             "C0603", "C19702", "电源储能"),
]

# 极限降本版：AHT20 替 SHT40，去掉 SGP40
CHEAP = [
    ("ESP32-C3-MINI-1-N4", ["U1"], "SMD,16.6x13.2mm", "C2838502", "主控"),
    ("AHT20",              ["U2"], "SMD-6P_L3.0-W3.0", "C2757850", "温湿度 ±0.3C/±2%RH"),
    ("ME6211C33M5G-N",     ["U4"], "SOT-23-5_L3.0-W1.6-P0.95", "C82942", "LDO"),
    ("SRV05-4.TCT",        ["U5"], "SOT-23-6_L3.0-W1.6-P0.95", "C13612", "ESD"),
    ("KH-TYPE-C-16P",      ["J1"], "USB-C-SMD_16P", "C709357", "USB-C"),
    ("PZ254V-12-4P",       ["J2"], "HDR-TH_4P-P2.54", "C492419", "OLED 排母座（配弯针）"),
    ("TS-1187B-C",         ["SW1","SW2","SW3"], "SW-SMD_4P-L4.8-W4.8", "C405945", "按键"),
    ("KT-0603B",           ["D1"], "LED-0603", "C2288", "状态"),
    ("KT-0603G",           ["D2"], "LED-0603", "C12624", "电源"),
    ("5.1k",  ["R7","R8"], "R0603", "C23186", "CC 下拉"),
    ("22R",   ["R1","R2"], "R0603", "C23345", "USB 串阻"),
    ("4.7k",  ["R3","R4"], "R0603", "C23162", "I2C 上拉"),
    ("1k",    ["R5","R6"], "R0603", "C21190", "LED 限流"),
    ("10k",   ["R9","R10","R11","R12"], "R0603", "C25804", "上拉"),
    ("100nF", ["C1","C4","C5","C7"], "C0603", "C14663", "去耦"),
    ("1uF",   ["C2","C6"], "C0603", "C15849", "LDO"),
    ("10uF",  ["C3","C8"], "C0603", "C19702", "储能"),
]

# 增强版：SHT45 + SCD40 真 CO2
PREMIUM = [
    ("ESP32-C3-MINI-1-N4", ["U1"], "SMD,16.6x13.2mm", "C2838502", "主控"),
    ("SHT45-AD1B-R2",      ["U2"], "DFN-4_L1.5-W1.5-P0.8", "C5221601", "±0.1C/±1%RH"),
    ("SCD40-D-R1",         ["U3"], "SMD-20P_L10.1-W10.1", "C3037696", "真 CO2 NDIR"),
    ("ME6211C33M5G-N",     ["U4"], "SOT-23-5_L3.0-W1.6-P0.95", "C82942", "LDO"),
    ("SRV05-4.TCT",        ["U5"], "SOT-23-6_L3.0-W1.6-P0.95", "C13612", "ESD"),
    ("KH-TYPE-C-16P",      ["J1"], "USB-C-SMD_16P", "C709357", "USB-C"),
    ("PZ254V-12-4P",       ["J2"], "HDR-TH_4P-P2.54", "C492419", "OLED 排母座（配弯针）"),
    ("TS-1187B-C",         ["SW1","SW2","SW3"], "SW-SMD_4P-L4.8-W4.8", "C405945", "按键"),
    ("KT-0603B",           ["D1"], "LED-0603", "C2288", "状态"),
    ("KT-0603G",           ["D2"], "LED-0603", "C12624", "电源"),
    ("5.1k",  ["R7","R8"], "R0603", "C23186", "CC 下拉"),
    ("22R",   ["R1","R2"], "R0603", "C23345", "USB 串阻"),
    ("4.7k",  ["R3","R4"], "R0603", "C23162", "I2C 上拉"),
    ("1k",    ["R5","R6"], "R0603", "C21190", "LED 限流"),
    ("10k",   ["R9","R10","R11","R12"], "R0603", "C25804", "上拉"),
    ("100nF", ["C1","C4","C5","C7"], "C0603", "C14663", "去耦"),
    ("1uF",   ["C2","C6"], "C0603", "C15849", "LDO"),
    ("10uF",  ["C3","C8"], "C0603", "C19702", "储能"),
]


def write_csv(name, rows):
    path = os.path.join(BASE, name)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "说明"])
        for comment, des, fp, lcsc, note in rows:
            w.writerow([comment, ",".join(des), fp, lcsc, note])
    print("wrote %-26s %2d 行  %s" % (name, len(rows), path))


def write_pos_example():
    """坐标文件格式示例（真实坐标由 EDA 自动导出，这个只是格式参照）"""
    path = os.path.join(BASE, "POS_example.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerow(["U1", "30.0", "22.0", "top", "0"])
        w.writerow(["U2", "44.0", "33.0", "top", "90"])
        w.writerow(["U3", "52.0", "33.0", "top", "0"])
    print("wrote POS_example.csv（仅格式示例，实际由 EDA 导出）")


if __name__ == "__main__":
    write_csv("BOM_JLC_standard.csv", STD)
    write_csv("BOM_JLC_cheap.csv", CHEAP)
    write_csv("BOM_JLC_premium.csv", PREMIUM)
    write_pos_example()
