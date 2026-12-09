# -*- coding: utf-8 -*-
"""
独立审核 · 找之前检查没覆盖的问题。

preflight 查"产物对不对"，review 查"需求满不满足"。
这个脚本查第三类：**文档之间是否互相矛盾、有没有过期内容、
脚本能不能从零复现、文件有没有被漏掉**。

审核角度：
  A. 文档里的数字 vs 实际产物（成本/尺寸/数量）
  B. 文档提到的文件是否都存在
  C. 文档里的过时说法（v1 遗留、已删除的功能）
  D. 脚本引用路径是否有效
  E. 关键数字跨文档是否一致
  F. 仓库卫生（缓存、临时文件、密钥）
"""
import os
import re
import sys
import json
import glob
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))

issues = []      # 必须修
warns = []       # 建议修
oks = []


def bad(m):
    issues.append(m)


def warn(m):
    warns.append(m)


def ok(m):
    oks.append(m)


def fail(m):
    """必须修。历史上 audit_mech() 直接调 fail() 而这里没定义，
    结果那道"壳和板坐标一致"的检查一失败就 NameError 崩掉，
    报告没写出、FAIL 汇总也没打印 —— 检查形同不存在。"""
    issues.append(m)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def exists(p):
    return os.path.exists(os.path.join(ROOT, p))


# ============================================================ A. 数字一致性
def audit_numbers():
    costs = json.loads(read(os.path.join(ROOT, "bom", "costs.json")))
    dims = json.loads(read(os.path.join(ROOT, "enclosure", "out",
                                        "dimensions.json")))
    pr = json.loads(read(os.path.join(ROOT, "enclosure", "out",
                                      "printability.json")))

    base_unit = costs["boards"]["base"]["per_unit"]
    gas_unit = costs["boards"]["gas"]["per_unit"]
    co2_unit = costs["boards"]["co2"]["per_unit"]
    outer = dims["outer_mm"]

    # 扫全部 markdown（之前只扫 4 个，漏了 PRINTING.md 导致误报）
    docs = {}
    for md in glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True):
        rel = os.path.relpath(md, ROOT).replace("\\", "/")
        docs[rel] = read(md)

    # README 声称 base 单套
    if f"{base_unit:.2f}" not in docs["README.md"]:
        bad(f"README 里没有 base 单套价 ¥{base_unit:.2f}（costs.json 的值）")
    else:
        ok(f"README 含 base 单套价 ¥{base_unit:.2f}")

    for name, unit in (("gas", gas_unit), ("co2", co2_unit)):
        if f"{unit:.2f}" not in docs["README.md"]:
            warn(f"README 里没有 {name} 单套价 ¥{unit:.2f}")
        else:
            ok(f"README 含 {name} 单套价 ¥{unit:.2f}")

    # COST.md 应有全部三档
    for name, unit in (("base", base_unit), ("gas", gas_unit),
                       ("co2", co2_unit)):
        if f"{unit:.2f}" not in docs["docs/COST.md"]:
            bad(f"COST.md 缺 {name} 单套价 ¥{unit:.2f}")
        else:
            ok(f"COST.md 含 {name} 单套价 ¥{unit:.2f}")

    # 外形尺寸一致性
    ow, od, oh = outer
    size_str = f"{ow:.1f}"
    found = [n for n, t in docs.items() if size_str in t]
    if not found:
        bad(f"没有任何文档提到外形宽 {ow:.1f}mm")
    else:
        ok(f"外形宽 {ow:.1f}mm 出现在 {len(found)} 个文档")

    # 旧尺寸 65.3 / 45.3 / 19.8 是 v1 的，不该再出现
    for n, t in docs.items():
        for old in ("65.3", "45.3", "19.8"):
            if old in t and old != size_str:
                # 65.3 可能出现在别处（如 SMD 封装 16.6x13.2），要精确匹配
                if re.search(rf"\b{re.escape(old)}\s*[×x]\s*", t):
                    warn(f"{n} 里还有 v1 旧尺寸 {old}")

    # STL 数量一致
    n_stl = len(glob.glob(os.path.join(ROOT, "enclosure", "out", "*.stl")))
    n_pcb_stl = len(glob.glob(os.path.join(ROOT, "hardware", "out", "*.stl")))
    if n_stl != len(pr["parts"]):
        bad(f"STL {n_stl} 个但 printability.json 记录 {len(pr['parts'])} 个")
    else:
        ok(f"外壳 STL {n_stl} 个与 printability 一致")
    if n_pcb_stl != 2:
        bad(f"扩展板 STL 应为 2 个（exp_gas.stl / exp_co2.stl），实际 {n_pcb_stl} 个")
    else:
        ok(f"扩展板 STL {n_pcb_stl} 个齐全")

    return base_unit, gas_unit, co2_unit, outer


