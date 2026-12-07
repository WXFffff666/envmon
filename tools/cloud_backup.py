# -*- coding: utf-8 -*-
"""
把仓库当前提交打成 zip，放到云同步目录（OneDrive），并写一份可在离线查看的清单。

为什么用 `git archive` 而不是直接压缩工作目录：
* 只会打包**已被 git 追踪**的文件，天然排除 __pycache__、.deps、临时产物；
* 打出来的就是 HEAD 那个提交的内容，与 GitHub 上的一致，可对账。

用法：
    python tools/cloud_backup.py                  # 备份到默认目录
    python tools/cloud_backup.py --dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))

# 云同步目录候选（按优先级）。本机实测只有 OneDrive。
CANDIDATES = [
    os.path.join(os.environ.get("USERPROFILE", ""), "OneDrive"),
    os.environ.get("OneDrive", ""),
    os.path.join(os.environ.get("USERPROFILE", ""), "Nutstore"),
]
SUB_DIR = "envmon-backup"


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True)
    return (r.stdout or b"").decode("utf-8", "replace").strip()


def pick_cloud_dir() -> str | None:
    for c in CANDIDATES:
        if c and os.path.isdir(c):
            return c
    return None


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    head = git("rev-parse", "--short", "HEAD")
    subj = git("log", "-1", "--pretty=%s")
    if not head:
        print("取不到 HEAD，先确认这是 git 仓库")
        return 1

    cloud = pick_cloud_dir()
    if not cloud:
        print("没找到云同步目录（OneDrive / Nutstore 都不存在），只做本地包")
        cloud = ROOT
    target_dir = os.path.join(cloud, SUB_DIR)

    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    name = f"envmon_{stamp}_{head}.zip"
    out = os.path.join(target_dir, name)

    print(f"提交   {head}  {subj}")
    print(f"云端   {cloud}")
    print(f"目标   {out}")

    if a.dry_run:
        n = len([x for x in git("ls-files").splitlines() if x.strip()])
        print(f"（dry-run）将打包 {n} 个已追踪文件")
        return 0

    os.makedirs(target_dir, exist_ok=True)

    # 1. git archive 出干净包
    tmp = os.path.join(target_dir, f".tmp_{head}.zip")
    r = subprocess.run(["git", "-C", ROOT, "archive", "--format=zip",
                        f"--output={tmp}", "HEAD"], capture_output=True)
    if r.returncode != 0:
        print("git archive 失败:", (r.stderr or b"").decode("utf-8", "replace")[:400])
        return 1

    # 2. 追加一份离线清单
    try:
        audit = json.load(open(os.path.join(ROOT, "audit_report.json"), encoding="utf-8"))
        audit_line = f"audit: {len(audit.get('ok', []))} OK / {len(audit.get('warn', []))} 建议 / {len(audit.get('fail', []))} 必修"
    except Exception:
        audit_line = "audit: （没有 audit_report.json，先跑 python tools/audit.py）"

    manifest = "\n".join([
        "EnvMon 备份清单",
        "=" * 40,
        f"时间      {dt.datetime.now().isoformat(timespec='seconds')}",
        f"提交      {head}",
        f"提交说明  {subj}",
        f"分支      {git('rev-parse', '--abbrev-ref', 'HEAD')}",
        f"远端      {git('remote', 'get-url', 'origin')}",
        f"{audit_line}",
        "",
        "内容说明：",
        "  eda/EnvMon-v3/     嘉立创 EDA 专业版原生工程（EDA 专用券首单 0 元的凭据）",
        "  hardware/          板框/摆放/网表/原理图与 PCB 布局渲染图（脚本生成）",
        "  enclosure/out/     外壳 STL（65.7×59.7×21.0mm）",
        "  docs/HANDBOOK.pdf  打印用手册（20 页）",
        "  docs/STATUS.md     审核结果 + 已完成 / 未完成（PCB 布线未布通）",
        "  firmware/          ESPHome 固件（7 个版本，米家走 bempa MQTT）",
        "",
        "恢复：解压后 git init + git add -A 即可，或用 eda/ 里的工程直接打开。",
        "注意：PCB 尚未布通线，不能下单。详见 docs/STATUS.md。",
    ])
    with zipfile.ZipFile(tmp, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr("MANIFEST.txt", manifest)

    os.replace(tmp, out)
    size = os.path.getsize(out) / 1024 / 1024
    print(f"\n已写出 {out}  {size:.1f} MB")

    # 3. 只留最近 10 份，避免云盘无限膨胀
    olds = sorted(
        [f for f in os.listdir(target_dir) if f.startswith("envmon_") and f.endswith(".zip")],
        reverse=True)
    for f in olds[10:]:
        os.remove(os.path.join(target_dir, f))
        print(f"清理旧备份 {f}")
    print(f"目录里现有 {min(len(olds), 10)} 份备份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
