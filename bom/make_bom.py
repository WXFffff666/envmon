# -*- coding: utf-8 -*-
"""
EnvMon v2 · BOM 生成器（实时价格核验 + 位号对账）

档位：
  base       基础板（必要功能：温湿度 + VOC + 时钟 + 米家）
  base_wifi6 同 base，主控换 ESP32-C6（WiFi 6 原生）
  gas        燃气扩展板（MiCS-5524，可选）
  co2        真 CO2 扩展板（STCC4，可选）
  thermo     独立温湿度计
  water      水位（不单独打板）

两条硬约束（都是踩过坑才补上的）：
  1) 每一行都必须有 Designator。嘉立创 SMT 上传 BOM 时空位号会
     直接匹配失败；早期版本 IC/接插件行的位号是空的，等于白填。
  2) 位号集合必须和 hardware/out/netlist.json 完全一致。早期版本
     给 10k 电阻写了 R9/R10/R11/R12，但板上只有 R9——多出的三个
     位号在贴片清单里找不到位置，下单会卡住。

价格每次运行都从嘉立创 SMT 接口重新抓（6 小时缓存），不写死。
"""
import os
import sys
import csv
import json
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, ".."))
NETLIST = os.path.join(ROOT, "hardware", "out", "netlist.json")
API = ("https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/"
       "smtGood/selectSmtComponentList")

# ---------------- 表格式
# 元件: (型号, LCSC, 封装, 位号列表, 每颗焊点数, 说明)
# 阻容: (值,   位号列表, 封装, LCSC, 说明)   —— 每颗 2 个焊点
# 位号一律写全，不再靠"数量"猜。

# ---------------- 基础板（EnvMon 带屏 / 无屏共用同一块 PCB）
BASE_PARTS = [
    ("ESP32-C3-MINI-1-N4", "C2838502", "SMD,16.6x13.2mm", ["U1"], 53,
     "主控 WiFi+BLE5+原生USB"),
    ("SHT40-AD1B-R2", "C2909890", "DFN-4_L1.5-W1.5-P0.8", ["U2"], 4,
     "温湿度 ±0.2C/±1.8%RH"),
    ("SGP40-D-R4", "C2874215", "DFN-6_L2.4-W2.4-P0.8", ["U3"], 6,
     "VOC Index 0-500"),
    ("ME6211C33M5G-N", "C82942", "SOT-23-5", ["U4"], 5,
     "3.3V/500mA LDO"),
    ("SRV05-4.TCT", "C13612", "SOT-23-6", ["U5"], 6,
     "USB ESD 保护"),
    ("KH-TYPE-C-16P", "C709357", "USB-C-SMD_16P", ["J1"], 16,
     "USB-C 母座（必须 16P）"),
    ("2.54-1*4PFemale", "C2718488", "HDR-TH_4P-P2.54-V-F", ["J2"], 4,
     "J2 OLED 1x4P 排母座 (1=GND 2=3V3 3=SCL 4=SDA)"),
    ("2.54-2*4", "C2977588", "HDR-TH_2x4P-P2.54", ["J3"], 8,
     "J3 扩展口（燃气/水位/CO2 共用）"),
    ("PZ254V-11-02P", "C492401", "HDR-TH_2P-P2.54", ["J4"], 2,
     "J4 水位电极座"),
    ("TS-1187B-C", "C405945", "SW-SMD_4P-L4.8-W4.8", ["SW1", "SW2"], 4,
     "SW1 翻页 / SW2 配网"),
    ("KT-0603B", "C2288", "LED-0603", ["D1"], 2,
     "D1 状态蓝灯"),
    ("KT-0603G", "C12624", "LED-0603", ["D2"], 2,
     "D2 电源绿灯"),
]

# 基础阻容。10k 只有 R9（EN 上拉）；按键用芯片内部上拉，没有外挂电阻。
PASSIVES = [
    ("5.1k", ["R7", "R8"], "R0603", "C23186", "USB-C CC 下拉，缺了不通电"),
    ("22R", ["R1", "R2"], "R0603", "C23345", "USB D+/D- 串阻"),
    ("4.7k", ["R3", "R4"], "R0603", "C23162", "I2C 上拉（全板只装这一组）"),
    ("1k", ["R5", "R6"], "R0603", "C21190", "LED 限流"),
    ("10k", ["R9"], "R0603", "C25804", "EN 上拉（按键走内部上拉）"),
    ("100nF", ["C1", "C4", "C5", "C7"], "C0603", "C14663", "去耦"),
    ("1uF", ["C2", "C6"], "C0603", "C15849", "LDO 输入/输出"),
    ("10uF", ["C3", "C8"], "C0603", "C19702", "电源储能"),
]

