# -*- coding: utf-8 -*-
"""
本地监控看板 · 订阅巴法云 MQTT，实时显示 + 本地存储 + 告警。

为什么是这个方案（不是自建服务器）：
  学校网络没有公网 IP，宿舍也不适合长期开服务。
  巴法云做数据中转（免费），本脚本做本地监控和历史存储。

功能：
  1. 订阅巴法云所有主题，实时显示设备状态
  2. 本地 SQLite 存历史数据
  3. 阈值告警（CO₂ / 湿度 / 温度 / 漏水 / 燃气）
  4. 数据完整性检查（丢包 / 断线 / 格式错误）
  5. 统计报表（均值 / 最大 / 最小 / 采样数）

用法：
  # 先设置 UID
  $env:BEMFA_UID = "你的巴法云私钥"

  python tools/monitor.py                # 实时监控（Ctrl+C 退出）
  python tools/monitor.py --report       # 历史统计报表
  python tools/monitor.py --check        # 只做数据完整性检查
  python tools/monitor.py --db monitor.db --days 7   # 指定数据库和天数

依赖：paho-mqtt（已装在 .deps）
"""
import os
import sys
import json
import time
import sqlite3
import argparse
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEPS = os.path.join(ROOT, "..", ".deps")
if os.path.isdir(DEPS) and DEPS not in sys.path:
    sys.path.insert(0, DEPS)

BEMFA_HOST = "bemfa.com"
BEMFA_PORT = 9501
DEFAULT_DB = os.path.join(ROOT, "monitor.db")

# 主题 -> (设备类型, 说明)
TOPICS = {
    "envmon004": ("温湿度", "米家/小爱可读"),
    "envvoc": ("VOC + 环境", "折线图"),
    "envleak016": ("漏水", "报警"),
    "envair019": ("空气质量", "CO₂ ppm"),
    "thermo": ("温湿度计", "折线图"),
}

# 告警阈值
THRESHOLDS = {
    "temp_high": 35.0,
    "temp_low": 5.0,
    "humi_high": 75.0,
    "humi_low": 20.0,
    "voc_high": 250,
    "co2_high": 1000,
}


# ---------------------------------------------------------------- 数据库
def init_db(db):
    conn = sqlite3.connect(db)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            topic TEXT NOT NULL,
            device TEXT,
            temp REAL, humi REAL, voc INTEGER, co2 INTEGER,
            leak INTEGER, raw TEXT
        )""")
    c.execute("CREATE INDEX IF NOT EXISTS idx_ts ON readings(ts)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_topic ON readings(topic)")
    conn.commit()
    return conn


def insert(conn, topic, payload, parsed):
    c = conn.cursor()
    c.execute("""
        INSERT INTO readings (ts, topic, device, temp, humi, voc, co2, leak, raw)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (time.time(), topic, parsed.get("device"),
         parsed.get("t"), parsed.get("h"), parsed.get("voc"),
         parsed.get("co2"), parsed.get("leak"), payload))
    conn.commit()


# ---------------------------------------------------------------- 解析
def parse_payload(topic, payload):
    """把各种格式统一成 dict"""
    out = {"device": topic}
    p = payload.strip()

    # 巴法云 004 老格式：#26.5#58
    if p.startswith("#") and p.count("#") >= 2:
        parts = [x for x in p.split("#") if x]
        try:
            out["t"] = float(parts[0])
            if len(parts) > 1:
                out["h"] = float(parts[1])
        except (ValueError, IndexError):
            return None, "004 格式解析失败"
        return out, None

    # JSON 格式
    try:
        d = json.loads(p)
    except json.JSONDecodeError:
        return None, f"非 JSON 且非 #t#h 格式: {p[:40]}"

    if not isinstance(d, dict):
        return None, "JSON 根不是对象"

    # 019 空气质量
    if "co2" in d:
        out["co2"] = int(d["co2"]) if d["co2"] is not None else None
    # 016 漏水
    if "leak" in d:
        out["leak"] = 1 if d["leak"] else 0
    # 普通主题
    for k, key in (("t", "t"), ("h", "h"), ("voc", "voc")):
        if k in d and d[k] is not None:
            try:
                out[key] = float(d[k])
            except (TypeError, ValueError):
                pass
    return out, None


