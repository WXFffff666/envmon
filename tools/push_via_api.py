# -*- coding: utf-8 -*-
"""
用 GitHub Git Data API 推送本地提交。

为什么需要这个：校园网经常把 github.com:443 的 git push 掐断
（send-pack: unexpected disconnect），但 api.github.com 一直通。
这个脚本走 API 完成同样的推送，不依赖 git 协议。

用法：
    python tools/push_via_api.py                 # 推 HEAD
    python tools/push_via_api.py --dry-run       # 只看要推什么

依赖 gh CLI（已认证）或环境变量 GITHUB_TOKEN。
"""
import os
import sys
import json
import base64
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
REPO = "WXFffff666/envmon"
BRANCH = "master"
# GitHub API 单次 blob 上限较宽松，但 base64 后请求体会变大。
# 超过这个值就分次或提示，避免请求被网关丢掉。
BIG_FILE = 8 * 1024 * 1024


def run(cmd, **kw):
    """跑命令并强制 UTF-8 解码。

    坑：Windows 上 git log 输出中文提交信息时，subprocess 用 cp936 解码
    会失败并把 stdout 置为 None，后面 .strip() 就崩。
    统一用 bytes 收再自己解码，绕开平台编码。
    """
    r = subprocess.run(cmd, shell=True, capture_output=True, **kw)
    def dec(b):
        if b is None:
            return ""
        try:
            return b.decode("utf-8", errors="replace").strip()
        except Exception:
            return b.decode("latin-1", errors="replace").strip()
    return r.returncode, dec(r.stdout), dec(r.stderr)


def gh_api(method, path, body=None, jq=None):
    cmd = f'gh api --method {method} "repos/{REPO}/{path}"'
    tmp = None
    if body is not None:
        tmp = os.path.join(os.environ.get("TEMP", "/tmp"), "_gh_body.json")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(body, f, ensure_ascii=False)
        cmd += f' --input "{tmp}"'
    if jq:
        cmd += f' --jq "{jq}"'
    rc, out, err = run(cmd)
    return rc, out, err


def get_head():
    rc, out, _ = run(f'git -C "{ROOT}" rev-parse HEAD')
    return out if rc == 0 else None


def get_remote_head():
    rc, out, err = gh_api("GET", f"commits/{BRANCH}", jq=".sha")
    return out if rc == 0 else None


def changed_files(local_sha, remote_sha):
    """本地与远程之间变更的文件（相对路径）"""
    rc, out, _ = run(f'git -C "{ROOT}" diff --name-only {remote_sha} {local_sha}')
    if rc != 0:
        return []
    return [l for l in out.splitlines() if l.strip()]


def deleted_files(local_sha, remote_sha):
    rc, out, _ = run(
        f'git -C "{ROOT}" diff --name-status --diff-filter=D {remote_sha} {local_sha}')
    if rc != 0:
        return []
    return [l.split("\t", 1)[1] for l in out.splitlines() if "\t" in l]


def upload_blob(path):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return None, f"missing: {path}"
    size = os.path.getsize(full)
    if size > BIG_FILE:
        return None, f"too big ({size/1e6:.1f}MB): {path}"
    # 二进制也按 base64 传，GitHub 会原样存
    with open(full, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    rc, out, err = gh_api("POST", "git/blobs",
                          {"content": data, "encoding": "base64"}, jq=".sha")
    if rc != 0:
        return None, f"blob fail {path}: {err[:160]}"
    return out, None


def build_tree(base_tree, entries):
    return {"base_tree": base_tree, "tree": entries}


def main():
    dry = "--dry-run" in sys.argv
    local = get_head()
    remote = get_remote_head()
    if not local:
        print("无法读取本地 HEAD")
        return 1
    print(f"local  {local[:12]}")
    print(f"remote {remote[:12] if remote else '(none)'}")

    if remote == local:
        print("已同步，无需推送")
        return 0

    files = changed_files(local, remote)
    dels = deleted_files(local, remote)
    print(f"\n变更 {len(files)} 个文件，删除 {len(dels)} 个")
    for f in files:
        p = os.path.join(ROOT, f)
        sz = os.path.getsize(p) if os.path.exists(p) else 0
        print(f"  {f}  {sz/1024:.1f} KB")
    for d in dels:
        print(f"  [del] {d}")

    if dry:
        print("\n--dry-run，未推送")
        return 0

    # --- 远程当前 tree
    rc, base_tree, err = gh_api("GET", f"commits/{BRANCH}", jq=".commit.tree.sha")
    if rc != 0:
        print("读远程 tree 失败:", err[:200])
        return 1
    print(f"\nbase tree {base_tree[:12]}")

    # --- 上传 blob
    entries = []
    for f in files:
        sha, err = upload_blob(f)
        if err:
            # 超大文件（如 bin）跳过，不让整个推送失败
            print(f"  [skip] {err}")
            continue
        entries.append({"path": f, "mode": "100644", "type": "blob", "sha": sha})
        print(f"  blob {sha[:8]}  {f}")

    # --- 一次性建 tree（deletions 用 sha:null 表示）
    for d in dels:
        entries.append({"path": d, "mode": "100644", "type": "blob", "sha": None})

    if not entries:
        print("没有可推送的 blob")
        return 1

    rc, tree, err = gh_api("POST", "git/trees", build_tree(base_tree, entries),
                           jq=".sha")
    if rc != 0:
        print("建 tree 失败:", err[:300])
        return 1
    print(f"\nnew tree {tree[:12]}")

    # --- 提交信息：把 remote..HEAD 之间的提交全部合起来，不要只留最后一条
    # （本脚本的语义是"把本地未推的改动压成一个 commit 推到远端"，
    #   所以只取最后一条提交信息会丢掉前几条的理由）
    rc, log, _ = run(f'git -C "{ROOT}" log --reverse --pretty=%B {remote}..HEAD')
    lines = [ln.rstrip() for ln in (log or "").splitlines()]
    msg = "\n".join(lines).strip()
    if not msg:
        rc, msg, _ = run(f'git -C "{ROOT}" log -1 --pretty=%B')

    # --- 父提交必须是**远端** HEAD。
    # 原来取的是本地 HEAD 的父提交（git log -1 --pretty=%P），当本地有多个未推提交时
    # 那个父提交在远端根本不存在，GitHub 会直接 422：Parent SHA does not exist。
    parent_list = [remote] if remote else []
    if not parent_list:
        rc2, parents, _ = run(f'git -C "{ROOT}" log -1 --pretty=%P')
        parent_list = parents.split() if parents else []

    rc, commit, err = gh_api("POST", "git/commits", {
        "message": msg, "tree": tree, "parents": parent_list}, jq=".sha")
    if rc != 0:
        print("建 commit 失败:", err[:300])
        return 1
    print(f"commit {commit[:12]}")

    # --- 更新分支
    rc, out, err = gh_api("PATCH", f"git/refs/heads/{BRANCH}", {"sha": commit})
    if rc != 0:
        print("更新分支失败:", err[:300])
        return 1
    print(f"\n已推送到 {BRANCH}: {commit[:12]}")

    # --- 让本地 git 与远程对齐（避免下次再算一遍）
    run(f'git -C "{ROOT}" fetch origin {BRANCH}')
    run(f'git -C "{ROOT}" reset --soft origin/{BRANCH}')
    print("本地指针已对齐远程")
    return 0


if __name__ == "__main__":
    sys.exit(main())