# ---------------- WiFi 6 版（仅作 C6 独立改板选型储备，与 C3 主板焊盘不兼容）
#   ESP32-C3-MINI-1-N4   C2838502   WiFi 4 (802.11b/g/n)
#   ESP32-C6-MINI-1-N4   C5736265   WiFi 6 (802.11ax) 原生（差价 ¥0.87）
# 注：C6 外形虽同为 16.6x13.2mm，但 USB 在 Pad 17/18（C3 在 Pad 26/27），不可直接贴在 C3 主板上。
WIFI6_PARTS = [
    ("ESP32-C6-MINI-1-N4", "C5736265", "SMD,16.6x13.2mm", ["U1"], 53,
     "主控 WiFi6 原生+WPA3+BLE5"),
] + BASE_PARTS[1:]          # 其余元件与 base 完全相同

# ---------------- 温湿度计（独立产品，独立 PCB，只测温湿度）
# 比 EnvMon 少：SGP40（VOC）、J3（扩展口）、J4（水位）、SW1（翻页键）。
# 位号沿用主板的编号习惯，便于跨文档对照（所以没有 U3）。
THERMO_PARTS = [
    ("ESP32-C3-MINI-1-N4", "C2838502", "SMD,16.6x13.2mm", ["U1"], 53,
     "主控 WiFi+BLE5"),
    ("SHT40-AD1B-R2", "C2909890", "DFN-4_L1.5-W1.5-P0.8", ["U2"], 4,
     "温湿度 ±0.2C/±1.8%RH"),
    ("ME6211C33M5G-N", "C82942", "SOT-23-5", ["U4"], 5,
     "3.3V/500mA LDO"),
    ("SRV05-4.TCT", "C13612", "SOT-23-6", ["U5"], 6,
     "USB ESD 保护"),
    ("KH-TYPE-C-16P", "C709357", "USB-C-SMD_16P", ["J1"], 16,
     "USB-C 母座（必须 16P）"),
    ("2.54-1*4PFemale", "C2718488", "HDR-TH_4P-P2.54-V-F", ["J2"], 4,
     "J2 OLED 1x4P 排母"),
    ("TS-1187B-C", "C405945", "SW-SMD_4P-L4.8-W4.8", ["SW2"], 4,
     "SW2 配网键"),
    ("KT-0603B", "C2288", "LED-0603", ["D1"], 2,
     "D1 状态蓝灯"),
    ("KT-0603G", "C12624", "LED-0603", ["D2"], 2,
     "D2 电源绿灯"),
]

THERMO_PASSIVES = [
    ("5.1k", ["R7", "R8"], "R0603", "C23186", "USB-C CC 下拉，缺了不通电"),
    ("22R", ["R1", "R2"], "R0603", "C23345", "USB D+/D- 串阻"),
    ("4.7k", ["R3", "R4"], "R0603", "C23162", "I2C 上拉"),
    ("1k", ["R5", "R6"], "R0603", "C21190", "LED 限流"),
    ("10k", ["R9"], "R0603", "C25804", "EN 上拉"),
    ("100nF", ["C1", "C4", "C5"], "C0603", "C14663", "去耦"),
    ("1uF", ["C2", "C6"], "C0603", "C15849", "LDO 输入/输出"),
    ("10uF", ["C3", "C8"], "C0603", "C19702", "电源储能"),
]

