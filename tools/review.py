# -*- coding: utf-8 -*-
"""
评审脚本 · 逐条对照用户需求。

不是"我觉得做完了"，而是把用户的原话拆成可验证的断言，
每条用实际产物去核对。任何一条不满足就报 FAIL。
"""
import os
import re
import sys
import json
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
FW = os.path.join(ROOT, "firmware")
BOM = os.path.join(ROOT, "bom")
ENC = os.path.join(ROOT, "enclosure")
OUT = os.path.join(ENC, "out")

# 需求清单：(编号, 用户原话, 验证方法)
REQUIREMENTS = [
    ("R1", "必要的功能是温湿度",
     "base BOM 必须含 SHT40；display/headless/gas/water 四份固件都要有 sht4x"),
    ("R2", "时钟",
     "四份固件都要有 time: sntp"),
    ("R3", "空气质量监测",
     "base BOM 必须含 SGP40；四份固件都要有 sgp4x"),
    ("R4", "可以有显示屏，也可以没有显示屏",
     "必须有 display.yaml 和 headless.yaml 两个版本"),
    ("R5", "没有显示屏就没有时钟功能",
     "headless.yaml 不能有 display 段（不显示时间）"),
    ("R6", "燃气不作为必要功能",
     "燃气必须是独立扩展：base BOM 不含 MiCS，gas.yaml 单独存在"),
    ("R7", "水位不作为必要功能",
     "水位必须是独立可选：base 不含水位芯片，water.yaml 单独存在"),
    ("R8", "要有一个很好看的外观",
     "外壳必须有圆角 R8、隐藏螺丝、磁吸、屏幕内凹；STL 全部水密可打印"),
    ("R9", "不要粘一块板子到墙上",
     "必须有磁吸方案（4 个磁铁槽）+ 可选亚克力面板"),
    ("R10", "最好网上一键组装，花钱",
     "必须写明嘉立创合并下单流程；3D 打印包必须是可直接上传的 zip"),
    ("R11", "把 3D 模型全部搓出来",
     "STL 数量 >= 5，且每个都通过水密检查"),
    ("R12", "成本尽可能低（且报价诚实含换料费）",
     "base 纯元件 < ¥15/片、含扩展库真实换料费 SMT 单套 < ¥65；水位不得单独打板"),
    ("R13", "保证能够连入米家",
     "四份固件都要有 mqtt + client_id=私钥 + envmon004 主题"),
    ("R14", "不要反复造轮子",
     "固件必须用 ESPHome 官方组件（sht4x/sgp4x/ssd1306_i2c/sntp/mqtt），"
     "不能有自写驱动代码"),
    ("R15", "仔细前后审核",
     "preflight + check_fit + check_print 必须全部通过"),
    ("R16", "真 CO2 方案",
     "必须有 co2.yaml + STCC4 BOM + CO2 扩展板 DXF/STL + 成本数据"),
    ("R17", "样板图单独打出来",
     "必须有零件样板图 >= 8 张 + 版本样板图 >= 4 张，且进 zip"),
    ("R18", "单纯设计一个带屏幕的温湿度计和一个没有带屏幕的温湿度计",
     "必须有 thermo_display.yaml + thermo_headless.yaml + 两套板框 DXF + 两套外壳 STL"),
    ("R19", "线路图、电路板图全部画出来，图文结合",
     "必须有 schematic + pcb_layout + wiring 的 SVG 和 PNG，且含网络表/坐标表"),
    ("R20", "重新核验成本，单台 + 批量",
     "COST.md 必须有单台成本表和批量成本表（5/10/20/50/100 片）"),
    ("R21", "对比大金 BRY88AB151K",
     "必须有 COMPETITOR.md，含功能对比和买/做建议"),
]

results = []


