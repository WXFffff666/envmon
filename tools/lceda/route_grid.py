# -*- coding: utf-8 -*-
"""
自建网格布线器（两层曼哈顿 A*）。

为什么自己写
------------
嘉立创 EDA 的 `pcb_Document.autoRouting` / `startAutoRouting` 在本机这块板上
一律返回 0 通（连 2 焊盘网络都 275ms 判死，作业日志显示所有焊盘在 sealed precheck
里被封死）。常规/极速、带参/无参、清空铺铜后重跑都试过，不再指望它。

算法
----
* 栅格：0.5mm（19.685 mil），板框 2401.576×2165.356 mil → 122×110 格，两层共 26840 节点；
* 障碍：所有焊盘按 "(线宽/2 + 间距 + 半格)" 外扩后占格；板外、安装孔不可走；
* 顺序：按网络焊盘数从多到少（GND 跳过，交给铺铜）；
* 连法：先对焊盘做最小生成树，再逐段 A*；层间切换按过孔计费；
* 占位：布完一个网络后把它经过的格子在对应层上封住（含 1 格外扩），防止后续网络撞线。

输出
----
`route_plan.json`：{segments:[{net,layer,x1,y1,x2,y2,width}], vias:[{net,x,y,hole,dia}]}
`--apply` 时交给 apply_pcb.js 写进 EDA。

用法：
    python tools/lceda/route_grid.py            # 只规划，输出统计
    python tools/lceda/route_grid.py --apply    # 规划并写入 PCB
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(HERE, "project.json")
INV = os.path.join(HERE, "pad_inventory.json")
PLAN = os.path.join(HERE, "route_plan.json")
APPLY = os.path.join(HERE, "apply_pcb.js")
LCEDA = os.path.join(HERE, "lceda.py")

MM = 39.3701
# 0.25mm：USB-C 排针是 0.5mm 间距，用 0.5mm 栅格时相邻焊盘的间距缓冲区会互相盖住对方中心，
# 焊盘变成孤岛（实测就是这样，CC1/CC2 直接「起点被封」）。
CELL = 0.25 * MM             # 9.8425 mil
# 间距用 DRC 的真实要求，不是设计文档里写的 6mil。
# 实测（drc_last.json 里 Safe Spacing 的 clearance 字段）要求 0.5984mm = 23.56mil；
# 按 6mil 布出来的板子会报 85 条间距违规，白布一遍。
# 间距以 DRC **实际报出来的 need 值**为准，不是规则表里那个数、也不是设计文档。
# 实测（drc_last.json 的 Safe Spacing）：Track↔SMD Pad 要求 0.7874mm = 31mil。
# 按 0.2mm 布会报 84 条违规，按 31mil 布才对得上。
CLEAR = 0.2 * MM             # 7.874 mil —— 与当前 DRC 规则表一致（已核对：全表 0.2mm）
# 余量：除了"严格大于"，还要吃掉**栅格量化误差** ——
# 封的是"格中心落入禁区"，而线段走格中心之间，边缘还能再靠近约半格 + 线半宽。
# 只留 2mil 时实测仍报 30 条 Track↔SMD Pad 违规。这里按一格(9.84)再加 2 留。
EPS = 4.0
VIA_COST = 18                # 换层代价（格）
# 过孔尺寸。实测 12/24 mil（0.3/0.6mm）时报了 32 条 Hole×Hole（要求 1.1811mm 孔心距）
# 和 9 条 Via×Via —— 过孔太胖、彼此太近。JLC 免费券工艺：最小孔 0.3mm、孔环 ≥0.3mm，
# 所以 0.3/0.6mm 本身合规，问题在**间距**：孔心距要 ≥1.1811mm（Other Spacing 的
# hole2Hole），焊环间距要 ≥0.7874mm（Safe Spacing 的 Via×Via）。
# 这里把孔环收到 0.2mm（0.3 孔 + 0.2 环 = 0.5mm 外径），并让 block_via 按真实间距封格。
VIA_HOLE, VIA_DIA = 12.0, 20.0
# 孔心距要求（Other Spacing → hole2Hole，mm → mil）
HOLE2HOLE = 1.1811 * MM

# 线宽（mil）：电源粗、信号细
WIDTH = {"VBUS": 24.0, "3V3": 24.0}
DEFAULT_WIDTH = 8.0
# 栅格障碍按最宽的线建表（记录每格到焊盘的真实距离）；
# 判定时 free_for 按本网络自己的线宽筛 —— 窄线能过的格宽线过不了。
MAX_WIDTH = max(list(WIDTH.values()) + [DEFAULT_WIDTH])

# 细脚距器件处电源线必须收窄（neck down）才穿得过去 —— 物理约束，不是算法问题。
# 实测：24mil 的 VBUS/3V3 在 J1（0.5mm 排针）、U3（DFN-6 0.65mm）、U1（0.8mm）
# 的焊盘处净距不够，起终点直接被封；同样这几条腿用 8mil 就能通。
# JLC 免费券是 1oz 铜：0.25mm 线宽按 IPC-2152 约能过 0.9A，这块板峰值才 300mA，
# 载流完全够；真正需要粗线的只有 VBUS 输入那一小段，用铺铜补即可。
NECK_WIDTH = 10.0

# 默认跳过 GND（想靠双面铺铜连）。但实测这块板的覆铜建得出来却灌注不出铜
# （pouredCount 恒为 0，61 条 GND 飞线一条不消），所以用 --with-gnd 让布线器显式连地。
SKIP_NETS = {"GND"}


def invoke(ops, timeout_ms=600000):
    arg = json.dumps({"ops": ops}, ensure_ascii=False, separators=(",", ":"))
    cmd = [sys.executable, LCEDA, "js", APPLY, "--args", arg, "--timeout", str(timeout_ms)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 180)
    out = (p.stdout or b"").decode("utf-8", "replace")
    i = out.find("{")
    if i < 0:
        raise RuntimeError(out[:800])
    return json.loads(out[i:])


class Grid:
    def __init__(self, w_mil: float, h_mil: float):
        self.nx = int(math.ceil(w_mil / CELL))
        self.ny = int(math.ceil(h_mil / CELL))
        # free[layer][j][i]：板边/安装孔等结构性不可走
        self.free = {1: [[True] * self.nx for _ in range(self.ny)],
                     2: [[True] * self.nx for _ in range(self.ny)]}
        self.owner = {}          # (layer,i,j) -> net（已布线的占位）
        # (layer,i,j) -> {net,...}：若有一根 DEFAULT_WIDTH 的线从该格中心穿过，
        # 会违反哪些网络焊盘的间距。**按真实几何距离算**（点→矩形），不用外扩矩形。
        #
        # 为什么必须精确：早先版本把焊盘按 `半宽 + 间距 + EPS` 外扩成矩形当障碍，
        # EPS=4mil 一加，U1（ESP32-C3-MINI-1，0.8mm 脚距）的相邻焊盘避让圈直接互相盖住
        # 对方中心 —— 实测 U1.26(USB_DM) 的中心格被 USB_DP 的避让圈封死，
        # 3x3 邻域全 0，连 USB_DM/USB_DP/LED_STATUS 这些 2 焊盘网络都布不通。
        # 精确距离下：U1.26 中心到 U1.27 焊盘边 14.7mil > 需求 11.87mil，本该可走。
        self.near = {}
        # 已有过孔占的格：via_fits 要按孔心距（46.5mil）避开它们，
        # 光靠 owner 不够 —— 实测报过 16 条 Hole×Hole。
        self.via_cells = set()
        # 每条腿的"出脚区"：现在用精确几何，不需要了。
        self.leg_ok = set()

    def cell_of(self, x, y):
        i = min(max(int(x // CELL), 0), self.nx - 1)
        j = min(max(int(y // CELL), 0), self.ny - 1)
        return i, j

    def center(self, i, j):
        return (i + 0.5) * CELL, (j + 0.5) * CELL

    def mark_near(self, cx, cy, hw, hh, layers, net, need):
        """把「线宽 need 范围内会碰到这个焊盘」的格子记到 near 里。

        need = 线半宽 + 间距。判定用点到矩形的真实距离，不是外扩矩形，
        这样细脚距器件（U1 0.8mm、USB-C 0.5mm）的相邻焊盘不会互相封死。

        near[(L,i,j)] 存的是 {net: 该网络走线需要的净距}。
        查询时按**本网络自己的线宽**比：窄线可以贴着走，宽线不行。
        """
        x0, x1 = cx - hw - need, cx + hw + need
        y0, y1 = cy - hh - need, cy + hh + need
        i0, j0 = self.cell_of(x0, y0)
        i1, j1 = self.cell_of(x1, y1)
        for L in layers:
            for j in range(j0, j1 + 1):
                for i in range(i0, i1 + 1):
                    if not (0 <= i < self.nx and 0 <= j < self.ny):
                        continue
                    px, py = self.center(i, j)
                    # 点到矩形的距离（矩形内部为 0）
                    dx = max(abs(px - cx) - hw, 0.0)
                    dy = max(abs(py - cy) - hh, 0.0)
                    dist = math.hypot(dx, dy)
                    if dist < need:
                        d = self.near.setdefault((L, i, j), {})
                        if net not in d or d[net] > dist:
                            d[net] = dist

    def block_via(self, net, x, y, layers=(1, 2)):
        """过孔占位：按真实间距要求封格，两层都要封。

        要同时满足两个规则（实测各报过一批）：
          · Safe Spacing 的 Via×Via / Via×Pad：焊环间距 ≥ 0.7874mm（31mil）
          · Other Spacing 的 hole2Hole：孔心距 ≥ 1.1811mm（46.5mil）
        取两者更大的那个作为封锁半径 —— 孔心距是瓶颈。
        """
        r_mil = max(VIA_DIA / 2 + CLEAR, HOLE2HOLE / 2)
        i0, j0 = self.cell_of(x - r_mil, y - r_mil)
        i1, j1 = self.cell_of(x + r_mil, y + r_mil)
        for L in layers:
            for j in range(j0, j1 + 1):
                for i in range(i0, i1 + 1):
                    if 0 <= i < self.nx and 0 <= j < self.ny:
                        key = (L, i, j)
                        if key not in self.owner:
                            self.owner[key] = net
                            self.free[L][j][i] = False
        # 记下过孔实际所在的格，via_fits 用它按孔心距避让
        ci, cj = self.cell_of(x, y)
        for L in layers:
            self.via_cells.add((L, ci, cj))

    def block_own(self, net, path, ring=1):
        """布线占位：沿该网络走过的格子（含 ring 格外扩）在对应层上封住。

        path 的元素是 (i, j, layer)，层由路径自己带，不需要外部再传。
        """
        for (i, j, L) in path:
            for dj in range(-ring, ring + 1):
                for di in range(-ring, ring + 1):
                    ii, jj = i + di, j + dj
                    if 0 <= ii < self.nx and 0 <= jj < self.ny:
                        key = (L, ii, jj)
                        if key not in self.owner:
                            self.owner[key] = net
                            self.free[L][jj][ii] = False


def pad_rect(p):
    """焊盘的外形 → (半宽, 半高)，单位 mil。只处理 RECT / ELLIPSE。"""
    shape = p.get("pad") or []
    if not shape:
        return 0.0, 0.0
    kind = str(shape[0]).upper()
    if kind in ("RECT", "ELLIPSE", "OVAL", "ROUND") and len(shape) >= 3:
        return float(shape[1]) / 2.0, float(shape[2]) / 2.0
    return 0.0, 0.0


def pad_layers(p):
    # layer 12 = MULTI（通孔，两层都有）；1 = 顶层；2 = 底层
    return [1, 2] if p.get("layer") == 12 else [int(p.get("layer") or 1)]


def build_grid(pads, board):
    g = Grid(board[0], board[1])
    for p in pads:
        hw, hh = pad_rect(p)
        h = p.get("hole")
        if h and isinstance(h, list) and len(h) >= 2:
            hw = max(hw, float(h[1]) / 2.0)
            hh = max(hh, float(h[1]) / 2.0)
        layers = pad_layers(p)
        net = (p.get("net") or "").strip()
        # ⚠️ NC 焊盘（没网络）也必须当障碍！
        # 实测教训：只给有网络的焊盘建表，结果 28 条 Safe Spacing（Track×SMD Pad，
        # minDistance=0）—— 线直接压在 U5.4 / U1.25 / U1.10 这些 NC 脚上。
        # NC 焊盘照样有铜，走线压上去就是间距违规。
        # 用一个伪网络名标记，任何网络都会避开它。
        g.mark_near(float(p["x"]), float(p["y"]), hw, hh, layers,
                    net or "__NC__", MAX_WIDTH / 2 + CLEAR)
    # 板边内缩
    edge = 20.0
    for L in (1, 2):
        for j in range(g.ny):
            row = g.free[L][j]
            for i in range(g.nx):
                cx, cy = g.center(i, j)
                if not (edge <= cx <= board[0] - edge and edge <= cy <= board[1] - edge):
                    row[i] = False
    return g


def width_of(net: str) -> float:
    """这个网络实际用的线宽。

    电源网络用 NECK_WIDTH 而不是 WIDTH 里写的 24mil：细脚距器件处 24mil 穿不过去
    （实测 J1/U3/U1 的焊盘处起终点直接被封），而 0.25mm 在 1oz 铜上载流约 0.9A，
    这块板峰值 300mA，够用。
    """
    return NECK_WIDTH if net in WIDTH else DEFAULT_WIDTH


# 分层偏好：电源走底层、信号走顶层，两类各占一层不互相挤占。
LAYER_PENALTY = 3          # 走非偏好层每格多花的代价（格）
POWER_NETS = set(WIDTH)    # VBUS / 3V3


def preferred_layer(net: str) -> int:
    return 2 if net in POWER_NETS else 1


def free_for(g, L, i, j, net, refs=()):
    """该格对本网络是否可走。

    可走 = 本网络自己已占的格（走线/占位）→ 可走（同网络可以贴着自己走）
          其它网络占的格                  → 不可走
          结构性不可走（板边）            → 不可走
          该格离**别的网络**的焊盘不足本网络线宽所需的净距 → 不可走
          其余                            → 可走

    ⚠️ 「本网络自己占的格也可走」这条是必须的：block_own 会把走过的格子标成障碍，
    如果 free_for 不认自己网络的占用，同一网络的第二段就会撞上第一段留下的封条，
    表现为"起点终点都空但搜不到通路"（J3 两个 GND 脚就是这么失败的）。
    """
    if not (0 <= i < g.nx and 0 <= j < g.ny):
        return False
    own = g.owner.get((L, i, j))
    if own is not None:
        return own == net
    if (L, i, j) in g.leg_ok:
        return True
    if not g.free[L][j][i]:
        return False
    need = width_of(net) / 2 + CLEAR
    for other, dist in (g.near.get((L, i, j)) or {}).items():
        if other != net and dist < need:
            return False                  # 会碰到别的网络的焊盘
    return True


def via_fits(g, i, j, net):
    """在 (i,j) 这一格打过孔，两层都放得下吗。

    过孔的净距要求（焊环间距 31mil、孔心距 46.5mil）比走线大得多，
    所以要单独查：这一格在**两层**上、周围 r 范围内都不能碰到别的网络的焊盘。

    ⚠️ 还要查**已有过孔**的孔心距 —— 实测教训：只查焊盘不查过孔，
    报出 16 条 Other Spacing（Hole×Hole，clearance=1.1811mm）。
    """
    r = max(VIA_DIA / 2 + CLEAR, HOLE2HOLE / 2)
    span = int(math.ceil(r / CELL))
    for L in (1, 2):
        for dj in range(-span, span + 1):
            for di in range(-span, span + 1):
                ii, jj = i + di, j + dj
                if not (0 <= ii < g.nx and 0 <= jj < g.ny):
                    return False
                for other in (g.near.get((L, ii, jj)) or {}):
                    if other != net:
                        return False
                own = g.owner.get((L, ii, jj))
                if own is not None and own != net:
                    return False
                # 已有过孔：owner 记的是网络，但过孔的孔心距要求比走线更严，
                # 所以任何已有占位（哪怕同网络）都按孔心距挡住 —— 同网络过孔叠在一起
                # 在制造上就是"孔重叠"，JLC 会判废。
                if g.via_cells and (L, ii, jj) in g.via_cells:
                    return False
    return True


def astar(g, start, goal, net, layers=(1, 2), refs=()):
    """start/goal = (i,j,layer)。返回 [(i,j,layer), ...] 或 None。

    refs 是起终点焊盘所属器件，用于同封装间距豁免。
    """
    def h(n):
        return abs(n[0] - goal[0]) + abs(n[1] - goal[1])

    if not free_for(g, start[2], start[0], start[1], net, refs):
        return None
    if not free_for(g, goal[2], goal[0], goal[1], net, refs):
        return None

    openq = [(h(start), 0, start, None)]
    came = {}
    best = {start: 0}
    while openq:
        _f, gcost, cur, prev = heapq.heappop(openq)
        if cur in came:
            continue
        came[cur] = prev
        if cur == goal:                      # 必须连层一起对上
            path = []
            n = cur
            while n is not None:
                path.append(n)
                n = came[n]
            return path[::-1]
        i, j, L = cur
        nbrs = []
        # 分层偏好：电源网（VBUS/3V3）偏好底层，信号网偏好顶层。
        # 两类网络各占一层就不会互相挤占走廊 —— 实测 3V3（15 焊盘，要穿整板）
        # 和 I2C_SCL/USB_DM_C 在同一层上抢路，来回换顺序都只能通一个。
        pref = preferred_layer(net)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ii, jj = i + di, j + dj
            if free_for(g, L, ii, jj, net, refs):
                nbrs.append((ii, jj, L, 1 + (0 if L == pref else LAYER_PENALTY)))
        for L2 in layers:
            if L2 == L:
                continue
            if free_for(g, L2, i, j, net, refs):
                # 换层要在这一格打过孔 —— 过孔的孔环和孔心距比走线宽得多，
                # 光"两层都可走"不够，还要看这一格周围容不容得下过孔。
                # 实测教训：不查这一条就出了 14 条 SMD Pad×Via
                # （过孔直接打在 U1/J1/U3 的焊盘旁边）和 9 条 Via×Via。
                if via_fits(g, i, j, net):
                    nbrs.append((i, j, L2, VIA_COST))
        for ii, jj, LL, cost in nbrs:
            nc = gcost + cost
            nxt = (ii, jj, LL)
            if nxt in came or (nxt in best and best[nxt] <= nc):
                continue
            best[nxt] = nc
            heapq.heappush(openq, (nc + h(nxt), nc, nxt, cur))
    return None


def mst_order(points):
    """简单 Prim：返回连接顺序（点索引对）。"""
    n = len(points)
    if n < 2:
        return []
    in_tree = {0}
    edges = []
    while len(in_tree) < n:
        best = None
        for a in in_tree:
            for b in range(n):
                if b in in_tree:
                    continue
                d = math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1])
                if best is None or d < best[0]:
                    best = (d, a, b)
        edges.append((best[1], best[2]))
        in_tree.add(best[2])
    return edges


def _dir(a, b):
    """a→b 的单位方向（只可能是四向之一）。"""
    di, dj = b[0] - a[0], b[1] - a[1]
    return (0 if di == 0 else (1 if di > 0 else -1),
            0 if dj == 0 else (1 if dj > 0 else -1))


def validate_segments(segs, pads, verbose=False):
    """写盘前用它自己核一遍：有没有线压到别的网络的焊盘上。

    为什么必须有这一步：栅格避让和"最后真写进 PCB 的线"之间对不上过 ——
    DRC 报 46 条 minDistance=0 的铜贴铜，而图上看不出来。信任栅格没用，
    只能在出口按真实几何验一遍。违规的网络整网丢弃（宁可不通，不可短路）。

    同封装豁免：走线的起终点焊盘如果和被检焊盘属于同一器件，则不判违规
    （DRC 对同封装焊盘豁免间距；0603 两焊盘只隔 27.5 mil < 31 mil 要求）。
    """
    bad = {}
    offenders = set()      # 违规段的索引：只丢这几段，不整网丢弃
    for idx, s in enumerate(segs):
        net = s["net"]
        L = s["layer"]
        w2 = float(s.get("width") or DEFAULT_WIDTH) / 2.0
        x1, y1, x2, y2 = s["x1"], s["y1"], s["x2"], s["y2"]
        length = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(length / (CELL * 0.5)))
        # 这条线两端各自所属器件（路由时记在 refs 里）
        seg_refs = set(s.get("refs") or ())
        for p in pads:
            pn = (p.get("net") or "").strip() or "__NC__"
            if pn == net:
                continue
            pl = [1, 2] if int(p.get("layer") or 1) == 12 else [int(p.get("layer") or 1)]
            if L not in pl:
                continue
            hw, hh = pad_rect(p)
            if hw <= 0 or hh <= 0:
                continue
            pref = (p.get("componentRef") or "").strip()
            if pref and pref in seg_refs:
                continue                      # 同封装，DRC 豁免
            cx, cy = float(p["x"]), float(p["y"])
            need = CLEAR + w2
            for k in range(steps + 1):
                t = k / steps
                px = x1 + (x2 - x1) * t
                py = y1 + (y2 - y1) * t
                # 点到矩形真实距离（与栅格 mark_near 同一口径），矩形内部为 0
                dx = max(abs(px - cx) - hw, 0.0)
                dy = max(abs(py - cy) - hh, 0.0)
                if math.hypot(dx, dy) < need:
                    bad.setdefault(net, set()).add(pn)
                    offenders.add(idx)
                    break
    if verbose and bad:
        for n, peers in bad.items():
            print(f"    ✗ {n} 与 {', '.join(sorted(peers))} 的焊盘重叠")
    return bad, offenders


def validate_vias(vias, pads, verbose=False):
    """出口校验过孔：有没有打到别的网络（或 NC）的焊盘上。

    实测教训：不查这一条报过 14 条 SMD Pad×Via（过孔打在 U1/J1/U3 焊盘旁）
    和 7 条 SMD Pad×Hole。孔心距要求 1.1811mm，比焊环间距更严。
    """
    bad = {}
    offenders = set()
    need = max(VIA_DIA / 2 + CLEAR, HOLE2HOLE / 2)
    for idx, v in enumerate(vias):
        net = v["net"]
        vx, vy = float(v["x"]), float(v["y"])
        for p in pads:
            pn = (p.get("net") or "").strip() or "__NC__"
            if pn == net:
                continue
            hw, hh = pad_rect(p)
            if hw <= 0 or hh <= 0:
                continue
            cx, cy = float(p["x"]), float(p["y"])
            dx = max(abs(vx - cx) - hw, 0.0)
            dy = max(abs(vy - cy) - hh, 0.0)
            if math.hypot(dx, dy) < need:
                bad.setdefault(net, set()).add(pn)
                offenders.add(idx)
                break
    if verbose and bad:
        for n, peers in bad.items():
            print(f"    ✗ 过孔 {n} 压到 {', '.join(sorted(peers))} 的焊盘")
    return bad, offenders


def path_to_segments(g, path, net, width, refs=()):
    """把格路径压成直线段；换层处记一个过孔。

    规则：同一层上沿着直线一直走，直到「拐弯」或「换层」才收一段。
    段端点用格中心坐标 —— 起点格就是焊盘所在格，中心落在焊盘内部，电气上已经连通，
    不需要再把端点吸附到焊盘中心（吸附反而可能拉出斜线）。

    refs 记进每一段：出口校验（validate_segments）靠它对同封装焊盘豁免间距。
    """
    segs, vias = [], []
    if not path:
        return segs, vias

    def emit(a, b):
        if a[:2] == b[:2]:
            return
        x1, y1 = g.center(a[0], a[1])
        x2, y2 = g.center(b[0], b[1])
        segs.append({"net": net, "layer": a[2], "x1": x1, "y1": y1,
                     "x2": x2, "y2": y2, "width": width,
                     "refs": list(refs)})

    run_start = path[0]
    prev = path[0]
    for node in path[1:]:
        if node[2] != prev[2]:
            emit(run_start, prev)
            x, y = g.center(prev[0], prev[1])
            vias.append({"net": net, "x": x, "y": y, "hole": VIA_HOLE, "dia": VIA_DIA})
            run_start = node
        elif prev[:2] != run_start[:2] and _dir(run_start, prev) != _dir(prev, node):
            emit(run_start, prev)            # 拐弯
            run_start = prev
        prev = node
    emit(run_start, prev)
    return simplify(segs), vias


def simplify(segs):
    """合并同层共线的相邻段。"""
    out = []
    for s in segs:
        if out:
            p = out[-1]
            same = (p["net"] == s["net"] and p["layer"] == s["layer"]
                    and abs(p["x2"] - s["x1"]) < 1e-6 and abs(p["y2"] - s["y1"]) < 1e-6
                    and ((abs(p["y1"] - p["y2"]) < 1e-6 and abs(s["y1"] - s["y2"]) < 1e-6)
                         or (abs(p["x1"] - p["x2"]) < 1e-6 and abs(s["x1"] - s["x2"]) < 1e-6)))
            if same:
                p["x2"], p["y2"] = s["x2"], s["y2"]
                continue
        out.append(dict(s))
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--with-gnd", action="store_true",
                    help="把 GND 也显式布线（不依赖铺铜灌注）")
    a = ap.parse_args()

    if a.with_gnd:
        SKIP_NETS.discard("GND")

    inv = json.load(open(INV, encoding="utf-8"))
    board_src = inv["boardLine"]["src"]
    board = (float(board_src[3]), float(board_src[4]))
    pads = inv["pads"]

    by_net: dict[str, list[dict]] = {}
    for p in pads:
        n = (p.get("net") or "").strip()
        if not n or n in SKIP_NETS:
            continue
        by_net.setdefault(n, []).append(p)

    print(f"板框 {board[0]:.1f} × {board[1]:.1f} mil · 焊盘 {len(pads)}")
    base = build_grid(pads, board)
    print(f"栅格 {base.nx} × {base.ny} × 2 层 = {base.nx * base.ny * 2} 节点")
    free_n = sum(1 for L in (1, 2) for j in range(base.ny) for i in range(base.nx)
                 if base.free[L][j][i])
    print(f"可走节点 {free_n}（{free_n / (base.nx * base.ny * 2) * 100:.1f}%）")

    def route_once(nets, verbose=False):
        """按给定顺序布一遍，返回 (segs, vias, failed, debug)。"""
        g = build_grid(pads, board)          # 每次尝试都用干净栅格
        segs_all, vias_all, fail, dbg = [], [], [], []
        for net in nets:
            ps = by_net[net]
            width = width_of(net)
            cells = [(g.cell_of(float(p["x"]), float(p["y"])),
                      int(p.get("layer") if p.get("layer") != 12 else 1)) for p in ps]
            pts = [(c[0][0], c[0][1]) for c in cells]
            order = mst_order(pts) if len(pts) > 1 else []
            ok_all, net_segs, net_vias = True, [], []
            bad_legs = 0
            for (ai, bi) in order:
                s_i, s_j = cells[ai][0]
                e_i, e_j = cells[bi][0]
                sl, el = cells[ai][1], cells[bi][1]
                # 这条腿起终点所属器件 —— 同封装焊盘之间 DRC 豁免间距，
                # 靠它才能从 0603 那种"两焊盘只隔 27.5 mil"的器件里出脚。
                leg_refs = tuple(
                    r for r in (ps[ai].get("componentRef"), ps[bi].get("componentRef")) if r
                )
                # 间距按真实规则（0.2mm）算之后，焊盘能从垂直方向正常出脚，
                # 不需要"出脚区无条件放行"这种会放走短路的做法，这里留空。
                g.leg_ok = set()
                path = astar(g, (s_i, s_j, sl), (e_i, e_j, el), net, refs=leg_refs)
                if not path:
                    # 一条腿失败不再丢弃整个网络：其余腿照样布，部分连通也是连。
                    # 64 个焊盘的 GND 能过 59/63 条腿，abort 掉就一条都不剩。
                    ok_all = False
                    bad_legs += 1
                    if verbose:
                        why = []
                        if not free_for(g, sl, s_i, s_j, net, leg_refs):
                            why.append("起点被封")
                        if not free_for(g, el, e_i, e_j, net, leg_refs):
                            why.append("终点被封")
                        if not why:
                            why.append("起点终点都空但搜不到通路")
                        dbg.append("    ↳ {} 段 {}→{} 失败：{}".format(
                            net, (s_i, s_j, sl), (e_i, e_j, el), "；".join(why)))
                    continue
                sg, vi = path_to_segments(g, path, net, width, refs=leg_refs)
                net_segs.extend(sg)
                net_vias.extend(vi)
                # 占位格数按线宽算：相邻走线中心距必须 ≥ 线宽 + 间距。
                # 只用 1 格（9.84mil）时，8mil 线 + 6mil 间距需要 10mil，刚好不够，
                # 实测 DRC 报了 58 条 Safe Spacing —— 所以这里向上取整并按线宽放大。
                ring = max(1, int(math.ceil((width / 2 + CLEAR + EPS) / CELL)))
                g.block_own(net, path, ring=ring)
                for v in vi:
                    g.block_via(net, v["x"], v["y"])
            # 部分布通也要保留：连上的那些腿就是实打实的连通性
            if net_segs:
                segs_all.extend(simplify(net_segs))
                vias_all.extend(net_vias)
            if not ok_all:
                fail.append(net)
        if verbose:
            for line in dbg[:24]:
                print(line)
        return segs_all, vias_all, fail, dbg

    # 顺序对布通率影响很大（同批网络换个顺序就通了），所以多试几种取最优
    import random
    rnd = random.Random(20261207)
    orders = []

    def by_mst_len(ns):
        def total(n):
            ps = by_net[n]
            cells = [tuple(base.cell_of(float(p["x"]), float(p["y"]))) for p in ps]
            return sum(math.hypot(cells[a][0] - cells[b][0], cells[a][1] - cells[b][1])
                       for a, b in (mst_order(cells) if len(cells) > 1 else []))
        return sorted(ns, key=total)

    orders.append(("焊盘少→多", sorted(by_net, key=lambda n: (len(by_net[n]), n))))
    orders.append(("焊盘多→少", sorted(by_net, key=lambda n: (-len(by_net[n]), n))))
    orders.append(("连线短→长", by_mst_len(list(by_net))))
    orders.append(("连线长→短", list(reversed(by_mst_len(list(by_net))))))
    # GND 最先布：它焊盘最多（64 个）且分布在全板，最需要通道。
    # 实测：GND 排后面时，它的焊盘会被 VBUS/3V3/I2C 的走线围死，
    # 事后补线时直线会压到别的网络焊盘（诊断输出里全是「直线压到 VBUS/3V3」）。
    if "GND" in by_net:
        orders.append(("GND 优先", ["GND"] + [n for n in by_net if n != "GND"]))
        orders.append(("GND 优先 + 焊盘少→多",
                       ["GND"] + sorted((n for n in by_net if n != "GND"),
                                        key=lambda n: (len(by_net[n]), n))))
    # 多给一些随机起点：这块板的失败网络互相挤占走廊，
    # 顺序对布通率影响很大（同一批网络换个顺序就差 3 条）。
    # 24 次实测最好 17/20；这里给 60 次并多换几个种子。
    for k in range(60):
        ns = list(by_net)
        rnd.shuffle(ns)
        orders.append((f"随机#{k + 1}", ns))

    best = None
    for label, ns in orders:
        segs, vias, fail, _dbg = route_once(ns)
        done = len(by_net) - len(fail)
        print(f"  尝试「{label}」：布通 {done}/{len(by_net)}，{len(segs)} 段")
        if best is None or done > (len(by_net) - len(best[1])):
            best = (ns, fail, segs, vias, label)
        if not fail:
            break

    ns, failed, all_segs, all_vias, best_label = best
    print(f"\n采用顺序「{best_label}」，布通 {len(by_net) - len(failed)}/{len(by_net)}")

    # 重布的种子池：每轮换一批新随机顺序（而不只是把失败网络提前）。
    # 实测只靠"提前失败网络"会在 3V3↔I2C_SCL 之间来回震荡；
    # 真正有效的是换全新顺序 —— 每次重排都会得到不同的走廊分配。
    for rnd_i in range(10):
        if not failed:
            break
        improved = False

        # A) 全部失败网络提前
        cand = [n for n in ns if n in failed] + [n for n in ns if n not in failed]
        segs, vias, fail2, _dbg = route_once(cand)
        if len(fail2) < len(failed):
            print(f"  重布#{rnd_i + 1}A 失败网络全部提前："
                  f"布通 {len(by_net) - len(fail2)}/{len(by_net)}")
            ns, failed, all_segs, all_vias = cand, fail2, segs, vias
            best_label = "重布（失败网络全部优先）"
            improved = True
            continue

        # B) 逐个提前，只接受严格改善
        for net in list(failed):
            cand = [net] + [n for n in ns if n != net]
            segs, vias, fail2, _dbg = route_once(cand)
            if len(fail2) < len(failed):
                print(f"  重布#{rnd_i + 1}B「{net}」优先："
                      f"布通 {len(by_net) - len(fail2)}/{len(by_net)}")
                ns, failed, all_segs, all_vias = cand, fail2, segs, vias
                best_label = f"重布（{net} 优先）"
                improved = True
                break
        if improved:
            continue

        # C) 全新随机顺序（换种子）
        for k in range(12):
            cand = list(by_net)
            rnd.shuffle(cand)
            segs, vias, fail2, _dbg = route_once(cand)
            if len(fail2) < len(failed):
                print(f"  重布#{rnd_i + 1}C 全新顺序#{k + 1}："
                      f"布通 {len(by_net) - len(fail2)}/{len(by_net)}")
                ns, failed, all_segs, all_vias = cand, fail2, segs, vias
                best_label = f"重布（全新顺序#{k + 1}）"
                improved = True
                break
        if not improved:
            print("  拆线重布无改善，停止")
            break

    print(f"最终顺序「{best_label}」")
    for net in ns:
        ps = by_net[net]
        if net in failed:
            print(f"  ✗ {net:<12} 布不通（{len(ps)} 焊盘）")
        else:
            print(f"  ✓ {net:<12} {len(ps):>2} 焊盘")

    # 出口校验：按真实焊盘几何验一遍，把压到别的网络焊盘上的网络整网丢弃。
    # 栅格避让与最终写出的线对不上过（DRC 报 46 条铜贴铜），不能只信栅格。
    # NC 焊盘也算障碍 —— 实测 28 条 Track×SMD Pad 全是压在 NC 脚上。
    print("\n出口校验：检查走线有没有压到别的网络（或 NC）的焊盘")
    bad, offenders = validate_segments(all_segs, pads, verbose=True)
    if offenders:
        # 只丢违规的那几段，而不是整网丢弃 —— 整网丢会把 3V3/GND 这种大网络的
        # 其它已经连通的段一起扔掉，未连接数反而暴涨（实测 4 条间距换 82 条未连接）。
        kept = [s for k, s in enumerate(all_segs) if k not in offenders]
        print(f"  丢弃 {len(offenders)} 段压到别人焊盘的走线（保留其余 {len(kept)} 段）")
        all_segs = kept
    else:
        print("  没有走线压到别的网络的焊盘")

    print("出口校验：检查过孔有没有打到别的网络（或 NC）的焊盘")
    vbad, voff = validate_vias(all_vias, pads, verbose=True)
    if voff:
        all_vias = [v for k, v in enumerate(all_vias) if k not in voff]
        print(f"  丢弃 {len(voff)} 个压到别人焊盘的过孔（保留其余 {len(all_vias)} 个）")
    else:
        print("  没有过孔压到别的网络的焊盘")

    print(f"\n合计 {len(all_segs)} 段走线 / {len(all_vias)} 个过孔；失败 {len(failed)} 个网络")
    if failed:
        print("  失败：", ", ".join(failed))

    plan = {"segments": all_segs, "vias": all_vias, "failed": failed}
    with open(PLAN, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print(f"已写出 {PLAN}")

    if not a.apply:
        return 0 if not failed else 2

    proj = json.load(open(PROJ, encoding="utf-8"))
    tab = proj["pcbUuid"] + "@" + proj["projectId"]
    print("\n写入 PCB：清旧走线 → 画线 → 打过孔")
    invoke([{"op": "openDoc", "docUuid": proj["pcbUuid"]},
            {"op": "activateDoc", "tabId": tab},
            {"op": "cleanTraces"}], 300000)

    ops = [{"op": "trace", "tag": s["net"], "net": s["net"], "layer": s["layer"],
            "x1": round(s["x1"], 3), "y1": round(s["y1"], 3),
            "x2": round(s["x2"], 3), "y2": round(s["y2"], 3),
            "width": s["width"]} for s in all_segs]
    ops += [{"op": "via", "tag": v["net"], "net": v["net"], "x": round(v["x"], 3),
             "y": round(v["y"], 3), "hole": v["hole"], "dia": v["dia"]} for v in all_vias]

    B = 4000
    batch, size, n_ok, n_fail = [], 0, 0, 0
    for op in ops:
        ln = len(json.dumps(op, ensure_ascii=False, separators=(",", ":"))) + 1
        if batch and size + ln > B:
            r = invoke(batch)
            n_ok += r["okCount"]; n_fail += r["failCount"]
            batch, size = [], 0
        batch.append(op); size += ln
    if batch:
        r = invoke(batch)
        n_ok += r["okCount"]; n_fail += r["failCount"]
    print(f"写入完成：{n_ok} 成功 / {n_fail} 失败")
    invoke([{"op": "save"}], 300000)
    return 0 if n_fail == 0 and not failed else 1


if __name__ == "__main__":
    sys.exit(main())
