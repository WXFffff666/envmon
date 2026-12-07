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
VIA_HOLE, VIA_DIA = 12.0, 24.0

# 线宽（mil）：电源粗、信号细
WIDTH = {"VBUS": 24.0, "3V3": 24.0}
DEFAULT_WIDTH = 8.0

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
        # free[layer][j][i]
        self.free = {1: [[True] * self.nx for _ in range(self.ny)],
                     2: [[True] * self.nx for _ in range(self.ny)]}
        self.owner = {}          # (layer,i,j) -> net（已布线的占位）
        self.pad_net = {}        # (layer,i,j) -> {net,...}：该格被哪些网络的焊盘覆盖
        # (layer,i,j) -> {net,...}：该格被哪些网络的**焊盘避让区**封住。
        # 只有同时满足「在本网焊盘区内」且「没有被别的网络的避让区覆盖」才算可走，
        # 否则两个焊盘的避让圈重叠处会对两个网络同时放行，线就穿过去了（实测就是这么短路的）。
        self.block_owner = {}
        # 每条腿的"出脚区"：起终点焊盘自己的避让区。0603 这类元件两个焊盘只隔 27.5mil，
        # 比间距要求还小 —— DRC 对**同一封装内**的焊盘是豁免的，但栅格不知道谁和谁同封装
        # （焊盘表里没有位号），于是两个焊盘的避让区互相封死，焊盘连第一步都出不来。
        # 这里把起终点焊盘自己的区域无条件放行，让线能从两个焊盘之间挤出来；
        # 真穿到别人焊盘上的情况由出口校验（validate_segments）兜住并整网丢弃。
        self.leg_ok = set()

    def cell_of(self, x, y):
        i = min(max(int(x // CELL), 0), self.nx - 1)
        j = min(max(int(y // CELL), 0), self.ny - 1)
        return i, j

    def center(self, i, j):
        return (i + 0.5) * CELL, (j + 0.5) * CELL

    def mark_pad(self, cx, cy, hw, hh, layers, net):
        """记录焊盘**实际覆盖**的格子属于哪个网络（不外扩）。

        这是关键：外扩后的缓冲区会被标成障碍，但焊盘自己的中心格必须对本网络可走，
        否则 A* 从焊盘上出发的第一步就发现起点被封，直接判布不通（踩过）。
        """
        i0, j0 = self.cell_of(cx - hw, cy - hh)
        i1, j1 = self.cell_of(cx + hw, cy + hh)
        for L in layers:
            for j in range(j0, j1 + 1):
                for i in range(i0, i1 + 1):
                    self.pad_net.setdefault((L, i, j), set()).add(net)

    def block_rect(self, cx, cy, hw, hh, layers, pad=0.0, net=None):
        """把矩形（含外扩 pad）覆盖的格子标为不可走。

        net 用来记「这块禁走区是谁的」：只有当一格**只**被本网络自己的避让区覆盖时，
        本网络才可以从中穿行（那是自己的出脚通道）。否则两个焊盘的避让圈重叠处
        会对两个网络同时放行，走线直接穿过别人的间距圈（实测短路的根因）。
        """
        x0, x1 = cx - hw - pad, cx + hw + pad
        y0, y1 = cy - hh - pad, cy + hh + pad
        i0, j0 = self.cell_of(x0, y0)
        i1, j1 = self.cell_of(x1, y1)
        for L in layers:
            for j in range(j0, j1 + 1):
                row = self.free[L][j]
                for i in range(i0, i1 + 1):
                    row[i] = False
                    if net:
                        self.block_owner.setdefault((L, i, j), set()).add(net)

    def block_via(self, net, x, y, layers=(1, 2)):
        """过孔占位：过孔外径 + 间距，两层都要封。

        不单独封过孔是实测踩到的：29 条 Track↔Via + 6 条 Via↔Via 违规，
        因为 block_own 只按走线宽度封格，没算过孔的 24mil 外径。
        """
        r_mil = VIA_DIA / 2 + CLEAR + EPS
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
        # 1) 记录"本网络从自己的焊盘往外走"的可走区域。
        #    外扩量必须和下面 block_rect 的**完全一致**：两者不同会在焊盘外围留一圈
        #    「对谁都不可走」的死带（差 4mil 就够让 0603 的焊盘彻底出不来）。
        #    间距规则约束的是不同网络之间，自己焊盘周围这圈本来就是自己的出脚通道。
        _pad = DEFAULT_WIDTH / 2 + CLEAR + EPS
        if net:
            g.mark_pad(float(p["x"]), float(p["y"]), hw + _pad, hh + _pad, layers, net)
        # 2) 再把"焊盘 + 间距"的范围标成障碍。
        #    别再额外加半格：多算半格实测会把相邻焊盘的缓冲区连成整片墙，
        #    连 0.5mm 间距的 USB-C 排针都出不来（CC2/USB_DP_C 报"起点被封"）。
        g.block_rect(float(p["x"]), float(p["y"]), hw, hh, layers, pad=_pad, net=net)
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


def pad_zone_cells(g, p, infl):
    """某个焊盘按 infl 外扩后覆盖的格子集合（两层都算）。"""
    hw, hh = pad_rect(p)
    if hw <= 0 or hh <= 0:
        return set()
    x0, x1 = float(p["x"]) - hw - infl, float(p["x"]) + hw + infl
    y0, y1 = float(p["y"]) - hh - infl, float(p["y"]) + hh + infl
    i0, j0 = g.cell_of(x0, y0)
    i1, j1 = g.cell_of(x1, y1)
    out = set()
    for L in (1, 2):
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                if 0 <= i < g.nx and 0 <= j < g.ny:
                    out.add((L, i, j))
    return out


def free_for(g, L, i, j, net):
    """该格对本网络是否可走。

    可走 = 本网络自己已占的格（走线/占位）→ 可走（同网络可以贴着自己走）
          其它网络占的格          → 不可走
          未被占用且原始可走      → 可走
          被焊盘缓冲区挡住但属于本网焊盘（含间距区）→ 可走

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
    if g.free[L][j][i]:
        return True
    # 被焊盘避让区封住：只有「这是本网络焊盘的出脚区」且「没有别的网络也封着这里」才可走
    zones = g.pad_net.get((L, i, j))
    if not zones or net not in zones:
        return False
    owners = g.block_owner.get((L, i, j)) or set()
    return owners <= {net}


def astar(g, start, goal, net, layers=(1, 2)):
    """start/goal = (i,j,layer)。返回 [(i,j,layer), ...] 或 None。"""
    def h(n):
        return abs(n[0] - goal[0]) + abs(n[1] - goal[1])

    if not free_for(g, start[2], start[0], start[1], net):
        return None
    if not free_for(g, goal[2], goal[0], goal[1], net):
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
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ii, jj = i + di, j + dj
            if free_for(g, L, ii, jj, net):
                nbrs.append((ii, jj, L, 1))
        for L2 in layers:
            if L2 == L:
                continue
            if free_for(g, L2, i, j, net):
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
        for p in pads:
            pn = (p.get("net") or "").strip()
            if not pn or pn == net:
                continue
            pl = [1, 2] if int(p.get("layer") or 1) == 12 else [int(p.get("layer") or 1)]
            if L not in pl:
                continue
            hw, hh = pad_rect(p)
            if hw <= 0 or hh <= 0:
                continue
            cx, cy = float(p["x"]), float(p["y"])
            lim_x, lim_y = hw + CLEAR + w2, hh + CLEAR + w2
            for k in range(steps + 1):
                t = k / steps
                px = x1 + (x2 - x1) * t
                py = y1 + (y2 - y1) * t
                if abs(px - cx) < lim_x and abs(py - cy) < lim_y:
                    bad.setdefault(net, set()).add(pn)
                    offenders.add(idx)
                    break
    if verbose and bad:
        for n, peers in bad.items():
            print(f"    ✗ {n} 与 {', '.join(sorted(peers))} 的焊盘重叠")
    return bad, offenders


def path_to_segments(g, path, net, width):
    """把格路径压成直线段；换层处记一个过孔。

    规则：同一层上沿着直线一直走，直到「拐弯」或「换层」才收一段。
    段端点用格中心坐标 —— 起点格就是焊盘所在格，中心落在焊盘内部，电气上已经连通，
    不需要再把端点吸附到焊盘中心（吸附反而可能拉出斜线）。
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
                     "x2": x2, "y2": y2, "width": width})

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
            width = WIDTH.get(net, DEFAULT_WIDTH)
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
                # 间距按真实规则（0.2mm）算之后，焊盘能从垂直方向正常出脚，
                # 不需要"出脚区无条件放行"这种会放走短路的做法，这里留空。
                g.leg_ok = set()
                path = astar(g, (s_i, s_j, sl), (e_i, e_j, el), net)
                if not path:
                    # 一条腿失败不再丢弃整个网络：其余腿照样布，部分连通也是连。
                    # 64 个焊盘的 GND 能过 59/63 条腿，abort 掉就一条都不剩。
                    ok_all = False
                    bad_legs += 1
                    if verbose:
                        why = []
                        if not free_for(g, sl, s_i, s_j, net):
                            why.append("起点被封")
                        if not free_for(g, el, e_i, e_j, net):
                            why.append("终点被封")
                        if not why:
                            why.append("起点终点都空但搜不到通路")
                        dbg.append("    ↳ {} 段 {}→{} 失败：{}".format(
                            net, (s_i, s_j, sl), (e_i, e_j, el), "；".join(why)))
                    continue
                sg, vi = path_to_segments(g, path, net, width)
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
    for k in range(6):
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

    # 拆线重布：把布不通的网络提到最前面再试一遍。
    # 布线是顺序依赖的 —— 某个网络失败往往只是因为它想走的走廊先被别的网络占了；
    # 把它排到第一个，通常就通了。反复几轮直到没有改善。
    for rnd_i in range(4):
        if not failed:
            break
        improved = False
        for net in list(failed):
            cand = [net] + [n for n in ns if n != net]
            segs, vias, fail2, _dbg = route_once(cand)
            if len(fail2) < len(failed):
                print(f"  拆线重布「{net}」优先：布通 {len(by_net) - len(fail2)}/{len(by_net)}")
                ns, failed, all_segs, all_vias = cand, fail2, segs, vias
                best_label = f"重布（{net} 优先）"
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
    print("\n出口校验：检查走线有没有压到别的网络的焊盘")
    bad, offenders = validate_segments(all_segs, pads, verbose=True)
    if offenders:
        # 只丢违规的那几段，而不是整网丢弃 —— 整网丢会把 3V3/GND 这种大网络的
        # 其它已经连通的段一起扔掉，未连接数反而暴涨（实测 4 条间距换 82 条未连接）。
        kept = [s for k, s in enumerate(all_segs) if k not in offenders]
        print(f"  丢弃 {len(offenders)} 段压到别人焊盘的走线（保留其余 {len(kept)} 段）")
        all_segs = kept
    else:
        print("  没有走线压到别的网络的焊盘")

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
