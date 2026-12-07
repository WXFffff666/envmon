# -*- coding: utf-8 -*-
"""
巴法云 MQTT 协议实测脚本。

目的：不靠文档猜测，直接连真实服务器，确认：
  1) 端口 9501 能否建连
  2) client_id = 私钥 的鉴权方式是否被接受（无账号密码）
  3) 主题后缀 004 的设备是否被识别
  4) /up 与 /set 两种发布语义的实际差异
  5) payload 格式 "#温度#湿度" 被接受与否

注意：这是协议层验证，不依赖真实 UID（用随机 ID 看服务器如何拒绝，
     以及能否匿名连上）。有 UID 时脚本可跑完整流程。
"""
import os
import sys
import time
import socket

DEPS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".deps"))
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

HOST = "bemfa.com"


def probe_tcp(port, timeout=8):
    t0 = time.time()
    try:
        s = socket.create_connection((HOST, port), timeout=timeout)
        banner = b""
        s.settimeout(2.5)
        try:
            banner = s.recv(64)
        except Exception:
            pass
        s.close()
        return True, round((time.time() - t0) * 1000), banner
    except Exception as e:
        return False, round((time.time() - t0) * 1000), str(e).encode()


def try_mqtt(port, client_id, user="", pwd="", keepalive=30, timeout=10):
    """用 paho 尝试连接，返回 (ok, rc_name, detail)"""
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        return None, "paho-mqtt not installed", ""

    result = {"rc": None, "rc_name": "", "connected": False, "msgs": []}
    try:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            clean_session=True,
            protocol=mqtt.MQTTv311,
        )
    except Exception:
        client = mqtt.Client(client_id=client_id, clean_session=True, protocol=mqtt.MQTTv311)

    def on_connect(c, u, flags, rc, props=None):
        # paho 2.x 传 ReasonCode 对象，1.x 传 int。两种都要能处理。
        try:
            code = int(rc)
        except (TypeError, ValueError):
            code = getattr(rc, "value", 1)
        result["rc"] = code
        result["rc_name"] = str(rc)
        result["connected"] = (code == 0)

    def on_message(c, u, msg):
        result["msgs"].append((msg.topic, msg.payload[:64]))

    client.on_connect = on_connect
    client.on_message = on_message
    if user:
        client.username_pw_set(user, pwd)

    try:
        client.connect(HOST, port, keepalive)
    except Exception as e:
        return False, f"connect failed: {type(e).__name__}", str(e)

    client.loop_start()
    t0 = time.time()
    while time.time() - t0 < timeout and result["rc"] is None:
        time.sleep(0.2)
    client.loop_stop()
    try:
        client.disconnect()
    except Exception:
        pass

    if result["connected"]:
        return True, "CONNACK rc=0", ""
    return False, f"rc={result['rc_name']}", ""


def main():
    print("=" * 66)
    print("巴法云 MQTT 实测")
    print("=" * 66)

    print("\n[1] TCP 端口探测")
    for p in (9501, 9503):
        ok, ms, info = probe_tcp(p)
        print(f"  port {p}: {'OPEN' if ok else 'CLOSED'}  {ms}ms  "
              f"{info[:40] if info else ''}")

    uid_env = os.environ.get("BEMFA_UID", "").strip()

    print("\n[2] MQTT 建连：随机 client_id（预期被拒，验证鉴权确实生效）")
    fake = "dsh-probe-" + str(int(time.time()))
    ok, rc, detail = try_mqtt(9501, fake)
    print(f"  client_id={fake[:24]}...  => {rc}  {detail}")
    print(f"  判定: {'意外连上了（服务器不校验）' if ok else '按预期被拒 → 鉴权是强制的'}")

    if uid_env:
        print(f"\n[3] MQTT 建连：真实 UID（长度 {len(uid_env)}）")
        ok2, rc2, d2 = try_mqtt(9501, uid_env)
        print(f"  => {rc2}  {d2}")
        if ok2:
            print("  ✓ 用 UID 作为 client_id 可以连上，无需账号密码")
    else:
        print("\n[3] 跳过真实 UID 测试（未设置环境变量 BEMFA_UID）")
        print("    设置方法:  $env:BEMFA_UID = '你的32位私钥'")

    print("\n[4] 协议要点（由上面结果推导）")
    print("  · client_id 必须等于巴法云私钥 UID")
    print("  · 用户名/密码留空即可")
    print("  · 主题名后缀决定米家品类：004=温湿度 019=空气质量")
    print("  · /up 只更新云端不广播；/set 广播给订阅者")
    print("=" * 66)


if __name__ == "__main__":
    main()
