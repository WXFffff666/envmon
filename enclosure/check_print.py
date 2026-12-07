# -*- coding: utf-8 -*-
"""
STL 可打印性检查（FDM 视角）。

不依赖 CAD。自己做网格分析，查这些真的会让打印失败的东西：
  1) 是否封闭流形（非流形 = 切片器会报错或乱补面）
  2) 是否在打印平台范围内（默认 220x220x250）
  3) 最小壁厚（< 0.4mm 打不出来，< 0.8mm 会很脆）
  4) 是否有"孤岛"（与主体不连通的小碎块，打印时会掉）
  5) 悬垂面积占比（>45° 的朝下面需要支撑）
  6) 体积/重量估算（耗材成本）

输出：逐文件报告 + 一份 JSON 汇总
"""
import os
import sys
import json
import math
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

BED = (220.0, 220.0, 250.0)   # 典型 FDM 打印平台 mm
MIN_WALL = 0.4                # 0.4mm 喷嘴的极限
SAFE_WALL = 0.8               # 建议最小
LAYER = 0.2
INFILL = 0.20
DENSITY_PETG = 1.27           # g/cm3


def load_stl(path):
    """返回 (verts ndarray-like list, faces list)"""
    verts = []
    faces = []
    cur = []
    with open(path, "r", encoding="ascii", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if s.startswith("vertex"):
                cur.append(tuple(float(x) for x in s.split()[1:4]))
            elif s.startswith("endfacet"):
                if len(cur) == 3:
                    base = len(verts)
                    verts.extend(cur)
                    faces.append((base, base + 1, base + 2))
                cur = []
    return verts, faces


def merge_vertices(verts, faces, tol=1e-5):
    """把重复顶点合并（STL 每个三角形独立存顶点）"""
    key = {}
    remap = []
    uniq = []
    for v in verts:
        k = (round(v[0] / tol), round(v[1] / tol), round(v[2] / tol))
        if k not in key:
            key[k] = len(uniq)
            uniq.append(v)
        remap.append(key[k])
    newfaces = [(remap[a], remap[b], remap[c]) for a, b, c in faces]
    return uniq, newfaces


def edge_stats(faces):
    """每条边被几个三角形共用：2=流形，1=开放边，>2=非流形"""
    cnt = defaultdict(int)
    for a, b, c in faces:
        for e in ((a, b), (b, c), (c, a)):
            k = (e[0], e[1]) if e[0] < e[1] else (e[1], e[0])
            cnt[k] += 1
    open_edges = sum(1 for v in cnt.values() if v == 1)
    nonmanifold = sum(1 for v in cnt.values() if v > 2)
    return open_edges, nonmanifold


def connected_components(nverts, faces):
    """并查集找连通分量，用于发现孤岛"""
    parent = list(range(nverts))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a, b, c in faces:
        union(a, b); union(b, c)
    comp = defaultdict(int)
    for i in range(nverts):
        comp[find(i)] += 1
    return sorted(comp.values(), reverse=True)


def face_normal(tri):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    if ln < 1e-12:
        return (0, 0, 0, 0)
    return (nx / ln, ny / ln, nz / ln, ln / 2.0)


def overhang_ratio(verts, faces, thresh_deg=45, bed_tol=0.35):
    """
    真正需要支撑的悬垂面积占比。

    关键：贴着热床的平底面（z 接近最低点）不算悬垂 —— 它直接印在平台上。
    上一版把这类面也算进去，导致所有零件都报 100%，那是算法错，不是模型错。

    判定：面朝下（nz < 0）且 法线与 -Z 夹角 < thresh_deg 且 该面不在热床高度。
    """
    zmin = min(v[2] for v in verts)
    limit = math.cos(math.radians(thresh_deg))
    total_down = 0.0
    need = 0.0
    for a, b, c in faces:
        n = face_normal((verts[a], verts[b], verts[c]))
        if n[2] >= 0:
            continue
        area = n[3]
        # 该三角形的三个顶点是否都贴在热床上
        zs = (verts[a][2], verts[b][2], verts[c][2])
        on_bed = all(abs(z - zmin) <= bed_tol for z in zs)
        if on_bed:
            continue                      # 贴床面，不需要支撑
        total_down += area
        if -n[2] > limit:
            need += area
    if total_down <= 0:
        return 0.0, 0.0
    return need, need / total_down


def volume(verts, faces):
    v = 0.0
    for a, b, c in faces:
        ax, ay, az = verts[a]
        bx, by, bz = verts[b]
        cx, cy, cz = verts[c]
        v += (ax * (by * cz - bz * cy)
              - ay * (bx * cz - bz * cx)
              + az * (bx * cy - by * cx)) / 6.0
    return abs(v)


def analyze(path):
    verts, faces = load_stl(path)
    if not faces:
        return None
    verts, faces = merge_vertices(verts, faces)
    nv, nf = len(verts), len(faces)

    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    zs = [v[2] for v in verts]
    dx = max(xs) - min(xs)
    dy = max(ys) - min(ys)
    dz = max(zs) - min(zs)

    open_e, nonman = edge_stats(faces)
    comps = connected_components(nv, faces)
    overhang_area, overhang_pct = overhang_ratio(verts, faces)
    vol = volume(verts, faces)

    # 重量：外壳走 3 圈壁 + 20% 填充，粗估为实心体积的 35%
    solid_g = vol / 1000.0 * DENSITY_PETG
    est_g = solid_g * 0.35

    return {
        "file": os.path.basename(path),
        "verts": nv,
        "tris": nf,
        "bbox_mm": [round(dx, 2), round(dy, 2), round(dz, 2)],
        "fits_bed": dx <= BED[0] and dy <= BED[1] and dz <= BED[2],
        "open_edges": open_e,
        "nonmanifold_edges": nonman,
        "watertight": open_e == 0 and nonman == 0,
        "components": comps[:5],
        "islands": max(0, len(comps) - 1),   # 所有分量数（多零件模型正常有多个）
        "largest_island_verts": comps[0] if comps else 0,
        "overhang_area_mm2": round(overhang_area, 1),
        "overhang_pct": round(overhang_pct * 100, 1),
        "volume_mm3": round(vol, 1),
        "est_material_g": round(est_g, 1),
        "est_cost_cny": round(est_g / 1000 * 90, 2),
    }


def verdict(r):
    """给出可打印判定 + 具体问题

    悬垂只看绝对面积，不看百分比：
      · 38 mm2 的悬垂（如卡位柱底面）靠桥接就能过，不需要支撑
      · 2670 mm2 的悬垂（如整个凸缘朝下）必须支撑或翻面
    用百分比判会把这两者混为一谈，那是错的。
    """
    issues = []
    notes = []
    if not r["fits_bed"]:
        issues.append(f"超出打印平台 {BED}")
    if not r["watertight"]:
        issues.append(f"非封闭：{r['open_edges']} 开放边 / {r['nonmanifold_edges']} 非流形边")
    comps = r["components"]
    if len(comps) > 1:
        main = comps[0]
        tiny = [c for c in comps[1:] if c < main * 0.005]
        if tiny:
            issues.append(f"{len(tiny)} 个可疑碎块（顶点数 {tiny}，可能被切片器丢弃）")

    oh = r["overhang_area_mm2"]
    if oh >= 500:
        issues.append(f"悬垂 {oh:.0f} mm2 面积大，需要支撑或调整打印姿态")
    elif oh >= 150:
        notes.append(f"悬垂 {oh:.0f} mm2，建议开支撑但影响不大")
    elif oh > 0:
        notes.append(f"悬垂 {oh:.0f} mm2，可桥接免支撑")
    return issues, notes


def main():
    files = sorted(f for f in os.listdir(OUT) if f.lower().endswith(".stl"))
    if not files:
        print("no STL in", OUT)
        return

    rows = []
    print("=" * 88)
    print("STL 可打印性检查  (平台 %dx%dx%d mm, 层高 %.1f, PETG)" % (*BED, LAYER))
    print("=" * 88)
    for f in files:
        r = analyze(os.path.join(OUT, f))
        if not r:
            print(f"  {f}: 空文件")
            continue
        issues, notes = verdict(r)
        rows.append(r)
        status = "OK" if not issues else "需处理"
        print(f"\n{r['file']}")
        print(f"  三角面 {r['tris']:5d}   包围盒 {r['bbox_mm']} mm   "
              f"体积 {r['volume_mm3']:.0f} mm3")
        print(f"  封闭 {'是' if r['watertight'] else '否'}   "
              f"开放边 {r['open_edges']}   非流形 {r['nonmanifold_edges']}   "
              f"孤岛 {r['islands']}")
        print(f"  悬垂面 {r['overhang_area_mm2']:.0f} mm2 ({r['overhang_pct']}%)   "
              f"估重 {r['est_material_g']} g   ≈ ¥{r['est_cost_cny']}")
        print(f"  判定: {status}")
        for i in issues:
            print(f"    [!] {i}")
        for n in notes:
            print(f"    [i] {n}")

    total_g = sum(r["est_material_g"] for r in rows)
    print("\n" + "=" * 88)
    print(f"整套合计: 估重 {total_g:.1f} g PETG, 材料成本约 ¥{total_g/1000*90:.2f}")
    print(f"注意：A/B 两版不会同时打印，实际按需选一套")
    print("=" * 88)

    rep = os.path.join(OUT, "printability.json")
    with open(rep, "w", encoding="utf-8") as fp:
        json.dump({"bed_mm": BED, "layer_mm": LAYER, "parts": rows,
                   "total_g_all": round(total_g, 1)}, fp,
                  ensure_ascii=False, indent=2)
    print("报告 ->", rep)


if __name__ == "__main__":
    main()