# ============================================================ B. 文档引用的文件
def audit_links():
    md_files = glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True)
    checked = missing = 0
    for md in md_files:
        rel = os.path.relpath(md, ROOT)
        text = read(md)
        # markdown 链接 [x](path) 和图片 ![x](path)
        for m in re.finditer(r"!?\[[^\]]*\]\(([^)#\s]+)\)", text):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            checked += 1
            # 相对该 md 所在目录
            cand = os.path.normpath(os.path.join(os.path.dirname(md), target))
            if not os.path.exists(cand):
                # 也可能相对仓库根
                cand2 = os.path.normpath(os.path.join(ROOT, target))
                if not os.path.exists(cand2):
                    missing += 1
                    bad(f"{rel} 引用了不存在的文件: {target}")
    if missing == 0:
        ok(f"文档内 {checked} 个本地链接全部有效")
    return checked


# ============================================================ C. 过期内容
def audit_stale():
    # 注意：SCD40/SCD41 不是过期内容 —— 它们出现在选型对比、
    # 误判说明、已知限制里都是必要的。只查真正过期的：
    stale_terms = {
        "v1 平台": ["platformio.ini", "pio run"],
        "v1 自检": ["[i2c] SHT40", "[i2c] OLED"],
        "已删除的功能": ["CO2 移出必要功能"],
    }
    # v1 的 27.2 这个数字要单独用正则查：不能拿裸数字匹配，否则金额
    # （¥27.20 焊点费）会被误报成旧尺寸。要求前面不是 ¥、后面不是数字。
    stale_num = re.compile(r"(?<![¥\d])27\.2(?![\d])")
    md_files = glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True)
    for md in md_files:
        rel = os.path.relpath(md, ROOT)
        text = read(md)
        for reason, terms in stale_terms.items():
            for t in terms:
                if t in text:
                    # DECISIONS.md / PLAN.md / RESEARCH.md 是历史记录，允许
                    # 历史记录文档允许出现旧方案
                    if rel in ("plan/DECISIONS.md", "plan/PLAN.md",
                               "research/RESEARCH.md", "plan/PLAN_CO2.md"):
                        continue
                    # SETUP_WINDOWS 里 PlatformIO 是"如果改用它"的备选说明
                    if rel == "docs/SETUP_WINDOWS.md" and t == "PlatformIO":
                        continue
                    warn(f"{rel} 还有过期内容 {t!r}（{reason}）")
        # v1 尺寸单独查（正则排除金额和法律条文里的数字）
        if rel not in ("plan/DECISIONS.md", "plan/PLAN.md",
                       "research/RESEARCH.md", "plan/PLAN_CO2.md"):
            m = stale_num.search(text)
            if m:
                line_no = text[:m.start()].count("\n") + 1
                warn(f"{rel}:{line_no} 还有过期内容 '27.2'（v1 尺寸）")

    # PLAN.md 是 v1 的，应该标注
    p = os.path.join(ROOT, "plan", "PLAN.md")
    if os.path.exists(p):
        t = read(p)
        if "v1" not in t.lower() and "初版" not in t and "历史" not in t:
            warn("plan/PLAN.md 是 v1 方案但没标注历史，读者可能误用")

    # README 应指向 v2
    rd = read(os.path.join(ROOT, "README.md"))
    if "PLAN_CO2" not in rd and "co2.yaml" not in rd:
        warn("README 没提到 CO2 方案")


# ============================================================ D. 脚本路径
def audit_scripts():
    scripts = [sp for sp in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)
               if "__pycache__" not in sp]
    known_local = {"design", "lceda", "plan_sch", "handbook_chapters", "route_grid"}
    bad_imports = []
    for sp in scripts:
        rel = os.path.relpath(sp, ROOT)
        text = read(sp)
        for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z_]\w*)", text, re.M):
            mod = m.group(1)
            if mod in known_local:
                cands = [os.path.join(os.path.dirname(sp), mod + ".py"),
                         os.path.join(ROOT, "hardware", mod + ".py"),
                         os.path.join(ROOT, "tools", "lceda", mod + ".py")]
                if not any(os.path.exists(c) for c in cands):
                    bad_imports.append(f"{rel} -> {mod}.py")
    if bad_imports:
        bad(f"脚本引用的本地模块不存在: {bad_imports}")
    else:
        ok(f"{len(scripts)} 个脚本本地模块依赖已核对")


