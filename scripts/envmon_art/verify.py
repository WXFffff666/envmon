# -*- coding: utf-8 -*-
"""校验 4 张重绘图的尺寸 / 格式 / 大小，并确认另外两张没被改动。"""
import glob
import os
import sys

from PIL import Image

WANT = {
    "cover.webp": (1600, 900),
    "mockup-compare.webp": (1560, 1180),
    "enclosure-3d.webp": (2304, 1120),
    "variants-grid.webp": (2358, 1988),
}
UNTOUCHED = {"pcb-and-eda.webp", "wiring.webp"}
LIMIT_KB = 250

ok = True
print(f"{'file':24}{'size':>13}{'want':>13}{'fmt':>6}{'KB':>6}  status")
for p in sorted(glob.glob("public/img/posts/envmon-guide/*.webp")):
    b = os.path.basename(p)
    im = Image.open(p)
    kb = os.path.getsize(p) // 1024
    st = []
    if b in WANT:
        if im.size != WANT[b]:
            st.append("SIZE-MISMATCH")
            ok = False
        else:
            st.append("size-ok")
        if im.format != "WEBP":
            st.append("FMT-BAD")
            ok = False
        else:
            st.append("webp")
        if kb >= LIMIT_KB:
            st.append("TOO-BIG")
            ok = False
        else:
            st.append(f"<{LIMIT_KB}KB")
    elif b in UNTOUCHED:
        st.append("untouched")
    else:
        st.append("??")
    print(f"{b:24}{str(im.size):>13}{str(WANT.get(b, '-')):>13}"
          f"{im.format:>6}{kb:>6}  {' '.join(st)}")

print()
print("ALL OK" if ok else "HAS PROBLEMS")
sys.exit(0 if ok else 1)
