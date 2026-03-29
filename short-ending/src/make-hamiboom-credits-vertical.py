#!/usr/bin/env python3
"""
Creates a vertical Instagram-reel style credits sequence for Momentum + Hamiboom.

Expected assets:
  - workspace/hamiboom-logo.png
  - workspace/momentum-stars.png
  - workspace/Alchemy-logo.png
  - assets/ZT Formom.ttf

Optional:
  - workspace/music.mp3  (enable with -music)

Output:
  - workspace/hamiboom-credits-vertical.mp4
"""

import math
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# ── Config ────────────────────────────────────────────────────────────────────
W, H = 1080, 1920
FPS = 30
BG = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)

FONT_PATH = "assets/ZT Formom.ttf"
HAMIBOOM_PATH = "workspace/hamiboom-logo.png"
MOMENTUM_PATH = "workspace/momentum-stars.png"
ALCHEMY_PATH = "workspace/Alchemy-logo.png"
AUDIO_PATH = "workspace/music.mp3"
OUTPUT = "workspace/hamiboom-credits-vertical.mp4"
WITH_MUSIC = "-music" in sys.argv[1:]

# Timings
OPEN_HOLD_SEC = 0.75
LINK_IN_SEC = 0.20
LINK_HOLD_SEC = 0.18
LINK_PIVOT_SEC = 0.22
LINK_PIVOT_HOLD_SEC = 0.52
BLACK_CUT_SEC = 0.20
PROMPT_HOLD_SEC = 0.75
ALCHEMY_HOLD_SEC = 1.25
SHOWCASE_HOLD_SEC = 0.95
BIO_HOLD_SEC = 0.95

# ── Utilities ─────────────────────────────────────────────────────────────────
def c01(v):
    return max(0.0, min(1.0, float(v)))


def eio(t):
    t = c01(t)
    return t * t * (3.0 - 2.0 * t)


def eout(t):
    t = c01(t)
    return 1.0 - (1.0 - t) ** 3


def eout_back(t, s=1.15):
    t = c01(t) - 1.0
    return t * t * ((s + 1.0) * t + s) + 1.0


def nf(sec):
    return max(1, round(sec * FPS))


def ensure_exists(path_str):
    path = Path(path_str)
    if not path.exists():
        raise FileNotFoundError(f"Missing required asset: {path_str}")
    return path


def new_frame():
    return Image.new("RGBA", (W, H), BG)


def fit_image(img, max_w=None, max_h=None):
    scale = 1.0
    if max_w is not None:
        scale = min(scale, max_w / img.width)
    if max_h is not None:
        scale = min(scale, max_h / img.height)
    scale = max(0.01, scale)
    w = max(1, round(img.width * scale))
    h = max(1, round(img.height * scale))
    return img.resize((w, h), Image.LANCZOS)


def paste_center(base, img, cx, cy, alpha=1.0, scale=1.0):
    if scale != 1.0:
        w = max(1, round(img.width * scale))
        h = max(1, round(img.height * scale))
        img = img.resize((w, h), Image.LANCZOS)
    if alpha < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda p: round(p * alpha))
        img = Image.merge("RGBA", (r, g, b, a))
    base.alpha_composite(img, (round(cx - img.width / 2), round(cy - img.height / 2)))


def centered_text_pos(draw, text, font, cy):
    bb = draw.textbbox((0, 0), text, font=font)
    x = W // 2 - (bb[2] - bb[0]) // 2 - bb[0]
    y = cy - (bb[3] - bb[1]) // 2 - bb[1]
    return x, y, bb


def draw_centered_text(draw, text, font, cy, fill=WHITE):
    x, y, _ = centered_text_pos(draw, text, font, cy)
    draw.text((x, y), text, font=font, fill=fill)


def make_text_sprite(text, font, fill=WHITE, padding=16):
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    bb = d.textbbox((0, 0), text, font=font)
    w = (bb[2] - bb[0]) + padding * 2
    h = (bb[3] - bb[1]) + padding * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((padding - bb[0], padding - bb[1]), text, font=font, fill=fill)
    return img