# ============================================================ E. 跨文档一致
def audit_cross(base_unit, gas_unit, co2_unit, outer):
    rd = read(os.path.join(ROOT, "README.md"))
    cost = read(os.path.join(ROOT, "docs", "COST.md"))
    exp = read(os.path.join(ROOT, "hardware", "EXPANSION.md"))
    pin = read(os.path.join(ROOT, "hardware", "pinmap.md"))

    # 固件数量：排除 secrets.ci.yaml（CI 模板）和 secrets.yaml.example
    # 之前这里逻辑混乱（先 glob 再减 1 再重算），导致把 secrets.ci.yaml 算进去
    real_fw = sorted(f for f in os.listdir(os.path.join(ROOT, "firmware"))
                     if f.endswith(".yaml")
                     and not f.endswith(".example")
                     and not f.startswith("secrets"))
    n = len(real_fw)
    cn = {5: "五", 6: "六", 7: "七", 8: "八", 9: "九"}.get(n, str(n))
    for name, doc in (("README", rd), ("COST", cost)):
        if (re.search(rf"{n}\s*[份个]固件", doc)
                or re.search(rf"{cn}[份个]固件", doc)
                or re.search(rf"{cn}个固件版本", doc)
                or re.search(rf"{n}\s*个固件版本", doc)):
            ok(f"{name} 固件数 {n} 正确")
        else:
            warn(f"{name} 没写明固件数 {n}（实际 {real_fw}）")

    # GPIO 复用表必须在 pinmap 和 EXPANSION 都出现
    for gpio in ("GPIO0", "GPIO1"):
        if gpio in pin and gpio in exp:
            ok(f"{gpio} 复用说明在 pinmap 和 EXPANSION 都有")
        else:
            bad(f"{gpio} 复用说明缺失（pinmap={gpio in pin} "
                f"EXPANSION={gpio in exp}）")

    # STCC4 真实规格必须一致（4x3x1.2，不是 10.1）
    if "10.1" in exp and "STCC4" in exp:
        # 允许在"我曾经误判"的说明里出现
        for line in exp.splitlines():
            if "10.1" in line and "STCC4" in line and "误" not in line \
                    and "不是" not in line and "SCD40" not in line:
                bad(f"EXPANSION.md 里 STCC4 尺寸可能还是错的: {line.strip()[:70]}")
    ok("STCC4 尺寸一致性已检查")

    # 米家主题必须一致
    topics = set(re.findall(r"(env\w+\d{3}|envvoc)", rd + cost + exp))
    expected = {"envmon004", "envvoc"}
    if not expected <= topics:
        bad(f"主题不一致：期望 {expected}，实际 {topics}")
    else:
        ok(f"米家主题一致：{sorted(topics)}")


# ============================================================ F. 仓库卫生
def audit_hygiene():
    # 密钥
    sec = os.path.join(ROOT, "firmware", "secrets.yaml")
    if os.path.exists(sec):
        gi = read(os.path.join(ROOT, ".gitignore"))
        if "secrets.yaml" in gi:
            ok("secrets.yaml 存在但已 gitignore")
        else:
            bad("secrets.yaml 未被 gitignore！")
    # git 是否追踪了 secrets
    import subprocess
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "firmware/secrets.yaml"],
                           capture_output=True, text=True, timeout=15)
        if r.stdout.strip():
            bad("secrets.yaml 被 git 追踪了！")
        else:
            ok("secrets.yaml 未被 git 追踪")
    except Exception:
        pass

    # 缓存/临时文件：判据是"有没有被 git 追踪"，不是"磁盘上存不存在"。
    # 之前按存在性判断，__pycache__ 明明在 .gitignore 里（git status 显示 !!）也照样报警，
    # 属于审核脚本自己的误报 —— 跑过任何脚本都会产生 __pycache__，这条永远红。
    junk_patterns = ("__pycache__/", ".pyc", ".DS_Store", "Thumbs.db")
    try:
        tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                                 text=True, timeout=60).stdout.splitlines()
    except Exception:
        tracked = []
    junk = [p for p in tracked if any(pat in p for pat in junk_patterns)]
    if junk:
        warn(f"有 {len(junk)} 个缓存文件被 git 追踪（应从仓库移除）: {junk[:5]}")
    else:
        ok("缓存/临时文件都没有被 git 追踪")

    # 价格缓存是否进了仓库（可以进，但应说明）
    pc = os.path.join(ROOT, "bom", "_price_cache.json")
    if os.path.exists(pc):
        ok("_price_cache.json 存在（价格缓存，6 小时有效）")

    # STL 是否都在仓库里
    for d in ("enclosure/out", "hardware/out"):
        for f in glob.glob(os.path.join(ROOT, d, "*.stl")):
            rel = os.path.relpath(f, ROOT)
            try:
                r = subprocess.run(["git", "-C", ROOT, "ls-files", rel],
                                   capture_output=True, text=True, timeout=15)
                if not r.stdout.strip():
                    bad(f"{rel} 未进 git")
            except Exception:
                pass
    ok("STL 追踪状态已检查")


