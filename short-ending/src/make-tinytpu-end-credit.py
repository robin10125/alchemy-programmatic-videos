#!/usr/bin/env python3
import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

# Widescreen canvas
W, H = 1920, 1080
FPS = 30

FONT_PATH = "assets/ZT Formom.ttf"
MOMENTUM_PATH = "workspace/momentum-logo.png"
ALCHEMY_PATH = "workspace/Alchemy-logo.png"
OUTPUT = "workspace/tinytpu-end-credit-widescreen-v6.mp4"
AUDIO_PATH = "workspace/music.mp3"
WITH_MUSIC = "-music" in sys.argv[1:]

BG = (0, 0, 0, 255)
FG = (255, 255, 255, 255)
TMP = "/tmp/tinytpu_end_credit_widescreen_v6_frames"

CHIP_LINES = [
    "see how they designed an ai chip",
    "from first principles",
]
DEMOS_LINE = "and 30 more amazing demos at"
LINK_LINES = ["march 24", "link in bio"]


def clamp01(x):
    return max(0.0, min(1.0, float(x)))


def ease_out_cubic(t):
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t):
    t = clamp01(t)
    return t ** 3


def ease_in_out(t):
    t = clamp01(t)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)


def load_rgba(path, label):
    try:
        return Image.open(path).convert("RGBA")
    except FileNotFoundError as e:
        raise FileNotFoundError(f"Missing required asset for {label}: {path}") from e


def resize_by_height(img, target_h):
    target_h = int(round(target_h))
    target_w = max(1, int(round(target_h * img.width / img.height)))
    return img.resize((target_w, target_h), Image.LANCZOS)


def fit_text_font(draw, text, max_w, start_size, min_size=18):
    size = start_size
    while size > min_size:
        font = ImageFont.truetype(FONT_PATH, size)
        bb = draw.textbbox((0, 0), text, font=font)
        if (bb[2] - bb[0]) <= max_w:
            return font, bb
        size -= 2
    font = ImageFont.truetype(FONT_PATH, min_size)
    bb = draw.textbbox((0, 0), text, font=font)
    return font, bb


def new_frame():
    return Image.new("RGBA", (W, H), BG)


def alpha_paste(dst, src, x, y):
    dst.alpha_composite(src, (int(round(x)), int(round(y))))


def render_text_layer(text, font, fill=FG, pad=16):
    dummy = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    bb = d.textbbox((0, 0), text, font=font)
    w = bb[2] - bb[0]
    h = bb[3] - bb[1]
    layer = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)
    dl.text((pad - bb[0], pad - bb[1]), text, font=font, fill=fill)
    return layer


momentum_src = load_rgba(MOMENTUM_PATH, "momentum logo")
alchemy_src = load_rgba(ALCHEMY_PATH, "Alchemy logo")

momentum_logo = resize_by_height(momentum_src, H * 0.17)
alchemy_logo = resize_by_height(alchemy_src, H * 0.33)

probe = ImageDraw.Draw(new_frame())
font_main, _ = fit_text_font(probe, CHIP_LINES[0], int(W * 0.68), 56)
font_secondary, _ = fit_text_font(probe, DEMOS_LINE, int(W * 0.62), 56)
font_link, _ = fit_text_font(probe, max(LINK_LINES, key=len), int(W * 0.24), 48)

chip_layers = [render_text_layer(line, font_main) for line in CHIP_LINES]
demos_line_layer = render_text_layer(DEMOS_LINE, font_secondary)
link_layers = [render_text_layer(line, font_link) for line in LINK_LINES]

# Layout
logo_y = (H - momentum_logo.height) / 2
line_gap = int(font_main.size * 1.16)
line1_y = int(H * 0.405)
line_ys = [line1_y + i * line_gap for i in range(len(CHIP_LINES))]
demos_y = int(H * 0.45)
demos_off_y = H + 60
alchemy_final_y = (H - alchemy_logo.height) / 2
link_gap = int(font_link.size * 0.72)
link_total_h = link_layers[0].height + link_gap + link_layers[1].height
link_y0 = int((H - link_total_h) / 2)
link_ys = [link_y0, link_y0 + link_layers[0].height + link_gap]

# Timing (seconds)
T1_IN = 0.20
T1_HOLD = 0.54
T1_OUT = 0.20
T2_LINE_IN = 0.17
T2_LINE_HOLD = 0.20
T2_FULL_HOLD = 1.05
T2_OUT = 0.22
T3_HOLD = 1.00
T3_DOWN = 0.24
T4_HOLD = 1.05
T5_HOLD = 1.10

F1_IN = round(T1_IN * FPS)
F1_HOLD = round(T1_HOLD * FPS)
F1_OUT = round(T1_OUT * FPS)
F2_LINE_IN = round(T2_LINE_IN * FPS)
F2_LINE_HOLD = round(T2_LINE_HOLD * FPS)
F2_FULL_HOLD = round(T2_FULL_HOLD * FPS)
F2_OUT = round(T2_OUT * FPS)
F3_HOLD = round(T3_HOLD * FPS)
F3_DOWN = round(T3_DOWN * FPS)
F4_HOLD = round(T4_HOLD * FPS)
F5_HOLD = round(T5_HOLD * FPS)

