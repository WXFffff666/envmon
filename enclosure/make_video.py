# -*- coding: utf-8 -*-
"""
演示视频生成器：把固件的真实 OLED 布局逐帧渲染成动画。

屏幕布局不是照抄示意图，而是按 firmware/packages/display_oled.yaml 的真实坐标画：
  (0,0)   时间  HH:MM:SS      font_time
  (92,2)  日期  MM/DD         font_label
  (0,28)  温度  %.1f          font_big（纯数字字型）
  (66,38) "C"                 font_label
  (86,28) 湿度  %.0f%%RH      font_label
  (0,55)  VOC %d %s           font_label
屏幕是 SSD1306 128×64。

视频内容（按真实使用场景排）：
  1. 开机 → VOC 预热（固件里 warming up 约 10s）
  2. 正常显示：温湿度缓慢变化、VOC 分级 GOOD → POOR → BAD 随读数变色
  3. 空气变差 → 恢复
  4. 切到无屏版外观（同一块板不焊 J2/OLED）

用法：
    python enclosure/make_video.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

from PIL import Image, ImageDraw, ImageFont, ImageFilter  # noqa: E402

FONT_DIR = r"C:\Windows\Fonts"

# ---------------- 屏幕（SSD1306 128×64）
SW, SH = 128, 64

# ---------------- 设备外观（mm → px）
#
# ⚠️ 屏幕必须**先画成 128×64 原生分辨率，再按屏幕宽度缩放**塞进玻璃。
# 早先按 SCALE=4 直接放大成 512px 宽，而玻璃只有 26mm×8px/mm=208px，
# 结果屏幕左边被切掉、时间显示成 "01:39"、温度只剩 ".0"。
PX_PER_MM = 8.0
OW, OD = 65.7, 45.7
W, H = int(OW * PX_PER_MM), int(OD * PX_PER_MM)
R = int(8.0 * PX_PER_MM)

GLASS_W, GLASS_H = 26.0, 19.0
GX, GY = int(GLASS_W * PX_PER_MM), int(GLASS_H * PX_PER_MM)
# 屏幕占玻璃的 88%（四周留黑边），按宽度定比例
SCREEN_W = int(GX * 0.88)
SCREEN_H = int(SCREEN_W * SH / SW)
SX = (GX - SCREEN_W) // 2
SY = (GY - SCREEN_H) // 2

FPS = 15
DURATION = 24                   # 秒
N_FRAMES = FPS * DURATION


def font(size, bold=False):
    size = max(6, int(size))
    cands = ["msyhbd.ttc", "segoeuib.ttf", "arialbd.ttf"] if bold else \
            ["msyh.ttc", "segoeui.ttf", "arial.ttf"]
    for name in cands:
        p = os.path.join(FONT_DIR, name)
        if not os.path.exists(p):
            continue
        for idx in (0, 1):
            try:
                return ImageFont.truetype(p, size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def mono(size, bold=False):
    size = max(6, int(size))
    cands = ["consolab.ttf", "consola.ttf"] if bold else ["consola.ttf", "cour.ttf"]
    for name in cands:
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return font(size, bold)


# ---------------- 场景脚本：按时间给出 (温度, 湿度, VOC, 阶段)
def scene(t: float):
    """t 秒 → (temp, humi, voc, phase)。phase: boot / warm / normal。"""
    if t < 1.5:
        return None, None, None, "boot"
    if t < 6.0:
        return None, None, None, "warm"
    # 温度：24.0 起步，缓慢升到 26.5，再回到 25.2
    if t < 14:
        temp = 24.0 + (26.5 - 24.0) * ((t - 6) / 8.0)
    else:
        temp = 26.5 - (26.5 - 25.2) * min(1.0, (t - 14) / 8.0)
    # 湿度：52% → 58% → 55%
    if t < 14:
        humi = 52 + (58 - 52) * ((t - 6) / 8.0)
    else:
        humi = 58 - (58 - 55) * min(1.0, (t - 14) / 8.0)
    # VOC：先 GOOD，12s 后空气变差到 POOR，再升到 BAD，最后恢复
    if t < 12:
        voc = 60 + (112 - 60) * ((t - 6) / 6.0)
    elif t < 16:
        voc = 112 + (180 - 112) * ((t - 12) / 4.0)
    elif t < 19:
        voc = 180 + (320 - 180) * ((t - 16) / 3.0)
    else:
        voc = 320 - (320 - 95) * min(1.0, (t - 19) / 5.0)
    return temp, humi, voc, "normal"


def voc_label(v):
    """固件里的分级：与 display_oled.yaml 一致。"""
    if v < 150:
        return "GOOD", (80, 220, 120)
    if v < 250:
        return "POOR", (255, 190, 60)
    return "BAD", (255, 80, 70)


def draw_screen(t: float) -> Image.Image:
    """按固件真实坐标画 128×64 原生屏（不放大，交给 draw_device 缩放）。"""
    im = Image.new("RGB", (SW, SH), (0, 0, 0))
    d = ImageDraw.Draw(im)
    temp, humi, voc, phase = scene(t)

    # 字号按 128×64 原生像素给（固件里 font_time / font_label / font_big 的比例）
    f_time = mono(11)
    f_label = font(9)
    f_big = mono(18, bold=True)

    WHITE = (235, 235, 235)

    if phase == "boot":
        d.text((4, 22), "EnvMon", font=f_big, fill=WHITE)
        return im

    # ---- 时间 (0,0)
    sec = int(t)
    d.text((0, 0), f"{14:02d}:{1 + sec // 60:02d}:{22 + sec % 38:02d}",
           font=f_time, fill=WHITE)
    # ---- 日期 (92,2)
    d.text((92, 2), "12/09", font=f_label, fill=(170, 170, 170))
    # 顶栏分隔线
    d.line([(0, 14), (SW, 14)], fill=(60, 60, 60), width=1)

    if phase == "warm":
        d.text((0, 22), "--.-", font=f_big, fill=WHITE)
        d.text((58, 30), "C", font=f_label, fill=WHITE)
        d.text((82, 24), "--%RH", font=f_label, fill=WHITE)
        d.text((0, 52), "VOC warming up", font=f_label, fill=(255, 190, 60))
        return im

    # ---- 温度 (0,28) + "C" (66,38)
    d.text((0, 20), f"{temp:.1f}", font=f_big, fill=WHITE)
    d.text((58, 30), "C", font=f_label, fill=WHITE)
    # ---- 湿度 (86,28)
    d.text((82, 22), f"{humi:.0f}%RH", font=f_label, fill=WHITE)
    # 湿度进度条（固件里 it.rectangle 画的）
    bx0, bx1 = 82, 126
    by0, by1 = 36, 41
    d.rectangle([bx0, by0, bx1, by1], outline=(120, 120, 120), width=1)
    fill_w = int((bx1 - bx0 - 2) * min(1.0, humi / 100.0))
    if fill_w > 0:
        d.rectangle([bx0 + 1, by0 + 1, bx0 + 1 + fill_w, by1 - 1],
                    fill=(90, 170, 230))

    # ---- VOC (0,55)
    label, col = voc_label(voc)
    d.text((0, 51), f"VOC {int(voc)} {label}", font=f_label, fill=col)
    return im


def draw_device(screen: Image.Image, t: float) -> Image.Image:
    """整机外观：外壳 + 玻璃 + 屏幕 + 右侧进气孔。"""
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=R,
                        fill=(240, 240, 238), outline=(200, 200, 198), width=2)

    # 屏幕玻璃
    gx0 = int(9.0 * PX_PER_MM)
    gy0 = int(11.0 * PX_PER_MM)
    d.rectangle([gx0, gy0, gx0 + GX, gy0 + GY],
                fill=(18, 18, 20), outline=(150, 150, 150), width=2)
    if screen is not None:
        # 原生 128×64 → 缩放到玻璃内（NEAREST 保持像素感，像真实 OLED）
        scr = screen.resize((SCREEN_W, SCREEN_H), Image.NEAREST)
        im.paste(scr, (gx0 + SX, gy0 + SY))

    # 右侧进气孔（10 个 Ø2）
    for row in range(5):
        for col in range(2):
            cx = int((50.0 + col * 5.0) * PX_PER_MM)
            cy = int((16.0 + row * 3.4) * PX_PER_MM)
            rr = int(1.0 * PX_PER_MM)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(30, 30, 32))

    # 底部说明文字
    return im


def add_caption(im: Image.Image, text: str, sub: str = "") -> Image.Image:
    """在图下方加说明条。"""
    bar = 46
    out = Image.new("RGB", (im.width, im.height + bar), (18, 18, 20))
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    d.text((14, im.height + 6), text, font=font(17, True), fill=(235, 235, 235))
    if sub:
        d.text((14, im.height + 26), sub, font=font(12), fill=(160, 160, 160))
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    frames = []
    for i in range(N_FRAMES):
        t = i / FPS
        scr = draw_screen(t)
        dev = draw_device(scr, t)
        temp, humi, voc, phase = scene(t)
        if phase == "boot":
            cap, sub = "开机", "ESP32-C3 启动，I²C 扫描 SHT40 / SGP40"
        elif phase == "warm":
            cap, sub = "VOC 传感器预热", "SGP40 加热丝稳定中（约 10 秒）"
        else:
            label, _ = voc_label(voc)
            cap = f"实时显示 · {temp:.1f}℃ / {humi:.0f}%RH / VOC {int(voc)} {label}"
            sub = "顶栏时间+日期，大字温度，湿度进度条，VOC 分级变色（GOOD/POOR/BAD）"
        frames.append(add_caption(dev, cap, sub))

    # 导出 GIF（GitHub README 能直接播）+ MP4（有 ffmpeg 时）
    gif_path = os.path.join(OUT, "demo.gif")
    frames[0].save(gif_path, save_all=True, append_images=frames[1:],
                   duration=int(1000 / FPS), loop=0, optimize=True)
    print(f"  -> {gif_path}  {len(frames)} 帧  {os.path.getsize(gif_path) // 1024} KB")

    mp4_path = os.path.join(OUT, "demo.mp4")
    ok = False
    try:
        import subprocess
        r = subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
             "-i", os.path.join(OUT, "_f_%04d.png"), "-pix_fmt", "yuv420p",
             "-crf", "20", mp4_path],
            capture_output=True, timeout=300)
        ok = r.returncode == 0
    except Exception:
        ok = False
    if not ok:
        # 没有 ffmpeg 就先把帧存下来，再试一次
        tmp = os.path.join(OUT, "_frames")
        os.makedirs(tmp, exist_ok=True)
        for i, f in enumerate(frames):
            f.save(os.path.join(tmp, f"_f_{i:04d}.png"))
        try:
            import subprocess
            r = subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                 "-i", os.path.join(tmp, "_f_%04d.png"), "-pix_fmt", "yuv420p",
                 "-crf", "20", mp4_path],
                capture_output=True, timeout=600)
            ok = r.returncode == 0
            if ok:
                import shutil
                shutil.rmtree(tmp, ignore_errors=True)
        except Exception as e:
            print("  ffmpeg 不可用，跳过 MP4：", str(e)[:80])

    if ok and os.path.exists(mp4_path):
        print(f"  -> {mp4_path}  {os.path.getsize(mp4_path) // 1024} KB")
    else:
        print("  （只出了 GIF；装 ffmpeg 可再出 MP4）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
