# -*- coding: utf-8 -*-
"""
EnvMon v2 · BOM 生成器（实时价格核验）

档位：
  base      基础板（必要功能：温湿度 + VOC + 时钟 + 米家）
  gas       燃气扩展板（MiCS-5524，可选）
  water     水位扩展（电极 + 座，几乎免费，可选）

价格每次运行都从嘉立创 SMT 接口重新抓，不写死。
"""
import os
import sys
import csv
import json
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
API = ("https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/"
       "smtGood/selectSmtComponentList")

# ---------------- 基础板元件
# (名称, LCSC, 封装, 说明, 焊点数)
BASE_PARTS = [
    ("ESP32-C3-MINI-1-N4", "C2838502", "SMD,16.6x13.2mm", "主控 WiFi+BLE5+原生USB", 53),
    ("SHT40-AD1B-R2",      "C2909890", "DFN-4_L1.5-W1.5-P0.8", "温湿度 ±0.2C/±1.8%RH", 4),
    ("SGP40-D-R4",         "C2874215", "DFN-6_L2.4-W2.4-P0.8", "VOC Index 0-500", 6),
    ("ME6211C33M5G-N",     "C82942",   "SOT-23-5", "3.3V/500mA LDO", 5),
    ("SRV05-4.TCT",        "C13612",   "SOT-23-6", "USB ESD 保护", 6),
    ("KH-TYPE-C-16P",      "C709357",  "USB-C-SMD_16P", "USB-C 母座（必须16P）", 16),
    ("PZ254V-12-4P",       "C492419",  "HDR-TH_4P-P2.54", "J2 OLED 排母座", 4),
    ("PZ254V-11-02P",      "C492401",  "HDR-TH_2P-P2.54", "J4 水位电极座", 2),
    ("TS-1187B-C",         "C405945",  "SW-SMD_4P-L4.8-W4.8", "SW1 翻页 / SW2 配网", 8),
    ("KT-0603B",           "C2288",    "LED-0603", "D1 状态蓝灯", 2),
    ("KT-0603G",           "C12624",   "LED-0603", "D2 电源绿灯", 2),
]

# J3 扩展口（2x4P），基础板上焊
J3 = ("2.54-2*4", "C2977588", "HDR-TH_2x4P-P2.54",
      "J3 扩展口（燃气/水位/CO2 共用）", 8)

# 基础阻容 (值, 位号列表, 封装, LCSC, 说明)
PASSIVES = [
    ("5.1k",  ["R7", "R8"],           "R0603", "C23186", "USB-C CC 下拉，缺了不通电"),
    ("22R",   ["R1", "R2"],           "R0603", "C23345", "USB D+/D- 串阻"),
    ("4.7k",  ["R3", "R4"],           "R0603", "C23162", "I2C 上拉"),
    ("1k",    ["R5", "R6"],           "R0603", "C21190", "LED 限流"),
    ("10k",   ["R9", "R10", "R11", "R12"], "R0603", "C25804", "EN 上拉 + 按键上拉"),
    ("100nF", ["C1", "C4", "C5", "C7"],     "C0603", "C14663", "去耦"),
    ("1uF",   ["C2", "C6"],           "C0603", "C15849", "LDO 输入/输出"),
    ("10uF",  ["C3", "C8"],           "C0603", "C19702", "电源储能"),
]

# ---------------- WiFi 6 版基础板（ESP32-C6 主控）
# 与 base 唯一区别：主控从 ESP32-C3 换成 ESP32-C6。
#   ESP32-C3-MINI-1-N4   C2838502   ¥3.1289   WiFi 4 (802.11b/g/n)
#   ESP32-C6-MINI-1-N4   C5736265   ¥3.9972   WiFi 6 (802.11ax) 原生
#                                   差价 ¥0.87
# C6 原生支持 WPA3-SAE + PMF + TWT，WiFi 6/7 路由器免配置。
# 封装相同（16.6x13.2mm），PCB 不用改。
# 已验证：ESPHome 2026.11.2 编译成功（RAM 31.4% / Flash 42.2%）。
WIFI6_PARTS = [
    ("ESP32-C6-MINI-1-N4", "C5736265", "SMD,16.6x13.2mm",
     "主控 WiFi6 原生+WPA3+BLE5", 53),
] + BASE_PARTS[1:]      # 其余元件与 base 完全相同