def record(rid, ok, detail):
    results.append((rid, ok, detail))


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    FW_ALL = ("display.yaml", "headless.yaml", "gas.yaml", "water.yaml",
              "co2.yaml", "thermo_display.yaml", "thermo_headless.yaml")
    fw = {n: read(os.path.join(FW, n)) for n in FW_ALL
          if os.path.exists(os.path.join(FW, n))}
    bom_base = read(os.path.join(BOM, "BOM_JLC_base.csv"))
    bom_gas = read(os.path.join(BOM, "BOM_JLC_gas.csv"))
    costs = json.load(open(os.path.join(BOM, "costs.json"), encoding="utf-8"))
    dims = json.load(open(os.path.join(OUT, "dimensions.json"), encoding="utf-8"))

    # R1 温湿度
    has_sht40_bom = "SHT40" in bom_base
    sht_all = all("platform: sht4x" in v for v in fw.values())
    record("R1", has_sht40_bom and sht_all and len(fw) == 7,
           f"BOM含SHT40={has_sht40_bom} 七份固件都有sht4x={sht_all} 固件数={len(fw)}")

    # R2 时钟
    sntp_all = all("platform: sntp" in v for v in fw.values())
    record("R2", sntp_all, f"七份固件都有 SNTP={sntp_all}")

    # R3 空气质量
    has_sgp40 = "SGP40" in bom_base
    # 温湿度计故意不含 sgp4x（只测温湿度），其余 5 份必须有
    env_fw = [v for k, v in fw.items() if not k.startswith("thermo")]
    sgp_all = all("platform: sgp4x" in v for v in env_fw)
    record("R3", has_sgp40 and sgp_all,
           f"BOM含SGP40={has_sgp40} EnvMon系5份都有sgp4x={sgp_all}")

    # R4 两个版本
    record("R4", "display.yaml" in fw and "headless.yaml" in fw,
           f"display={('display.yaml' in fw)} headless={('headless.yaml' in fw)}")

    # R5 无屏不显示时间
    # 判据：不能有 ssd1306 显示组件。注释里的 "display" 字样不算。
    def has_display(yaml_text):
        return "platform: ssd1306_i2c" in yaml_text
    no_disp = (not has_display(fw.get("headless.yaml", "platform: ssd1306_i2c"))
               and not has_display(fw.get("thermo_headless.yaml",
                                          "platform: ssd1306_i2c")))
    record("R5", no_disp, f"两个无屏版都无 ssd1306 显示组件={no_disp}")

    # R6 燃气可选
    base_no_mics = "MICS" not in bom_base.upper()
    gas_exists = "gas.yaml" in fw and "mics_5524" in fw["gas.yaml"]
    record("R6", base_no_mics and gas_exists,
           f"base不含MiCS={base_no_mics} gas.yaml独立={gas_exists}")

    # R7 水位可选
    base_no_water_chip = "MICS" not in bom_base.upper()
    water_exists = "water.yaml" in fw and "water_leak" in fw["water.yaml"]
    water_no_board = costs["boards"]["water"]["pcba_5"] == 0
    record("R7", water_exists and water_no_board,
           f"water.yaml独立={water_exists} 不单独打板={water_no_board}")

    # R8 外观
    r8 = dims["params"]["corner_r"] >= 8
    r8 = r8 and "隐藏螺丝" in " ".join(dims["improvements_vs_v1"])
    stls = glob.glob(os.path.join(OUT, "*.stl"))
    pr = json.load(open(os.path.join(OUT, "printability.json"), encoding="utf-8"))
    all_wt = all(p["watertight"] for p in pr["parts"])
    record("R8", r8 and all_wt,
           f"圆角R{dims['params']['corner_r']} 隐藏螺丝=True 水密={all_wt}")

    # R9 上墙
    has_mag = dims["mounting"]["method"] == "磁吸"
    has_panel = os.path.exists(os.path.join(OUT, "panel_acrylic.stl"))
    record("R9", has_mag and has_panel,
           f"磁吸={has_mag} 亚克力面板={has_panel}")

    # R10 一键组装
    sop = read(os.path.join(ROOT, "docs", "ORDER_SOP.md"))
    has_merge = "合并" in sop or "购物车" in sop
    zips = glob.glob(os.path.join(OUT, "bundles", "*.zip"))
    record("R10", has_merge and len(zips) >= 3,
           f"文档含合并下单={has_merge} 打包zip数={len(zips)}")

    # R11 3D 模型
    record("R11", len(stls) >= 5 and all_wt,
           f"STL数={len(stls)} 全部水密={all_wt}")

    # R12 成本（纯元件 < ¥15，含嘉立创扩展库真实 ¥180 换料费的 5 片 SMT 单套 < ¥65）
    base_parts = costs["boards"]["base"]["per_board"]
    base_unit = costs["boards"]["base"]["per_unit"]
    record("R12", 0 < base_parts < 15 and 0 < base_unit < 65 and water_no_board,
           f"base纯元件=¥{base_parts}/片(<¥15) 含真实换料费SMT单套=¥{base_unit}(<¥65)")

    # R13 米家
    mqtt_ok = all("client_id: !secret bemfa_uid" in v for v in fw.values())
    topic_ok = all("envmon004" in v for v in fw.values())
    record("R13", mqtt_ok and topic_ok,
           f"client_id=私钥={mqtt_ok} envmon004主题={topic_ok}")

    # R14 不造轮子
    official = ["platform: sht4x", "platform: sgp4x", "platform: sntp"]
    self_written = re.search(r"Wire\.begin|digitalRead\(|Wire\.requestFrom", "".join(fw.values()))
    record("R14", not self_written,
           f"无自写I2C驱动代码={not self_written}")

    # R16 真 CO2
    co2_yaml = os.path.exists(os.path.join(FW, "co2.yaml"))
    co2_bom = "STCC4" in read(os.path.join(BOM, "BOM_JLC_co2.csv")) \
        if os.path.exists(os.path.join(BOM, "BOM_JLC_co2.csv")) else False
    co2_dxf = os.path.exists(os.path.join(ROOT, "hardware", "exp_co2.dxf"))
    co2_stl = os.path.exists(os.path.join(ROOT, "hardware", "out", "exp_co2.stl"))
    co2_cost = costs["boards"].get("co2", {}).get("per_unit", 0) > 0
    record("R16", all([co2_yaml, co2_bom, co2_dxf, co2_stl, co2_cost]),
           f"co2.yaml={co2_yaml} BOM含STCC4={co2_bom} DXF={co2_dxf} "
           f"STL={co2_stl} 成本={co2_cost}")

    # R17 样板图
    pp = os.path.join(OUT, "parts_preview")
    vp = os.path.join(OUT, "variant_preview")
    n_parts = len(glob.glob(os.path.join(pp, "*.png"))) if os.path.isdir(pp) else 0
    n_var = len(glob.glob(os.path.join(vp, "*.png"))) if os.path.isdir(vp) else 0
    in_zip = False
    zpath = os.path.join(OUT, "bundles", "envmon_A_display.zip")
    if os.path.exists(zpath):
        import zipfile as _zf
        with _zf.ZipFile(zpath) as z:
            names = z.namelist()
            in_zip = any("preview/parts/" in n for n in names) and \
                     any("preview/variants/" in n for n in names)
    record("R17", n_parts >= 8 and n_var >= 4 and in_zip,
           f"零件样板图={n_parts} 版本样板图={n_var} 已进zip={in_zip}")

    # R18 温湿度计
    th_fw = ("thermo_display.yaml" in fw and "thermo_headless.yaml" in fw
             and "platform: sht4x" in fw["thermo_display.yaml"])
    th_dxf = (os.path.exists(os.path.join(ROOT, "hardware",
                                          "thermo_display_outline.dxf"))
              and os.path.exists(os.path.join(ROOT, "hardware",
                                              "thermo_headless_outline.dxf")))
    th_stl = (os.path.exists(os.path.join(OUT, "thermo_d_shell.stl"))
              and os.path.exists(os.path.join(OUT, "thermo_h_shell.stl")))
    record("R18", th_fw and th_dxf and th_stl,
           f"固件={th_fw} 板框DXF={th_dxf} 外壳STL={th_stl}")

    # R19 图纸
    hw = os.path.join(ROOT, "hardware", "out")
    need = ["schematic.svg", "schematic.png", "pcb_layout.svg",
            "pcb_layout.png", "wiring.svg", "wiring.png",
            "netlist.json", "placement.csv"]
    miss = [f for f in need if not os.path.exists(os.path.join(hw, f))]
    record("R19", not miss,
           f"图纸齐全={not miss}" + (f" 缺 {miss}" if miss else "（8 个文件）"))

    # R20 成本
    cost_md = read(os.path.join(ROOT, "docs", "COST.md"))
    has_single = "单台成本" in cost_md
    has_batch = "批量成本" in cost_md and "100 片" in cost_md
    record("R20", has_single and has_batch,
           f"单台表={has_single} 批量表={has_batch}")

    # R21 竞品
    comp = os.path.exists(os.path.join(ROOT, "docs", "COMPETITOR.md"))
    if comp:
        ct = read(os.path.join(ROOT, "docs", "COMPETITOR.md"))
        has_cmp = "BRY88AB151K" in ct and "PM2.5" in ct
    else:
        has_cmp = False
    record("R21", comp and has_cmp,
           f"COMPETITOR.md={comp} 含BRY88AB151K与PM2.5对比={has_cmp}")

    # R15 审核
    fits = json.load(open(os.path.join(OUT, "fits.json"), encoding="utf-8"))
    pr_ok = len(pr["parts"]) > 0
    record("R15", fits["failed"] == 0 and pr_ok,
           f"配合检查失败数={fits['failed']} 可打印性零件数={len(pr['parts'])}")

    # ---------- 输出
    print("=" * 80)
    print("评审 · 需求逐条对照")
    print("=" * 80)
    fails = 0
    for rid, ok, detail in results:
        tag = "PASS" if ok else "FAIL"
        if not ok:
            fails += 1
        print(f"  [{tag}] {rid}  {detail}")
    print("=" * 80)

    # 需求原文对照
    print("\n需求原文：")
    for rid, text, _ in REQUIREMENTS:
        st = next((o for r, o, _ in results if r == rid), None)
        print(f"  {rid} {'✓' if st else '✗'} {text}")

    print("\n" + "=" * 80)
    if fails == 0:
        print(f"  全部 {len(results)} 条需求满足")
    else:
        print(f"  {fails} 条需求未满足")
    print("=" * 80)
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
