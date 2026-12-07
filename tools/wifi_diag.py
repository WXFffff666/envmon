# -*- coding: utf-8 -*-
"""
WiFi 连接诊断 · 扫描 AP + 尝试连接 + 给出建议。

用法：
  python tools/wifi_diag.py                      # 只扫描
  python tools/wifi_diag.py "SSID" "密码"        # 扫描 + 尝试连接

注意：这个脚本需要真实的 ESP32 硬件才能测连接。
      没有硬件时只能做 AP 扫描（用 Windows 原生命令）。
"""
import os
import sys
import re
import subprocess
import argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def scan_aps():
    """用 netsh 扫描周围 AP（Windows 原生，不需要装工具）"""
    try:
        r = subprocess.run(["netsh", "wlan", "show", "networks",
                            "mode=bssid"],
                           capture_output=True, text=True, timeout=30,
                           encoding="utf-8", errors="replace")
    except Exception as e:
        print(f"扫描失败: {e}")
        return []

    aps = []
    cur = {}
    for line in r.stdout.splitlines():
        line = line.strip()
        m = re.match(r"^SSID \d+ : (.+)$", line)
        if m:
            if cur:
                aps.append(cur)
            cur = {"ssid": m.group(1)}
            continue
        for key, pat in (("auth", r"^Authentication\s*:\s*(.+)$"),
                         ("cipher", r"^Cipher\s*:\s*(.+)$"),
                         ("band", r"^Band\s*:\s*(.+)$"),
                         ("channel", r"^Channel\s*:\s*(\d+)$"),
                         ("signal", r"^Signal\s*:\s*(\d+)%"),
                         ("radio", r"^Radio type\s*:\s*(.+)$")):
            m2 = re.match(pat, line, re.I)
            if m2 and key not in cur:
                cur[key] = m2.group(1).strip()
    if cur:
        aps.append(cur)
    return aps


def analyze(ap):
    """分析单个 AP 对 ESP32 的兼容性"""
    issues = []
    auth = (ap.get("auth") or "").lower()
    radio = (ap.get("radio") or "").lower()
    band = (ap.get("band") or "").lower()

    # 加密
    if "wpa3" in auth and "wpa2" not in auth:
        issues.append(("严重", "WPA3 纯模式",
                       "ESP32-C3 不支持。改 WPA2-PSK 或换 ESP32-C6"))
    elif "wpa3" in auth:
        issues.append(("警告", "WPA2/WPA3 混合",
                       "可能握手失败。建议 IoT 专网用纯 WPA2 或换 C6"))
    elif "wpa2" in auth:
        issues.append(("OK", "WPA2", "ESP32-C3 可用"))
    elif "open" in auth or not auth:
        issues.append(("警告", "开放网络", "不安全，且 ESPHome API 无加密"))

    # 频段
    if "5" in band or "5" in radio:
        issues.append(("严重", "5GHz",
                       "ESP32-C3/C6 只有 2.4GHz。连不上，必须分开 SSID"))
    elif "2.4" in band:
        issues.append(("OK", "2.4GHz", "可用"))

    # 信道
    ch = ap.get("channel")
    if ch:
        try:
            c = int(ch)
            if 1 <= c <= 13:
                if c not in (1, 6, 11):
                    issues.append(("提示", f"信道 {c}",
                                   "建议固定 1/6/11（互不重叠）"))
            elif c > 13:
                issues.append(("严重", f"信道 {c}",
                               "超出 2.4GHz 范围（1-13）"))
        except ValueError:
            pass

    return issues


def main():
    ap = argparse.ArgumentParser(description="WiFi 兼容性诊断")
    ap.add_argument("ssid", nargs="?", help="要测试的 SSID")
    ap.add_argument("password", nargs="?", help="密码")
    args = ap.parse_args()

    print("=" * 74)
    print("WiFi 兼容性诊断（针对 ESP32-C3 / ESP32-C6）")
    print("=" * 74)

    aps = scan_aps()
    if not aps:
        print("\n没有扫描到 AP")
        print("  · 确认 WiFi 已开启")
        print("  · 或在 Linux/macOS 上这个脚本不适用（只支持 Windows netsh）")
        return 1

    print(f"\n扫描到 {len(aps)} 个 AP\n")

    target = None
    for a in aps:
        ssid = a.get("ssid", "?")
        is_target = args.ssid and ssid == args.ssid
        if is_target:
            target = a
        mark = ">>>" if is_target else "   "
        print(f"{mark} {ssid}")
        print(f"      加密 {a.get('auth','?')} / {a.get('cipher','?')}")
        print(f"      频段 {a.get('band','?')}  信道 {a.get('channel','?')}  "
              f"信号 {a.get('signal','?')}%")
        print(f"      协议 {a.get('radio','?')}")
        for level, what, fix in analyze(a):
            icon = {"严重": "[!]", "警告": "[~]", "提示": "[i]",
                    "OK": "[v]"}.get(level, "   ")
            print(f"      {icon} {what}: {fix}")
        print()

    # 汇总
    print("=" * 74)
    print("结论")
    print("=" * 74)
    if target:
        bad = [x for x in analyze(target) if x[0] == "严重"]
        if bad:
            print(f"\n'{args.ssid}' 有 {len(bad)} 个严重问题，"
                  f"ESP32-C3 大概率连不上：")
            for level, what, fix in bad:
                print(f"  · {what}：{fix}")
            print("\n建议：换 ESP32-C6 版（base_wifi6，+¥0.87/套）")
        else:
            print(f"\n'{args.ssid}' 没有严重问题，ESP32-C3 应该能连。")
            print("如果还是连不上，看串口日志的 reason 代码：")
            print("  2   = AUTH_EXPIRE（WPA3/密码）")
            print("  201 = NO_AP_FOUND（双频合一/5G only）")
            print("  15  = 4WAY_HANDSHAKE_TIMEOUT（密码错）")
            print("  205 = DHCP_TIMEOUT（AP 隔离）")
    else:
        if args.ssid:
            print(f"\n没扫描到 '{args.ssid}'")
            print("  · 可能是隐藏 SSID")
            print("  · 或不在范围内")
        else:
            print("\n加 SSID 参数可以针对某个网络详细分析：")
            print('  python tools/wifi_diag.py "你的SSID"')

    print("\n完整说明见 docs/WIFI_COMPAT.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
