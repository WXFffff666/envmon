# -*- coding: utf-8 -*-
"""
PCB 自动布线收尾修复脚本（配合 pcb_route2.py 使用）：
1. 修正 U1.3 (3V3) 扇出方向：从向上穿进 U1 顶层散热焊盘改为向下 (374.0, 452.0) 换到底层空旷区走线，消除 U1 间距违规；
2. 修正 J1 (VBUS) 扇出方向：避开 J1 底部两个塑胶定位槽（Slot Region），从焊盘上方 y=423.0 跨接，消除 J1 槽间距违规；
3. 为 U1 右列散热焊盘及 U2/C5、U3/C6 局部 GND 焊盘打 12/24mil 标准接地缝合过孔（Stitching Vias），消除全部孤岛地飞线；
4. 以 preserveSilos=false 重建双面 GND 铺铜（自动剔除无源死铜孤岛）并保存、导出渲染图。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
LCEDA = os.path.join(HERE, "lceda.py")
APPLY = os.path.join(HERE, "apply_pcb.js")

MM = 39.3701
BOARD_W, BOARD_H, CORNER_R, POUR_INSET = 61.0, 55.0, 2.0, 0.3


def mm(v: float) -> float:
    return round(v * MM, 3)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    proj = json.load(open(PROJ, encoding="utf-8"))

    # 1. 删除自动布线在 U1 内部和 J1 定位槽区的违规段（兼容重跑：同时清理上一轮补过的局部 VBUS/3V3/GND 缝合线与过孔）
    del_js = """