# ---------------- 燃气扩展板
GAS_PARTS = [
    ("MICS-5524", "C3659348", "SMD-10P,7x5mm", ["U1"], 10,
     "CO/H2/乙醇/可燃气体（裸片 VH=2.4V 须串 R4 82R）"),
    ("SI2302", "C181087", "SOT-23", ["Q1"], 3,
     "加热低边开关 MOS（高电平导通加热）"),
    ("2.54-2*4PVertical SMD Pin", "C192300", "HDR-SMD_2x4P-P2.54-V-M", ["J1"], 8,
     "J1 底装排针插主板 J3 排母（拔/剪 Pin7 防呆）"),
    ("WAFER-PH2.0-2PWB", "C3029440", "SMD,P=2mm", ["J2"], 4,
     "J2 可选外接传感器"),
]
GAS_PASSIVES = [
    ("10k", ["R1"], "R0603", "C25804", "Q1 栅极下拉（上电默认关加热）"),
    ("20k", ["R2"], "R0603", "C4184", "AO 分压上臂（AO→GPIO0，1/3 分压防 C3 ADC 饱和）"),
    ("10k", ["R3"], "R0603", "C25804", "AO 分压下臂（GPIO0→GND）"),
    ("82R", ["R4"], "R0805", "C17841", "加热丝 5V→2.4V/32mA 限流（0805 1/8W 必装）"),
    ("100nF", ["C1"], "C0603", "C14663", "电源去耦"),
    ("10uF", ["C2"], "C0603", "C19702", "加热冲击储能"),
]

# ---------------- CO2 扩展板（真 CO2 ppm）
# STCC4 vs SCD40/SCD41（2026-12-07 实时核价）：
#   STCC4-D-R3  ¥11.33  库存 2555  SMD（4 pin 够用）  ← 选它
#   SCD40-D-R1  ¥15.68  库存  759  SMD
#   SCD40-D-R2  ¥15.92  库存 2169  LGA-20（难焊）
#   SCD41-D-R2  ¥19.46  库存  259  LGA-20
CO2_PARTS = [
    ("STCC4-D-R3", "C49191471", "SMD", ["U1"], 20,
     "真 CO2 光声式（内置 SHT4x）"),
    ("2.54-2*4PVertical SMD Pin", "C192300", "HDR-SMD_2x4P-P2.54-V-M", ["J1"], 8,
     "J1 底装排针插主板 J3 排母（拔/剪 Pin1/5/6 防呆）"),
]
CO2_PASSIVES = [
    ("4.7k", ["R1", "R2"], "R0603", "C23162", "备用 I2C 上拉（插主板 J3 时免贴，主板已有 R3/R4）"),
    ("100nF", ["C1"], "C0603", "C14663", "电源去耦"),
    ("1uF", ["C2"], "C0603", "C15849", "储能"),
]

# ---------------- 水位（板都不需要，只卖线）
WATER_PARTS = [
    ("PZ254V-11-02P", "C492401", "HDR-TH_2P-P2.54", ["J1"], 2,
     "J1 电极座（插主板 J4）"),
    ("1N4148W", "C2099", "SOD-123", ["D1"], 2,
     "D1 防反向电流（可选）"),
]
WATER_PASSIVES = [
    ("10k", ["R1"], "R0603", "C25804", "R1 额外上拉（可选）"),
]

CACHE = os.path.join(BASE, "_price_cache.json")

# 价格查询失败清单。断网时接口全部 miss，以前会把失败项写成 price=0.0、
# 照常写出 costs.json（base 单套价 ¥31.19 → ¥18.30），并以退出码 0 收场，
# 等于"网络故障 = 成本变便宜"。现在失败即中止。
PRICE_FAILURES = []

# 与主板共用同一块 PCB 的档位 —— 只有这两档需要对账位号
SAME_PCB = ("base", "base_wifi6")


# ---------------------------------------------------------------- 位号对账
def netlist_refs():
    """读 hardware/out/netlist.json 的全部位号（元件 + 无源）。"""
    if not os.path.exists(NETLIST):
        return None
    with open(NETLIST, encoding="utf-8") as f:
        nl = json.load(f)
    refs = {c["ref"] for c in nl["components"]}
    refs |= {p["ref"] for p in nl["passives"]}
    return refs


def check_refs(rows, tier, expect):
    """BOM 位号集合必须和网表完全一致。

    返回 (missing, extra)：missing = 网表有但 BOM 漏，
    extra = BOM 有但板上根本没有。
    """
    got = set()
    for r in rows:
        for d in r["designators"].split(","):
            if d.strip():
                got.add(d.strip())
    return sorted(expect - got), sorted(got - expect)


