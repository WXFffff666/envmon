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


# 仓库根必须问 git，不能靠「脚本上两级」猜。
# 踩过的坑：把本脚本拷到某个仓库的**根目录**运行时，HERE/.. 会跑到父目录，
# 而那个父目录恰好也是 git 仓库 —— 于是 REPO 认成了完全不相干的另一个仓库。
_rc, _top, _ = run(f'git -C "{HERE}" rev-parse --show-toplevel')
ROOT = _top if _rc == 0 and _top else os.path.abspath(os.path.join(HERE, ".."))
# GitHub API 单次 blob 上限较宽松，但 base64 后请求体会变大。
# 超过这个值就分次或提示，避免请求被网关丢掉。
BIG_FILE = 8 * 1024 * 1024

# ---------------------------------------------------------------------------
# 仓库与分支：必须从**当前仓库的 git remote** 读，不能硬编码。
#
# 踩过的坑：这里原来写死 REPO="WXFffff666/envmon" / BRANCH="master"。
# 同事把这个脚本拷到另一个仓库（分支 main）里跑，它就按本地 HEAD 的 tree
# 建 commit 然后 PATCH 到 envmon 的 master —— 直接把 envmon 覆盖成只有
# 4 个文件的样子，整个工程目录全没了（靠 reflog 里的上一个 commit 才救回来）。
# ---------------------------------------------------------------------------
import re  # noqa: E402


def _detect_repo_branch():
    rc, url, err = run(f'git -C "{ROOT}" remote get-url origin')
    if rc != 0 or not url:
        sys.exit(f"读不到 git remote origin：{err[:200]}")
    m = re.search(r"github\.com[:/]+([^/]+)/(.+?)(?:\.git)?$", url.strip())
    if not m:
        sys.exit(f"remote origin 不是 GitHub 地址：{url[:200]}")
    repo = f"{m.group(1)}/{m.group(2)}"
    rc2, br, _ = run(f'git -C "{ROOT}" rev-parse --abbrev-ref HEAD')
    if rc2 != 0 or not br:
        sys.exit("读不到当前分支")
    return repo, br.strip()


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


REPO, BRANCH = _detect_repo_branch()


def _remote_file_count():
    """远端当前分支的 tree 里有多少个文件（递归）。失败返回 None。"""
    rc, sha, _ = run(f'gh api repos/{REPO}/commits/{BRANCH} --jq .commit.tree.sha')
    if rc != 0 or not sha:
        return None
    rc2, n, _ = run(f'gh api repos/{REPO}/git/trees/{sha}?recursive=1 '
                    f'--jq "[.tree[] | select(.type==\\"blob\\")] | length"')
    if rc2 != 0 or not n:
        return None
    try:
        return int(n.strip())
    except ValueError:
        return None


def _local_file_count():
    rc, n, _ = run(f'git -C "{ROOT}" ls-tree -r --name-only HEAD')
    if rc != 0:
        return None
    return len([l for l in n.splitlines() if l.strip()])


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
    """本地相对远端的变更文件（相对路径）。

    不依赖远端 commit 在本地存在 —— 用 tree 对比。
    """
    return [p for p, _st in _tree_delta(local_sha, remote_sha)[0]]


def deleted_files(local_sha, remote_sha):
    return [p for p, _st in _tree_delta(local_sha, remote_sha)[1]]


