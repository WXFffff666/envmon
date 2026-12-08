# -*- coding: utf-8 -*-
"""
把外壳 STL 打包成"能直接交给打印服务"的形式。

产出：
  enclosure/out/parts/            拆开的单件（有些打印服务只收单件）
  enclosure/out/bundles/*.zip     按方案打包（A 版 / B 版 / 全套）
  enclosure/out/MANIFEST.json     每个文件的用途、尺寸、重量、摆放方向

为什么打包：嘉立创 3D / 淘宝代打通常一次上传一个 zip，
散文件容易漏件或重复下单。
"""
import os
import sys
import json
import zipfile
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PARTS = os.path.join(OUT, "parts")
BUNDLES = os.path.join(OUT, "bundles")

# 方案定义：哪些文件组成一套
PLANS = {
    "A_display": {
        "title": "带屏版整套（底壳 + OLED 顶盖 + 脚垫）",
        "files": ["A_shell_bottom.stl", "A_cover_oled.stl", "feet_x4.stl"],
        "desc": "装 0.96\" OLED 模块的版本",
    },
    "A_display_panel": {
        "title": "带屏版 + 亚克力面板",
        "files": ["A_shell_bottom.stl", "A_cover_oled.stl", "feet_x4.stl",
                  "panel_acrylic.stl"],
        "desc": "加了正面亚克力面板（¥20 定制，质感最好）",
    },
    "B_headless": {
        "title": "无屏版整套（底壳 + 格栅顶盖 + 脚垫）",
        "files": ["B_shell_bottom.stl", "B_cover_grille.stl", "feet_x4.stl"],
        "desc": "无显示屏，进气格栅更密",
    },
    "thermo_display": {
        "title": "温湿度计带屏版（底壳 + OLED 顶盖 + 脚垫）",
        "files": ["thermo_d_shell.stl", "thermo_d_cover.stl", "feet_x4.stl"],
        "desc": "只测温湿度，板框 50x32，比 EnvMon 小一圈",
    },
    "thermo_headless": {
        "title": "温湿度计无屏版（底壳 + 格栅顶盖 + 脚垫）",
        "files": ["thermo_h_shell.stl", "thermo_h_cover.stl", "feet_x4.stl"],
        "desc": "最便宜的版本，板框 30x26",
    },
    "both": {
        "title": "两个版本全套（A + B 各一套）",
        "files": ["A_shell_bottom.stl", "A_cover_oled.stl",
                  "B_shell_bottom.stl", "B_cover_grille.stl", "feet_x4.stl"],
        "desc": "一次打两套，省邮费",
    },
}

# 摆正/支撑建议（切片器要用的信息）
ORIENT = {
    "A_shell_bottom.stl": {
        "rotate": "无需旋转",
        "flat_face": "底面贴热床",
        "supports": "局部需要（USB 沉台开孔与背面磁铁槽悬空处）",
        "notes": "4 颗 M2×5 从壳内锁入螺柱，底壳背面无螺丝孔",
    },
    "B_shell_bottom.stl": {
        "rotate": "无需旋转",
        "flat_face": "底面贴热床",
        "supports": "局部需要（USB 沉台开孔与背面磁铁槽悬空处）",
        "notes": "与 A 版底壳完全相同，可互换",
    },
    "A_cover_oled.stl": {
        "rotate": "已翻面，无需再转",
        "flat_face": "外表面（光滑面）贴热床",
        "supports": "不需要（四边卡扣凸缘与按键导筒朝上自然生长）",
        "notes": "翻面导出外表面最光洁；OLED 直插主板 J2 免剪脚",
    },
    "B_cover_grille.stl": {
        "rotate": "已翻面，无需再转",
        "flat_face": "外表面贴热床",
        "supports": "不需要",
        "notes": "23 个格栅孔靠桥接成型，四边卡扣压入底壳锁紧",
    },
    "thermo_d_shell.stl": {
        "rotate": "无需旋转",
        "flat_face": "底面贴热床",
        "supports": "需要（USB/按键孔 + 磁铁凸台）",
        "notes": "板框 50x32，磁铁槽在腔内要清支撑",
    },
    "thermo_d_cover.stl": {
        "rotate": "已翻面，无需再转",
        "flat_face": "外表面贴热床",
        "supports": "不需要（凸缘朝上）",
        "notes": "26x19 屏幕窗，OLED 从背面压入卡位柱",
    },
    "thermo_h_shell.stl": {
        "rotate": "无需旋转",
        "flat_face": "底面贴热床",
        "supports": "需要（USB/按键孔 + 磁铁凸台）",
        "notes": "板框 30x26，最小的一款",
    },
    "thermo_h_cover.stl": {
        "rotate": "已翻面，无需再转",
        "flat_face": "外表面贴热床",
        "supports": "不需要",
        "notes": "进气格栅，无屏幕",
    },
    "panel_acrylic.stl": {
        "rotate": "无需旋转",
        "flat_face": "背面贴热床",
        "supports": "不需要",
        "notes": "这个件是给嘉立创面板定制做参考用的，不是 3D 打印件。"
                 "真实下单请上传 DXF/AI 图纸到 szlcmb.com，¥20 起",
    },
    "feet_x4.stl": {
        "rotate": "无需旋转",
        "flat_face": "平底贴热床",
        "supports": "不需要",
        "notes": "4 个脚垫一体，打完掰开即可",
    },
}