function val(o, g) { try { return o && typeof o[g] === 'function' ? o[g]() : undefined; } catch (e) { return undefined; } }
const lines = await eda.pcb_PrimitiveLine.getAll();
const delLines = [];
for (const l of lines || []) {
  const id = val(l, 'getState_PrimitiveId');
  const net = val(l, 'getState_Net');
  const x1 = val(l, 'getState_StartX'), y1 = val(l, 'getState_StartY');
  const x2 = val(l, 'getState_EndX'), y2 = val(l, 'getState_EndY');
  // U1.3 附近 3V3 扇出段（x <= 710, 420 <= y <= 625）
  if (net === '3V3' && Math.max(x1, x2) <= 710 && Math.min(x1, x2) < 510 && Math.max(y1, y2) <= 625 && Math.min(y1, y2) >= 420) {
    delLines.push(id);
  }
  // J1 附近 VBUS 扇出段（x <= 607, y <= 530）
  if (net === 'VBUS' && Math.max(x1, x2) <= 607 && Math.max(y1, y2) <= 530) {
    delLines.push(id);
  }
  // 上一轮补过的 5 处局部 GND 短线
  if (net === 'GND') {
    delLines.push(id);
  }
}
const vias = await eda.pcb_PrimitiveVia.getAll();
const delVias = [];
for (const v of vias || []) {
  const id = val(v, 'getState_PrimitiveId');
  const net = val(v, 'getState_Net');
  const x = val(v, 'getState_X'), y = val(v, 'getState_Y');
  if (net === '3V3' && x < 440 && y > 410 && y < 630) delVias.push(id);
  if (net === 'VBUS' && x < 600 && y > 400 && y < 530) delVias.push(id);
  if (net === 'GND') delVias.push(id);
}
const rL = delLines.length ? await eda.pcb_PrimitiveLine.delete(delLines) : true;
const rV = delVias.length ? await eda.pcb_PrimitiveVia.delete(delVias) : true;
return { delLines: delLines.length, delVias: delVias.length, rL, rV };
"""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(del_js)
        jp = tf.name
    r = subprocess.run([sys.executable, LCEDA, "js", jp], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("清理局部铜线与过孔:", r.stdout.strip())

    # 2. 补入无冲突的 J1 VBUS 向上扇出、U1.3 3V3 向下扇出、5 处 12/24mil 标准 GND 缝合过孔，并重建无孤岛双面铺铜
    ops = [
        {"op": "openDoc", "docUuid": proj["pcbUuid"]},
        {"op": "cleanPours"},
        # --- J1 VBUS 向上扇出至 y=423.0 跨接（避开 y≈255 塑胶定位槽与 y=397.1 的 L2 CC2）
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 277.6, "y1": 314.4, "x2": 289.4, "y2": 314.4, "width": 10},
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 283.5, "y1": 314.4, "x2": 283.5, "y2": 423.0, "width": 10},
        {"op": "via",   "net": "VBUS", "x": 283.5, "y": 423.0, "hole": 12, "dia": 24},
        {"op": "trace", "net": "VBUS", "layer": 2, "x1": 283.5, "y1": 423.0, "x2": 472.4, "y2": 423.0, "width": 10},
        {"op": "via",   "net": "VBUS", "x": 472.4, "y": 423.0, "hole": 12, "dia": 24},
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 466.5, "y1": 314.4, "x2": 478.3, "y2": 314.4, "width": 10},
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 472.4, "y1": 314.4, "x2": 472.4, "y2": 423.0, "width": 10},
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 472.4, "y1": 423.0, "x2": 595.0, "y2": 423.0, "width": 12},
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 595.0, "y1": 423.0, "x2": 595.0, "y2": 202.2, "width": 12},
        {"op": "trace", "net": "VBUS", "layer": 1, "x1": 595.0, "y1": 202.2, "x2": 606.3, "y2": 202.2, "width": 12},
        # --- U1.3 (3V3) 向下至 (374.0, 452.0) 换至底层空旷区直连 (708.7, 617.5)
        {"op": "trace", "net": "3V3",  "layer": 1, "x1": 374.0, "y1": 473.8, "x2": 374.0, "y2": 452.0, "width": 12},
        {"op": "via",   "net": "3V3",  "x": 374.0, "y": 452.0, "hole": 12, "dia": 24},
        {"op": "trace", "net": "3V3",  "layer": 2, "x1": 374.0, "y1": 452.0, "x2": 374.0, "y2": 617.5, "width": 14},
        {"op": "trace", "net": "3V3",  "layer": 2, "x1": 374.0, "y1": 617.5, "x2": 708.7, "y2": 617.5, "width": 14},
        # --- 全部采用嘉立创双面板免费标准过孔 12mil/24mil (0.3mm/0.6mm) 缝合 GND 焊盘至底层完整地平面
        {"op": "trace", "net": "GND",  "layer": 1, "x1": 468.5, "y1": 628.4, "x2": 468.5, "y2": 783.9, "width": 10},
        {"op": "via",   "net": "GND",  "x": 468.5, "y": 706.1, "hole": 12, "dia": 24},
        {"op": "trace", "net": "GND",  "layer": 1, "x1": 1976.4, "y1": 1259.8, "x2": 2002.0, "y2": 1259.8, "width": 10},
        {"op": "via",   "net": "GND",  "x": 2002.0, "y": 1259.8, "hole": 12, "dia": 24},
        {"op": "trace", "net": "GND",  "layer": 1, "x1": 2129.9, "y1": 1259.8, "x2": 2156.6, "y2": 1275.6, "width": 8},
        {"op": "trace", "net": "GND",  "layer": 1, "x1": 2156.6, "y1": 1275.6, "x2": 2185.0, "y2": 1275.6, "width": 8},
        {"op": "via",   "net": "GND",  "x": 2185.0, "y": 1275.6, "hole": 12, "dia": 24},
        {"op": "trace", "net": "GND",  "layer": 1, "x1": 1976.4, "y1": 1063.0, "x2": 2002.0, "y2": 1063.0, "width": 10},
        {"op": "via",   "net": "GND",  "x": 2002.0, "y": 1063.0, "hole": 12, "dia": 24},
        {"op": "trace", "net": "GND",  "layer": 1, "x1": 2089.5, "y1": 1063.0, "x2": 2134.3, "y2": 1063.0, "width": 8},
        {"op": "via",   "net": "GND",  "x": 2134.3, "y": 1063.0, "hole": 12, "dia": 24},
        # --- 双面无孤岛 GND 铺铜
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
        {"op": "snapshot", "uri": "D:/Works/envmon_pcb_routed.png"},
        {"op": "snapshot", "uri": "D:/Works/envmon-repo/hardware/out/eda_pcb.png"},
    ]
    r2 = subprocess.run(
        [sys.executable, LCEDA, "js", APPLY, "--args", json.dumps({"ops": ops}, separators=(",", ":")), "--timeout", "600000"],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    res = json.loads(r2.stdout[r2.stdout.find("{"):])
    print(f"写入补线+重铺铜: ok={res['okCount']} fail={res['failCount']}")
    for it in res["results"]:
        if not it.get("ok"):
            print("  FAIL:", it)
    return 0 if res["failCount"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