# ---------------- 温湿度计（独立产品，只测温湿度）
# 比 EnvMon 少：SGP40（VOC）、J3（扩展口）、J4（水位）、SW1（翻页键）
THERMO_PARTS = [
    ("ESP32-C3-MINI-1-N4", "C2838502", "SMD,16.6x13.2mm", "主控 WiFi+BLE5", 53),
    ("SHT40-AD1B-R2",      "C2909890", "DFN-4_L1.5-W1.5-P0.8", "温湿度 ±0.2C/±1.8%RH", 4),
    ("ME6211C33M5G-N",     "C82942",   "SOT-23-5", "3.3V/500mA LDO", 5),
    ("SRV05-4.TCT",        "C13612",   "SOT-23-6", "USB ESD 保护", 6),
    ("KH-TYPE-C-16P",      "C709357",  "USB-C-SMD_16P", "USB-C 母座（必须16P）", 16),
    ("PZ254V-12-4P",       "C492419",  "HDR-TH_4P-P2.54", "J2 OLED 排母", 4),
    ("TS-1187B-C",         "C405945",  "SW-SMD_4P-L4.8-W4.8", "SW2 配网键", 4),
    ("KT-0603B",           "C2288",    "LED-0603", "D1 状态蓝灯", 2),
    ("KT-0603G",           "C12624",   "LED-0603", "D2 电源绿灯", 2),
]

THERMO_PASSIVES = [
    ("5.1k",  ["R7", "R8"],     "R0603", "C23186", "USB-C CC 下拉，缺了不通电"),
    ("22R",   ["R1", "R2"],     "R0603", "C23345", "USB D+/D- 串阻"),
    ("4.7k",  ["R3", "R4"],     "R0603", "C23162", "I2C 上拉"),
    ("1k",    ["R5", "R6"],     "R0603", "C21190", "LED 限流"),
    ("10k",   ["R9", "R10"],    "R0603", "C25804", "EN 上拉 + 按键上拉"),
    ("100nF", ["C1", "C4", "C5"], "C0603", "C14663", "去耦"),
    ("1uF",   ["C2", "C6"],     "C0603", "C15849", "LDO 输入/输出"),
    ("10uF",  ["C3", "C8"],     "C0603", "C19702", "电源储能"),
]

# ---------------- 燃气扩展板
GAS_PARTS = [
    ("MICS-5524", "C3659348", "SMD-10P,7x5mm", "CO/H2/乙醇/可燃气体", 10),
    ("SI2302",    "C181087", "SOT-23", "加热使能 MOS（低 Rds）", 3),
    ("2.54-2*4", "C2977588", "HDR-TH_2x4P-P2.54", "J1 插主板 J3（堵Pin7防呆）", 8),
    ("WAFER-PH2.0-2PWB", "C3029440", "SMD,P=2mm", "J2 可选外接传感器", 4),
]
GAS_PASSIVES = [
    ("10k",  ["R1"],       "R0603", "C25804", "EN 下拉（确保上电默认关）"),
    ("20k",  ["R2"],       "R0603", "C4184", "AO 分压上臂"),
    ("10k",  ["R3"],       "R0603", "C25804", "AO 分压下臂"),
    ("100nF", ["C1"],      "C0603", "C14663", "电源去耦"),
    ("10uF", ["C2"],       "C0603", "C19702", "加热冲击储能"),
]

