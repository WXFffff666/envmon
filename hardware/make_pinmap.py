# -*- coding: utf-8 -*-
"""
pinmap.md §2「引脚分配表」生成器。

为什么要有它
------------
pinmap.md 原来在 §2 写着「本表由 design.py 生成，不要手改」，但**根本没有生成器** ——
那是一段手写的静态表格。后果是改电路后这张表会悄悄过期，而读者按"已生成"的声明
信任它。上一轮就出过整张表错位（把 pad2 写成 3V3）的事故。

现在把 §2 真正变成生成物：表格由 design.py 的 DEVICES/NETS 算出，
生成器在 §2 的两个 HTML 注释之间原地替换，其余章节一个字都不动。

用法：
    python hardware/make_pinmap.py          # 重新生成 §2
    python hardware/make_pinmap.py --check  # 只校验，不写（CI 用）
"""
from __future__ import annotations

import argparse
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PINMAP = os.path.join(HERE, "pinmap.md")

sys.path.insert(0, HERE)
import design  # noqa: E402

BEGIN = "<!-- §2 BEGIN: 由 hardware/make_pinmap.py 生成，不要手改 -->"
END = "<!-- §2 END -->"

# 网络 → 备注。这些是给人看的解释，design.py 里没有，集中在这一处维护。
NOTES = {
    "3V3": "LDO 输出，去耦 C3/C5/C6/C7/C8",
    "GND": "全板地",
    "VBUS": "USB 5V 输入，经 U4(ME6211) 降到 3V3",
    "EN": "10k 上拉 + 100nF 到地（R9/C4）",
    "I2C_SDA": "U2/U3/J2/J3 的 SDA，4.7k 上拉到 3V3（R3）",
    "I2C_SCL": "U2/U3/J2/J3 的 SCL，4.7k 上拉到 3V3（R4）",
    "GPIO0": "SW1 备用键（**固件暂未读取**，留给后续扩展）/ J3.5 扩展"
             "（燃气版接 MiCS AO）/ J4.2 水位电极，内部上拉",
    "GPIO1": "**SW2 配网键**（长按 5s 清 WiFi）/ J3.6 扩展（燃气版接 MOS 栅极）",
    "GPIO3": "预留焊盘 U1.6，**未接任何按键**（燃气版走 Web/HA 软重置）",
    "LED_STATUS": "GPIO6 → R5(1k) → D1 蓝灯阳极",
    "LED_PWR": "GPIO7 → R6(1k) → D2 绿灯阳极",
    "USB_DM": "IO18 → R1(22R) → J1 D−，并挂 U5 的 I/O1",
    "USB_DP": "IO19 → R2(22R) → J1 D+，并挂 U5 的 I/O2",
    "USB_DM_C": "连接器侧 D−（R1 之后 / U5 之前）",
    "USB_DP_C": "连接器侧 D+（R2 之后 / U5 之前）",
    "CC1": "CC1 下拉 5.1k 到 GND（R7）—— 不接充电器不供电",
    "CC2": "CC2 下拉 5.1k 到 GND（R8）—— 不接充电器不供电",
    "D1_A": "R5 → D1 阳极",
    "D2_A": "R6 → D2 阳极",
    "UART_RX": "RXD0/IO20 测试点，本期不焊排针",
    "UART_TX": "TXD0/IO21 测试点，本期不焊排针",
}

# 表里只列「挂在 U1 上」的网络；纯连接器/无源网络不进这张表。
U1 = "U1"


def build_table() -> str:
    owner = design.pin_owner()
    u1_pads = design.DEVICES[U1][3]

    # 网络 → (U1 焊盘号列表, 焊盘名)
    by_net: dict[str, list[str]] = {}
    for pad in u1_pads:
        net = owner.get(f"{U1}.{pad}")
        if net:
            by_net.setdefault(net, []).append(pad)

    def pad_sort(p: str):
        return (0, int(p)) if p.isdigit() else (1, p)

    rows = []
    for net in sorted(by_net, key=lambda n: (-len(by_net[n]), n)):
        pads = sorted(by_net[net], key=pad_sort)
        names = sorted({u1_pads[p] for p in pads})
        # 接到：除 U1 自己以外的焊盘
        others = [p for p in design.NETS[net] if not p.startswith(f"{U1}.")]
        note = NOTES.get(net, "")
        rows.append(
            f"| `{net}` | {', '.join(pads)} | {', '.join(names)} | "
            f"{', '.join(others) if others else '（仅 MCU 自身）'} | {note} |"
        )

    head = (
        "| 网络 | 模组焊盘 | 焊盘名 | 接到 | 备注 |\n"
        "|---|---|---|---|---|\n"
    )
    stray = (
        "\n**必须避开的脚**：GPIO2(pad5)、GPIO8(pad22)、GPIO9(pad23) 是 strapping，"
        "本设计一个都没接；GPIO10(pad16) 未用。\n"
    )
    return head + "\n".join(rows) + "\n" + stray


def render(text: str, table: str) -> str:
    if BEGIN not in text or END not in text:
        raise SystemExit(
            f"pinmap.md 里找不到 §2 的生成标记：\n  {BEGIN}\n  {END}"
        )
    i = text.index(BEGIN) + len(BEGIN)
    j = text.index(END)
    return text[:i] + "\n\n" + table + "\n" + text[j:]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验是否最新，不写文件")
    a = ap.parse_args()

    old = io.open(PINMAP, encoding="utf-8").read()
    table = build_table()
    new = render(old, table)

    if a.check:
        if old == new:
            print("✓ pinmap.md §2 与 design.py 一致")
            return 0
        print("✗ pinmap.md §2 已过期，跑 python hardware/make_pinmap.py 重新生成")
        return 1

    if old == new:
        print("pinmap.md §2 已是最新，无需改动")
        return 0
    io.open(PINMAP, "w", encoding="utf-8", newline="\n").write(new)
    print(f"✓ 已重新生成 pinmap.md §2（{table.count(chr(10))} 行表格）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
