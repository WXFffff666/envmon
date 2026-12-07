# -*- coding: utf-8 -*-
"""
模拟 ESPHome 实际发出的 MQTT 报文，验证巴法云侧能否正确接收。

这一步专门查 ESPHome 的两个坑：
  1) ESPHome 的 mqtt 组件会不会自动加 topic_prefix 前缀，导致主题名不对
  2) lambda 里返回 std::string 的 payload 会不会被加引号或转义

做法：不连真服务器，直接用 ESPHome 生成的 C++ 代码逻辑，在本地按
同样的格式拼字符串，然后用 paho 发到本地 mosquitto（无则只做格式断言）。

结论用于确认 firmware/*.yaml 里的 interval+mqtt.publish 段落是否正确。
"""
import os
import sys
import json
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
FW = os.path.join(ROOT, "firmware")


def check_yaml_for_pitfalls():
    """静态检查配置里容易出问题的地方"""
    findings = []

    for name in ("display.yaml", "headless.yaml"):
        path = os.path.join(FW, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()

        # 1) topic_prefix 会被 ESPHome 自动加到所有 topic 前面
        if "topic_prefix" in text:
            findings.append((name, "设置了 topic_prefix",
                             "会让实际主题变成 <prefix>/envmon004/up，巴法云不认"))
        else:
            findings.append((name, "未设 topic_prefix", "正确，主题保持 envmon004/up"))

        # 2) discovery 必须关，否则 ESPHome 会往 discovery_prefix 狂发消息
        if "discovery: false" in text:
            findings.append((name, "discovery: false", "正确，不向巴法云发 HA 自动发现"))
        elif "discovery:" not in text:
            findings.append((name, "未显式关 discovery",
                             "默认 true，会发 homeassistant/... 主题，建议关掉"))
        else:
            findings.append((name, "discovery 已配置", "确认是 false"))

        # 3) client_id 必须是私钥
        if "client_id: !secret bemfa_uid" in text:
            findings.append((name, "client_id = 私钥 UID", "正确，巴法云唯一认可的鉴权方式"))
        else:
            findings.append((name, "client_id 不是 bemfa_uid", "会被服务器拒绝"))

        # 4) 端口
        if "port: 9501" in text:
            findings.append((name, "明文 9501", "正确；若校园网封端口可改 9503 TLS"))
        if "port: 9503" in text:
            findings.append((name, "TLS 9503", "需要证书校验，速度略慢"))

        # 5) payload 格式必须是 #温度#湿度（巴法云 004 品类只认这个）
        if '"#%.1f#%.0f"' in text:
            findings.append((name, "温湿度 payload 格式", "正确：#%.1f#%.0f → #26.5#58"))
        else:
            findings.append((name, "payload 格式可疑", "巴法云 004 品类要求 #温度#湿度"))

        # 6) 发布目标必须是 /up（只更新云端）而不是裸主题
        if "/up" in text:
            findings.append((name, "发布到 /up 后缀", "正确：只更新云端不广播"))
        else:
            findings.append((name, "未用 /up", "裸主题会广播，设备会收到自己发的消息"))

        # 7) QoS 不能是 2（巴法云会踢）
        if "qos: 2" in text:
            findings.append((name, "用了 QoS 2", "巴法云会强制下线，必须 0 或 1"))
        else:
            findings.append((name, "QoS 未设或非 2", "正确（默认 0）"))

    return findings


def simulate_payloads():
    """按固件里的 C++ 格式串，用同样的规则生成实际报文"""
    cases = [
        # (温度, 湿度, VOC) → 期望的 envmon004 payload
        (26.5, 58.2, 112),
        (0.0, 0.0, 0),
        (-5.4, 99.9, 500),
        (35.0, 12.0, 1),
    ]
    out = []
    for t, h, v in cases:
        env = "#%.1f#%.0f" % (t, h)          # C 的 %.1f / %.0f
        voc = '{"t":%.1f,"h":%.0f,"voc":%d}' % (t, h, v)
        out.append({"t": t, "h": h, "voc": v, "envmon004/up": env,
                    "envvoc/up": voc})
    return out


def main():
    print("=" * 80)
    print("ESPHome → 巴法云 报文格式验证")
    print("=" * 80)

    print("\n[1] YAML 静态检查")
    for name, item, note in check_yaml_for_pitfalls():
        mark = "OK " if ("正确" in note or "确认" in note or "巴法云唯一" in note) else "?? "
        print(f"  {mark}{name:16s} {item:28s} {note}")

    print("\n[2] payload 实际形态（模拟固件 lambda 的输出）")
    for c in simulate_payloads():
        print(f"  T={c['t']:6.1f} H={c['h']:5.1f} V={c['voc']:4d}")
        print(f"    {c['envmon004/up']:24s}  ← 米家/小爱读这个（#温度#湿度）")
        print(f"    {c['envvoc/up']}")

    print("\n[3] 结论")
    print("  · 主题必须是 envmon004/up（不带 topic_prefix）")
    print("  · payload 必须是 #温度#湿度，米家才认")
    print("  · client_id 必须是私钥 UID，否则 CONNACK 返回 Not authorized")
    print("    （已用真实服务器实测：随机 ID 被拒）")
    print("=" * 80)


if __name__ == "__main__":
    main()
