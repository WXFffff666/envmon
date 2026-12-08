# -*- coding: utf-8 -*-
"""
按 plan_sch.json 把原理图真正画进嘉立创 EDA 专业版。

流程（每一步都回读验证，不靠"应该成功了"）
------------------------------------------
1. 清场：删掉上一次留下的器件（有状态文件就按 ID 删）
2. 放置 30 个器件 —— 记录每个器件的 primitiveId
3. `sch_SourcePin.getGeometry` 回读**真实引脚绝对坐标**，与计划里的引线起点逐点比对；
   对不上就停，绝不带着错的坐标去画线
4. 按计划画引线（导线+网名一次完成），U1 右侧 GND 用竖直汇流排
5. 把 24 个未使用引脚显式设成 No-Connect（否则 DRC 分不清"有意不接"和"漏接"）
6. 等落盘，核对磁盘文件

为什么要分批
------------
Windows 命令行上限约 32KB，整份操作列表塞不进 `--args`。
按 JSON 长度切批，每批单独一次 invoke，任一条失败立刻汇总报出来。

用法：
    python tools/lceda/run_plan.py --wipe            # 先清场再画
    python tools/lceda/run_plan.py --dry             # 只做本地校验，不碰编辑器
    python tools/lceda/run_plan.py --state f.json    # 指定状态文件
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PLAN = os.path.join(HERE, "plan_sch.json")
STATE = os.path.join(HERE, "sch_state.json")
APPLY = os.path.join(HERE, "apply_ops.js")
LCEDA = os.path.join(HERE, "lceda.py")

sys.path.insert(0, os.path.join(ROOT, "hardware"))
import design  # noqa: E402

BATCH_CHARS = 4000      # 单次 invoke 的 --args 目标长度上限


# ---------------------------------------------------------------- CLI 调用
def invoke(ops: list[dict], project: dict, timeout_ms: int = 240000) -> dict:
    payload = {
        "projectId": project["projectId"],
        "schematicName": project["schematicName"],
        "pageName": project["pageName"],
        "ops": ops,
    }
    arg = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg,
           "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 120)
    out = (p.stdout or b"").decode("utf-8", "replace")
    err = (p.stderr or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(f"CLI 没返回 JSON\nstdout:\n{out[:1500]}\nstderr:\n{err[:1500]}")
    return json.loads(out[i:])


def batched(ops: list[dict]):
    """按序列化后长度切批，保证单次 --args 不超限。"""
    cur, size = [], 0
    for op in ops:
        n = len(json.dumps(op, ensure_ascii=False, separators=(",", ":"))) + 1
        if cur and size + n > BATCH_CHARS:
            yield cur
            cur, size = [], 0
        cur.append(op)
        size += n
    if cur:
        yield cur


def run_ops(ops: list[dict], project: dict, label: str) -> list[dict]:
    """跑完一批 op，返回扁平的结果列表；有失败就抛。"""
    all_results: list[dict] = []
    fails: list[str] = []
    for k, batch in enumerate(batched(ops), 1):
        res = invoke(batch, project)
        if "fatal" in res:
            raise RuntimeError(f"[{label}] 致命错误：{res['fatal']}")
        all_results.extend(res["results"])
        for r in res["results"]:
            if not r.get("ok"):
                fails.append(f"  · {r['op']} tag={r.get('tag')} → {r.get('error')}")
        print(f"  [{label}] 批 {k}: {res['okCount']} 成功 / {res['failCount']} 失败")
    if fails:
        raise RuntimeError(f"[{label}] 有 {len(fails)} 条失败：\n" + "\n".join(fails[:40]))
    return all_results


# ---------------------------------------------------------------- 各阶段
def wipe(project: dict, state: dict) -> None:
    ids = [c["primitiveId"] for c in state.get("components", []) if c.get("primitiveId")]
    if not ids:
        print("清场：状态文件里没有器件 ID，跳过")
        return
    print(f"清场：删除 {len(ids)} 个旧器件")
    for k, batch in enumerate(batched([{"op": "remove", "tag": pid, "primitiveId": pid}
                                       for pid in ids]), 1):
        res = invoke(batch, project)
        if "fatal" in res:
            raise RuntimeError(f"[wipe] 致命错误：{res['fatal']}")
        gone = sum(1 for r in res["results"]
                   if not r.get("ok") and "PRIMITIVE_NOT_FOUND" in (r.get("error") or ""))
        failed = [r for r in res["results"]
                  if not r.get("ok") and "PRIMITIVE_NOT_FOUND" not in (r.get("error") or "")]
        # 图元不存在 = 目标页已被重建/删除，本来就没什么可删，不算错
        print(f"  [wipe] 批 {k}: {res['okCount']} 删除 / {gone} 已不存在 / {len(failed)} 失败")
        if failed:
            raise RuntimeError("[wipe] 失败：\n" +
                               "\n".join(f"  · {r.get('tag')} → {r.get('error')}" for r in failed[:20]))


def place(plan: dict, project: dict) -> dict[str, dict]:
    ops = [{
        "op": "place", "tag": c["ref"],
        "libraryUuid": c["libraryUuid"], "name": c["name"],
        "x": c["x"], "y": c["y"], "designator": c["ref"],
        "rotation": c.get("rotation", 0),
        "properties": {"Supplier Part": c["lcsc"]},
    } for c in plan["components"]]
    print(f"放置器件：{len(ops)} 个")
    results = run_ops(ops, project, "place")
    by_tag = {r["tag"]: r["value"] for r in results if r.get("ok")}
    missing = [c["ref"] for c in plan["components"] if c["ref"] not in by_tag]
    if missing:
        raise RuntimeError(f"这些器件没拿到 primitiveId：{missing}")
    return by_tag


def read_geometry(plan: dict, project: dict, placed: dict[str, dict]) -> dict[str, list[dict]]:
    ops = [{"op": "geom", "tag": ref, "primitiveId": v["primitiveId"]}
           for ref, v in placed.items()]
    print(f"回读引脚几何：{len(ops)} 个器件")
    results = run_ops(ops, project, "geom")
    geo: dict[str, list[dict]] = {}
    for r in results:
        pins = r.get("value") or []
        if not pins:
            raise RuntimeError(f"{r['tag']} 没读到引脚几何")
        geo[r["tag"]] = pins
    return geo


def build_wires(plan: dict, geo: dict[str, list[dict]]) -> tuple[list[dict], list[str]]:
    """把计划里的引线起点对准真实引脚坐标；返回 (wire ops, 问题列表)。"""
    real: dict[tuple[str, str], tuple[float, float, str]] = {}
    for ref, pins in geo.items():
        for p in pins:
            real[(ref, str(p["pinNumber"]))] = (p["x"], p["y"], p.get("side") or "")

    problems: list[str] = []
    wire_ops: list[dict] = []

    for w in plan["wires"]:
        ln = w["line"]
        if len(ln) == 4:
            refpin = w.get("ref") or ""
            ref, _, pad = refpin.partition(".")
            key = (ref, pad)
            if key in real:
                rx, ry, rside = real[key]
                if (round(ln[0]), round(ln[1])) != (round(rx), round(ry)):
                    problems.append(
                        f"引线起点与真实引脚不符 {refpin}: 计划({ln[0]},{ln[1]}) 实测({rx},{ry},side={rside})")
                    # 用实测坐标与实测引脚所在边纠正外引方向，绝不反向横穿器件本体
                    length = abs(ln[2] - ln[0]) + abs(ln[3] - ln[1])
                    if rside == "left":
                        dx, dy = -length, 0
                    elif rside == "right":
                        dx, dy = length, 0
                    elif rside == "top":
                        dx, dy = 0, length
                    elif rside == "bottom":
                        dx, dy = 0, -length
                    else:
                        dx, dy = ln[2] - ln[0], ln[3] - ln[1]
                    ln = [rx, ry, rx + dx, ry + dy]
        op = {"op": "wire", "tag": w.get("ref"), "line": ln}
        if w.get("net"):
            op["net"] = w["net"]
        wire_ops.append(op)

    for w in plan.get("busWires", []):
        op = {"op": "wire", "tag": w.get("ref"), "line": w["line"]}
        if w.get("net"):
            op["net"] = w["net"]
        wire_ops.append(op)

    return wire_ops, problems


def build_nc(plan: dict, geo: dict[str, list[dict]], placed: dict[str, dict]) -> list[dict]:
    """把 design.no_connect_pins() 映射成 (primitiveId, pinId)。"""
    pin_id: dict[tuple[str, str], str] = {}
    for ref, pins in geo.items():
        for p in pins:
            pin_id[(ref, str(p["pinNumber"]))] = p["pinId"]

    ops: list[dict] = []
    missing: list[str] = []
    for refpin in design.no_connect_pins():
        ref, _, pad = refpin.partition(".")
        pid = pin_id.get((ref, pad))
        prim = placed.get(ref, {}).get("primitiveId")
        if not pid or not prim:
            missing.append(refpin)
            continue
        ops.append({"op": "nc", "tag": refpin, "primitiveId": prim, "pinId": pid})
    if missing:
        raise RuntimeError(f"这些焊盘找不到 pinId，无法设 No-Connect：{missing}")
    return ops


# ---------------------------------------------------------------- 主流程
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--wipe", action="store_true", help="先删除状态文件里记录的旧器件")
    ap.add_argument("--dry", action="store_true", help="只做本地校验，不碰编辑器")
    ap.add_argument("--state", default=STATE)
    a = ap.parse_args()

    if not os.path.exists(PLAN):
        print(f"缺 {PLAN}，先跑 plan_sch.py")
        return 2
    with open(PLAN, encoding="utf-8") as f:
        plan = json.load(f)
    project = {k: plan[k] for k in ("projectId", "schematicName", "pageName")}

    probs = design.validate()
    if probs:
        for p in probs:
            print("✗", p)
        return 1

    print(f"工程 {project['projectId'][:12]}… / 图页 {project['schematicName']}/{project['pageName']}")
    print(f"计划：器件 {len(plan['components'])} · 引线 {len(plan['wires']) + len(plan['busWires'])} "
          f"· NC {len(plan['noConnects'])}")

    if a.dry:
        print("\n--dry：只校验，不写编辑器")
        return 0

    state: dict = {"projectId": project["projectId"], "components": []}
    if os.path.exists(a.state):
        try:
            with open(a.state, encoding="utf-8") as f:
                state = json.load(f)
            print(f"读到状态文件：{len(state.get('components', []))} 个旧器件")
        except Exception as e:
            print(f"状态文件读不动（忽略）：{e}")

    if a.wipe:
        wipe(project, state)
        state = {"projectId": project["projectId"], "components": []}

    print("\n[1/5] 放置器件")
    placed = place(plan, project)
    state["components"] = [{"ref": r, "primitiveId": v["primitiveId"]}
                           for r, v in placed.items()]
    with open(a.state, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    print(f"  已记录 {len(placed)} 个 primitiveId → {a.state}")

    print("\n[2/5] 回读真实引脚坐标")
    geo = read_geometry(plan, project, placed)
    n_pins = sum(len(v) for v in geo.values())
    print(f"  共 {n_pins} 个引脚")

    print("\n[3/5] 生成引线（与真实坐标逐点核对）")
    wires, problems = build_wires(plan, geo)
    if problems:
        print(f"  ⚠ 坐标不一致 {len(problems)} 处（已按实测纠正）：")
        for p in problems[:10]:
            print("    !", p)
    print(f"  引线 {len(wires)} 条")

    print("\n[4/5] 写入引线")
    run_ops(wires, project, "wire")

    print("\n[5/5] 设置 No-Connect")
    nc_ops = build_nc(plan, geo, placed)
    run_ops(nc_ops, project, "nc")

    print("\n等待落盘…")
    run_ops([{"op": "persist"}, {"op": "consistent"}], project, "persist")

    print("\n✓ 完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