def paste_top_left(base, img, x, y, alpha=1.0):
    if alpha < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda p: round(p * alpha))
        img = Image.merge("RGBA", (r, g, b, a))
    base.alpha_composite(img, (round(x), round(y)))


def rotate_about_top_left(img, angle_deg):
    # Put the sprite in a larger canvas so that the original top-left point
    # stays fixed after rotation.
    side = max(img.width, img.height) * 3
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    pivot = (side // 3, side // 3)
    canvas.alpha_composite(img, pivot)
    rotated = canvas.rotate(angle_deg, resample=Image.BICUBIC, center=pivot, expand=False)
    return rotated, pivot


# ── Assets ────────────────────────────────────────────────────────────────────
ensure_exists(FONT_PATH)
ensure_exists(HAMIBOOM_PATH)
ensure_exists(MOMENTUM_PATH)
ensure_exists(ALCHEMY_PATH)

hamiboom_src = Image.open(HAMIBOOM_PATH).convert("RGBA")
momentum_src = Image.open(MOMENTUM_PATH).convert("RGBA")
alchemy_src = Image.open(ALCHEMY_PATH).convert("RGBA")

hamiboom_logo = fit_image(hamiboom_src, max_w=W * 0.60, max_h=H * 0.18)
momentum_logo = fit_image(momentum_src, max_w=W * 0.34, max_h=H * 0.10)
alchemy_logo = fit_image(alchemy_src, max_w=W * 0.54, max_h=H * 0.22)

font_big = ImageFont.truetype(FONT_PATH, 88)
font_mid = ImageFont.truetype(FONT_PATH, 68)
font_small = ImageFont.truetype(FONT_PATH, 56)
font_link = ImageFont.truetype(FONT_PATH, 46)

# ── Vertical opener layout ───────────────────────────────────────────────────
CENTER_X = W // 2
HAM_Y = round(H * 0.61)
MOM_Y = round(H * 0.43)

ham_left = round(CENTER_X - hamiboom_logo.width / 2)
ham_top = round(HAM_Y - hamiboom_logo.height / 2)

# Place the CTA near the bottom-right of the Hamiboom logo.
link_sprite = make_text_sprite("link in bio", font_link)
LINK_X = ham_left + hamiboom_logo.width - link_sprite.width + 26
LINK_Y = ham_top + hamiboom_logo.height - round(link_sprite.height * 0.35)
PIVOT_ANGLE = -20.0

# ── ffmpeg pipe ────────────────────────────────────────────────────────────────
ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-vcodec", "rawvideo",
    "-s", f"{W}x{H}", "-pix_fmt", "rgba", "-r", str(FPS),
    "-i", "pipe:0",
]
if WITH_MUSIC and Path(AUDIO_PATH).exists():
    ffmpeg_cmd += [
        "-i", AUDIO_PATH,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", OUTPUT,
    ]
else:
    ffmpeg_cmd += [
        "-map", "0:v:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        OUTPUT,
    ]

proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)


def emit(img):
    proc.stdin.write(img.tobytes())


def emit_n(img, n):
    data = img.tobytes()
    for _ in range(max(0, n)):
        proc.stdin.write(data)


def opener_base():
    f = new_frame()
    paste_center(f, momentum_logo, CENTER_X, MOM_Y)
    paste_center(f, hamiboom_logo, CENTER_X, HAM_Y)
    return f


# ── Scene 1: stacked lockup cuts in ──────────────────────────────────────────
base_open = opener_base()
emit_n(base_open, nf(OPEN_HOLD_SEC))

# link in bio appears near bottom-right of hamiboom logo
LINK_IN = nf(LINK_IN_SEC)
for i in range(LINK_IN):
    t = (i + 1) / LINK_IN
    alpha = eout(t)
    f = opener_base()
    paste_top_left(f, link_sprite, LINK_X, LINK_Y, alpha=alpha)
    emit(f)

link_flat = opener_base()
paste_top_left(link_flat, link_sprite, LINK_X, LINK_Y)
emit_n(link_flat, nf(LINK_HOLD_SEC))

