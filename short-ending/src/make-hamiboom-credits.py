#!/usr/bin/env python3
"""
Creates a short credits sequence for Momentum + Hamiboom.

Expected assets:
  - workspace/hamiboom-logo.png
  - workspace/momentum-stars.png
  - workspace/Alchemy-logo.png
  - assets/ZT Formom.ttf

Optional:
  - workspace/music.mp3  (enable with -music)

Output:
  - workspace/hamiboom-credits.mp4
"""

import math
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# ── Config ────────────────────────────────────────────────────────────────────
W, H = 1920, 1080
FPS = 30
BG = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)

FONT_PATH = "assets/ZT Formom.ttf"
HAMIBOOM_PATH = "workspace/hamiboom-logo.png"
MOMENTUM_PATH = "workspace/momentum-stars.png"
ALCHEMY_PATH = "workspace/Alchemy-logo.png"
AUDIO_PATH = "workspace/music.mp3"
OUTPUT = "workspace/hamiboom-credits.mp4"
WITH_MUSIC = "-music" in sys.argv[1:]

# Timings
BLACK_CUT_SEC = 0.20
FINAL_LOCKUP_HOLD_SEC = 1.05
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

def damped_offset(t, amp, cycles=2.4, decay=5.0):
    t = c01(t)
    return amp * math.exp(-decay * t) * math.cos(2.0 * math.pi * cycles * t)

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


# ── Assets ────────────────────────────────────────────────────────────────────
ensure_exists(FONT_PATH)
ensure_exists(HAMIBOOM_PATH)
ensure_exists(MOMENTUM_PATH)
ensure_exists(ALCHEMY_PATH)

hamiboom_src = Image.open(HAMIBOOM_PATH).convert("RGBA")
momentum_src = Image.open(MOMENTUM_PATH).convert("RGBA")
alchemy_src = Image.open(ALCHEMY_PATH).convert("RGBA")

hamiboom_logo = fit_image(hamiboom_src, max_w=W * 0.46, max_h=H * 0.22)
momentum_logo = fit_image(momentum_src, max_w=W * 0.30, max_h=H * 0.15)
alchemy_logo = fit_image(alchemy_src, max_w=W * 0.42, max_h=H * 0.34)

font_big = ImageFont.truetype(FONT_PATH, 88)
font_mid = ImageFont.truetype(FONT_PATH, 76)
font_small = ImageFont.truetype(FONT_PATH, 66)
font_plus = ImageFont.truetype(FONT_PATH, 92)

# Final centered stacked layout
HAM_X = W // 2
HAM_Y = H // 2 - 185
PLUS_X = W // 2
PLUS_Y = H // 2 + 8
MOM_X = W // 2
MOM_Y = H // 2 + 200

# Impact layout: stars stop just above the hamiboom logo, then bounce back down.
IMPACT_GAP = 18
IMPACT_Y = HAM_Y + hamiboom_logo.height / 2 + IMPACT_GAP + momentum_logo.height / 2
HAM_START_Y = -hamiboom_logo.height
MOM_START_Y = -momentum_logo.height - 140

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


# ── Scene 1: Hamiboom drops in with bounce ───────────────────────────────────
DROP1 = nf(0.72)
for i in range(DROP1):
    t = (i + 1) / DROP1
    y = HAM_START_Y + (HAM_Y - HAM_START_Y) * eout_back(t, 1.18)
    f = new_frame()
    paste_center(f, hamiboom_logo, HAM_X, y)
    emit(f)

# settle / micro bounce hold
SETTLE1 = nf(0.24)
for i in range(SETTLE1):
    t = (i + 1) / SETTLE1
    y = HAM_Y + damped_offset(t, amp=10, cycles=1.6, decay=7.0)
    f = new_frame()
    paste_center(f, hamiboom_logo, HAM_X, y)
    emit(f)

# ── Scene 2: Momentum drops, impacts, plus appears, both settle ─────────────
DROP2 = nf(0.58)
for i in range(DROP2):
    t = (i + 1) / DROP2
    y = MOM_START_Y + (IMPACT_Y - MOM_START_Y) * eout(t)
    f = new_frame()
    paste_center(f, hamiboom_logo, HAM_X, HAM_Y)
    paste_center(f, momentum_logo, MOM_X, y)
    emit(f)

# Impact and separation.
# Hamiboom gets nudged down a little; momentum rebounds upward, then returns to final lower line.
IMPACT = nf(0.82)
for i in range(IMPACT):
    t = (i + 1) / IMPACT
    ham_y = HAM_Y + damped_offset(t, amp=18, cycles=1.9, decay=5.8)
    # Starts at impact point, springs upward, then settles to MOM_Y.
    mom_progress = eout_back(t, 1.08)
    mom_y = IMPACT_Y + (MOM_Y - IMPACT_Y) * mom_progress + damped_offset(t, amp=-44, cycles=1.8, decay=5.0)
    plus_alpha = c01((t - 0.08) / 0.30)
    plus_scale = 0.78 + 0.22 * eout_back(c01((t - 0.05) / 0.40), 0.9)

    f = new_frame()
    paste_center(f, hamiboom_logo, HAM_X, ham_y)
    paste_center(f, momentum_logo, MOM_X, mom_y)

    d = ImageDraw.Draw(f)
    x, y, _ = centered_text_pos(d, "+", font_plus, PLUS_Y)
    fill = (255, 255, 255, round(255 * plus_alpha))
    d.text((x, y), "+", font=font_plus, fill=fill)
    if abs(plus_scale - 1.0) > 1e-6:
        # redraw plus at scaled size for a small pop.
        temp_font = ImageFont.truetype(FONT_PATH, max(12, round(92 * plus_scale)))
        x2, y2, _ = centered_text_pos(d, "+", temp_font, PLUS_Y)
        d.text((x2, y2), "+", font=temp_font, fill=fill)
    emit(f)

# lockup hold
lockup = new_frame()
paste_center(lockup, hamiboom_logo, HAM_X, HAM_Y)
paste_center(lockup, momentum_logo, MOM_X, MOM_Y)
d = ImageDraw.Draw(lockup)
draw_centered_text(d, "+", font_plus, PLUS_Y)
emit_n(lockup, nf(FINAL_LOCKUP_HOLD_SEC))

# brief cut to black
emit_n(new_frame(), nf(BLACK_CUT_SEC))

# ── Scene 3: prompt line ──────────────────────────────────────────────────────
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

# ── Scene 4: Alchemy logo card ────────────────────────────────────────────────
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

# ── Scene 5: Western's greatest demo day ─────────────────────────────────────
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

# ── Scene 6: hard cut to link in bio ──────────────────────────────────────────
link_card = new_frame()
d = ImageDraw.Draw(link_card)
draw_centered_text(d, "link in bio", font_big, H // 2)
emit_n(link_card, nf(BIO_HOLD_SEC))

# ── Finish ────────────────────────────────────────────────────────────────────
proc.stdin.close()
proc.wait()
print(f"Done -> {OUTPUT}")