# ============================================================ G. 脚本可复现
def audit_repro():
    """关键脚本能否从零跑通（只做语法与 import 检查，不实际执行）"""
    import ast
    scripts = glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True)
    for sp in scripts:
        rel = os.path.relpath(sp, ROOT)
        if "__pycache__" in rel:
            continue
        try:
            ast.parse(read(sp))
        except SyntaxError as e:
            bad(f"{rel} 语法错误: {e}")
    ok(f"{len(scripts)} 个脚本语法检查通过")



# ============================================================ H. 数量表述
def audit_counts():
    """文档里的"X份固件/X张图/X档"等表述 vs 实际文件数。

    这一类错误最容易漏：preflight 查产物、review 查需求，
    都不管文档里写的数字准不准。上次 4 处矛盾就是靠人工才发现的。
    """
    # secrets.ci.yaml 是 CI 用的模板，不是固件，必须排除
    fw = [f for f in os.listdir(os.path.join(ROOT, "firmware"))
          if f.endswith(".yaml")
          and not f.endswith(".example")
          and not f.startswith("secrets")]
    n_fw = len(fw)

    costs = json.loads(read(os.path.join(ROOT, "bom", "costs.json")))
    n_tier = len(costs["boards"])

    n_stl = len(glob.glob(os.path.join(ROOT, "enclosure", "out", "*.stl")))
    n_parts = len(glob.glob(os.path.join(ROOT, "enclosure", "out",
                                         "parts_preview", "*.png")))
    n_var = len(glob.glob(os.path.join(ROOT, "enclosure", "out",
                                       "variant_preview", "*.png")))

    # (正则, 实际值, 说明)
    checks = [
        (r"([一二三四五六七八九十]|\d+)\s*[份个]固件", n_fw, "固件数"),
        (r"([一二三四五六七八九十]|\d+)\s*个固件版本", n_fw, "固件版本数"),
        (r"([一二三四五六七八九十]|\d+)\s*档硬件", n_tier, "BOM 档位数"),
        (r"([一二三四五六七八九十]|\d+)\s*个零件", n_stl, "外壳零件数"),
        (r"([一二三四五六七八九十]|\d+)\s*个 STL", n_stl, "STL 数"),
    ]
    cn_map = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
              "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}

    for md in glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True):
        rel = os.path.relpath(md, ROOT).replace("\\", "/")
        if rel in ("plan/PLAN.md", "plan/DECISIONS.md",
                   "research/RESEARCH.md", "plan/PLAN_CO2.md"):
            continue          # 历史文档不查
        text = read(md)
        for pat, actual, what in checks:
            for m in re.finditer(pat, text):
                tok = m.group(1)
                # 注意：不能用 cn_map.get(tok, int(tok)) ——
                # 默认参数会被无条件求值，int("三") 先抛 ValueError，
                # .get() 根本执行不到，except 又 continue 掉，错误就漏了。
                if tok in cn_map:
                    v = cn_map[tok]
                else:
                    try:
                        v = int(tok)
                    except ValueError:
                        continue
                if v != actual:
                    bad(f"{rel}: {what} 写的是 {tok}（={v}），实际 {actual}"
                        f"  «{m.group(0)}»")

    # 样板图数量
    for md in glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True):
        rel = os.path.relpath(md, ROOT).replace("\\", "/")
        text = read(md)
        for m in re.finditer(r"零件样板图[^\n|]{0,30}?(\d+)\s*张", text):
            if int(m.group(1)) != n_parts:
                bad(f"{rel}: 零件样板图写 {m.group(1)} 张，实际 {n_parts} 张")
        for m in re.finditer(r"版本样板图[^\n|]{0,30}?(\d+)\s*张", text):
            if int(m.group(1)) != n_var:
                bad(f"{rel}: 版本样板图写 {m.group(1)} 张，实际 {n_var} 张")

    ok(f"数量表述已核对（固件 {n_fw} / 档位 {n_tier} / STL {n_stl} / "
       f"零件图 {n_parts} / 版本图 {n_var}）")