# immediate pivot about top-left corner
LINK_PIV = nf(LINK_PIVOT_SEC)
for i in range(LINK_PIV):
    t = (i + 1) / LINK_PIV
    ang = PIVOT_ANGLE * eout_back(t, 0.75)
    f = opener_base()
    rotated, pivot = rotate_about_top_left(link_sprite, ang)
    paste_top_left(f, rotated, LINK_X - pivot[0], LINK_Y - pivot[1])
    emit(f)

link_pivot = opener_base()
rotated, pivot = rotate_about_top_left(link_sprite, PIVOT_ANGLE)
paste_top_left(link_pivot, rotated, LINK_X - pivot[0], LINK_Y - pivot[1])
emit_n(link_pivot, nf(LINK_PIVOT_HOLD_SEC))

# brief cut to black
emit_n(new_frame(), nf(BLACK_CUT_SEC))

# ── Scene 2: prompt line ──────────────────────────────────────────────────────
prompt = "See hamiboom's rise to stardom at"
PROMPT_IN = nf(0.26)
for i in range(PROMPT_IN):
    t = (i + 1) / PROMPT_IN
    y = H // 2 - 26 * (1.0 - eout_back(t, 0.82))
    a = round(255 * eout(t))
    f = new_frame()
    d = ImageDraw.Draw(f)
    x, yy, _ = centered_text_pos(d, prompt, font_small, y)
    d.text((x, yy), prompt, font=font_small, fill=(255, 255, 255, a))
    emit(f)

prompt_hold = new_frame()
d = ImageDraw.Draw(prompt_hold)
draw_centered_text(d, prompt, font_small, H // 2)
emit_n(prompt_hold, nf(PROMPT_HOLD_SEC))

PROMPT_OUT = nf(0.18)
for i in range(PROMPT_OUT):
    t = (i + 1) / PROMPT_OUT
    y = H // 2 + 18 * eio(t)
    a = round(255 * (1.0 - t))
    f = new_frame()
    d = ImageDraw.Draw(f)
    x, yy, _ = centered_text_pos(d, prompt, font_small, y)
    d.text((x, yy), prompt, font=font_small, fill=(255, 255, 255, a))
    emit(f)

# ── Scene 3: Alchemy logo card ────────────────────────────────────────────────
ALCH_IN = nf(0.28)
for i in range(ALCH_IN):
    t = (i + 1) / ALCH_IN
    y = H // 2 - 24 * (1.0 - eout_back(t, 0.9))
    a = eout(t)
    f = new_frame()
    paste_center(f, alchemy_logo, W // 2, y, alpha=a)
    emit(f)

alch_hold = new_frame()
paste_center(alch_hold, alchemy_logo, W // 2, H // 2)
emit_n(alch_hold, nf(ALCHEMY_HOLD_SEC))

ALCH_OUT = nf(0.20)
for i in range(ALCH_OUT):
    t = (i + 1) / ALCH_OUT
    y = H // 2 + 36 * eio(t)
    a = 1.0 - t
    f = new_frame()
    paste_center(f, alchemy_logo, W // 2, y, alpha=a)
    emit(f)

# ── Scene 4: Western's greatest demo day ─────────────────────────────────────
showcase = "Western's greatest demo day"
SHOW_IN = nf(0.22)
for i in range(SHOW_IN):
    t = (i + 1) / SHOW_IN
    y = H // 2 - 18 * (1.0 - eout_back(t, 0.8))
    a = round(255 * eout(t))
    f = new_frame()
    d = ImageDraw.Draw(f)
    x, yy, _ = centered_text_pos(d, showcase, font_mid, y)
    d.text((x, yy), showcase, font=font_mid, fill=(255, 255, 255, a))
    emit(f)

show_hold = new_frame()
d = ImageDraw.Draw(show_hold)
draw_centered_text(d, showcase, font_mid, H // 2)
emit_n(show_hold, nf(SHOWCASE_HOLD_SEC))

# ── Scene 5: hard cut to link in bio ──────────────────────────────────────────
link_card = new_frame()
d = ImageDraw.Draw(link_card)
draw_centered_text(d, "link in bio", font_big, H // 2)
emit_n(link_card, nf(BIO_HOLD_SEC))

# ── Finish ────────────────────────────────────────────────────────────────────
proc.stdin.close()
proc.wait()
print(f"Done -> {OUTPUT}")
