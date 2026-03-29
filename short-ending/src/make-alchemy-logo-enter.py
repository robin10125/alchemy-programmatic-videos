#!/usr/bin/env python3
"""
Generate a simple video of the Alchemy logo entering from left to right,
ending centered on a black background.

Dependencies intentionally match the earlier reel generator style:
- Python stdlib: math, subprocess, sys
- Pillow
- ffmpeg available on PATH
"""

import math, subprocess, sys
from PIL import Image

# ── Config ─────────────────────────────────────────────────────────────────────
W, H = 1920, 1080
FPS = 30
ALCHEMY_PATH = "workspace/Alchemy-logo.png"
OUTPUT = "workspace/alchemy-logo-enter.mp4"
BG = (0, 0, 0, 255)

FAST = "--fast" in sys.argv[1:]
LARGE = "--large" in sys.argv[1:]
SQUARE = "--square" in sys.argv[1:]

if SQUARE:
    W = H = 1080

# ── Helpers ────────────────────────────────────────────────────────────────────
def c01(v):
    return max(0.0, min(1.0, float(v)))


def eio(t):
    t = c01(t)
    return t * t * (3.0 - 2.0 * t)


def nf(seconds):
    return max(1, round(seconds * FPS))


def new_frame():
    return Image.new("RGBA", (W, H), BG)


def emit(img):
    proc.stdin.write(img.convert("RGBA").tobytes())


def emit_n(img, n):
    data = img.convert("RGBA").tobytes()
    for _ in range(max(0, n)):
        proc.stdin.write(data)


def paste_on(dst, src, cx, cy, alpha=1.0):
    x = round(cx - src.width / 2)
    y = round(cy - src.height / 2)
    if alpha >= 0.999:
        dst.alpha_composite(src, (x, y))
        return
    if alpha <= 0.0:
        return
    s = src.copy()
    a = s.getchannel("A")
    a = a.point(lambda p: round(p * alpha))
    s.putalpha(a)
    dst.alpha_composite(s, (x, y))


# ── Assets ─────────────────────────────────────────────────────────────────────
alchemy_src = Image.open(ALCHEMY_PATH).convert("RGBA")
base_frac = 0.30 if not LARGE else 0.40
logo_h = round(H * base_frac)
logo_w = round(logo_h * alchemy_src.width / alchemy_src.height)
alchemy_scaled = alchemy_src.resize((logo_w, logo_h), Image.LANCZOS)

# ── Timing ─────────────────────────────────────────────────────────────────────
ENTER_SEC = 0.55 if FAST else 1.25
HOLD_SEC = 0.70
ENTER_N = nf(ENTER_SEC)
HOLD_N = nf(HOLD_SEC)

# ── ffmpeg pipe ────────────────────────────────────────────────────────────────
ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-f", "rawvideo",
    "-pix_fmt", "rgba",
    "-s", f"{W}x{H}",
    "-r", str(FPS),
    "-i", "-",
    "-an",
    "-vcodec", "libx264",
    "-pix_fmt", "yuv420p",
    OUTPUT,
]
proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

# ── Animation ──────────────────────────────────────────────────────────────────
start_cx = -alchemy_scaled.width / 2 - 40
end_cx = W / 2
cy = H / 2

for i in range(ENTER_N):
    t = eio((i + 1) / ENTER_N)
    cx = start_cx + (end_cx - start_cx) * t
    f = new_frame()
    paste_on(f, alchemy_scaled, cx, cy)
    emit(f)

hold = new_frame()
paste_on(hold, alchemy_scaled, end_cx, cy)
emit_n(hold, HOLD_N)

# ── Finish ─────────────────────────────────────────────────────────────────────
proc.stdin.close()
proc.wait()
print(f"Done → {OUTPUT}")