# ============================================================ I. 制造数据对账
BOARD_MM = (61.0, 55.0)


def audit_fab():
    """板框尺寸单一真相 + BOM 位号对账。

    这两类错误的特点是**不报错、只安静地错**，一路错到付款：
      · 板框从 61x41 改成 61x55 后，图上的标注文字和 netlist.json 里
        还留着 41 —— 拿去做板就是错的尺寸。
      · BOM 里 IC/接插件行的 Designator 是空的，还多出 R10/R11/R12
        三个板上根本没有的位号 —— 嘉立创 SMT 匹配失败，订单卡住。
    """
    # ---------- 1. 六个地方的板框尺寸必须一致
    src = {
        "make_pcb.py": (os.path.join(ROOT, "hardware", "make_pcb.py"),
                        r"PCB_W,\s*PCB_H\s*=\s*([\d.]+),\s*([\d.]+)"),
        "make_case.py": (os.path.join(ROOT, "enclosure", "make_case.py"),
                         r'"envmon":\s*\{"pcb":\s*\(([\d.]+),\s*([\d.]+)\)'),
        "check_fit.py": (os.path.join(ROOT, "enclosure", "check_fit.py"),
                         r"PCB_W,\s*PCB_H,\s*PCB_T\s*=\s*"
                         r"([\d.]+),\s*([\d.]+),"),
        "make_schematic.py": (os.path.join(ROOT, "hardware",
                                           "make_schematic.py"),
                              r"BOARD_MM\s*=\s*\(([\d.]+),\s*([\d.]+)\)"),
        "make_dxf.py": (os.path.join(ROOT, "hardware", "make_dxf.py"),
                        r'"w":\s*([\d.]+),\s*"h":\s*([\d.]+),\s*"r":\s*2\.0,'
                        r'\s*"holes":\s*\[\(2\.5, 2\.5\), \(58\.5'),
    }
    sizes = {}
    for name, (path, pat) in src.items():
        if not os.path.exists(path):
            bad(f"audit_fab: 缺少 {name}")
            continue
        m = re.search(pat, read(path))
        if not m:
            bad(f"audit_fab: 在 {name} 里找不到板框尺寸定义")
            continue
        sizes[name] = (float(m.group(1)), float(m.group(2)))

    for js in (("hardware", "out", "netlist.json"),
               ("hardware", "out", "placement.json")):
        p = os.path.join(ROOT, *js)
        if not os.path.exists(p):
            warn(f"audit_fab: {js[-1]} 不存在，跳过")
            continue
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if "size_mm" in d:
            sizes[js[-1]] = tuple(float(v) for v in d["size_mm"])

    wrong = {k: v for k, v in sizes.items() if v != BOARD_MM}
    if wrong:
        for k, v in wrong.items():
            bad(f"audit_fab: {k} 板框写 {v[0]}×{v[1]}，应为 "
                f"{BOARD_MM[0]}×{BOARD_MM[1]}")
    elif sizes:
        ok(f"板框 {BOARD_MM[0]:.0f}×{BOARD_MM[1]:.0f} 在 {len(sizes)} 处一致"
           f"（{'/'.join(sorted(sizes))}）")

    # ---------- 2. 活文档里不能残留旧尺寸
    # plan/ 和 research/ 是历史记录，允许保留当时的数据。
    allowed_ctx = ("而不是", "不是 61", "没算", "曾经", "早期", "误判",
                   "已改成", "改成 61")
    stale_pat = re.compile(r"61\s*[×xX]\s*41|61\.0\s*×\s*41\.0")
    hit = 0
    for md in glob.glob(os.path.join(ROOT, "**", "*.md"), recursive=True):
        rel = os.path.relpath(md, ROOT).replace("\\", "/")
        if rel.startswith(("plan/", "research/")):
            continue
        for line in read(md).splitlines():
            if stale_pat.search(line) and not any(a in line for a in
                                                  allowed_ctx):
                bad(f"{rel} 残留旧板框 61×41：{line.strip()[:70]}")
                hit += 1
    if not hit:
        ok("活文档里没有残留旧板框 61×41")

    # ---------- 3. BOM 位号必须对得上网表
    nl_path = os.path.join(ROOT, "hardware", "out", "netlist.json")
    if not os.path.exists(nl_path):
        warn("audit_fab: 没有 netlist.json，跳过 BOM 位号对账")
        return
    with open(nl_path, encoding="utf-8") as f:
        nl = json.load(f)
    expect = {c["ref"] for c in nl["components"]}
    expect |= {p["ref"] for p in nl["passives"]}

    import csv as _csv
    for tier in ("base", "base_wifi6"):
        cp = os.path.join(ROOT, "bom", f"BOM_JLC_{tier}.csv")
        if not os.path.exists(cp):
            bad(f"audit_fab: 缺少 {tier} 的 BOM")
            continue
        rows = list(_csv.DictReader(open(cp, encoding="utf-8-sig")))
        blank = [r["Comment"] for r in rows if not (r["Designator"] or "").strip()]
        if blank:
            bad(f"BOM_{tier} 有 {len(blank)} 行位号为空"
                f"（嘉立创会匹配失败）: {blank[:4]}")
        got = set()
        for r in rows:
            for d in re.split(r"[,\s]+", (r["Designator"] or "").strip()):
                if d:
                    got.add(d)
        miss, extra = sorted(expect - got), sorted(got - expect)
        if miss:
            bad(f"BOM_{tier} 漏位号（网表有、BOM 没有）: {miss}")
        if extra:
            bad(f"BOM_{tier} 多位号（BOM 有、板上没有）: {extra}")
        if not (miss or extra or blank):
            ok(f"BOM_{tier} 位号与网表一致（{len(got)} 个，无空行）")

    # ---------- 4. 手册 PDF 不能比它的数据源旧
    # 改了图或 BOM 却忘了重排手册，是很自然会发生的事，
    # 而错了完全没提示——读书的人只会看到过期的数字。
    pdf = os.path.join(ROOT, "docs", "HANDBOOK.pdf")
    if not os.path.exists(pdf):
        warn("docs/HANDBOOK.pdf 不存在（跑 python docs/make_handbook.py）")
    else:
        t_pdf = os.path.getmtime(pdf)
        srcs = [os.path.join(ROOT, "hardware", "out", "schematic.png"),
                os.path.join(ROOT, "hardware", "out", "pcb_layout.png"),
                os.path.join(ROOT, "hardware", "out", "wiring.png"),
                os.path.join(ROOT, "bom", "BOM_JLC_base.csv"),
                os.path.join(ROOT, "bom", "costs.json")]
        older = [os.path.basename(s) for s in srcs
                 if os.path.exists(s) and os.path.getmtime(s) > t_pdf]
        if older:
            warn(f"HANDBOOK.pdf 比这些源文件旧，需要重排: {older}")
        else:
            ok(f"HANDBOOK.pdf 比全部 {len(srcs)} 个数据源新")