# ---------------------------------------------------------------- 价格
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
            out[c] = {"code": c, "stock": 0, "price": 0.0, "model": "?",
                      "err": True}
    cache.update(out)
    cache["_ts"] = time.time()
    # 只把查成功的写进缓存。以前把 err:true 也写进去，断网跑一次会污染后续 6 小时。
    ok_cache = {k: v for k, v in out.items() if not v.get("err")}
    ok_cache["_ts"] = cache["_ts"]
    json.dump(ok_cache, open(CACHE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    failed = [c for c in codes if out.get(c, {}).get("err")]
    PRICE_FAILURES.extend(failed)
    print(f"价格核验: 缓存 {hit}, 新查 {miss}, 失败 {len(failed)}")
    if failed:
        print(f"  ⚠ 这些编号没查到价格（网络/接口问题）：{', '.join(failed[:8])}"
              f"{' …' if len(failed) > 8 else ''}")
        print("  ⚠ 失败项按 0 元计入会让成本偏低，本次不写成本报告")
    return out


# ---------------------------------------------------------------- 生成
def build(parts, passives, prices):
    """一颗元件一行；阻容按值合并成一行，位号全列出来。

    返回 (rows, 元件成本/板, 焊点数/板)
    """
    rows, total, pts = [], 0.0, 0

    for name, lcsc, fp, des, pins, note in parts:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append({
            "comment": name, "designators": ",".join(des), "footprint": fp,
            "lcsc": lcsc, "note": note, "qty": n,
            "unit": q.get("price", 0), "sub": q.get("price", 0) * n,
            "stock": q.get("stock", 0), "points": pins * n,
        })
        total += q.get("price", 0) * n
        pts += pins * n

    for val, des, fp, lcsc, note in passives:
        q = prices.get(lcsc, {})
        n = len(des)
        rows.append({
            "comment": val, "designators": ",".join(des), "footprint": fp,
            "lcsc": lcsc, "note": note, "qty": n,
            "unit": q.get("price", 0), "sub": q.get("price", 0) * n,
            "stock": q.get("stock", 0), "points": 2 * n,
        })
        total += q.get("price", 0) * n
        pts += 2 * n

    return rows, total, pts


def write_csv(key, rows):
    path = os.path.join(BASE, f"BOM_JLC_{key}.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint",
                    "LCSC Part #", "说明"])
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
    for grp in (PASSIVES, GAS_PASSIVES, WATER_PASSIVES,
                CO2_PASSIVES, THERMO_PASSIVES):
        for _, _, _, lcsc, _ in grp:
            codes.add(lcsc)

    force = "--refresh" in sys.argv
    prices = load_prices(sorted(codes), force)
    if PRICE_FAILURES:
        print(f"\n✗ {len(PRICE_FAILURES)} 个立创编号取不到价格，成本数字不可信，已中止。", file=sys.stderr)
        print("  排查网络/接口后重跑；或先确认这几个编号是否仍然有效：", file=sys.stderr)
        print("  " + ", ".join(PRICE_FAILURES), file=sys.stderr)
        return 2

    bad = [c for c, v in prices.items()
           if c != "_ts" and (v.get("err") or v.get("stock", 0) <= 0)]
    if bad:
        print(f"\n[!] 缺货或查不到: {bad}")
        for c in bad:
            print(f"    {c}  {prices.get(c, {}).get('model', '?')}")
    else:
        print("\n[OK] 所有编号均有库存")

    # 焊点费单价（经济型 SMT：工程费 ¥50 + 焊点 ¥0.01/点 + 扩展库换料 ¥20/种；
    # 插件 J2/J3/J4 推荐到手自焊，若全交嘉立创后焊需另加插件工程费 ¥20 + 换料 ¥20/种 + ¥0.1/点）
    SOLDER = 0.01
    tiers = {}

    b_rows, b_total, b_pts = build(BASE_PARTS, PASSIVES, prices)
    # base SMT 扩展库 9 种（U1..U5, J1, SW1/2, D1, D2）× ¥20 = ¥180；阻容 8 种全为基础库 ¥0
    b_smd_pts = b_pts - (4 + 8 + 2)
    tiers["base"] = (b_rows, b_total, b_pts,
                     50.0 + b_smd_pts * 5 * SOLDER + b_total * 5 + 4.0 + 180.0,
                     "必要功能（PCB 免费券 ¥0 + SMT 贴片 + 自焊 3 个排针）")

    g_rows, g_total, g_pts = build(GAS_PARTS, GAS_PASSIVES, prices)
    g_smd_pts = g_pts - 8
    tiers["gas"] = (g_rows, g_total, g_pts,
                    50.0 + g_smd_pts * 5 * SOLDER + g_total * 5 + 2.0 + 60.0,
                    "可选扩展：可燃气体（自焊 J1 排针）")

    # 水位：不单独打板。主板已焊 J4 水位座，直接插两根导线就是电极。
    w_rows, w_total, w_pts = build(WATER_PARTS, WATER_PASSIVES, prices)
    tiers["water"] = (w_rows, w_total, w_pts, 0.0,
                      "不单独打板：主板 J4 插两根导线即可，导线约 ¥3")

    c_rows, c_total, c_pts = build(CO2_PARTS, CO2_PASSIVES, prices)
    c_smd_pts = c_pts - 8
    tiers["co2"] = (c_rows, c_total, c_pts,
                    50.0 + c_smd_pts * 5 * SOLDER + c_total * 5 + 2.0 + 20.0,
                    "可选扩展：真 CO2 ppm（STCC4，自焊 J1 排针）")

    w6_rows, w6_total, w6_pts = build(WIFI6_PARTS, PASSIVES, prices)
    w6_smd_pts = w6_pts - (4 + 8 + 2)
    tiers["base_wifi6"] = (w6_rows, w6_total, w6_pts,
                           50.0 + w6_smd_pts * 5 * SOLDER + w6_total * 5
                           + 4.0 + 180.0,
                           "WiFi 6 原生（ESP32-C6），WiFi 6/7 路由器免配置")

    t_rows, t_total, t_pts = build(THERMO_PARTS, THERMO_PASSIVES, prices)
    t_smd_pts = t_pts - 4
    tiers["thermo"] = (t_rows, t_total, t_pts,
                       50.0 + t_smd_pts * 5 * SOLDER + t_total * 5 + 3.0 + 160.0,
                       "独立产品：只测温湿度，板框 50x32（带屏）/30x26（无屏）")

    for k in ("base", "gas", "water", "co2", "base_wifi6", "thermo"):
        write_csv(k, tiers[k][0])

    # ---------------- 位号对账（硬门禁）
    expect = netlist_refs()
    ref_ok = True
    if expect is None:
        print("\n[跳过] 没有 hardware/out/netlist.json，无法对账位号")
    else:
        for k in SAME_PCB:
            miss, extra = check_refs(tiers[k][0], k, expect)
            if miss or extra:
                ref_ok = False
                print(f"\n[x] {k} 位号与网表不符")
                if miss:
                    print(f"    网表有、BOM 漏: {miss}")
                if extra:
                    print(f"    BOM 有、板上没有: {extra}")
            else:
                print(f"[OK] {k} 位号与网表一致（{len(expect)} 个）")
        # 空位号是下单致命伤，单独查一遍
        blank = [r["comment"] for r in tiers["base"][0]
                 if not r["designators"]]
        if blank:
            ref_ok = False
            print(f"\n[x] base 有空位号的行（嘉立创会匹配失败）: {blank}")
        else:
            print("[OK] base 每行都有位号")

    print("\n" + "=" * 74)
    print(f"{'档位':<12}{'元件/板':>10}{'焊点':>7}{'5片PCBA':>12}{'单套':>10}")
    print("=" * 74)
    for k in ("base", "base_wifi6", "gas", "co2", "thermo", "water"):
        _r, t, p, n, _note = tiers[k]
        print(f"{k:<12}{t:>10.2f}{p:>7}{n:>12.2f}{n / 5:>10.2f}")
    print("=" * 74)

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
        "smt": {"engineering_fee": 50.0, "solder_per_point": SOLDER,
                "boards": 5},
        "ref_check": ("pass" if ref_ok else "fail") if expect else "skipped",
        "boards": {},
        "outbuy": [{"item": n, "price": p, "note": d} for n, p, d in outbuy],
        "outbuy_total": round(ob, 2),
    }
    for k in ("base", "base_wifi6", "gas", "co2", "thermo", "water"):
        rows, t, p, n, note = tiers[k]
        refs = []
        for r in rows:
            refs.extend(d for d in r["designators"].split(",") if d)
        rep["boards"][k] = {
            "per_board": round(t, 2),
            "points": p,
            "pcba_5": round(n, 2),
            "per_unit": round(n / 5, 2),
            "parts": len(refs),
            "refs": refs,
            "note": note,
        }
    json.dump(rep, open(os.path.join(BASE, "costs.json"), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=2)
    print("\n成本报告 -> bom/costs.json")

    if not ref_ok:
        print("\n位号对账失败，BOM 不能用于下单。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
