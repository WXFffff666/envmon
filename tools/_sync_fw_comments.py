# -*- coding: utf-8 -*-
"""把固件注释同步到 SW1→GPIO3 / SW2→GPIO1 的新接线。只改注释，不改行为。"""
import io
import os

EDITS = {
    "firmware/headless.yaml": [
        ("#  ⚠️ GPIO0/GPIO1 用作按键，与 gas.yaml / water.yaml 不能混刷。",
         "#  ⚠️ SW2(GPIO1) 是配网键、SW1(GPIO3) 是翻页键，与 gas.yaml / water.yaml 不能混刷。"),
    ],
    "firmware/co2.yaml": [
        ("#  ⚠️ GPIO0/GPIO1 本版保留按键用途（与基础版一致），",
         "#  ⚠️ SW2(GPIO1) 配网键、SW1(GPIO3) 翻页键（与基础版一致），"),
    ],
    "firmware/gas.yaml": [
        ("#  ⚠️ GPIO0/GPIO1 本版用作 ADC/MOS，与 display/headless/water 不能混刷。",
         "#  ⚠️ GPIO0/GPIO1 本版用作 ADC/MOS，配网键在 SW1(GPIO3)，"
         "与 display/headless/water 不能混刷。"),
    ],
    "firmware/water.yaml": [
        ("#  ⚠️ GPIO0 本版用作水位输入，与 display/headless/gas 不能混刷。",
         "#  ⚠️ GPIO0 本版用作水位输入，配网键在 SW1(GPIO3)，"
         "与 display/headless/gas 不能混刷。"),
    ],
    "firmware/packages/input_button.yaml": [
        ("#  SW2（GPIO1）：长按 5 秒清 WiFi 重新配网\n"
         "#  SW1（GPIO0）：短按翻页（当前只有一页，留给未来扩展）",
         "#  SW2（GPIO1）：长按 5 秒清 WiFi 重新配网\n"
         "#  SW1（GPIO3）：短按翻页（当前只有一页，留给未来扩展）"),
        ("#  ⚠️ GPIO0/GPIO1 在燃气版/水位版被占用（ADC / MOS / 水位输入），\n"
         "#     所以这个模块不能和 sensor_mics.yaml / sensor_water.yaml 同时用。\n"
         "#     燃气版和水位版的配网键改到 GPIO3（见各自的 variant）。",
         "#  ⚠️ GPIO0/GPIO1 在燃气版/水位版被占用（ADC / MOS / 水位输入），\n"
         "#     所以这个模块不能和 sensor_mics.yaml / sensor_water.yaml 同时用。\n"
         "#     燃气版和水位版把 button_pin 改成 GPIO3 —— 板上 SW1 就接在 GPIO3，键真实存在。\n"
         "#\n"
         "#  硬件：SW1/SW2 是 TS-1187B-C，1-2 同极、3-4 同极；\n"
         "#  极A(1+2) 接 GPIO，极B(3+4) 接 GND。平时断开，按下导通到 GND，\n"
         "#  与下面的 INPUT_PULLUP + inverted 匹配。"),
    ],
}


def main() -> int:
    miss = 0
    for path, subs in EDITS.items():
        if not os.path.exists(path):
            print("MISS 文件", path)
            miss += 1
            continue
        s = io.open(path, encoding="utf-8").read()
        for old, new in subs:
            if old in s:
                s = s.replace(old, new, 1)
                print("OK  ", path, "|", old.splitlines()[0][:46])
            else:
                print("MISS", path, "|", old.splitlines()[0][:46])
                miss += 1
        io.open(path, "w", encoding="utf-8", newline="\n").write(s)
    print(f"\n未命中 {miss} 处")
    return 1 if miss else 0


if __name__ == "__main__":
    raise SystemExit(main())
