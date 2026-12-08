# -*- coding: utf-8 -*-
"""
嘉立创 EDA 专业版（lceda-pro）命令行驱动。

为什么要有这层壳：
  1. 可执行文件不在 PATH 上（装在 D:\\Program  Flies\\lceda-pro\\，注意中间两个空格），
     每次手敲全路径不现实。这里从注册表读安装位置。
  2. 这个程序的 stdout 在 PowerShell 里用 `&` 和 `>` 都抓不到（官方帮助里写明了），
     必须走管道或重定向。Python 的 subprocess 管道没问题，正好包一层。
  3. 每个命令都返回统一 JSON 信封，但要自己剥掉前置空行、判断 ok 字段。
  4. 会话 ID 每次都变，不该硬编码。

用法：
    python tools/lceda/lceda.py doctor              # 探测桥接服务
    python tools/lceda/lceda.py sessions            # 列出编辑器窗口
    python tools/lceda/lceda.py probe               # 跑 tools/lceda/probe.js
    python tools/lceda/lceda.py js path/to/x.js     # 跑任意 JS（函数体）
    python tools/lceda/lceda.py raw --help          # 原样透传给 CLI
    python tools/lceda/lceda.py doctor --exe "D:/x/lceda-pro.exe"

约定：
  · JS 文件内容是「一个 async 函数的函数体」，返回值原样回传。
  · 退出码 0 = 命令成功；1 = CLI 报错；2 = 取不到会话/参数不对。
  · 注意 ok:true 只代表代码跑通，不代表业务成功 —— 业务判断写在 JS 里。
"""
import os
import re
import sys
import json
import argparse
import subprocess