# ---------------- CO2 扩展板（真 CO2 ppm）
# STCC4 vs SCD40/SCD41（2026-12-07 实时核价）：
#   STCC4-D-R3  ¥11.33  库存 2555  SMD（4 pin 够用）  ← 选它
#   SCD40-D-R1  ¥15.68  库存  759  SMD
#   SCD40-D-R2  ¥15.92  库存 2169  LGA-20（难焊）
#   SCD41-D-R2  ¥19.46  库存  259  LGA-20
# STCC4 便宜 28-42%，库存最多，且只需 4 pin。
CO2_PARTS = [
    ("STCC4-D-R3", "C49191471", "SMD", "真 CO2 光声式（内置 SHT4x）", 20),
    ("2.54-2*4", "C2977588", "HDR-TH_2x4P-P2.54", "J1 插主板 J3（堵Pin1/5/6防呆）", 8),
]

CO2_PASSIVES = [
    ("4.7k",  ["R1", "R2"], "R0603", "C23162", "I2C 上拉（板载一组即可）"),
    ("100nF", ["C1"],       "C0603", "C14663", "电源去耦"),
    ("1uF",   ["C2"],       "C0603", "C15849", "储能"),
]

# ---------------- 水位扩展（板都不需要，只卖线）
WATER_PARTS = [
    ("PZ254V-11-02P", "C492401", "HDR-TH_2P-P2.54",
     "J1 电极座（插主板 J4）", 2),
    ("1N4148W", "C2099", "SOD-123", "D1 防反向电流（可选）", 2),
]

WATER_PASSIVES = [
    ("10k", ["R1"], "R0603", "C25804", "R1 额外上拉（可选）"),
]

CACHE = os.path.join(BASE, "_price_cache.json")