def load_report():
    p = os.path.join(OUT, "printability.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return {r["file"]: r for r in json.load(f)["parts"]}
    return {}


def main():
    os.makedirs(PARTS, exist_ok=True)
    os.makedirs(BUNDLES, exist_ok=True)
    rep = load_report()

    stls = sorted(f for f in os.listdir(OUT) if f.lower().endswith(".stl"))
    if not stls:
        print("no STL found in", OUT)
        return

    # --- 1. 单件复制到 parts/
    for f in stls:
        shutil.copy2(os.path.join(OUT, f), os.path.join(PARTS, f))
    print(f"parts/: {len(stls)} 个单件")

    # --- 2. 按方案打包 zip
    made = []
    for key, plan in PLANS.items():
        missing = [f for f in plan["files"] if f not in stls]
        if missing:
            print(f"  跳过 {key}: 缺 {missing}")
            continue
        zpath = os.path.join(BUNDLES, f"envmon_{key}.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
            # 附上打印说明，代打服务可直接看到
            readme = [
                f"EnvMon 外壳 · {plan['title']}",
                f"说明：{plan['desc']}",
                "",
                "打印参数：",
                "  材料   PETG（首推，耐温不脆）或 PLA+",
                "  层高   0.2 mm",
                "  填充   20%（网格或螺旋）",
                "  壁数   3 圈 / 1.2 mm",
                "  温度   PETG: 喷头 240C / 热床 80C",
                "",
                "各件摆放：",
            ]
            for f in plan["files"]:
                o = ORIENT.get(f, {})
                r = rep.get(f, {})
                readme.append(f"  {f}")
                readme.append(f"    尺寸 {r.get('bbox_mm', '?')} mm  估重 {r.get('est_material_g', '?')} g")
                readme.append(f"    朝向 {o.get('rotate', '-')} / {o.get('flat_face', '-')}")
                readme.append(f"    支撑 {o.get('supports', '-')}")
                if o.get("notes"):
                    readme.append(f"    注意 {o['notes']}")
            readme += [
                "",
                "装配：",
                "  1. PCB 落入底壳 4 个螺柱，4 颗 M2x5 自攻从板面往下锁入螺柱（外表面无任何螺丝孔）",
                "  2. A 版：OLED 模块核对 GND-VCC-SCL-SDA 丝印后正放直插板顶 J2 排母（免剪脚）",
                "  3. 顶盖四边卡扣对准底壳顶部卡槽，垂直压下咔哒锁紧（竖挂墙面不会脱落）",
                "  4. 背面压入 4 颗 Ø6x2 磁铁上墙，或掰开 4 颗连体脚垫贴底桌面平放",
                "",
                "",
                "预览图：",
                "  preview/*.png            成品效果图（屏幕点亮与上墙比例）",
                "  preview/parts/*.png      12 张零件样板图（全部外壳与扩展板逐件核对）",
                "  preview/variants/*.png   6 张版本样板图（六大硬件/固件组合对照）",
                "",
                "开源硬件许可 CERN-OHL-P-2.0 · https://github.com/WXFffff666/envmon",
            ]
            z.writestr("README.txt", "\n".join(readme))
            for f in plan["files"]:
                z.write(os.path.join(OUT, f), f)
            # 附上成品效果图 + 样板图，方便对照
            for mk in ("mockup_front.png", "mockup_panel.png",
                       "mockup_wall.png", "mockup_compare.png"):
                mp = os.path.join(OUT, mk)
                if os.path.exists(mp):
                    z.write(mp, "preview/" + mk)
            # 零件样板图与版本样板图（单独目录）
            for sub, prefix in (("parts_preview", "parts"),
                                ("variant_preview", "variants")):
                sd = os.path.join(OUT, sub)
                if not os.path.isdir(sd):
                    continue
                for fn in sorted(os.listdir(sd)):
                    if fn.endswith(".png"):
                        z.write(os.path.join(sd, fn),
                                "preview/%s/%s" % (prefix, fn))
        size_kb = os.path.getsize(zpath) / 1024
        print(f"  {os.path.basename(zpath):28s} {size_kb:7.0f} KB  ({len(plan['files'])} 件)")
        made.append({"file": os.path.basename(zpath), "plan": key,
                     "title": plan["title"], "count": len(plan["files"])})

    # --- 3. MANIFEST
    manifest = {
        "project": "EnvMon",
        "license": "CERN-OHL-P-2.0",
        "units": "mm",
        "print_settings": {
            "material": "PETG 优先 / PLA+ 可用",
            "layer_height_mm": 0.2,
            "infill": "20%",
            "perimeters": 3,
            "nozzle_mm": 0.4,
            "supports": "底壳需要，顶盖与脚垫不需要",
        },
        "parts": [],
        "bundles": made,
    }
    for f in stls:
        r = rep.get(f, {})
        o = ORIENT.get(f, {})
        manifest["parts"].append({
            "file": f,
            "bbox_mm": r.get("bbox_mm"),
            "volume_mm3": r.get("volume_mm3"),
            "est_material_g": r.get("est_material_g"),
            "watertight": r.get("watertight"),
            "overhang_mm2": r.get("overhang_area_mm2"),
            "orientation": o.get("flat_face"),
            "rotate": o.get("rotate"),
            "supports": o.get("supports"),
            "notes": o.get("notes"),
        })

    mpath = os.path.join(OUT, "MANIFEST.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"\nMANIFEST -> {mpath}")

    total = sum(r.get("est_material_g", 0) for f, r in rep.items())
    print(f"全套 5 件合计约 {total:.1f} g PETG")


if __name__ == "__main__":
    main()