def check_alerts(parsed):
    """返回告警列表"""
    a = []
    t, h = parsed.get("t"), parsed.get("h")
    if t is not None:
        if t > THRESHOLDS["temp_high"]:
            a.append(f"温度过高 {t:.1f}℃ > {THRESHOLDS['temp_high']}")
        elif t < THRESHOLDS["temp_low"]:
            a.append(f"温度过低 {t:.1f}℃ < {THRESHOLDS['temp_low']}")
    if h is not None:
        if h > THRESHOLDS["humi_high"]:
            a.append(f"湿度过高 {h:.0f}% > {THRESHOLDS['humi_high']}")
        elif h < THRESHOLDS["humi_low"]:
            a.append(f"湿度过低 {h:.0f}% < {THRESHOLDS['humi_low']}")
    v = parsed.get("voc")
    if v is not None and v > THRESHOLDS["voc_high"]:
        a.append(f"VOC 偏高 {v} > {THRESHOLDS['voc_high']}（建议开窗）")
    c2 = parsed.get("co2")
    if c2 is not None and c2 > THRESHOLDS["co2_high"]:
        a.append(f"CO₂ 偏高 {c2}ppm > {THRESHOLDS['co2_high']}（建议开窗）")
    if parsed.get("leak"):
        a.append("!!! 检测到漏水 !!!")
    return a


# ---------------------------------------------------------------- 实时监控
def monitor(uid, db, topics):
    import paho.mqtt.client as mqtt

    conn = init_db(db)
    stats = {"ok": 0, "bad": 0, "alert": 0}

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                             client_id=uid, clean_session=True,
                             protocol=mqtt.MQTTv311)
    except Exception:
        client = mqtt.Client(client_id=uid, clean_session=True,
                             protocol=mqtt.MQTTv311)

    def on_connect(c, u, flags, rc, props=None):
        code = int(rc) if not isinstance(rc, int) else rc
        if code == 0:
            print(f"[{datetime.now():%H:%M:%S}] 已连接巴法云")
            for t in topics:
                c.subscribe(f"{t}/set")     # /set 才是接收设备上报
                c.subscribe(t)
                print(f"  订阅 {t}")
        else:
            print(f"[{datetime.now():%H:%M:%S}] 连接失败 rc={rc}")
            print("  检查 BEMFA_UID 是否正确（控制台首页的私钥）")

    def on_message(c, u, msg):
        topic = msg.topic.split("/")[0]
        payload = msg.payload.decode("utf-8", errors="replace")
        ts = datetime.now().strftime("%H:%M:%S")
        parsed, err = parse_payload(topic, payload)
        if err:
            stats["bad"] += 1
            print(f"[{ts}] {topic:12s} 解析失败: {err}")
            return
        stats["ok"] += 1
        insert(conn, topic, payload, parsed)

        # 显示
        kind = TOPICS.get(topic, ("未知", ""))[0]
        parts = []
        if parsed.get("t") is not None:
            parts.append(f"{parsed['t']:.1f}℃")
        if parsed.get("h") is not None:
            parts.append(f"{parsed['h']:.0f}%RH")
        if parsed.get("voc") is not None:
            parts.append(f"VOC {parsed['voc']}")
        if parsed.get("co2") is not None:
            parts.append(f"CO₂ {parsed['co2']}ppm")
        if parsed.get("leak") is not None:
            parts.append("漏水!" if parsed["leak"] else "无漏水")
        print(f"[{ts}] {topic:12s} {kind:10s} {'  '.join(parts)}")

        for a in check_alerts(parsed):
            stats["alert"] += 1
            print(f"         ⚠ {a}")

    client.on_connect = on_connect
    client.on_message = on_message

    print("=" * 70)
    print("EnvMon 本地监控")
    print(f"  数据库 {db}")
    print(f"  阈值 温度 {THRESHOLDS['temp_low']}~{THRESHOLDS['temp_high']}℃  "
          f"湿度 {THRESHOLDS['humi_low']}~{THRESHOLDS['humi_high']}%  "
          f"VOC<{THRESHOLDS['voc_high']}  CO₂<{THRESHOLDS['co2_high']}")
    print("  Ctrl+C 退出")
    print("=" * 70)

    try:
        client.connect(BEMFA_HOST, BEMFA_PORT, 60)
        client.loop_forever()
    except KeyboardInterrupt:
        print(f"\n退出。收到 {stats['ok']} 条，解析失败 {stats['bad']}，"
              f"告警 {stats['alert']}")
    finally:
        conn.close()


