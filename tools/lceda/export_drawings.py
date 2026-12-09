# -*- coding: utf-8 -*-
"""
从 EDA 工程导出图纸 + 生产数据（Gerber / 坐标 / BOM / 网表 / PDF / 3D / DXF）。

为什么要这一层
--------------
`export_drawings.js` 需要传 projectId / schematicName / pageName / pcbUuid 四个参数，
手敲容易抄错。这里自动从 `project.json` 读，只留一个 `--out` 可选。

前置：嘉立创 EDA 专业版客户端要开着（`renderRegion` 和 `getRenderedAreaImage`
都是画布接口，没有界面就拿不到图）。

用法：
    python tools/lceda/export_drawings.py
    python tools/lceda/export_drawings.py --out D:/Works/envmon_export
    python tools/lceda/export_drawings.py --only drawings     # 只出图，不要生产数据
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
JS = os.path.join(HERE, "export_drawings.js")
LCEDA = os.path.join(HERE, "lceda.py")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=r"D:/Works/envmon_export",
                    help="输出目录（必须在 EDA 可写范围 getProjectsPaths() 内）")
    ap.add_argument("--only", choices=["all", "drawings"], default="all",
                    help="all=图纸+生产数据；drawings=只出图")
    a = ap.parse_args()

    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)

    out_dir = a.out.replace("\\", "/").rstrip("/")
    os.makedirs(a.out, exist_ok=True)

    payload = {
        "projectId": proj["projectId"],
        "schematicName": proj["schematicName"],
        "pageName": proj["pageName"],
        "outDir": out_dir,
    }
    # 只出图时不给 pcbUuid，JS 那边就跳过 PCB 截图和生产数据
    if a.only == "all":
        payload["pcbUuid"] = proj["pcbUuid"]

    cmd = [sys.executable, LCEDA, "js", JS,
           "--args", json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
           "--timeout", "900000"]
    p = subprocess.run(cmd, capture_output=True, timeout=1200)
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        print("没拿到 JSON：")
        print(out[:1500])
        if err:
            print("stderr:", err[:600])
        return 1
    d = json.loads(out[i:])
    v = d.get("value") or d

    fails = 0
    for s in v.get("steps") or []:
        name = s.get("name", "?")
        if s.get("ok"):
            val = s.get("value")
            if isinstance(val, dict) and val.get("skipped"):
                print(f"  -    {name}: 跳过（{val['skipped']}）")
            elif isinstance(val, dict) and "size" in val:
                print(f"  OK   {name}: {val.get('name') or ''} "
                      f"{float(val['size']) / 1024:.0f} KB")
            else:
                print(f"  OK   {name}")
        else:
            fails += 1
            print(f"  FAIL {name}: {str(s.get('error'))[:200]}")

    print(f"\n输出目录：{a.out}")
    if fails:
        print(f"✗ {fails} 步失败（常见原因：EDA 客户端没开）")
        return 1
    print("✓ 导出完成")
    print("  图纸：eda_schematic.png / .svg、eda_pcb.png")
    if a.only == "all":
        print("  生产：EnvMon_gerber.zip / _pickplace.csv / _bom.csv / "
              "_netlist.txt / _pdf.pdf / _model3d.zip / _dxf.dxf")
        print(f"\n  提示：把生产文件拷进仓库后跑一次 "
              f"`git add hardware/out/production`")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
