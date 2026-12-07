# -*- coding: utf-8 -*-
"""把实时的嘉立创 EDA 工程同步进仓库 eda/EnvMon-v3/。

为什么需要这一步：仓库里的 eda/ 快照是旧的（无铜），而实时工程
D:\\Works\\环境监测器 EnvMon-v3 里才有真正的走线与器件。
另外工程索引文件名是中文（环境监测器 EnvMon-v3.eprj3），上次经 git 传输被破坏过，
所以落仓库时统一改成 ASCII 名 EnvMon-v3.eprj3，并把内部 name 字段也改成 ASCII。
"""
import json
import os
import shutil
import sys

LIVE = r"D:\Works\环境监测器 EnvMon-v3"
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", "eda", "EnvMon-v3"))

FILES = [
    ("pcb/PCB-EnvMon.epcb2", "pcb/PCB-EnvMon.epcb2"),
    ("sch/SCH-EnvMon/P1.esch2", "sch/SCH-EnvMon/P1.esch2"),
    ("sch/SCH-EnvMon/SCH-EnvMon.ecfg", "sch/SCH-EnvMon/SCH-EnvMon.ecfg"),
    ("panel/Panel1.epan2", "panel/Panel1.epan2"),
    ("eprj3-intro.md", "eprj3-intro.md"),
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not os.path.isdir(LIVE):
        print("找不到实时工程:", LIVE)
        return 1
    os.makedirs(REPO, exist_ok=True)

    for src_rel, dst_rel in FILES:
        s = os.path.join(LIVE, src_rel)
        if not os.path.exists(s):
            print("  跳过（不存在）:", src_rel)
            continue
        d = os.path.join(REPO, dst_rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)
        print(f"  {src_rel:<34} → {dst_rel}  {os.path.getsize(d)/1024:.1f} KB")

    # 工程索引：中文名 → ASCII，并改内部 name
    idx_src = None
    for f in os.listdir(LIVE):
        if f.endswith(".eprj3"):
            idx_src = os.path.join(LIVE, f)
            break
    if not idx_src:
        print("找不到 .eprj3 索引")
        return 1
    raw = open(idx_src, encoding="utf-8-sig").read()
    try:
        data = json.loads(raw)
        changed = False
        for k in ("name", "projectName", "title"):
            if isinstance(data.get(k), str) and any(ord(c) > 127 for c in data[k]):
                data[k] = "EnvMon-v3"
                changed = True
        out = json.dumps(data, ensure_ascii=False, indent=1)
        if changed:
            print("  索引内部名称已改为 ASCII")
    except Exception:
        out = raw
        print("  索引不是 JSON，原样拷贝")
    idx_dst = os.path.join(REPO, "EnvMon-v3.eprj3")
    with open(idx_dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print(f"  索引 → EnvMon-v3.eprj3  {os.path.getsize(idx_dst)/1024:.1f} KB")

    # 清掉旧的中文名索引（如果存在）
    for f in os.listdir(REPO):
        if f.endswith(".eprj3") and f != "EnvMon-v3.eprj3":
            os.remove(os.path.join(REPO, f))
            print("  已删除旧索引:", f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