frames = []
center_logo_x = (W - momentum_logo.width) / 2
chip_center_xs = [(W - layer.width) / 2 for layer in chip_layers]
center_demos_x = (W - demos_line_layer.width) / 2
center_alchemy_x = (W - alchemy_logo.width) / 2
link_center_xs = [(W - layer.width) / 2 for layer in link_layers]

# Scene 1: momentum logo slides in from left, holds, then slides out right
for i in range(F1_IN):
    t = ease_out_cubic((i + 1) / max(1, F1_IN))
    x = lerp(-momentum_logo.width - 120, center_logo_x, t)
    frame = new_frame()
    alpha_paste(frame, momentum_logo, x, logo_y)
    frames.append(frame)

for _ in range(F1_HOLD):
    frame = new_frame()
    alpha_paste(frame, momentum_logo, center_logo_x, logo_y)
    frames.append(frame)

for i in range(F1_OUT):
    t = ease_in_cubic((i + 1) / max(1, F1_OUT))
    x_logo = lerp(center_logo_x, W + 120, t)
    frame = new_frame()
    alpha_paste(frame, momentum_logo, x_logo, logo_y)
    frames.append(frame)

# Scene 2: two lines come in one by one from the left
for idx, layer in enumerate(chip_layers):
    y = line_ys[idx]
    cx = chip_center_xs[idx]
    for i in range(F2_LINE_IN):
        t = ease_out_cubic((i + 1) / max(1, F2_LINE_IN))
        x = lerp(-layer.width - 120, cx, t)
        frame = new_frame()
        for j in range(idx):
            alpha_paste(frame, chip_layers[j], chip_center_xs[j], line_ys[j])
        alpha_paste(frame, layer, x, y)
        frames.append(frame)
    for _ in range(F2_LINE_HOLD):
        frame = new_frame()
        for j in range(idx + 1):
            alpha_paste(frame, chip_layers[j], chip_center_xs[j], line_ys[j])
        frames.append(frame)

for _ in range(F2_FULL_HOLD):
    frame = new_frame()
    for j, layer in enumerate(chip_layers):
        alpha_paste(frame, layer, chip_center_xs[j], line_ys[j])
    frames.append(frame)

# Scene 3: both lines exit right together as demos line enters from left
for i in range(F2_OUT):
    t = ease_in_cubic((i + 1) / max(1, F2_OUT))
    demos_t = ease_out_cubic((i + 1) / max(1, F2_OUT))
    x_next = lerp(-demos_line_layer.width - 120, center_demos_x, demos_t)
    frame = new_frame()
    for j, layer in enumerate(chip_layers):
        x_text = lerp(chip_center_xs[j], W + 120, t)
        alpha_paste(frame, layer, x_text, line_ys[j])
    alpha_paste(frame, demos_line_layer, x_next, demos_y)
    frames.append(frame)

# Scene 4: demos line holds
for _ in range(F3_HOLD):
    frame = new_frame()
    alpha_paste(frame, demos_line_layer, center_demos_x, demos_y)
    frames.append(frame)

# Scene 5: demos line exits right as Alchemy logo slides in from the left
for i in range(F3_DOWN):
    t = ease_in_out((i + 1) / max(1, F3_DOWN))
    demos_x_now = lerp(center_demos_x, W + 120, t)
    alchemy_x = lerp(-alchemy_logo.width - 120, center_alchemy_x, t)
    frame = new_frame()
    alpha_paste(frame, demos_line_layer, demos_x_now, demos_y)
    alpha_paste(frame, alchemy_logo, alchemy_x, alchemy_final_y)
    frames.append(frame)

for _ in range(F4_HOLD):
    frame = new_frame()
    alpha_paste(frame, alchemy_logo, center_alchemy_x, alchemy_final_y)
    frames.append(frame)

# Scene 6: hard cut to march 24 / link in bio
for _ in range(F5_HOLD):
    frame = new_frame()
    alpha_paste(frame, link_layers[0], link_center_xs[0], link_ys[0])
    alpha_paste(frame, link_layers[1], link_center_xs[1], link_ys[1])
    frames.append(frame)

ensure_dir(TMP)
for name in os.listdir(TMP):
    if name.endswith('.png'):
        os.remove(os.path.join(TMP, name))

for idx, frame in enumerate(frames):
    frame.convert("RGB").save(os.path.join(TMP, f"frame_{idx:05d}.png"), quality=95)

ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-framerate", str(FPS),
    "-i", os.path.join(TMP, "frame_%05d.png"),
]

if WITH_MUSIC and os.path.exists(AUDIO_PATH):
    ffmpeg_cmd += ["-i", AUDIO_PATH, "-shortest"]

ffmpeg_cmd += [
    "-c:v", "libx264",
    "-pix_fmt", "yuv420p",
    "-movflags", "+faststart",
]

if WITH_MUSIC and os.path.exists(AUDIO_PATH):
    ffmpeg_cmd += ["-c:a", "aac", "-b:a", "192k"]

ffmpeg_cmd += [OUTPUT]

subprocess.run(ffmpeg_cmd, check=True)
print(f"Wrote {OUTPUT}")