def query(code):
    for lib in ("expand", "base"):
        body = json.dumps({"currentPage": 1, "pageSize": 8, "keyword": code,
                           "componentLibraryType": lib}).encode()
        req = urllib.request.Request(
            API, data=body,
            headers={"Content-Type": "application/json",
                     "User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                data = json.loads(r.read().decode())
            for it in (data["data"]["componentPageInfo"]["list"] or []):
                if it["componentCode"] == code:
                    return {"code": code, "stock": it.get("stockCount", 0),
                            "price": it["componentPrices"][0]["productPrice"],
                            "model": it.get("componentModelEn", "")}
        except Exception:
            pass
    return None


def load_prices(codes, force=False):
    cache = {}
    if os.path.exists(CACHE) and not force:
        try:
            cache = json.load(open(CACHE, encoding="utf-8"))
        except Exception:
            cache = {}
    fresh = cache.get("_ts", 0) and (time.time() - cache["_ts"] < 6 * 3600)
    out, hit, miss = {}, 0, 0
    for c in codes:
        if fresh and c in cache:
            out[c] = cache[c]; hit += 1; continue
        r = query(c)
        if r:
            out[c] = r; miss += 1
        else:
            out[c] = {"code": c, "stock": 0, "price": 0.0, "model": "?", "err": True}
    cache.update(out)
    cache["_ts"] = time.time()
    json.dump(cache, open(CACHE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"价格核验: 缓存 {hit}, 新查 {miss}")
    return out


def mkrow(name, lcsc, fp, note, qty, price, stock, points):
    return {"comment": name, "designators": "", "footprint": fp, "lcsc": lcsc,
            "note": note, "qty": qty, "unit": price, "sub": price * qty,
            "stock": stock, "points": points * qty}


def build_base(prices):
    rows, total, pts = [], 0.0, 0
    for name, lcsc, fp, note, p in BASE_PARTS:
        q = prices.get(lcsc, {})
        rows.append(mkrow(name, lcsc, fp, note, 1,
                          q.get("price", 0), q.get("stock", 0), p))
        total += q.get("price", 0); pts += p
    # J3
    name, lcsc, fp, note, p = J3
    q = prices.get(lcsc, {})
    rows.append(mkrow(name, lcsc, fp, note, 1,
                      q.get("price", 0), q.get("stock", 0), p))
    total += q.get("price", 0); pts += p
    # 阻容
    for val, des, fp, lcsc, note in PASSIVES:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append(mkrow(val, lcsc, fp, note, n,
                          q.get("price", 0), q.get("stock", 0), 2))
        rows[-1]["designators"] = ",".join(des)
        total += q.get("price", 0) * n; pts += 2 * n
    return rows, total, pts


def build_gas(prices):
    rows, total, pts = [], 0.0, 0
    for name, lcsc, fp, note, p in GAS_PARTS:
        q = prices.get(lcsc, {})
        rows.append(mkrow(name, lcsc, fp, note, 1,
                          q.get("price", 0), q.get("stock", 0), p))
        total += q.get("price", 0); pts += p
    for val, des, fp, lcsc, note in GAS_PASSIVES:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append(mkrow(val, lcsc, fp, note, n,
                          q.get("price", 0), q.get("stock", 0), 2))
        rows[-1]["designators"] = ",".join(des)
        total += q.get("price", 0) * n; pts += 2 * n
    return rows, total, pts


def build_water(prices):
    rows, total, pts = [], 0.0, 0
    for name, lcsc, fp, note, p in WATER_PARTS:
        q = prices.get(lcsc, {})
        rows.append(mkrow(name, lcsc, fp, note, 1,
                          q.get("price", 0), q.get("stock", 0), p))
        total += q.get("price", 0); pts += p
    for val, des, fp, lcsc, note in WATER_PASSIVES:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append(mkrow(val, lcsc, fp, note, n,
                          q.get("price", 0), q.get("stock", 0), 2))
        rows[-1]["designators"] = ",".join(des)
        total += q.get("price", 0) * n; pts += 2 * n
    return rows, total, pts


def build_co2(prices):
    rows, total, pts = [], 0.0, 0
    for name, lcsc, fp, note, p in CO2_PARTS:
        q = prices.get(lcsc, {})
        rows.append(mkrow(name, lcsc, fp, note, 1,
                          q.get("price", 0), q.get("stock", 0), p))
        total += q.get("price", 0); pts += p
    for val, des, fp, lcsc, note in CO2_PASSIVES:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append(mkrow(val, lcsc, fp, note, n,
                          q.get("price", 0), q.get("stock", 0), 2))
        rows[-1]["designators"] = ",".join(des)
        total += q.get("price", 0) * n; pts += 2 * n
    return rows, total, pts


def build_thermo(prices):
    rows, total, pts = [], 0.0, 0
    for name, lcsc, fp, note, p in THERMO_PARTS:
        q = prices.get(lcsc, {})
        rows.append(mkrow(name, lcsc, fp, note, 1,
                          q.get("price", 0), q.get("stock", 0), p))
        total += q.get("price", 0); pts += p
    for val, des, fp, lcsc, note in THERMO_PASSIVES:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append(mkrow(val, lcsc, fp, note, n,
                          q.get("price", 0), q.get("stock", 0), 2))
        rows[-1]["designators"] = ",".join(des)
        total += q.get("price", 0) * n; pts += 2 * n
    return rows, total, pts


def build_wifi6(prices):
    rows, total, pts = [], 0.0, 0
    for name, lcsc, fp, note, p in WIFI6_PARTS:
        q = prices.get(lcsc, {})
        rows.append(mkrow(name, lcsc, fp, note, 1,
                          q.get("price", 0), q.get("stock", 0), p))
        total += q.get("price", 0); pts += p
    # J3
    name, lcsc, fp, note, p = J3
    q = prices.get(lcsc, {})
    rows.append(mkrow(name, lcsc, fp, note, 1,
                      q.get("price", 0), q.get("stock", 0), p))
    total += q.get("price", 0); pts += p
    for val, des, fp, lcsc, note in PASSIVES:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append(mkrow(val, lcsc, fp, note, n,
                          q.get("price", 0), q.get("stock", 0), 2))
        rows[-1]["designators"] = ",".join(des)
        total += q.get("price", 0) * n; pts += 2 * n
    return rows, total, pts


def write_csv(key, rows):
    path = os.path.join(BASE, f"BOM_JLC_{key}.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "说明"])
        for r in rows:
            w.writerow([r["comment"], r["designators"], r["footprint"],
                        r["lcsc"], r["note"]])
    return path


def main():
    codes = set()
    for grp in (BASE_PARTS, WIFI6_PARTS, GAS_PARTS, WATER_PARTS,
                CO2_PARTS, THERMO_PARTS):
        for item in grp:
            codes.add(item[1])          # 第 2 项是 LCSC
    codes.add(J3[1])
    for _, _, _, lcsc, _ in PASSIVES:
        codes.add(lcsc)
    for _, _, _, lcsc, _ in GAS_PASSIVES:
        codes.add(lcsc)
    for _, _, _, lcsc, _ in WATER_PASSIVES:
        codes.add(lcsc)
    for _, _, _, lcsc, _ in CO2_PASSIVES:
        codes.add(lcsc)
    for _, _, _, lcsc, _ in THERMO_PASSIVES:
        codes.add(lcsc)

    force = "--refresh" in sys.argv
    prices = load_prices(sorted(codes), force)

    bad = [c for c, v in prices.items()
           if c != "_ts" and (v.get("err") or v.get("stock", 0) <= 0)]
    if bad:
        print(f"\n[!] 缺货或查不到: {bad}")
        for c in bad:
            print(f"    {c}  {prices.get(c,{}).get('model','?')}")
    else:
        print("\n[OK] 所有编号均有库存")

    # 焊点费单价
    SOLDER = 0.01
    # 基础板 5 片
    b_rows, b_total, b_pts = build_base(prices)
    write_csv("base", b_rows)
    b_pcba = 50.0 + b_pts * 5 * SOLDER + b_total * 5 + 4.0 + 30.0

    # 燃气扩展板 5 片（小板，SMT 工程费照收）
    g_rows, g_total, g_pts = build_gas(prices)
    write_csv("gas", g_rows)
    g_pcba = 50.0 + g_pts * 5 * SOLDER + g_total * 5 + 2.0 + 15.0

    # 水位：不单独打板。主板已焊 J4 水位座，直接插两根导线就是电极。
    # 单独打一块 50 元工程费的连接器板毫无意义（单套 11 元 > 导线 3 元）。
    w_rows, w_total, w_pts = build_water(prices)
    write_csv("water", w_rows)
    w_pcba = 0.0

    # CO2 扩展板：STCC4，5 片全贴
    c_rows, c_total, c_pts = build_co2(prices)
    write_csv("co2", c_rows)
    c_pcba = 50.0 + c_pts * 5 * SOLDER + c_total * 5 + 2.0 + 15.0

    # WiFi 6 版基础板
    w6_rows, w6_total, w6_pts = build_wifi6(prices)
    write_csv("base_wifi6", w6_rows)
    w6_pcba = 50.0 + w6_pts * 5 * SOLDER + w6_total * 5 + 4.0 + 30.0

    # 温湿度计（独立产品）
    t_rows, t_total, t_pts = build_thermo(prices)
    write_csv("thermo", t_rows)
    t_pcba = 50.0 + t_pts * 5 * SOLDER + t_total * 5 + 3.0 + 20.0

    print("\n" + "=" * 74)
    print(f"{'档位':<10}{'元件/板':>10}{'焊点':>7}{'5片PCBA':>12}{'单套':>10}")
    print("=" * 74)
    for k, t, p, n in (("base", b_total, b_pts, b_pcba),
                       ("base_wifi6", w6_total, w6_pts, w6_pcba),
                       ("gas", g_total, g_pts, g_pcba),
                       ("co2", c_total, c_pts, c_pcba),
                       ("thermo", t_total, t_pts, t_pcba),
                       ("water", w_total, w_pts, w_pcba)):
        print(f"{k:<10}{t:>10.2f}{p:>7}{n:>12.2f}{n/5:>10.2f}")
    print("=" * 74)
    print("base = 必要功能（温湿度+VOC+时钟+米家）")
    print("base_wifi6 = 同 base，主控换 ESP32-C6（WiFi 6 原生）")
    print("gas  = 可选（燃气）")
    print("co2  = 可选（真 CO2 ppm，STCC4 扩展板）")
    print("thermo= 独立产品（只测温湿度，板更小更便宜）")
    print("water= 可选（不单独打板，主板 J4 插两根导线即可，¥3）")

    outbuy = [
        ("0.96\" SSD1306 OLED（弯针 4P）", 7.0, "带屏版必配"),
        ("USB-C 5V/1A 电源适配器", 12.0, "整机供电"),
        ("USB-C 数据线 0.5m", 6.0, "烧录+供电"),
        ("3D 打印外壳 PETG（每套）", 15.0, "enclosure/out/bundles"),
        ("亚克力面板（可选）", 20.0, "正面板，质感好"),
        ("Ø6x2 钕磁铁 4 颗 + 金属片", 4.0, "磁吸上墙"),
        ("M2x5 自攻螺丝 4 颗", 3.0, "主板固定"),
        ("水位电极线 2 根 1m", 3.0, "水位版才需要"),
    ]
    print("\n外购件（不走 SMT）")
    ob = 0.0
    for n, p, d in outbuy:
        print(f"  {n:<40} ¥{p:>6.2f}  {d}")
        ob += p
    print(f"  {'合计':<40} ¥{ob:>6.2f}")

    rep = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "price_source": "jlcpcb SMT component API (live)",
        "smt": {"engineering_fee": 50.0, "solder_per_point": SOLDER, "boards": 5},
        "boards": {
            "base": {"per_board": round(b_total, 2), "points": b_pts,
                     "pcba_5": round(b_pcba, 2), "per_unit": round(b_pcba / 5, 2),
                     "note": "必要功能"},
            "base_wifi6": {"per_board": round(w6_total, 2),
                            "points": w6_pts, "pcba_5": round(w6_pcba, 2),
                            "per_unit": round(w6_pcba / 5, 2),
                            "note": "WiFi 6 原生（ESP32-C6），WiFi 6/7 路由器免配置"},
            "gas": {"per_board": round(g_total, 2), "points": g_pts,
                    "pcba_5": round(g_pcba, 2), "per_unit": round(g_pcba / 5, 2),
                    "note": "可选扩展"},
            "co2": {"per_board": round(c_total, 2), "points": c_pts,
                    "pcba_5": round(c_pcba, 2), "per_unit": round(c_pcba / 5, 2),
                    "note": "可选扩展：真 CO2 ppm（STCC4），米家 019 可显示"},
            "thermo": {"per_board": round(t_total, 2), "points": t_pts,
                       "pcba_5": round(t_pcba, 2),
                       "per_unit": round(t_pcba / 5, 2),
                       "note": "独立产品：只测温湿度，板框 50x32（带屏）/30x26（无屏）"},
            "water": {"per_board": round(w_total, 2), "points": w_pts,
                      "pcba_5": 0.0, "per_unit": 0.0,
                      "note": "不单独打板：主板 J4 插两根导线即可，导线约 ¥3"},
        },
        "outbuy": [{"item": n, "price": p, "note": d} for n, p, d in outbuy],
        "outbuy_total": round(ob, 2),
    }
    json.dump(rep, open(os.path.join(BASE, "costs.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"\n成本报告 -> bom/costs.json")


if __name__ == "__main__":
    main()
