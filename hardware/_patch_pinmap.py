# -*- coding: utf-8 -*-
"""给 pinmap.md §2 加生成标记并原地重写；同时修正 §9 复用表里过期的按键归属。

只改 pinmap.md，不碰别的文件。幂等：跑两遍结果一样。
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PINMAP = os.path.join(HERE, "pinmap.md")

BEGIN = "<!-- §2 BEGIN: 由 hardware/make_pinmap.py 生成，不要手改 -->"
END = "<!-- §2 END -->"

NEW_HEAD = """## 2. 引脚分配表

> 本表由 `python hardware/make_pinmap.py` 从 `hardware/design.py` 的 `DEVICES`/`NETS` 生成，
> **不要手改**。改电路请改 `design.py`，然后重新跑生成器。
> 焊盘号是 ESP32-C3-MINI-1-N4 模组的**真实焊盘编号**（对应数据手册 §3.1）。
> 历史上这张表整体错位过（把 pad2 写成 3V3、pad11 写成 EN），照它接线会 3V3 短地 ——
> 所以现在它是生成物，`make_pinmap.py --check` 能拦住任何漂移。

"""

SW_SECTION = """
### 按键接线（TS-1187B-C，务必按这个来）

TS-1187B-C 是**单刀单掷**，四脚分两极：**1—2 同极、3—4 同极**（不是 1/3 一组）。
依据：立创官方符号图 `https://lceda.cn/components_pngs/C405945_sch.png`、
本板实测焊盘坐标（SW1 的 1/2 同在 y=387.8，3/4 同在 y=242.1）、商城参数「电路结构：单刀单掷」。

| 开关 | 极 A（脚 1+2） | 极 B（脚 3+4） | 用途 |
|---|---|---|---|
| SW1 | `GPIO3` | `GND` | 翻页键；燃气/水位版当配网键 |
| SW2 | `GPIO1` | `GND` | 配网键（长按 5s 清 WiFi） |

> ⚠️ 早期版本按「1/3 一组、2/4 一组」接线，导致 GPIO 经内部导体永久短到 GND，
> 配合 `INPUT_PULLUP + inverted + 长按 5s factory_reset`，表现为**每次开机 5 秒后自动清 WiFi**。
> 现已修正。上板前建议用万用表实测一次「不按时哪两脚常通」复核（10 秒的事）。
"""

# §9 复用表：GPIO0 不再是按键，GPIO3 才是 SW1
REUSE_FIX = [
    ("| GPIO0 | KEY_PAGE 按键 | **ADC ← MiCS AO** | **水位检测输入** | 按键 |",
     "| GPIO0 | 空闲（未接键） | **ADC ← MiCS AO** | **水位检测输入** | 空闲 |"),
    ("| GPIO1 | KEY_WIFI 按键 | **MOS 栅极** | 空闲 | 按键 |",
     "| GPIO1 | **KEY_WIFI 按键（SW2）** | **MOS 栅极** | 空闲 | **按键（SW2）** |"),
    ("| GPIO3 | 备用 | **配网按键** | **配网按键** | 备用 |",
     "| GPIO3 | **KEY_PAGE 按键（SW1）** | **配网按键（SW1）** | **配网按键（SW1）** | **按键（SW1）** |"),
    ("| SW1 | 翻页键 | 57.0 | 8.0 | 0° | 正对底壳按键孔 |",
     "| SW1 | 翻页键（GPIO3；燃气/水位版当配网键） | 57.0 | 8.0 | 0° | 正对底壳按键孔 |"),
]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    s = io.open(PINMAP, encoding="utf-8").read()
    n = s.replace("\r\n", "\n")
    before = n

    # 1) §2 标题块替换成带生成器说明的版本
    i = n.index("## 2. 引脚分配表")
    j = n.index("| 网络 | 模组焊盘 | 焊盘名 | 接到 | 备注 |")
    n = n[:i] + NEW_HEAD + BEGIN + "\n\n" + n[j:]

    # 2) 表格结束（"必须避开的脚"那一行）之后插 END + 按键说明
    anchor = "**必须避开的脚**："
    k = n.index(anchor)
    eol = n.index("\n", k) + 1
    if END not in n:
        n = n[:eol] + "\n" + END + "\n" + SW_SECTION + n[eol:]

    # 3) §9 复用表 / §4 布局表修正
    for old, new in REUSE_FIX:
        if old in n:
            n = n.replace(old, new, 1)
            print("OK   ", old[:52])
        else:
            print("MISS ", old[:52])

    if n == before:
        print("\n无需改动")
        return 0
    io.open(PINMAP, "w", encoding="utf-8", newline="\n").write(n)
    print(f"\n✓ 已更新 {PINMAP}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
