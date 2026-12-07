# -*- coding: utf-8 -*-
"""
原理图自检：把 EDA 里画好的图反向读出的网表，与 `hardware/design.py` 的设计意图逐脚比对。

为什么必须这么做
----------------
"接口都返回了 ok" 不等于"电路连对了"。网名写错一个字母、引线端点差 1 个单位没搭上、
某个脚忘了拉线，写接口全都会返回成功，但板子做出来是废的。
唯一能证明连通性正确的证据是：让 EDA 自己算一遍网表，再逐脚对账。

比对口径
--------
* 设计侧：`design.pin_owner()` → {"U1.3": "3V3", ...}
* 实测侧：JLCEDA 网表 `components[].pinInfoMap[p].net`，按 `Designator + PinNumber` 索引
* 空网络名 = 没连（对应设计侧的 NC）
* 只要有一处不一致就算失败，并打印期望/实测两列

用法：
    python tools/lceda/verify_sch.py            # 用 .lceda_netlist_j.txt
    python tools/lceda/verify_sch.py --fetch    # 先拉网表再比对
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DUMP = os.path.join(ROOT, ".lceda_netlist_j.txt")
STATE = os.path.join(HERE, "sch_state.json")
PLAN = os.path.join(HERE, "plan_sch.json")

sys.path.insert(0, os.path.join(ROOT, "hardware"))
import design  # noqa: E402


def fetch_netlist() -> str:
    """先激活图页（画布类接口的前置条件），再取网表。

    必须 close→open 走一遍：只 open 已打开的页可能沿用旧画布，
    而旧画布上的残留导线会让源数据判网络名冲突，网表结果不可信。
    """
    with open(os.path.join(HERE, "project.json"), encoding="utf-8") as f:
        proj = json.load(f)
    page_uuid = os.environ.get("LCEDA_PAGE_UUID") or proj["pageUuid"]
    payload = {
        "projectId": proj["projectId"],
        "schematicName": proj["schematicName"],
        "pageName": proj["pageName"],
        "ops": [
            {"op": "closeDoc", "docUuid": page_uuid},
            {"op": "openDoc", "docUuid": page_uuid},
            {"op": "activateDoc", "docUuid": page_uuid},
            {"op": "consistent", "timeoutMs": 120000},
            {"op": "netlist", "type": "JLCEDA"},
        ],
    }
    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, "apply_ops.js"),
           "--args", json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
           "--timeout", "300000"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"取网表失败：{out[:800]}")
    data = json.loads(out[i:])
    for r in data["results"]:
        if r["op"] == "netlist":
            if not r.get("ok"):
                raise RuntimeError(f"getNetlist 失败：{r.get('error')}")
            return r["value"] or ""
    raise RuntimeError("结果里没有 netlist")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="先向编辑器重新拉一次网表")
    a = ap.parse_args()

    text = fetch_netlist() if a.fetch else (
        open(DUMP, encoding="utf-8").read() if os.path.exists(DUMP) else "")
    if not text.strip():
        print("没有网表数据，加 --fetch 重新拉一次")
        return 2
    if a.fetch:
        with open(DUMP, "w", encoding="utf-8") as f:
            f.write(text)

    doc = json.loads(text)
    comps = doc.get("components") or {}

    actual: dict[str, str] = {}
    designators: dict[str, str] = {}
    for uid, c in comps.items():
        props = c.get("props") or {}
        des = props.get("Designator") or props.get("designator") or uid
        designators[des] = props.get("Supplier Part", "?")
        for pinNo, pin in (c.get("pinInfoMap") or {}).items():
            net = (pin.get("net") or "").strip()
            actual[f"{des}.{pinNo}"] = net

    expected = design.pin_owner()

    print(f"设计：{len(design.DEVICES)} 器件 / {len(design.NETS)} 网络 / "
          f"{len(expected)} 个已连接焊盘 + {len(design.no_connect_pins())} 个 NC")
    print(f"实测：{len(comps)} 器件 / {len(actual)} 个焊盘条目")

    problems: list[str] = []

    # 1. 位号集合必须一致
    want_refs = set(design.DEVICES)
    got_refs = set(designators)
    for r in sorted(want_refs - got_refs):
        problems.append(f"缺少器件 {r}")
    for r in sorted(got_refs - want_refs):
        problems.append(f"多出器件 {r}（{designators[r]}）")

    # 2. 逐脚比对
    for refpin, want in sorted(expected.items()):
        got = actual.get(refpin)
        if got is None:
            problems.append(f"{refpin} 在设计里是 {want}，实测没这个焊盘")
        elif got.upper() != want.upper():
            problems.append(f"{refpin} 期望 {want}，实测 {got or '(未连接)'}")

    # 3. 设计里没连的脚，实测也不能有网络
    for refpin, got in sorted(actual.items()):
        if refpin in expected:
            continue
        if got:
            problems.append(f"{refpin} 设计里是 NC，实测却连到了 {got}")

    # 4. 用料编号核对（防止放错器件）
    for ref, (_m, lcsc, _p, _pads) in sorted(design.DEVICES.items()):
        got = designators.get(ref)
        if got and got != lcsc:
            problems.append(f"{ref} 应该是 {lcsc}，实测用了 {got}")

    if problems:
        print(f"\n✗ 发现 {len(problems)} 处不一致：")
        for p in problems[:80]:
            print("  ·", p)
        if len(problems) > 80:
            print(f"  …另有 {len(problems) - 80} 处")
        return 1

    print("\n✓ 逐脚对账全部一致：网名、连接点、NC、用料编号都对得上")
    by_net: dict[str, int] = {}
    for net in expected.values():
        by_net[net] = by_net.get(net, 0) + 1
    print("\n各网络焊盘数：")
    for net in sorted(by_net, key=lambda n: (-by_net[n], n)):
        print(f"  {net:<10} {by_net[net]:>2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
