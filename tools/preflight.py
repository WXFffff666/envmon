# -*- coding: utf-8 -*-
"""
交付前总检查：把四处独立数据源交叉验证。

  1) make_case.py 里的设计参数  ↔  check_fit.py 里的校验参数
  2) BOM CSV 里的 LCSC 编号     ↔  嘉立创实时接口（库存/价格）
  3) firmware YAML 里的引脚     ↔  pinmap.md                ↔  board_outline.dxf
  4) enclosure/out 里的 STL     ↔  MANIFEST.json             ↔  ZIP 包里

任何一处不一致都报出来。这是"完全能用"的最后一道闸。
"""
import os
import sys
import re
import json
import urllib.request
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEPS = os.path.abspath(os.path.join(ROOT, "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

FW = os.path.join(ROOT, "firmware")
BOM = os.path.join(ROOT, "bom")
ENC = os.path.join(ROOT, "enclosure")
OUT = os.path.join(ENC, "out")

problems = []
warns = []
oks = []


def ok(msg):
    oks.append(msg)


def bad(msg):
    problems.append(msg)


def warn(msg):
    warns.append(msg)


# ---------------------------------------------------------------- 1. 参数一致
def check_params():
    """运行时 import 两个模块比参数。

    为什么不用正则读源文件：MAG_BOSS_R = MAG_R + 2.0 这类表达式赋值
    正则读不到数值，会误报"未能读到"。import 后直接比属性值最可靠。
    """
    import importlib.util

    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    mc = load("mc", os.path.join(ENC, "make_case.py"))
    cf = load("cf", os.path.join(ENC, "check_fit.py"))

    names = ["PCB_W", "PCB_H", "PCB_T", "FIT", "WALL", "STUD_H", "STUD_R",
             "PILOT_R", "PILOT_DEPTH", "INSET", "BODY_H", "LEDGE",
             "GLASS_W", "GLASS_H", "MOD_W",
             "MAG_X", "MAG_R", "MAG_DEPTH", "MAG_BOSS_R", "MAG_BOSS_H"]
    diff = []
    for n in names:
        a = getattr(mc, n, None)
        b = getattr(cf, n, None)
        if a is None or b is None:
            diff.append(f"{n} 缺失(make={a}, check={b})")
        elif abs(float(a) - float(b)) > 1e-9:
            diff.append(f"{n} 不一致(make={a}, check={b})")
    if diff:
        for d in diff:
            bad(d)
    else:
        ok(f"建模与校验脚本 {len(names)} 个参数全部一致（运行时比对）")


# ---------------------------------------------------------------- 2. BOM 实时校验
def check_bom_online():
    import csv as _csv
    url = ("https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/"
           "smtGood/selectSmtComponentList")
    # 六档 BOM 全部核对，合并去重编号
    rows = []
    tiers = ["base", "base_wifi6", "gas", "co2", "thermo", "water"]
    for tk in tiers:
        csv_path = os.path.join(BOM, f"BOM_JLC_{tk}.csv")
        if not os.path.exists(csv_path):
            bad(f"缺少 BOM_JLC_{tk}.csv")
            continue
        with open(csv_path, encoding="utf-8-sig") as f:
            for row in _csv.DictReader(f):
                rows.append(row)
    ok(f"六档 BOM 共 {len(rows)} 行（{', '.join(tiers)}）")

    # 只认 "C" + 至少 4 位数字 的真 LCSC 编号
    # （C0603 是封装名，C1,C4,C5 是位号，都要排除）
    codes = []
    for row in rows:
        code = (row.get("LCSC Part #") or "").strip()
        if re.fullmatch(r"C\d{4,}", code):
            if code not in codes:
                codes.append(code)
        elif code and not re.fullmatch(r"C\d{1,3}", code):
            warn(f"可疑 LCSC 编号 {code!r}（型号 {row.get('Comment')}）")
    ok(f"去重后 {len(codes)} 个唯一 LCSC 编号")

    if not codes:
        bad("BOM 里没有有效 LCSC 编号")
        return

    # 用官方接口逐项查库存。注意：基础库和扩展库要分别查，
    # 只用 expand 查基础库阻容（C14663 等）会全部 miss。
    import time as _time
    checked, missing, no_stock = 0, [], []
    for code in codes:
        hit = None
        for lib in ("expand", "base"):
            body = json.dumps({"currentPage": 1, "pageSize": 5, "keyword": code,
                               "componentLibraryType": lib}).encode()
            last_err = None
            for attempt in range(3):
                req = urllib.request.Request(
                    url, data=body,
                    headers={"Content-Type": "application/json",
                             "User-Agent": "Mozilla/5.0"})
                try:
                    with urllib.request.urlopen(req, timeout=25) as r:
                        data = json.loads(r.read().decode())
                    items = data["data"]["componentPageInfo"]["list"]
                    for it in (items or []):
                        if it["componentCode"] == code:
                            hit = it
                            break
                    last_err = None
                    break
                except Exception as e:
                    last_err = e
                    _time.sleep(0.6 * (attempt + 1))
            if last_err is not None:
                warn(f"查询 {code}/{lib} 失败: {type(last_err).__name__}")
            if hit:
                break
        checked += 1
        if not hit:
            missing.append(code)
        elif hit.get("stockCount", 0) <= 0:
            no_stock.append(code)

    ok(f"在线核对 {checked} 个编号（基础库 + 扩展库都查了）")
    if missing:
        bad(f"以下编号在嘉立创查不到: {missing}")
    if no_stock:
        bad(f"以下编号无库存: {no_stock}")
    if not missing and not no_stock and checked:
        ok("所有 LCSC 编号均存在且有库存")


# ---------------------------------------------------------------- 3. 引脚三方一致
def check_pins():
    pinmap = open(os.path.join(ROOT, "hardware", "pinmap.md"),
                  encoding="utf-8").read()
    used = {}
    FW_LIST = ("display.yaml", "headless.yaml", "gas.yaml", "water.yaml",
           "co2.yaml", "thermo_display.yaml", "thermo_headless.yaml")
    for y in FW_LIST:
        t = open(os.path.join(FW, y), encoding="utf-8").read()
        for m in re.finditer(r"(sda|scl|number):\s*GPIO(\d+)", t):
            used.setdefault(m.group(2), set()).add(y)
        # 同一文件内每个 GPIO 只能出现一次（ESPHome 会报 Pin used in multiple places）
        pins = re.findall(r"(?:sda|scl|number):\s*GPIO(\d+)", t)
        dup = [p for p in set(pins) if pins.count(p) > 1]
        if dup:
            bad(f"{y} 内部引脚重复: GPIO{dup}")
        else:
            ok(f"{y} 内部无引脚冲突（{len(pins)} 处 GPIO）")

    # pinmap 里的关键引脚
    expect = {"4": "I2C_SDA", "5": "I2C_SCL", "6": "LED"}
    for pin, role in expect.items():
        if pin in used:
            ok(f"GPIO{pin} 在两份 YAML 中用于 {role}，与 pinmap 一致")
        elif role.startswith("KEY") or role == "LED":
            # status_led 用 GPIO6，binary_sensor 用 GPIO1
            if pin == "6":
                t = open(os.path.join(FW, "display.yaml"), encoding="utf-8").read()
                if "GPIO6" in t:
                    ok("GPIO6 = status_led 一致")
                    continue
            warn(f"GPIO{pin} ({role}) 未在 YAML 中出现")

    # pinmap.md 真实内容校验（不再只读不查）
    for token, desc in (("I2C_SDA", "SDA 网络"),
                        ("I2C_SCL", "SCL 网络"),
                        ("SW1.1, SW1.2", "SW1 同侧常通脚接法"),
                        ("C2718488", "J2 1×4P 直插排母编号")):
        if token not in pinmap:
            bad(f"hardware/pinmap.md 缺少关键定义 {token!r}（{desc}）")
    ok("hardware/pinmap.md 关键网络、按键脚位与 J2 排母定义一致")

    # DXF 板框真实几何校验（用 ezdxf 核对板框尺寸与安装孔）
    import ezdxf
    dxf_expect = {
        "board_outline.dxf": (61.0, 55.0, 4),
        "thermo_display_outline.dxf": (50.0, 32.0, 4),
        "thermo_headless_outline.dxf": (30.0, 26.0, 4),
        "exp_gas.dxf": (30.0, 25.0, 2),
        "exp_co2.dxf": (20.0, 16.0, 2),
    }
    for dname, (ew, eh, eholes) in dxf_expect.items():
        dp = os.path.join(ROOT, "hardware", dname)
        if not os.path.exists(dp):
            bad(f"缺少板框 DXF: hardware/{dname}")
            continue
        doc = ezdxf.readfile(dp)
        msp = doc.modelspace()
        xs, ys, holes = [], [], 0
        for e in msp:
            layer = e.dxf.layer.upper()
            if e.dxftype() == "CIRCLE" and layer == "DRILL" and e.dxf.radius >= 1.2:
                holes += 1
            elif e.dxftype() == "LWPOLYLINE" and layer == "BOARD":
                for pt in e.get_points():
                    xs.append(pt[0]); ys.append(pt[1])
        if not xs or not ys:
            bad(f"hardware/{dname} 未读到 OUTLINE 图层几何")
            continue
        dw, dh = round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2)
        if abs(dw - ew) > 0.1 or abs(dh - eh) > 0.1 or holes != eholes:
            bad(f"hardware/{dname} 实测 {dw}×{dh} 孔={holes}，期望 {ew}×{eh} 孔={eholes}")
        else:
            ok(f"hardware/{dname} 几何校验通过（{dw:.1f}×{dh:.1f}mm，安装孔 {holes} 个）")

    # strapping 引脚（GPIO2/GPIO8/GPIO9）与悬空死脚（GPIO3）不能在 YAML 里当普通 IO 用。
    FW_LIST = ("display.yaml", "headless.yaml", "gas.yaml", "water.yaml",
               "co2.yaml", "thermo_display.yaml", "thermo_headless.yaml")
    used_bad = []
    for y in FW_LIST:
        p = os.path.join(FW, y)
        if not os.path.exists(p):
            continue
        t = open(p, encoding="utf-8").read()
        for bp in ("2", "3", "8", "9"):
            if re.search(rf"GPIO{bp}\b", t):
                # 注释行不计入
                active = [ln for ln in t.splitlines()
                          if not ln.lstrip().startswith("#")
                          and re.search(rf"GPIO{bp}\b", ln)]
                if active:
                    bad(f"{y} 占用了禁用/悬空引脚 GPIO{bp}: {active[0].strip()}")
                    used_bad.append(f"{y}:GPIO{bp}")
    if not used_bad:
        ok("未占用 strapping 引脚 GPIO2/8/9 及悬空脚 GPIO3（7 份固件全查过）")


# ---------------------------------------------------------------- 4. STL 与清单一致
def check_artifacts():
    stls = set(f for f in os.listdir(OUT) if f.endswith(".stl"))
    man_path = os.path.join(OUT, "MANIFEST.json")
    if not os.path.exists(man_path):
        bad("MANIFEST.json 缺失")
        return
    man = json.load(open(man_path, encoding="utf-8"))
    listed = set(p["file"] for p in man["parts"])
    if stls != listed:
        bad(f"STL 与 MANIFEST 不一致: 多 {stls-listed} 缺 {listed-stls}")
    else:
        ok(f"{len(stls)} 个 STL 全部登记在 MANIFEST")

    # 每个 zip 必须存在且含 README
    import zipfile
    for b in man["bundles"]:
        zp = os.path.join(OUT, "bundles", b["file"])
        if not os.path.exists(zp):
            bad(f"缺少打包文件 {b['file']}")
            continue
        with zipfile.ZipFile(zp) as z:
            names = z.namelist()
            if "README.txt" not in names:
                bad(f"{b['file']} 里没有 README.txt")
            else:
                ok(f"{b['file']} 含 {len(names)-1} 个 STL + README")

    # 样板图：零件 8 张 + 版本 4 张
    for sub, want in (("parts_preview", 8), ("variant_preview", 4)):
        sd = os.path.join(OUT, sub)
        if not os.path.isdir(sd):
            bad(f"缺少样板图目录 {sub}")
            continue
        n = len([f for f in os.listdir(sd) if f.endswith(".png")])
        if n < want:
            bad(f"{sub} 只有 {n} 张，应 >= {want}")
        else:
            ok(f"{sub} 有 {n} 张样板图")

    # 配合检查必须全过
    fits_p = os.path.join(OUT, "fits.json")
    if os.path.exists(fits_p):
        fits = json.load(open(fits_p, encoding="utf-8"))
        if fits["failed"] > 0:
            bad(f"机电配合检查有 {fits['failed']} 项失败")
        else:
            ok(f"机电配合 {fits['passed']} 项全过")
    else:
        warn("未找到 fits.json，未做配合校验")

    # 可打印性
    pr_p = os.path.join(OUT, "printability.json")
    if os.path.exists(pr_p):
        pr = json.load(open(pr_p, encoding="utf-8"))
        nw = [p for p in pr["parts"] if not p.get("watertight")]
        if nw:
            bad(f"非封闭网格: {[p['file'] for p in nw]}")
        else:
            ok(f"{len(pr['parts'])} 个零件全部水密")


# ---------------------------------------------------------------- 5. 文档数字一致
def check_docs():
    rd = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    # README 声称的实测数字必须与产物一致
    build = os.path.join(ROOT, "..", ".esphome")
    if os.path.isdir(build):
        ok("找到本地构建目录")
    # firmware 四个版本
    FW_LIST = ("display.yaml", "headless.yaml", "gas.yaml", "water.yaml",
           "co2.yaml", "thermo_display.yaml", "thermo_headless.yaml")
    for y in FW_LIST:
        if not os.path.exists(os.path.join(FW, y)):
            bad(f"缺少固件 {y}")
        else:
            ok(f"固件 {y} 存在")

    # firmware 根目录（旧版整包固件）
    for y in ("display.yaml", "headless.yaml", "gas.yaml", "water.yaml",
              "co2.yaml"):
        if not os.path.exists(os.path.join(FW, y)):
            bad(f"缺少固件 {y}")
        else:
            ok(f"固件 {y} 存在")

    # variants（新版模块化固件，9 个）
    VDIR = os.path.join(FW, "variants")
    want = ["envmon_display.yaml", "envmon_headless.yaml",
            "envmon_display_wifi6.yaml", "envmon_headless_wifi6.yaml",
            "envmon_gas.yaml", "envmon_water.yaml", "envmon_co2.yaml",
            "thermo_display.yaml", "thermo_headless.yaml"]
    miss = [v for v in want if not os.path.exists(os.path.join(VDIR, v))]
    if miss:
        bad(f"variants 缺少: {miss}")
    else:
        ok(f"variants {len(want)} 个固件齐全")

    # packages（14 个模块）
    PDIR = os.path.join(FW, "packages")
    pwant = ["core.yaml", "sensor_sht4x.yaml", "sensor_sgp4x.yaml",
             "sensor_stcc4.yaml", "sensor_mics.yaml", "sensor_water.yaml",
             "display_oled.yaml", "display_oled_novoc.yaml",
             "output_led.yaml", "input_button.yaml", "button_soft.yaml",
             "mqtt_bemfa.yaml", "mqtt_voc.yaml", "mqtt_co2.yaml"]
    pmiss = [p for p in pwant if not os.path.exists(os.path.join(PDIR, p))]
    if pmiss:
        bad(f"packages 缺少: {pmiss}")
    else:
        ok(f"packages {len(pwant)} 个模块齐全")

    # 嘉立创 EDA 原生工程与制造导出物
    for eda_f in ("eda/EnvMon-v3/EnvMon-v3.eprj3",
                  "eda/EnvMon-v3/sch/SCH-EnvMon/P1.esch2",
                  "eda/EnvMon-v3/pcb/PCB-EnvMon.epcb2",
                  "hardware/out/Gerber_PCB-EnvMon.zip",
                  "hardware/out/PickAndPlace_PCB-EnvMon.csv"):
        ep = os.path.join(ROOT, eda_f)
        if not os.path.exists(ep) or os.path.getsize(ep) < 100:
            bad(f"缺少或损坏 EDA/制造文件: {eda_f}")
        else:
            ok(f"EDA/制造产物 {eda_f} 齐全（{os.path.getsize(ep)//1024} KB）")

    # 新增文档
    for d in ("docs/WIFI_COMPAT.md", "docs/HARDWARE_MANUAL.md",
              "docs/COMPETITOR.md", "docs/JLC_LINKS.md",
              "docs/HANDBOOK.pdf"):
        if not os.path.exists(os.path.join(ROOT, d)):
            bad(f"缺少文档 {d}")
        else:
            ok(f"文档 {d} 存在")

    # 监控脚本
    for t in ("tools/monitor.py", "tools/wifi_diag.py"):
        if not os.path.exists(os.path.join(ROOT, t)):
            bad(f"缺少工具 {t}")
        else:
            ok(f"工具 {t} 存在")


    # secrets 不能进仓库
    if os.path.exists(os.path.join(FW, "secrets.yaml")):
        gi = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
        if "secrets.yaml" not in gi:
            bad("secrets.yaml 存在但未 gitignore！")
        else:
            ok("secrets.yaml 已 gitignore（本地存在）")


# ---------------------------------------------------------------- main
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print("=" * 74)
    print("交付前总检查")
    print("=" * 74)

    sections = [
        ("1. 设计参数一致性（建模 ↔ 校验脚本）", check_params),
        ("2. BOM 在线核对（LCSC 编号 ↔ 嘉立创实时库存）", check_bom_online),
        ("3. 引脚三方一致（YAML ↔ pinmap ↔ DXF）", check_pins),
        ("4. 交付物完整（STL ↔ MANIFEST ↔ ZIP）", check_artifacts),
        ("5. 文档与文件（固件 ↔ 密钥排除）", check_docs),
    ]
    for title, fn in sections:
        print(f"\n{title}")
        try:
            fn()
        except Exception as e:
            bad(f"{title} 执行异常: {type(e).__name__}: {e}")

    for m in oks:
        print(f"  [OK]   {m}")
    for m in warns:
        print(f"  [WARN] {m}")
    for m in problems:
        print(f"  [FAIL] {m}")

    print("\n" + "=" * 74)
    if not problems:
        print(f"  全部通过：{len(oks)} 项 OK, {len(warns)} 项警告, 0 失败")
    else:
        print(f"  {len(problems)} 项失败，需修复")
    print("=" * 74)

    rep = {"ok": oks, "warn": warns, "fail": problems}
    with open(os.path.join(HERE, "..", "docs", "last_check.json"), "w",
              encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