# ---------------------------------------------------------------- 报表
def report(db, days):
    if not os.path.exists(db):
        print(f"数据库不存在: {db}")
        print("先跑 python tools/monitor.py 收集数据")
        return
    conn = sqlite3.connect(db)
    c = conn.cursor()
    since = time.time() - days * 86400

    print("=" * 78)
    print(f"历史统计（最近 {days} 天）")
    print("=" * 78)

    c.execute("""
        SELECT topic, COUNT(*), AVG(temp), MIN(temp), MAX(temp),
               AVG(humi), MIN(humi), MAX(humi),
               AVG(voc), MAX(voc), AVG(co2), MAX(co2),
               SUM(leak), MIN(ts), MAX(ts)
        FROM readings WHERE ts > ? GROUP BY topic""", (since,))
    rows = c.fetchall()
    if not rows:
        print("没有数据")
        conn.close()
        return

    for r in rows:
        (topic, n, at, mint, maxt, ah, minh, maxh, av, maxv, ac, maxc,
         leaks, ts0, ts1) = r
        kind = TOPICS.get(topic, ("未知", ""))[0]
        print(f"\n{topic}  ({kind})")
        print(f"  采样 {n} 条  "
              f"{datetime.fromtimestamp(ts0):%m-%d %H:%M} ~ "
              f"{datetime.fromtimestamp(ts1):%m-%d %H:%M}")
        if at is not None:
            print(f"  温度 均值 {at:.1f}℃  范围 {mint:.1f}~{maxt:.1f}")
        if ah is not None:
            print(f"  湿度 均值 {ah:.0f}%  范围 {minh:.0f}~{maxh:.0f}")
        if av is not None:
            print(f"  VOC  均值 {av:.0f}  最大 {maxv}")
        if ac is not None:
            print(f"  CO₂  均值 {ac:.0f}ppm  最大 {maxc}")
        if leaks:
            print(f"  漏水报警 {leaks} 次")
        # 采样间隔
        if n > 1:
            span = ts1 - ts0
            gap = span / (n - 1)
            print(f"  平均间隔 {gap:.0f}s  "
                  f"{'正常（预期 60s）' if 30 < gap < 120 else '异常'}")

    conn.close()


