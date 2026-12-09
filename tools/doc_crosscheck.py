# -*- coding: utf-8 -*-
"""
文档 vs 设计源 交叉核对。

查的是「文档里写的和 design.py 不一致」这类语义问题 ——
audit.py / preflight.py 覆盖不到的部分。

用法：python tools/doc_crosscheck.py
"""
from __future__ import annotations

import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "hardware"))
import design  # noqa: E402

DOCS = []
for pat in ("*.md", "docs/*.md", "hardware/*.md", "enclosure/*.md",
            "bom/*.md", "eda/*.md", "tools/lceda/*.md"):
    DOCS += glob.glob(os.path.join(ROOT, pat))

# 设计源权威数据
LCSC = {}          # 料号 -> 位号
for ref, (model, lcsc, pkg, pads) in design.DEVICES.items():
    LCSC.setdefault(lcsc, []).append(ref)
REAL_LCSC = set(LCSC)

# 扩展板 / 替代方案 / 历史料号白名单 —— 它们本来就不在主板 design.py 里。
# 不列白名单会刷出 30+ 条误报，把真问题埋掉。
EXTRA_LCSC = {
    # 燃气扩展板（MiCS-5524 及相关）
    "C3659348", "C17841", "C192300", "C181087", "C99296", "C99297",
    "C242495", "C3037696", "C3659421", "C3659294",
    # CO2 扩展板（STCC4 及相关）
    "C492407", "C492418",
    # ESP32-C6（文档里用于「不要换贴 C6」的警示，不是主板器件）
    "C5736265",
    # 历史料号：J2 原来的 1×4P 排针，文档里用于说明「从排针换成排母」
    "C492419",
}
ALLOWED_LCSC = REAL_LCSC | EXTRA_LCSC

# 这些行是在「说明某事不存在/不要用」，属于合理引用，不算错误
def is_negated_context(line: str) -> bool:
    return any(k in line for k in ("不是", "不存在", "不要", "切勿", "禁止",
                                   "换成", "更换", "改为", "旧的", "原来的"))

# 焊点口径以 bom/costs.json 为准，不用 design.py 的焊盘数：
#   design.py 按「符号焊盘」数（J1 有 20 个、U2 有 5 个含 EP），
#   make_bom.py 按「实际封装焊点」数（J1 16、U2 4、U3 6）—— 嘉立创报价按后者。
# 扣掉不贴的 J2(4)/J3(8)/J4(2) = 14 个通孔点，才是 SMT 实际计费焊点。
import json  # noqa: E402
_COSTS = os.path.join(ROOT, "bom", "costs.json")
try:
    _c = json.load(open(_COSTS, encoding="utf-8"))
    _base = (_c.get("boards") or {}).get("base") or {}
    ALL_POINTS = int(_base.get("points") or 0)
    SOLDER = float((_c.get("smt") or {}).get("solder_per_point") or 0.01)
    BOARDS = int((_c.get("smt") or {}).get("boards") or 5)
    SMD_POINTS = ALL_POINTS - (4 + 8 + 2)
    SOLDER_FEE = SMD_POINTS * BOARDS * SOLDER
except Exception:
    ALL_POINTS = SMD_POINTS = 0
    SOLDER = 0.01
    BOARDS = 5
    SOLDER_FEE = 0.0

problems = []


def note(kind, path, line, msg):
    problems.append((kind, os.path.relpath(path, ROOT), line, msg))


# ---------------------------------------------------------------- 1. 料号
LCSC_RE = re.compile(r"\bC\d{5,7}\b")
for p in DOCS:
    if not os.path.exists(p):
        continue
    for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        for m in LCSC_RE.finditer(line):
            code = m.group()
            if code not in ALLOWED_LCSC:
                note("料号", p, i, f"{code} 既不在主板器件表、也不在扩展板白名单")

# ---------------------------------------------------------------- 2. 焊点数与焊点费
for p in DOCS:
    if not os.path.exists(p):
        continue
    for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        # 150 × 5 × 0.01 这类算法
        if re.search(r"150\s*[×x*]\s*5\s*[×x*]\s*0\.01", line):
            note("焊点", p, i,
                 f"用 150 点算焊点费，但 150 是全部焊盘；"
                 f"实际贴片点 = {SMD_POINTS}（扣掉不贴的 J2/J3/J4）")
        if "10.81" in line:
            note("焊点费", p, i,
                 f"¥10.81 无来源；按 {SMD_POINTS} 点 × 5 片 × ¥0.01 应为 "
                 f"¥{SMD_POINTS * 5 * 0.01:.2f}")

# ---------------------------------------------------------------- 3. 声称的焊点总数
for p in DOCS:
    if not os.path.exists(p):
        continue
    for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        m = re.search(r"焊点[^\d]{0,6}(\d{3})\b", line)
        if m:
            n = int(m.group(1))
            if n not in (ALL_POINTS, SMD_POINTS) and 100 < n < 300:
                note("焊点数", p, i,
                     f"写 {n} 点，设计源是全部 {ALL_POINTS} / 贴片 {SMD_POINTS}")

# ---------------------------------------------------------------- 4. 固件里不存在的标识
FW_TEXT = ""
for p in glob.glob(os.path.join(ROOT, "firmware", "**", "*.yaml"), recursive=True):
    FW_TEXT += open(p, encoding="utf-8", errors="replace").read()

for ident in ("KEY_WIFI", "KEY_PAGE"):
    if ident in FW_TEXT:
        continue
    for p in DOCS:
        if not os.path.exists(p):
            continue
        for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
            if ident in line:
                if is_negated_context(line):
                    continue
                note("固件标识", p, i,
                     f"{ident} 在固件里不存在（实际 id 是 btn_wifi / "
                     f"配网按键）；读者搜不到这个名字")

# ---------------------------------------------------------------- 5. 开机画面
for p in DOCS:
    if not os.path.exists(p):
        continue
    for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
        if re.search(r"上电应?显示\s*`?EnvMon`?", line):
            if '"EnvMon"' not in FW_TEXT and "EnvMon" not in FW_TEXT:
                note("开机画面", p, i,
                     "固件 lambda 里没有画 EnvMon 字样，"
                     "开机直接显示时间+温湿度")

# ---------------------------------------------------------------- 输出
if not problems:
    print("✓ 文档与设计源一致，没发现语义冲突")
    sys.exit(0)

print(f"发现 {len(problems)} 处文档与设计源不一致：\n")
by_kind = {}
for kind, path, line, msg in problems:
    by_kind.setdefault(kind, []).append((path, line, msg))
for kind, items in by_kind.items():
    print(f"【{kind}】{len(items)} 处")
    for path, line, msg in items:
        print(f"  {path}:{line}")
        print(f"    {msg}")
    print()
sys.exit(1)
