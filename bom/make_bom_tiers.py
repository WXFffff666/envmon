# -*- coding: utf-8 -*-
"""
四档 BOM 生成器（带实时价格核验）。

档位：
  1. standard   温湿度 + VOC           SHT40 + SGP40
  2. gas        温湿度 + VOC + 可燃气体  SHT40 + SGP40 + MiCS-5524
  3. co2        温湿度 + 真 CO2          SHT40 + STCC4
  4. full       温湿度 + VOC + CO2 + 气体 SHT45 + SGP40 + STCC4 + MiCS-5524

为什么不用 MQ-2 / MQ-5 / MQ-135：
  嘉立创全部 0 库存（已核验 C99296/C99297/C9900192117 等）。
  而且 MQ 系列是模拟加热式，需要 24h 老化 + 手工标定，宿舍做不了。
  MiCS-5524 是 SMD、出厂校准、ESPHome 有官方组件，是唯一现实选择。

价格来源：嘉立创 SMT 元件库接口，每次运行都重新抓，不写死。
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

# ---------------- 元件库：(名称, LCSC, 封装, 说明)
PARTS = {
    # 核心
    "esp32":   ("ESP32-C3-MINI-1-N4", "C2838502", "SMD,16.6x13.2mm", "主控 WiFi+BLE5"),
    "sht40":   ("SHT40-AD1B-R2", "C2909890", "DFN-4_L1.5-W1.5-P0.8", "温湿度 ±0.2C/±1.8%RH"),
    "sht45":   ("SHT45-AD1B-R2", "C5221601", "DFN-4_L1.5-W1.5-P0.8", "温湿度 ±0.1C/±1%RH"),
    "sgp40":   ("SGP40-D-R4", "C2874215", "DFN-6_L2.4-W2.4-P0.8", "VOC Index 0-500"),
    "stcc4":   ("STCC4-D-R3", "C49191471", "SMD", "真 CO2 NDIR + 内置 SHT4x"),
    "mics":    ("MICS-5524", "C3659348", "SMD-10P,7x5mm", "CO/H2/乙醇/可燃气体"),
    # 电源与接口
    "ldo":     ("ME6211C33M5G-N", "C82942", "SOT-23-5", "3.3V/500mA"),
    "esd":     ("SRV05-4.TCT", "C13612", "SOT-23-6", "USB ESD"),
    "usbc":    ("KH-TYPE-C-16P", "C709357", "USB-C-SMD_16P", "USB-C 母座"),
    "hdr4":    ("PZ254V-12-4P", "C492419", "HDR-TH_4P-P2.54", "OLED/扩展排母"),
    "sw":      ("TS-1187B-C", "C405945", "SW-SMD_4P-L4.8-W4.8", "轻触按键"),
    "ncsw":    ("TS-1187B-C", "C405945", "SW-SMD_4P-L4.8-W4.8", "MiCS 加热使能（常闭跳线）"),
    # 光与阻容
    "led_b":   ("KT-0603B", "C2288", "LED-0603", "状态蓝灯"),
    "led_g":   ("KT-0603G", "C12624", "LED-0603", "电源绿灯"),
    # 气体模块外围
    "mos":     ("SI2302", "C181087", "SOT-23", "MiCS 加热丝开关（低 Rds）"),
}

# 基础阻容（每个档位都需要）
PASSIVES = [
    ("5.1k",  ["R7", "R8"], "R0603", "C23186", "USB-C CC 下拉", 2),
    ("22R",   ["R1", "R2"], "R0603", "C23345", "USB D+/D- 串阻", 2),
    ("4.7k",  ["R3", "R4"], "R0603", "C23162", "I2C 上拉", 2),
    ("1k",    ["R5", "R6"], "R0603", "C21190", "LED 限流", 2),
    ("10k",   ["R9-R12"], "R0603", "C25804", "EN/按键上拉", 4),
    ("100nF", ["C1", "C4", "C5", "C7"], "C0603", "C14663", "去耦", 4),
    ("1uF",   ["C2", "C6"], "C0603", "C15849", "LDO 输入/输出", 2),
    ("10uF",  ["C3", "C8"], "C0603", "C19702", "电源储能", 2),
]

# 焊点数（用于算焊点费）
SOLDER_POINTS = {
    "esp32": 53, "sht40": 4, "sht45": 4, "sgp40": 6, "stcc4": 20, "mics": 10,
    "ldo": 5, "esd": 6, "usbc": 16, "hdr4": 4, "sw": 4, "ncsw": 4,
    "led_b": 2, "led_g": 2, "mos": 3,
}

# ---------------- 档位定义
TIERS = {
    "standard": {
        "title": "标准版 · 温湿度 + VOC",
        "modules": ["esp32", "sht40", "sgp40", "ldo", "esd", "usbc", "hdr4"],
        "switches": 3,
        "desc": "最便宜的完整方案。温度/湿度/VOC + OLED + 米家",
        "gas": False, "co2": False,
    },
    "gas": {
        "title": "燃气版 · 温湿度 + VOC + 可燃气体",
        "modules": ["esp32", "sht40", "sgp40", "mics", "mos", "ldo", "esd",
                    "usbc", "hdr4"],
        "switches": 3,
        "desc": "加 MiCS-5524，能测 CO / 氢气 / 乙醇 / 可燃气体",
        "gas": True, "co2": False,
    },
    "co2": {
        "title": "CO₂ 版 · 温湿度 + 真 CO2",
        "modules": ["esp32", "sht40", "stcc4", "ldo", "esd", "usbc", "hdr4"],
        "switches": 3,
        "desc": "STCC4 NDIR 真 CO₂（ppm），可完整填米家 019 空气质量字段",
        "gas": False, "co2": True,
    },
    "full": {
        "title": "全能版 · 温湿度 + VOC + CO2 + 可燃气体",
        "modules": ["esp32", "sht45", "sgp40", "stcc4", "mics", "mos",
                    "ldo", "esd", "usbc", "hdr4"],
        "switches": 3,
        "desc": "四合一。SHT45 ±0.1℃ + SGP40 VOC + STCC4 CO₂ + MiCS-5524 气体",
        "gas": True, "co2": True,
    },
}

CACHE = os.path.join(BASE, "_price_cache.json")


def query(code):
    """查单个 LCSC 编号，基础库和扩展库都查"""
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
                    return {
                        "code": code,
                        "stock": it.get("stockCount", 0),
                        "price": it["componentPrices"][0]["productPrice"],
                        "model": it.get("componentModelEn", ""),
                    }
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
    # 缓存 6 小时内有效
    fresh = cache.get("_ts", 0) and (time.time() - cache["_ts"] < 6 * 3600)
    out = {}
    hit = miss = 0
    for c in codes:
        if fresh and c in cache:
            out[c] = cache[c]
            hit += 1
            continue
        r = query(c)
        if r:
            out[c] = r
            miss += 1
        else:
            out[c] = {"code": c, "stock": 0, "price": 0.0, "model": "?", "err": True}
    cache.update(out)
    cache["_ts"] = time.time()
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1)
    print(f"价格核验: 缓存命中 {hit}, 新查询 {miss}")
    return out


def build_tier(key, prices):
    t = TIERS[key]
    rows = []
    total = 0.0
    points = 0

    for m in t["modules"]:
        name, lcsc, fp, note = PARTS[m]
        p = prices.get(lcsc, {}).get("price", 0.0)
        stock = prices.get(lcsc, {}).get("stock", 0)
        rows.append({
            "comment": name, "designators": "", "footprint": fp,
            "lcsc": lcsc, "note": note, "qty": 1,
            "unit": p, "sub": p, "stock": stock,
        })
        total += p
        points += SOLDER_POINTS.get(m, 8)

    for com, des, fp, lcsc, note, qty in PASSIVES:
        p = prices.get(lcsc, {}).get("price", 0.0)
        stock = prices.get(lcsc, {}).get("stock", 0)
        rows.append({
            "comment": com, "designators": ",".join(des), "footprint": fp,
            "lcsc": lcsc, "note": note, "qty": qty,
            "unit": p, "sub": p * qty, "stock": stock,
        })
        total += p * qty
        points += 2 * qty

    # 按键
    p = prices.get(PARTS["sw"][1], {}).get("price", 0.0)
    n = t["switches"]
    rows.append({
        "comment": "TS-1187B-C", "designators": ",".join(
            f"SW{i+1}" for i in range(n)),
        "footprint": "SW-SMD_4P-L4.8-W4.8", "lcsc": PARTS["sw"][1],
        "note": "轻触按键", "qty": n, "unit": p, "sub": p * n,
        "stock": prices.get(PARTS["sw"][1], {}).get("stock", 0),
    })
    total += p * n
    points += 4 * n

    # LED
    for lk in ("led_b", "led_g"):
        name, lcsc, fp, note = PARTS[lk]
        p = prices.get(lcsc, {}).get("price", 0.0)
        rows.append({
            "comment": name, "designators": "", "footprint": fp,
            "lcsc": lcsc, "note": note, "qty": 1, "unit": p, "sub": p,
            "stock": prices.get(lcsc, {}).get("stock", 0),
        })
        total += p
        points += 2

    return rows, total, points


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
    # 收集所有需要的编号
    codes = set()
    for t in TIERS.values():
        for m in t["modules"]:
            codes.add(PARTS[m][1])
    for _, _, _, lcsc, _, _ in PASSIVES:
        codes.add(lcsc)
    codes.add(PARTS["sw"][1])
    codes.add(PARTS["led_b"][1])
    codes.add(PARTS["led_g"][1])

    force = "--refresh" in sys.argv
    prices = load_prices(sorted(codes), force=force)

    # 缺货/查不到的编号集中报
    bad = [c for c, v in prices.items()
           if c != "_ts" and (v.get("err") or v.get("stock", 0) <= 0)]
    if bad:
        print(f"\n[!] 以下编号缺货或查不到: {bad}")
        for c in bad:
            print(f"    {c}  {prices.get(c, {}).get('model','?')}")
    else:
        print("\n[OK] 所有编号均有库存")

    summary = []
    print("\n" + "=" * 78)
    print(f"{'档位':<12}{'元件/板':>10}{'焊点':>7}{'5片PCBA':>12}{'单板':>10}")
    print("=" * 78)
    SMT_ENG = 50.0
    for key, t in TIERS.items():
        rows, per_board, points = build_tier(key, prices)
        write_csv(key, rows)
        # 5 片全贴成本
        boards = 5
        comp = per_board * boards
        solder = points * boards * 0.01
        loss = 4.0
        change = 30.0
        total = SMT_ENG + solder + comp + loss + change
        summary.append({
            "key": key, "title": t["title"], "desc": t["desc"],
            "per_board": round(per_board, 2),
            "points": points,
            "pcba_5": round(total, 2),
            "per_unit": round(total / boards, 2),
            "gas": t["gas"], "co2": t["co2"],
        })
        print(f"{key:<12}{per_board:>10.2f}{points:>7}{total:>12.2f}"
              f"{total/boards:>10.2f}")

    print("=" * 78)
    print("说明：5 片 PCBA = 工程费50 + 焊点×0.01 + 元件×5 + 损耗 + 换料费30")
    print("      免费打板 PCB 为 0 元；运费样板包邮")

    # 外购件（不走 SMT）
    print("\n外购件（不走 SMT，按需）")
    outbuy = [
        ("0.96\" SSD1306 OLED I2C 模块（弯针 4P）", 7.0, "带屏版必配"),
        ("USB-C 5V/1A 电源适配器", 12.0, "整机供电"),
        ("USB-C 数据线 0.5m", 6.0, "烧录+供电"),
        ("3D 打印外壳 PETG（每套）", 15.0, "见 enclosure/out/bundles"),
        ("M2x5 自攻螺丝 4 颗", 3.0, "50 颗一包"),
    ]
    ob_total = 0.0
    for name, price, note in outbuy:
        print(f"  {name:<44} ¥{price:>6.2f}  {note}")
        ob_total += price
    print(f"  {'合计':<44} ¥{ob_total:>6.2f}")

    rep = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "currency": "CNY",
        "price_source": "jlcpcb SMT component API",
        "smt_economy": {
            "engineering_fee": SMT_ENG,
            "solder_per_point": 0.01,
            "boards": 5,
        },
        "tiers": summary,
        "outbuy": [{"item": n, "price": p, "note": d} for n, p, d in outbuy],
        "outbuy_total": round(ob_total, 2),
        "unavailable": {
            "MQ-2": "0 库存 (C99296)",
            "MQ-5": "0 库存 (C99297)",
            "MQ-135": "0 库存 (C9900192117)",
            "note": "MQ 系列全部缺货且需 24h 老化手工标定，改用 MiCS-5524",
        },
    }
    p = os.path.join(BASE, "costs.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    print(f"\n成本报告 -> {p}")


if __name__ == "__main__":
    main()