EXE_NAMES = ("lceda-pro.exe", "easyeda-pro.exe")
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- 找可执行文件
def _from_registry():
    try:
        import winreg
    except ImportError:
        return None

    roots = [
        (winreg.HKEY_CURRENT_USER,
         r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, path in roots:
        try:
            root = winreg.OpenKey(hive, path)
        except OSError:
            continue
        for i in range(1024):
            try:
                name = winreg.EnumKey(root, i)
            except OSError:
                break
            try:
                sub = winreg.OpenKey(root, name)
                display = winreg.QueryValueEx(sub, "DisplayName")[0] or ""
            except OSError:
                continue
            if not re.search(r"EDA|EasyEDA|嘉立创", display, re.I):
                continue
            try:
                loc = winreg.QueryValueEx(sub, "InstallLocation")[0]
            except OSError:
                loc = ""
            if not loc:
                continue
            for exe in EXE_NAMES:
                cand = os.path.join(loc, exe)
                if os.path.exists(cand):
                    return cand
    return None


def find_exe(override=None):
    """按 显式指定 → 环境变量 → PATH → 注册表 的顺序找。"""
    if override:
        if os.path.exists(override):
            return override
        raise SystemExit(f"指定的可执行文件不存在: {override}")

    for key in ("LCEDA_PRO_EXE", "EASYEDA_PRO_EXE"):
        v = os.environ.get(key)
        if v and os.path.exists(v):
            return v

    for exe in EXE_NAMES:
        for d in os.environ.get("PATH", "").split(os.pathsep):
            cand = os.path.join(d, exe)
            if os.path.exists(cand):
                return cand

    reg = _from_registry()
    if reg:
        return reg

    raise SystemExit(
        "找不到 lceda-pro / easyeda-pro。\n"
        "  请安装嘉立创 EDA 专业版桌面客户端 v4.1.70+，\n"
        "  或用 --exe 指定路径 / 设环境变量 LCEDA_PRO_EXE。")


# ---------------------------------------------------------------- 调 CLI
def run(exe, args, timeout=120):
    """跑一次 CLI，返回 (ok, 解析后的 JSON 或 None, 原始 stdout, stderr)。"""
    try:
        p = subprocess.run([exe] + args, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, None, "", f"超时 {timeout}s"
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    # stdout 前面常有空行，从第一个 { 开始才是 JSON
    i = out.find("{")
    if i < 0:
        return False, None, out, err or f"exit={p.returncode}"
    try:
        data = json.loads(out[i:])
    except json.JSONDecodeError as e:
        return False, None, out, f"JSON 解析失败: {e}"
    return bool(data.get("ok")), data, out, err


def pick_session(exe, want=None):
    """没指定就用唯一的那个会话；多个会话时优先选已打开工程的会话，否则要求显式指定。"""
    if want:
        return want
    env_sid = os.environ.get("LCEDA_SESSION")
    if env_sid:
        return env_sid
    ok, data, _, err = run(exe, ["session", "list"])
    if not ok:
        raise SystemExit(f"列会话失败: {err[:200]}")
    alive = [s for s in (data.get("value") or []) if s.get("status") == "alive"]
    if not alive:
        raise SystemExit("没有活着的编辑器窗口。先在客户端里打开一个工程/窗口，"
                         "或用 `raw open --headless true` 让 CLI 自己开一个。")
    if len(alive) > 1:
        # 优先匹配打开了 EnvMon 工程或唯一带 path 的会话（忽略用户空窗口）
        envmon = [s for s in alive if "EnvMon" in str(s.get("path") or "")]
        if len(envmon) == 1:
            return envmon[0]["sessionId"]
        with_path = [s for s in alive if s.get("path")]
        if len(with_path) == 1:
            return with_path[0]["sessionId"]
        lines = [f"  {s['sessionId']}  origin={s.get('origin')}  "
                 f"path={s.get('path')}  title={s.get('title')}" for s in alive]
        raise SystemExit("有多个会话，请用 --session 指定：\n" + "\n".join(lines))
    return alive[0]["sessionId"]


# ---------------------------------------------------------------- 子命令
def cmd_doctor(exe, a):
    ok, data, out, err = run(exe, ["doctor"])
    if not ok:
        print(f"桥接服务不可用: {err[:300]}")
        return 1
    v = data.get("value") or {}
    print(f"endpoint    {v.get('endpoint')}")
    print(f"连接        {v.get('connected')}")
    print(f"桥接版本    {v.get('bridgeVersion')}")
    print(f"版本匹配    {v.get('versionMatch')}")
    print(f"结果通道    {v.get('resultChannel')}")
    return 0


def cmd_sessions(exe, a):
    ok, data, out, err = run(exe, ["session", "list"])
    if not ok:
        print(f"失败: {err[:300]}")
        return 1
    for s in data.get("value") or []:
        print(f"{s.get('sessionId')}  "
              f"{s.get('status'):<6} origin={str(s.get('origin')):<5} "
              f"headless={s.get('headless')}  {s.get('title')}")
    return 0


def cmd_js(exe, a):
    path = a.file
    if not os.path.isabs(path):
        path = os.path.join(os.getcwd(), path)
    if not os.path.exists(path):
        print(f"找不到 JS 文件: {path}")
        return 2
    sid = pick_session(exe, a.session)
    args = ["invoke", "--session", sid, "--timeout", str(a.timeout),
            "--code-file", path]
    if getattr(a, "args", None):
        args += ["--args", a.args]
    ok, data, out, err = run(exe, args, timeout=a.timeout / 1000 + 30)
    if not ok:
        print(f"invoke 失败\nstdout: {out[:600]}\nstderr: {err[:600]}")
        return 1
    print(json.dumps(data.get("value"), ensure_ascii=False, indent=2))
    return 0


def cmd_raw(exe, a):
    ok, data, out, err = run(exe, a.argv)
    if data is not None:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0 if ok else 1
    # --help 之类不是 JSON，原样打印
    sys.stdout.write(out)
    if err:
        sys.stderr.write(err)
    return 0


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        description="嘉立创 EDA 专业版 CLI 驱动",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__)
    ap.add_argument("--exe", help="lceda-pro.exe 路径（默认从注册表找）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("doctor", help="探测桥接服务")
    p.set_defaults(fn=cmd_doctor)

    p = sub.add_parser("sessions", help="列出编辑器会话")
    p.set_defaults(fn=cmd_sessions)

    for name, fn, helptext in (
            ("probe", cmd_js, "跑内置只读探针"),
            ("js", cmd_js, "跑一段 JS（async 函数体）")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("--session", help="会话 ID（只有一个会话时可省）")
        p.add_argument("--timeout", type=int, default=60000,
                       help="invoke 超时 ms，默认 60000")
        p.add_argument("--args", help="传给 JS 的 JSON 对象（__CLI__.args）")
        if name == "probe":
            p.set_defaults(fn=fn, file=os.path.join(HERE, "probe.js"))
        else:
            p.add_argument("file", help="JS 文件路径")
            p.set_defaults(fn=fn)

    p = sub.add_parser("raw", help="原样透传参数给 CLI")
    p.add_argument("argv", nargs=argparse.REMAINDER)
    p.set_defaults(fn=cmd_raw)

    a = ap.parse_args()
    exe = find_exe(a.exe)
    if a.cmd in ("doctor", "sessions"):
        return a.fn(exe, a)
    if a.cmd == "raw":
        return a.fn(exe, a)
    return a.fn(exe, a)


if __name__ == "__main__":
    sys.exit(main())