def _tree_delta(local_sha, remote_sha):
    """返回 (变更/新增列表, 删除列表)，元素是 (路径, 状态)。"""
    # 本地：git ls-tree -r <sha> → "100644 blob <sha>\t<path>"
    rc, out, err = run(f'git -C "{ROOT}" ls-tree -r {local_sha}')
    if rc != 0:
        print(f"  ! ls-tree 失败：{err[:120]}")
        return [], []
    local = {}
    for line in out.splitlines():
        if "\t" not in line:
            continue
        meta, path = line.split("\t", 1)
        parts = meta.split()
        if len(parts) >= 3 and parts[1] == "blob":
            local[path.strip()] = parts[2]

    # 远端：tree 接口（recursive）→ path:sha
    rc, tree_sha, err = gh_api("GET", f"commits/{BRANCH}", jq=".commit.tree.sha")
    if rc != 0 or not tree_sha:
        print(f"  ! 拿不到远端 tree：{err[:120]}")
        return [], []
    # 不用 --jq：过滤器里有空格，经 shell 传参会被拆成多个参数
    # （报错 "accepts 1 arg(s), received 2"）。直接拿原始 JSON 在 Python 里解析。
    rc, out, err = gh_api("GET", f"git/trees/{tree_sha}?recursive=1")
    if rc != 0:
        print(f"  ! 读远端 tree 失败：{err[:120]}")
        return [], []
    remote = {}
    try:
        data = json.loads(out)
    except Exception as e:
        print(f"  ! 远端 tree JSON 解析失败：{e}")
        return [], []
    for it in (data.get("tree") or []):
        if it.get("type") == "blob":
            remote[it["path"]] = it["sha"]

    changed = [(p, "M" if p in remote else "A")
               for p, sha in sorted(local.items()) if remote.get(p) != sha]
    deleted = [(p, "D") for p in sorted(remote) if p not in local]
    return changed, deleted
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
    if not remote:
        # 读不到远程 HEAD = GitHub API 不通（断网/被重置）。
        # 以前这里继续往下跑，changed_files() 拿到 None 之后 git diff 失败返回 []，
        # 于是打印"变更 0 个文件 / 没有可推送的 blob"——把网络故障伪装成"没东西可推"，
        # 让人以为提交已经上去了。
        print("✗ 读取远程 HEAD 失败：GitHub API 不可达（断网或被重置），本次未推送。")
        print("  本地提交仍然安全，网络恢复后重跑本脚本即可。")
        return 3

    print(f"local  {local[:12]}")
    print(f"remote {remote[:12]}")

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
        # 文件内容与远端完全一致（tree 对比为 0 变更）。
        # 这不是失败：本地可能又提交了一次相同内容，但没有东西需要上传。
        print("已同步：内容与远端一致，无需上传")
        return 0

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
    #
    # 护栏：如果本地 tree 的文件数远少于远端，说明这十有八九是「在别的仓库
    # 目录里跑了本脚本」或者「本地 checkout 不完整」。此时覆盖远端会把整个
    # 工程抹掉。默认中止，确需覆盖请加 --allow-shrink。
    loc_n = _local_file_count()
    rem_n = _remote_file_count()
    if loc_n and rem_n and rem_n >= 20 and loc_n < rem_n * 0.5:
        msg = (f"本地只有 {loc_n} 个文件，远端有 {rem_n} 个 —— "
               f"这会删掉远端 {rem_n - loc_n} 个文件，已中止。")
        if "--allow-shrink" in sys.argv:
            print("[!] " + msg + "（--allow-shrink 已指定，继续）")
        else:
            print("[X] " + msg)
            print("    确认要覆盖请重跑并加 --allow-shrink；"
                  "若是仓库搞错了，先检查 git remote -v。")
            return 2
    elif loc_n and rem_n:
        print(f"文件数检查：本地 {loc_n} / 远端 {rem_n}  OK")

    rc, out, err = gh_api("PATCH", f"git/refs/heads/{BRANCH}", {"sha": commit})
    if rc != 0:
        print("更新分支失败:", err[:300])
        return 1
    print(f"\n已推送到 {REPO} {BRANCH}: {commit[:12]}")

    # --- 让本地 git 与远程对齐（避免下次再算一遍）
    #
    # 两个坑：
    # 1. 以前用 `reset --soft origin/{BRANCH}` —— `--soft` 只挪 HEAD，索引和工作区不动，
    #    结果 HEAD 到了远端、但 git status 里还挂着一堆 staged 改动，
    #    下次 commit 会把这些"已经推上去的内容"再提交一遍（我踩过）。
    # 2. fetch 之后立刻用 `origin/{BRANCH}` 也可能拿到旧 ref。
    #    直接用刚拿到的 commit sha 最稳。
    run(f'git -C "{ROOT}" fetch origin {BRANCH}')
    rc_h, head_now, _ = run(f'git -C "{ROOT}" rev-parse HEAD')
    if head_now.strip() == commit:
        print(f"本地已指向远端提交 {commit[:12]}")
    else:
        rc_r, _, err_r = run(f'git -C "{ROOT}" reset --mixed {commit}')
        if rc_r != 0:
            print(f"对齐本地指针失败（不影响远端已推送）：{err_r[:200]}")
            return 0
        print(f"本地指针已对齐 {commit[:12]}（--mixed：索引一并回到远端状态）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