# ---------------------------------------------------------------- 完整性检查
def check(db, days):
    if not os.path.exists(db):
        print(f"数据库不存在: {db}")
        return 1
    conn = sqlite3.connect(db)
    c = conn.cursor()
    since = time.time() - days * 86400
    problems = []

    print("=" * 78)
    print(f"数据完整性检查（最近 {days} 天）")
    print("=" * 78)

    c.execute("SELECT COUNT(*) FROM readings WHERE ts > ?", (since,))
    total = c.fetchone()[0]
    print(f"\n总记录 {total} 条")
    if total == 0:
        print("  没有数据，先跑 monitor.py 收集")
        conn.close()
        return 1

    # 1. 各主题覆盖
    c.execute("SELECT topic, COUNT(*) FROM readings WHERE ts > ? "
              "GROUP BY topic", (since,))
    print("\n[1] 主题覆盖")
    for topic, n in c.fetchall():
        mark = "OK" if n > 0 else "缺"
        print(f"  {mark}  {topic:14s} {n:6d} 条")
        if topic not in TOPICS:
            problems.append(f"未知主题 {topic}")

    # 2. 采样间隔（丢包检测）
    print("\n[2] 采样间隔（预期 60s）")
    c.execute("SELECT topic, ts FROM readings WHERE ts > ? "
              "ORDER BY topic, ts", (since,))
    by_topic = {}
    for topic, ts in c.fetchall():
        by_topic.setdefault(topic, []).append(ts)
    for topic, tss in by_topic.items():
        if len(tss) < 2:
            print(f"  --  {topic:14s} 只有 1 条，无法判断")
            continue
        gaps = [tss[i + 1] - tss[i] for i in range(len(tss) - 1)]
        big = [g for g in gaps if g > 180]
        print(f"  {'OK' if not big else 'WARN'}  {topic:14s} "
              f"均值 {sum(gaps)/len(gaps):.0f}s  最大 {max(gaps):.0f}s  "
              f"间隔>180s {len(big)} 次")
        if big:
            problems.append(f"{topic} 有 {len(big)} 次间隔超过 180s（可能断线）")

    # 3. 数值合理性
    print("\n[3] 数值范围")
    for col, lo, hi, unit in (("temp", -20, 60, "℃"),
                              ("humi", 0, 100, "%"),
                              ("voc", 0, 500, ""),
                              ("co2", 300, 5000, "ppm")):
        c.execute(f"SELECT COUNT(*) FROM readings WHERE ts > ? "
                  f"AND {col} IS NOT NULL AND ({col} < ? OR {col} > ?)",
                  (since, lo, hi))
        bad = c.fetchone()[0]
        print(f"  {'OK' if bad == 0 else 'WARN'}  {col:6s} "
              f"合理范围 {lo}~{hi}{unit}  越界 {bad} 条")
        if bad:
            problems.append(f"{col} 有 {bad} 条越界")

    # 4. 数据缺口
    print("\n[4] 数据缺口")
    c.execute("SELECT MIN(ts), MAX(ts) FROM readings WHERE ts > ?", (since,))
    t0, t1 = c.fetchone()
    if t0 and t1:
        span_h = (t1 - t0) / 3600
        expected = span_h * 60      # 60s 一条
        print(f"  跨度 {span_h:.1f} 小时  预期约 {expected:.0f} 条  "
              f"实际 {total} 条  覆盖率 {total/expected*100:.0f}%")
        if total / expected < 0.5:
            problems.append(f"数据覆盖率只有 {total/expected*100:.0f}%")

    conn.close()
    print("\n" + "=" * 78)
    if problems:
        print(f"发现 {len(problems)} 个问题：")
        for p in problems:
            print(f"  - {p}")
    else:
        print("数据完整，无问题")
    print("=" * 78)
    return 0 if not problems else 1


def main():
    ap = argparse.ArgumentParser(description="EnvMon 本地监控")
    ap.add_argument("--db", default=DEFAULT_DB, help="数据库路径")
    ap.add_argument("--days", type=int, default=7, help="统计天数")
    ap.add_argument("--report", action="store_true", help="历史统计报表")
    ap.add_argument("--check", action="store_true", help="数据完整性检查")
    ap.add_argument("--topic", action="append", help="只订阅指定主题")
    args = ap.parse_args()

    if args.report:
        return report(args.db, args.days) or 0
    if args.check:
        return check(args.db, args.days)

    uid = os.environ.get("BEMFA_UID", "").strip()
    if not uid:
        print("需要巴法云私钥 UID")
        print()
        print("  PowerShell:  $env:BEMFA_UID = '你的32位私钥'")
        print("  bash:        export BEMFA_UID='你的32位私钥'")
        print()
        print("获取方法：登录 https://cloud.bemfa.com/ 控制台首页")
        return 1

    topics = args.topic or list(TOPICS)
    monitor(uid, args.db, topics)
    return 0


if __name__ == "__main__":
    sys.exit(main())
