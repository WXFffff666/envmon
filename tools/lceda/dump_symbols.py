# -*- coding: utf-8 -*-
"""抓全部立创编号的符号几何，存 .lceda_symbols.json（plan_sch.py 的输入）。"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SYM = os.path.join(ROOT, ".lceda_symbols.json")

sys.path.insert(0, os.path.join(ROOT, "hardware"))
import design  # noqa: E402


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ids = []
    for r in design.refs_sorted():
        lc = design.DEVICES[r][1]
        if lc not in ids:
            ids.append(lc)
    print(f"立创编号 {len(ids)} 个：{', '.join(ids)}")

    arg = json.dumps({"lcscIds": ids}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, os.path.join(HERE, "lceda.py"), "js",
           os.path.join(HERE, "dump_symbols.js"), "--args", arg, "--timeout", "300000"]
    p = subprocess.run(cmd, capture_output=True, timeout=600)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        print("没拿到 JSON：\n" + out[:1500])
        return 1
    d = json.loads(out[i:])
    v = d.get("value") or d
    parts = v.get("parts") or {}
    print(f"拿到 {len(parts)} 个符号")

    bad = [k for k, r in parts.items() if r.get("error") or r.get("geometryError")]
    if bad:
        print("✗ 这些编号取符号失败：")
        for k in bad:
            r = parts[k]
            print(f"   {k}: {r.get('error') or r.get('geometryError')}")

    for k in sorted(parts):
        r = parts[k]
        name = str(r.get("name") or "?")[:28]
        npin = len(r.get("pins") or [])
        flag = "" if npin else "   ← 没有引脚！"
        print(f"  {k:<10} {name:<30} pins={npin}{flag}")

    with open(SYM, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
    print(f"\n已写出 {SYM}（{os.path.getsize(SYM)} bytes）")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
