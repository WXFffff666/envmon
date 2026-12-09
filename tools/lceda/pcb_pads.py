# -*- coding: utf-8 -*-
"""抓 PCB 焊盘清单存 pad_inventory.json，并按器件归组（componentRef）。

为什么按器件归组
----------------
焊盘表里 parentId 恒为 null（实测 168/168），所以布线器不知道哪两个焊盘属于同一封装。
而 DRC 对**同一封装内**的焊盘是豁免间距的 —— 0603 两个焊盘只隔 27.5 mil，
比间距要求（31 mil）还小，栅格会把它们互相封死，焊盘连第一步都出不来。
这就是之前布不通、还短路的根因之一。

好消息：焊盘 id 就是 `<器件 id>` + 2 位序号（实测 164/168 精确匹配，无前缀冲突）。
所以这里用前缀匹配把 componentRef 补上，路由器就能对同封装焊盘豁免间距。

用法：
    python tools/lceda/pcb_pads.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
INV = os.path.join(HERE, "pad_inventory.json")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, "pcb_pad_inventory.js"), "--timeout", "300000"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        print("没拿到 JSON：\n" + out[:1500])
        return 1
    d = json.loads(out[i:])
    v = d.get("value") or d
    pads = v.get("pads") or []
    comps = v.get("components") or []
    ids = {c["id"]: c["designator"] for c in comps}

    matched, unmatched = 0, []
    for pad in pads:
        pid = pad.get("id") or ""
        ref = None
        for cid, des in ids.items():
            if pid.startswith(cid):
                ref = des
                break
        pad["componentRef"] = ref
        if ref:
            matched += 1
        else:
            unmatched.append(pid)

    v["pads"] = pads
    v["grouped"] = {"matched": matched, "unmatched": len(unmatched)}
    with open(INV, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)

    print(f"焊盘 {len(pads)} · 器件 {len(comps)} · 归组成功 {matched} · 未匹配 {len(unmatched)}")
    if unmatched:
        print("  未匹配 id：", unmatched[:8])
    print("板框：", json.dumps(v.get("boardLine"), ensure_ascii=False))
    print("铺铜", len(v.get("pours") or []), "· 过孔", len(v.get("vias") or []))

    # 按器件打印 SW1/SW2，验证新网表
    print("\n按键焊盘（验证 SW 极性接线）：")
    for pad in pads:
        if pad.get("componentRef") in ("SW1", "SW2"):
            print(f"  {pad['componentRef']} pad {pad['number']:>2}  "
                  f"x={pad['x']:>8} y={pad['y']:>8}  net={pad['net']}")
    print(f"\n已写出 {INV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
