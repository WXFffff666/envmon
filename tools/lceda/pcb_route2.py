# -*- coding: utf-8 -*-
"""
PCB 自动布线（作业模型 + 极速引擎）+ 重新铺铜。

为什么用作业模型
----------------
* `autoRouting` 是阻塞接口，内部 900s 硬上限，CLI 的 --timeout 盖不住；超时/取消都不保留几何。
* `startAutoRouting` 立即返回 jobId，可以轮询进度、可取消；几何只在作业 `completed` 时提交。
* **前置条件是 PCB 必须是当前激活文档**（`activateDocument`）。只 open 不 activate 时
  实测 autoRouting 465ms 就返回、20 个网络一个都没布通 —— 这是最容易误判成"板子有问题"的坑。

极速引擎的参数语义（doc api → startAutoRouting）
------------------------------------------------------------------
ULTRA_FAST 下 `props.RoutingNets / cornerStyle / layers / ignoreNets` **不参与**，
网络范围改由 `engineConfig.classes[].nets` 与 `engineConfig.skipNets` 控制。
GND 交给双面铺铜，所以这里 skip。

用法：
    python tools/lceda/pcb_route2.py            # 布线 + 重铺铜
    python tools/lceda/pcb_route2.py --status   # 只查最近一次作业
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")
JOBFILE = os.path.join(HERE, "route_job.json")

MM = 39.3701
BOARD_W, BOARD_H = 61.0, 55.0
CORNER_R, POUR_INSET = 2.0, 0.3

# 极速引擎的层方向：双层板常规做法，顶层竖直、底层水平
LAYERS = [{"id": 1, "dir": "V"}, {"id": 2, "dir": "H"}]

# 线宽（mil）：J1 Type-C 16P 焊盘宽仅 11.8mil、中心距 19.7mil，VBUS 用 12mil（1oz 外层载流 >1.1A，远超整板 150mA）可无违规进焊盘；3V3 用 16mil，信号 8mil
NET_CLASSES = [
    {"name": "VBUS_CLS", "nets": ["VBUS"], "width": 12, "priority": 22},
    {"name": "PWR_3V3", "nets": ["3V3"], "width": 16, "priority": 20},
    {"name": "USB", "nets": ["USB_DM", "USB_DP", "USB_DM_C", "USB_DP_C"],
     "width": 8, "priority": 15},
    {"name": "I2C", "nets": ["I2C_SDA", "I2C_SCL"], "width": 8, "priority": 10},
]


def mm(v: float) -> float:
    return round(v * MM, 3)


def invoke(ops: list[dict], timeout_ms: int) -> dict:
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"没返回 JSON\nstdout:\n{out[:1200]}\nstderr:\n{err[:600]}")
    return json.loads(out[i:])


def one(res: dict, label: str):
    for r in res["results"]:
        if r["op"] == label:
            if not r.get("ok"):
                raise RuntimeError(f"{label} 失败：{r.get('error')}")
            return r.get("value")
    raise RuntimeError(f"结果里没有 {label}")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    with open(PROJ, encoding="utf-8") as f:
        proj = json.load(f)

    if "--status" in sys.argv and os.path.exists(JOBFILE):
        job = json.load(open(JOBFILE, encoding="utf-8"))
        r = invoke([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
                    {"op": "jobStatus", "jobId": job["jobId"]}], 180000)
        print(json.dumps(one(r, "jobStatus"), ensure_ascii=False, indent=1)[:2000])
        return 0

    print("[1/6] 打开并**激活** PCB（自动布线的前置条件）")
    r = invoke([{"op": "openDoc", "docUuid": proj["pcbUuid"]}], 240000)
    tab = one(r, "openDoc")
    tab_id = tab.get("tabId") if isinstance(tab, dict) else tab
    print("  tabId:", tab_id)
    # activateDocument 要的是 tabId；传文档 UUID 会静默返回 false
    r = invoke([{"op": "activateDoc", "tabId": tab_id}], 180000)
    act = one(r, "activateDoc")
    print("  activateDoc →", act)
    if act is not True:
        print("  激活失败，自动布线会假成功，终止")
        return 1

    print("[2/6] 探启用中的信号层")
    r = invoke([{"op": "signalLayers"}], 180000)
    sig = one(r, "signalLayers")
    print("  ", json.dumps(sig, ensure_ascii=False)[:300])

    print("[3/6] 清铺铜 + 清已有导线（推倒重布）")
    r = invoke([{"op": "cleanPours"}], 240000)
    print("  cleanPours →", json.dumps(one(r, "cleanPours")))

    print("[4/6] 启动自动布线作业（ULTRA_FAST）")
    props = {
        "optimization": 2,                     # EPCB_AutoRoutingOptimization.ULTRA_FAST
        "existingPrimitiveMode": "remove",     # EPCB_AutoRoutingExistingPrimitiveMode.REMOVE
        "engineConfig": {
            "layers": LAYERS,
            "classes": NET_CLASSES,
            "skipNets": ["GND"],               # 地交给双面铺铜
        },
    }
    r = invoke([{"op": "startAutoRoute", "tag": "job", "props": props}], 300000)
    job = one(r, "startAutoRoute")
    print("  job:", json.dumps(job, ensure_ascii=False))
    if not job or not job.get("jobId"):
        print("  没拿到 jobId，终止")
        return 1
    with open(JOBFILE, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False)

    print("[5/6] 轮询作业状态")
    last = None
    for i in range(120):                        # 最多约 20 分钟
        time.sleep(10)
        r = invoke([{"op": "jobStatus", "jobId": job["jobId"]}], 180000)
        st = one(r, "jobStatus")
        brief = {k: st.get(k) for k in
                 ("state", "progress", "successNetsCount", "totalNetsCount",
                  "failedNets", "message") if isinstance(st, dict) and k in st}
        if brief != last:
            print(f"  [{i*10:>3}s]", json.dumps(brief, ensure_ascii=False)[:300])
            last = brief
        state = (st or {}).get("state")
        if state in ("completed", "failed", "cancelled"):
            print("  最终状态：", state)
            break

    print("[6/6] 重新铺铜 + 保存")
    r = invoke([
        {"op": "pour", "tag": "top", "net": "GND", "layer": 1,
         "x": mm(POUR_INSET), "y": mm(POUR_INSET),
         "w": mm(BOARD_W - 2 * POUR_INSET), "h": mm(BOARD_H - 2 * POUR_INSET),
         "r": mm(CORNER_R), "name": "GND_Top", "priority": 0, "preserveSilos": False},
        {"op": "pour", "tag": "bottom", "net": "GND", "layer": 2,
         "x": mm(POUR_INSET), "y": mm(POUR_INSET),
         "w": mm(BOARD_W - 2 * POUR_INSET), "h": mm(BOARD_H - 2 * POUR_INSET),
         "r": mm(CORNER_R), "name": "GND_Bottom", "priority": 0, "preserveSilos": False},
        {"op": "rebuildPour", "tag": "rebuild"},
        {"op": "save"},
    ], 900000)
    print(f"  批 {len(r['results'])} 条，失败 {r['failCount']}")
    for it in r["results"]:
        if not it.get("ok"):
            print("   ✗", it["op"], it.get("error"))

    print("\n✓ 布线流程结束。跑 tools/lceda/pcb_drc_report.py 看 DRC")
    return 0


if __name__ == "__main__":
    sys.exit(main())