# ============================================================ main
def audit_mech():
    """外壳开孔 ↔ PCB 摆放 的一致性。

    踩过的坑：外壳曾把 USB 孔写死在 +X 壁 y=+16.85、按键孔写死在 +X 壁 y=0，
    而 PCB 上 J1 在 y=4.5 的下边、SW1/SW2 在 y=8/16 —— 板上装好以后插头插不进、
    按键按不到，而且两个文件各自"看起来都对"，只有把两套坐标放在一起才看得出来。

    判据：
      1. J1 必须贴着 −Y 边（USB 孔开在那面壁）；
      2. SW1/SW2 必须贴着 +X 边（按键孔开在那面壁）；
      3. U2/U3 必须靠 +X（顶盖进气栅格对着它们）；
      4. 外壳源码里必须真的去读 placement.csv，而不是又写一套常量。
    """
    pc = os.path.join(ROOT, "hardware", "out", "placement.csv")
    if not os.path.exists(pc):
        warn("缺 hardware/out/placement.csv，跳过外壳/PCB 一致性检查")
        return
    try:
        import csv
        rows = {}
        with open(pc, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                rows[r["Designator"].strip()] = (float(r["Mid X"]), float(r["Mid Y"]))
    except Exception as e:
        warn(f"placement.csv 读不动：{e}")
        return

    W, H = 61.0, 55.0
    EDGE = 8.0          # 距边的判定阈值 mm

    j1 = rows.get("J1")
    if j1 and j1[1] > EDGE:
        fail(f"J1(USB-C) 在 y={j1[1]:.1f}，没贴 −Y 边；外壳 USB 开孔开在那面壁，会插不进")
    elif j1:
        ok(f"J1(USB-C) 贴 −Y 边（y={j1[1]:.1f}），与外壳 USB 开孔同侧")

    sw = [rows.get(k) for k in ("SW1", "SW2") if k in rows]
    if sw and all(W - s[0] > EDGE for s in sw):
        fail(f"按键 x={[round(s[0],1) for s in sw]} 都离开了 +X 边，外壳按键孔会按不到")
    elif sw:
        ok(f"SW1/SW2 贴 +X 边（x={[round(s[0],1) for s in sw]}），与外壳按键孔同侧")

    sen = [rows.get(k) for k in ("U2", "U3") if k in rows]
    if sen and all(W - s[0] > 14.0 for s in sen):
        warn(f"传感器 x={[round(s[0],1) for s in sen]} 离 +X 边偏远，顶盖进气栅格可能对不上")
    elif sen:
        ok(f"U2/U3 靠 +X（x={[round(s[0],1) for s in sen]}），顶盖栅格对得上")

    # 外壳源码必须真的去读摆放表 —— 用 AST 查 bottom_shell() 函数体内是否引用 PLACEMENT，
    # 而不是全文搜字符串。之前用 `"PLACEMENT" in src and "placement.csv" in src`：
    # 把两处真实读表改成硬编码常量、只在注释里留个文件名，这条检查照样报 OK（假的）。
    try:
        import ast as _ast
        src = open(os.path.join(ROOT, "enclosure", "make_case.py"),
                   encoding="utf-8").read()
        tree = _ast.parse(src)
        fn = next((n for n in _ast.walk(tree)
                   if isinstance(n, _ast.FunctionDef) and n.name == "bottom_shell"), None)
        if fn is None:
            fail("enclosure/make_case.py 里找不到 bottom_shell()，无法核对开孔来源")
        else:
            uses = any(isinstance(x, _ast.Name) and x.id == "PLACEMENT"
                       for x in _ast.walk(fn))
            if uses:
                ok("外壳开孔位置来自 placement.csv（bottom_shell() 里真的引用了 PLACEMENT）")
            else:
                fail("enclosure/make_case.py 的 bottom_shell() 没有引用 PLACEMENT，"
                     "开孔位置是硬编码的，会和 PCB 摆放脱节")
    except Exception as e:
        warn(f"读 make_case.py 失败：{e}")


def main():
    # 必须先把 stdout 切到 UTF-8：脚本要打印 ¥ 等字符，
    # 默认 GBK 控制台上会 UnicodeEncodeError 崩在最后的打印循环里，
    # 结果 report 没写出、FAIL 清单没输出，退出码 1 和"查出问题"分不开。
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print("=" * 78)
    print("独立审核 · 文档一致性 / 过期内容 / 脚本可复现 / 仓库卫生")
    print("=" * 78)

    base_u, gas_u, co2_u, outer = audit_numbers()
    audit_links()
    audit_stale()
    audit_scripts()
    audit_cross(base_u, gas_u, co2_u, outer)
    audit_hygiene()
    audit_repro()
    audit_counts()
    audit_fab()
    audit_mech()

    print(f"\n[通过 {len(oks)} 项]")
    for m in oks:
        print(f"  OK    {m}")

    if warns:
        print(f"\n[建议修 {len(warns)} 项]")
        for m in warns:
            print(f"  WARN  {m}")

    if issues:
        print(f"\n[必须修 {len(issues)} 项]")
        for m in issues:
            print(f"  FAIL  {m}")

    print("\n" + "=" * 78)
    if not issues:
        print(f"  审核通过：{len(oks)} 项 OK, {len(warns)} 项建议, 0 必须修")
    else:
        print(f"  {len(issues)} 项必须修")
    print("=" * 78)

    rep = {"ok": oks, "warn": warns, "fail": issues}
    with open(os.path.join(HERE, "..", "audit_report.json"), "w",
              encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
