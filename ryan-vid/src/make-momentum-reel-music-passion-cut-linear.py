#!/usr/bin/env python3
"""
src/make-momentum-reel.py
Generates the Momentum -> Alchemy promotional reel.
"""

import math, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ── Config ─────────────────────────────────────────────────────────────────────
W, H = 1920, 1080
FPS  = 30

FONT_BOLD = "assets/ZT Formom.ttf"
FONT_REG  = "assets/ZT Formom.ttf"
FONT_SEMI = "assets/ZT Formom.ttf"

STARS_PATH   = "workspace/momentum-stars.png"
ALCHEMY_PATH  = "workspace/Alchemy-logo.png"
MOMENTUM_PATH = "workspace/momentum-logo.png"
RYTECH_PATH   = "workspace/rytech.png"
MOMENTUM_BG_PATH = "workspace/momentum-background.png"
MOMENTUM_BG_BASE_SCALE = 1.10
OUTPUT        = "workspace/momentum-reel.mp4"
AUDIO_PATH    = "workspace/music.mp3"
WITH_MUSIC    = "-music" in sys.argv[1:]

BEAT_SEC = 60.0 / 127.0

WORDS = [
    "artist", "engineer", "filmmaker", "writer", "creator", "scientist",
    "entrepreneur", "musician", "founder", "designer", "researcher",
    "painter", "developer", "photographer", "hacker", "philosopher",
    "influencer", "maker", "poet", "sculptor", "inventor", "choreographer",
    "architect", "animator", "biologist", "vocalist", "planner",
    "organizer", "geneticist", "playwright", "roboticist", "passion",
]
N_CYCLE      = len(WORDS) - 1
PASSION_HOLD = 4 * BEAT_SEC

# Corrected musical schedule:
#   words 1-2   -> 2 beats each
#   words 3-6   -> 1 beat each
#   words 7-14  -> 0.5 beat each
#   words 15-31 -> 0.25 beat each, except word 31 is shortened so that
#                  word 32 ("passion") enters on beat exactly 16 beats after
#                  word 1 enters.
#
# We quantize by rounding cumulative beat-grid start times to whole frames,
# then taking differences. This keeps long-run drift bounded and lets the last
# pre-passion word absorb the residual timing error cleanly.
WORD_START_BEATS = []
_b = 0.0
for beats in ([2.0, 2.0] + [1.0] * 4 + [0.5] * 8 + [0.25] * 16):
    WORD_START_BEATS.append(_b)
    _b += beats
WORD_START_BEATS.append(16.0)  # word 31 starts exactly on beat 16
PASSION_START_BEATS = 16.0

WORD_START_FRAMES = [round(b * BEAT_SEC * FPS) for b in WORD_START_BEATS]
PASSION_START_FRAME_OFFSET = round(PASSION_START_BEATS * BEAT_SEC * FPS)
WORD_FRAMES = [
    WORD_START_FRAMES[i + 1] - WORD_START_FRAMES[i]
    for i in range(len(WORD_START_FRAMES) - 1)
]
WORD_FRAMES.append(PASSION_START_FRAME_OFFSET - WORD_START_FRAMES[-1])  # word 31
PASSION_HOLD_FRAMES = round(PASSION_HOLD * FPS)


# ── Assets ─────────────────────────────────────────────────────────────────────
stars_src   = Image.open(STARS_PATH).convert("RGBA")
alchemy_src = Image.open(ALCHEMY_PATH).convert("RGBA")

_ah = round(H * 0.42)
_aw = round(_ah * alchemy_src.width / alchemy_src.height)
alchemy_scaled = alchemy_src.resize((_aw, _ah), Image.LANCZOS)

try:
    momentum_src = Image.open(MOMENTUM_PATH).convert("RGBA")
except FileNotFoundError as e:
    raise FileNotFoundError(f"Required asset not found: {MOMENTUM_PATH}") from e

try:
    rytech_src = Image.open(RYTECH_PATH).convert("RGBA")
except FileNotFoundError as e:
    raise FileNotFoundError(f"Required asset not found: {RYTECH_PATH}") from e

try:
    momentum_bg_src = Image.open(MOMENTUM_BG_PATH).convert("RGBA")
except FileNotFoundError as e:
    raise FileNotFoundError(f"Required asset not found: {MOMENTUM_BG_PATH}") from e

_mh = round(H * 0.26)
_mw = round(_mh * momentum_src.width / momentum_src.height)
momentum_scaled = momentum_src.resize((_mw, _mh), Image.LANCZOS)

_rh = round(H * 0.16)
_rw = round(_rh * rytech_src.width / rytech_src.height)
rytech_scaled = rytech_src.resize((_rw, _rh), Image.LANCZOS)

momentum_bg = momentum_bg_src.resize((W, H), Image.LANCZOS)

def darkened_momentum_bg(visibility):
    """Blend the momentum background toward black. visibility in [0,1]."""
    visibility = max(0.0, min(1.0, float(visibility)))
    if visibility <= 0.0:
        return Image.new("RGBA", (W, H), (0, 0, 0, 255))
    if visibility >= 1.0:
        return momentum_bg.copy()
    return Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), momentum_bg, visibility)


def transformed_momentum_bg(scale=1.0, visibility=1.0):
    """Return the momentum background with optional centered scale and fade."""
    visibility = max(0.0, min(1.0, float(visibility)))
    scale = max(0.01, float(scale)) * MOMENTUM_BG_BASE_SCALE
    base = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    sw = max(1, round(W * scale))
    sh = max(1, round(H * scale))
    bg = momentum_bg.resize((sw, sh), Image.LANCZOS)
    base.alpha_composite(bg, ((W - sw) // 2, (H - sh) // 2))
    if visibility >= 1.0:
        return base
    if visibility <= 0.0:
        return Image.new("RGBA", (W, H), (0, 0, 0, 255))
    return Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), base, visibility)

_get_flat = getattr(alchemy_src, "get_flattened_data", None)
_apx    = list(_get_flat() if _get_flat else alchemy_src.getdata())
_bright = [p for p in _apx if p[3] > 128 and max(p[0], p[1], p[2]) > 150]
LOGO_COLOR = (
    round(sum(p[0] for p in _bright) / len(_bright)),
    round(sum(p[1] for p in _bright) / len(_bright)),
    round(sum(p[2] for p in _bright) / len(_bright)),
) if _bright else (255, 255, 255)


# ── Easing ─────────────────────────────────────────────────────────────────────
def c01(v):  return max(0.0, min(1.0, float(v)))
def eout(t): t = c01(t); return 1 - (1-t)**3
def eio(t):  t = c01(t); return t*t*(3-2*t)

def eout_back(t, s=1.30):
    """Ease-out with slight overshoot — new word slides in and settles."""
    t = c01(t) - 1.0
    return t*t*((s+1)*t + s) + 1.0

def damped_spring(t, amplitude=-8.0, omega=9.0, zeta=0.55):
    if t <= 0: return amplitude
    if t >= 1: return 0.0
    wd = omega * math.sqrt(max(0.0, 1.0 - zeta**2))
    return amplitude * math.exp(-zeta * omega * t) * math.cos(wd * t)


# ── Fonts ──────────────────────────────────────────────────────────────────────
FS_BODY = 68
FS_WORD = 104
FS_COME = 42
FS_LINK = 48   # larger than before

_fb  = ImageFont.truetype(FONT_REG,  FS_BODY)
_fw  = ImageFont.truetype(FONT_BOLD, FS_WORD)
_fco = ImageFont.truetype(FONT_SEMI, FS_COME)
_fli = ImageFont.truetype(FONT_REG,  FS_LINK)

_font_cache = {FS_WORD: _fw}
def scaled_word_font(size):
    if size not in _font_cache:
        _font_cache[size] = ImageFont.truetype(FONT_BOLD, size)
    return _font_cache[size]


# ── Layout ─────────────────────────────────────────────────────────────────────
_meas = Image.new("RGBA", (5000, 300))
_dm   = ImageDraw.Draw(_meas)
_bp   = _dm.textbbox((0, 0), "There is a ", font=_fb)
_bq   = _dm.textbbox((0, 0), " in you.", font=_fb)

OPENING_SHIFT_Y = 60
TEXT_CY      = H // 2 + OPENING_SHIFT_Y
STARS_W_TOP  = 400
STARS_CY_TOP = round(STARS_W_TOP * stars_src.height / stars_src.width / 2) + 20 + OPENING_SHIFT_Y
SLIDE_PX     = 0

# Shared text baseline: derive from word font metrics so all text rests on one line.
_word_ascent, _word_descent = _fw.getmetrics()
TEXT_BASELINE_Y = TEXT_CY + round((_word_ascent - _word_descent) * 0.18)

# Surrounding text positions from the same baseline
_body_ascent, _body_descent = _fb.getmetrics()
PRE_Y   = TEXT_BASELINE_Y - _body_ascent
POST_Y  = TEXT_BASELINE_Y - _body_ascent

# Comfortable max word width — words wider than this are gently scaled down
COMFY_W = 580   # ~filmmaker-level; 3 outliers (entrepreneur/philosopher/photographer) scale

def word_cfg(w):
    """
    Returns (font, draw_x, draw_y, pre_x, post_x, pixel_width) for a word.
    Words over COMFY_W are scaled down (max 17% reduction) to reduce layout severity.
    Both the word and the surrounding-text X positions come from this so the
    soft reflow has proportional targets.
    """
    base_bb = _dm.textbbox((0, 0), w, font=_fw)
    base_w  = base_bb[2] - base_bb[0]

    if base_w <= COMFY_W:
        fnt = _fw
    else:
        scale = max(0.83, COMFY_W / base_w)
        fnt   = scaled_word_font(round(FS_WORD * scale))

    bb = _dm.textbbox((0, 0), w, font=fnt)
    pw = bb[2] - bb[0]

    # Horizontal: pixel-center of word at W//2
    wx = W // 2 - pw // 2 - bb[0]
    # Vertical: true baseline alignment using font metrics
    ascent, _ = fnt.getmetrics()
    wy = TEXT_BASELINE_Y - ascent

    # Surrounding text X targets for this word
    pre_x  = W // 2 - pw // 2 - _bp[2]   # right edge of "There is a " = left edge of word
    post_x = W // 2 + pw // 2 - _bq[0]   # left edge of " in you."  = right edge of word

    return fnt, wx, wy, pre_x, post_x, pw

CONFIGS = {w: word_cfg(w) for w in WORDS}

# Two separate middle-slot widths:
# 1) opening sentence uses a natural-width "..." slot
# 2) cycling words still use the widest word slot for later transitions
_long_pw = max(cfg[5] for cfg in CONFIGS.values())

_bd     = _dm.textbbox((0, 0), ".", font=_fw)
DOT_W   = _bd[2] - _bd[0]
DOT_Y   = TEXT_BASELINE_Y - _word_ascent

_dots_bb = _dm.textbbox((0, 0), ". . .", font=_fw)
_dots_w  = _dots_bb[2] - _dots_bb[0]
NATURAL_DOT_SLOT_W = _dots_w

DOTS_PRE_X  = W // 2 - NATURAL_DOT_SLOT_W // 2 - _bp[2]
DOTS_POST_X = W // 2 + NATURAL_DOT_SLOT_W // 2 - _bq[0]

def dot_x(k, slot_w=None):
    sw = slot_w if slot_w is not None else NATURAL_DOT_SLOT_W
    left = W // 2 - sw // 2
    centers = [left + sw / 6.0, left + sw / 2.0, left + 5.0 * sw / 6.0]
    cx = centers[k]
    return round(cx - DOT_W / 2.0 - _bd[0])


# ── Frame utilities ─────────────────────────────────────────────────────────────
def new_frame():
    return Image.new("RGBA", (W, H), (0, 0, 0, 255))

def paste_on(base, img, cx, cy, alpha=1.0):
    if alpha < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda p: round(p * alpha))
        img = Image.merge("RGBA", (r, g, b, a))
    base.paste(img, (cx - img.width // 2, cy - img.height // 2), img)

def paste_visible_below(base, img, cx, cy, keep_from_y, alpha=1.0):
    left = cx - img.width // 2
    top = cy - img.height // 2
    bottom = top + img.height

    if keep_from_y <= top:
        paste_on(base, img, cx, cy, alpha=alpha)
        return
    if keep_from_y >= bottom:
        return

    crop_top = max(0, int(round(keep_from_y - top)))
    vis = img.crop((0, crop_top, img.width, img.height))
    if alpha < 1.0:
        r, g, b, a = vis.split()
        a = a.point(lambda p: round(p * alpha))
        vis = Image.merge("RGBA", (r, g, b, a))
    base.paste(vis, (left, top + crop_top), vis)

def scale_stars(px_w):
    w = max(1, round(px_w))
    h = round(w * stars_src.height / stars_src.width)
    return stars_src.resize((w, h), Image.LANCZOS)

def render_zoomed_stars(scale, blur_r=0.0):
    """Zoom into the negative-space center by cropping a shrinking source
    window and resizing it to the output frame.

    This keeps memory bounded because we never build a gigantic intermediate
    image as the stars expand. It also naturally discards parts of the logo
    that have moved out of frame.
    """
    src_w, src_h = stars_src.size

    # Focus point for the zoom. Start at image center; tweak these if the
    # negative-space triangle is slightly off-center in the source PNG.
    focus_x = src_w / 2.0
    focus_y = src_h / 2.0

    # As scale increases, the visible source window shrinks.
    crop_w = max(1, math.ceil(W / scale))
    crop_h = max(1, math.ceil(H / scale))

    left = int(round(focus_x - crop_w / 2.0))
    top = int(round(focus_y - crop_h / 2.0))
    right = left + crop_w
    bottom = top + crop_h

    # Pad with transparency if the crop extends outside the source image.
    pad_left = max(0, -left)
    pad_top = max(0, -top)
    pad_right = max(0, right - src_w)
    pad_bottom = max(0, bottom - src_h)

    left = max(0, left)
    top = max(0, top)
    right = min(src_w, right)
    bottom = min(src_h, bottom)

    cropped = stars_src.crop((left, top, right, bottom))

    if pad_left or pad_top or pad_right or pad_bottom:
        padded = Image.new("RGBA", (crop_w, crop_h), (0, 0, 0, 0))
        padded.paste(cropped, (pad_left, pad_top), cropped)
        cropped = padded

    img = cropped.resize((W, H), Image.LANCZOS)

    if blur_r > 0.01:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_r))
    return img

def draw_centered_cy(draw, text, cy, fnt, fill):
    bb = draw.textbbox((0, 0), text, font=fnt)
    x  = (W - (bb[2] - bb[0])) // 2 - bb[0]
    y  = cy - (bb[3] - bb[1]) // 2 - bb[1]
    draw.text((x, y), text, font=fnt, fill=fill)

def draw_surrounding(draw, pre_x, post_x, alpha=1.0):
    a = round(alpha * 255)
    draw.text((pre_x,  PRE_Y),  "There is a ", font=_fb, fill=(255, 255, 255, a))
    draw.text((post_x, POST_Y), " in you.",    font=_fb, fill=(255, 255, 255, a))

def draw_spread_dots(draw, n_stable, bounce_t, slot_w=None):
    # Use the natural opening "..." slot unless a custom slot is explicitly requested.
    slot_w = slot_w if slot_w is not None else NATURAL_DOT_SLOT_W
    for k in range(n_stable):
        draw.text((dot_x(k, slot_w), DOT_Y), ".", font=_fw, fill=(255, 255, 255, 255))
    k = n_stable
    if k < 3:
        by = round(damped_spring(bounce_t))
        draw.text((dot_x(k, slot_w), DOT_Y + by), ".", font=_fw, fill=(255, 255, 255, 255))

_s_top = scale_stars(STARS_W_TOP)
INTRO_ROW_CY = H // 2
INTRO_GAP = 44
INTRO_PLUS_TEXT = "+"
_intro_plus_bb = _dm.textbbox((0, 0), INTRO_PLUS_TEXT, font=_fw)
INTRO_PLUS_W = _intro_plus_bb[2] - _intro_plus_bb[0]
INTRO_TOTAL_W = _s_top.width + INTRO_GAP + INTRO_PLUS_W + INTRO_GAP + rytech_scaled.width
INTRO_LEFT_X = W // 2 - INTRO_TOTAL_W // 2
INTRO_STARS_CX = INTRO_LEFT_X + _s_top.width // 2
INTRO_PLUS_CX = INTRO_LEFT_X + _s_top.width + INTRO_GAP + INTRO_PLUS_W // 2
INTRO_RYTECH_CX = INTRO_LEFT_X + _s_top.width + INTRO_GAP + INTRO_PLUS_W + INTRO_GAP + rytech_scaled.width // 2


def base_frame():
    return new_frame()


def intro_logo_frame(row_cy=INTRO_ROW_CY):
    f = new_frame()
    paste_on(f, _s_top, INTRO_STARS_CX, row_cy)
    paste_on(f, rytech_scaled, INTRO_RYTECH_CX, row_cy)

    d = ImageDraw.Draw(f)
    plus_y = row_cy - (_intro_plus_bb[3] - _intro_plus_bb[1]) // 2 - _intro_plus_bb[1]
    plus_x = INTRO_PLUS_CX - INTRO_PLUS_W // 2 - _intro_plus_bb[0]
    d.text((plus_x, plus_y), INTRO_PLUS_TEXT, font=_fw, fill=(255, 255, 255, 255))
    return f


# ── ffmpeg pipe ─────────────────────────────────────────────────────────────────
ffmpeg_cmd = [
    "ffmpeg", "-y",
    "-f", "rawvideo", "-vcodec", "rawvideo",
    "-s", f"{W}x{H}", "-pix_fmt", "rgba", "-r", str(FPS),
    "-i", "pipe:0",
]

if WITH_MUSIC:
    ffmpeg_cmd += [
        "-i", AUDIO_PATH,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        OUTPUT,
    ]
else:
    ffmpeg_cmd += [
        "-map", "0:v:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        OUTPUT,
    ]

proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

def emit(img):  proc.stdin.write(img.tobytes())
def emit_n(img, n):
    data = img.tobytes()
    for _ in range(max(0, n)): proc.stdin.write(data)
def nf(sec): return max(1, round(sec * FPS))


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 0/1 — Intro logo row holds for 3 beats, then slides down off-screen
#               on beat 4. After beat 4, the sentence builds with no logos.
# ══════════════════════════════════════════════════════════════════════════════
INTRO_LOGO_HOLD_FRAMES = nf(3 * BEAT_SEC)
STAR_WIPE_FRAMES = nf(1 * BEAT_SEC)

_logo_hold = intro_logo_frame()
emit_n(_logo_hold, INTRO_LOGO_HOLD_FRAMES)

INTRO_ROW_END_CY = H + max(_s_top.height, rytech_scaled.height) // 2 + 40
for i in range(STAR_WIPE_FRAMES):
    t = eio((i + 1) / STAR_WIPE_FRAMES)
    cy = round(INTRO_ROW_CY + (INTRO_ROW_END_CY - INTRO_ROW_CY) * t)
    f = intro_logo_frame(row_cy=cy)
    emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 1a — "There is a" enters on beat 5
# ══════════════════════════════════════════════════════════════════════════════
THERE_IS_A_IN_FRAMES = nf(1 * BEAT_SEC)
THERE_IS_A_DROP_PX = 26

for i in range(THERE_IS_A_IN_FRAMES):
    t = (i + 1) / THERE_IS_A_IN_FRAMES
    y = round((PRE_Y - THERE_IS_A_DROP_PX) + THERE_IS_A_DROP_PX * eout_back(t, 0.85))
    f = base_frame()
    d = ImageDraw.Draw(f)
    d.text((DOTS_PRE_X, y), "There is a ", font=_fb, fill=(255, 255, 255, 255))
    emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 1b — Dots enter on beats 6, 6.5, and 7
# ══════════════════════════════════════════════════════════════════════════════
DOT_DUR = nf(0.5 * BEAT_SEC)
for dot_idx in range(3):
    for i in range(DOT_DUR):
        f = base_frame()
        d = ImageDraw.Draw(f)
        d.text((DOTS_PRE_X, PRE_Y), "There is a ", font=_fb, fill=(255, 255, 255, 255))
        draw_spread_dots(d, n_stable=dot_idx, bounce_t=i / DOT_DUR)
        emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 1c — " in you." enters on beat 8; artist still lands on beat 9
# ══════════════════════════════════════════════════════════════════════════════
IN_YOU_IN_FRAMES = nf(1 * BEAT_SEC)
ARTIST_BEAT_INDEX = 9
ARTIST_START_FRAMES = round((ARTIST_BEAT_INDEX - 1) * BEAT_SEC * FPS)
INTRO_FRAMES_BEFORE_IN_YOU_HOLD = (
    INTRO_LOGO_HOLD_FRAMES +
    STAR_WIPE_FRAMES +
    THERE_IS_A_IN_FRAMES +
    3 * DOT_DUR +
    IN_YOU_IN_FRAMES
)
IN_YOU_HOLD_FRAMES = max(1, ARTIST_START_FRAMES - INTRO_FRAMES_BEFORE_IN_YOU_HOLD)
IN_YOU_DROP_PX = 26

for i in range(IN_YOU_IN_FRAMES):
    t = (i + 1) / IN_YOU_IN_FRAMES
    y = round((POST_Y - IN_YOU_DROP_PX) + IN_YOU_DROP_PX * eout_back(t, 0.85))
    f = base_frame()
    d = ImageDraw.Draw(f)
    d.text((DOTS_PRE_X, PRE_Y), "There is a ", font=_fb, fill=(255, 255, 255, 255))
    draw_spread_dots(d, 3, 1.0)
    d.text((DOTS_POST_X, y), " in you.", font=_fb, fill=(255, 255, 255, 255))
    emit(f)

_hold_f = base_frame()
_dh = ImageDraw.Draw(_hold_f)
draw_surrounding(_dh, DOTS_PRE_X, DOTS_POST_X)
draw_spread_dots(_dh, 3, 1.0)
emit_n(_hold_f, IN_YOU_HOLD_FRAMES)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 2 — Word cycling with soft reflow
#
#  "There is a " and " in you." shift gently with each word (ease-in-out)
#  so the layout stays readable but feels alive, not mechanical.
#
#  New word: waits until later in the transition, then slides down from above and settles.
#  Old word: slides down and out first so the two words do not overlap as heavily.
#  Surrounding text: interpolates X positions with ease-in-out.
#
#  Transition length scales with period so fast words feel snappy and
#  slow words have a visible settle before the next arrives.
# ══════════════════════════════════════════════════════════════════════════════
cur_pre_x  = DOTS_PRE_X
cur_post_x = DOTS_POST_X
prev_word  = "..."
NEW_WORD_DELAY = 2.0   # disabled; incoming-word slide never starts

# Word-cycle transitions disabled for the center word: each word hard-cuts to the next,
# but the surrounding text reflows with a brief elastic bounce when widths change.
# "passion" is special: on its 3rd beat the background hard-cuts in as the word
# expands to 150%, with the surrounding text pushed away elastically. After the
# 4-beat hold, the word shrinks back to normal, the sentence cuts away, and only
# the background remains while it fades to black over 2 beats.
for wi, word in enumerate(WORDS):
    total = PASSION_HOLD_FRAMES if wi == N_CYCLE else WORD_FRAMES[wi]
    if total <= 0:
        cur_pre_x  = CONFIGS[word][3]
        cur_post_x = CONFIGS[word][4]
        prev_word  = word
        continue

    fnt, wx, wy, new_pre_x, new_post_x, pw = CONFIGS[word]

    # Use a short elastic reflow window for the surrounding text only.
    reflow_sec = total / FPS
    reflow_frames = min(total, max(2, round(min(0.18, reflow_sec * 0.65) * FPS)))

    if word != "passion":
        for i in range(total):
            f = base_frame()
            d = ImageDraw.Draw(f)

            if i < reflow_frames:
                t = (i + 1) / reflow_frames
                delayed_t = max(0.0, min(1.0, (t - 0.28) / 0.72))
                rt = eout_back(delayed_t, 1.18)
                rpx = round(cur_pre_x + (new_pre_x - cur_pre_x) * rt)
                rqx = round(cur_post_x + (new_post_x - cur_post_x) * rt)
            else:
                rpx = new_pre_x
                rqx = new_post_x

            draw_surrounding(d, rpx, rqx)
            d.text((wx, wy), word, font=fnt, fill=(255, 255, 255, 255))
            emit(f)
    else:
        passion_expand_start = nf(2 * BEAT_SEC)  # beat 3 starts after 2 beats of the hold
        passion_expand_frames = max(2, nf(1 * BEAT_SEC))
        passion_hold_large_start = min(total, passion_expand_start + passion_expand_frames)

        passion_big_size = max(fnt.size + 1, round(fnt.size * 1.5))
        passion_big_font = scaled_word_font(passion_big_size)
        big_bb = _dm.textbbox((0, 0), word, font=passion_big_font)
        big_pw = big_bb[2] - big_bb[0]
        big_wx = W // 2 - big_pw // 2 - big_bb[0]
        big_ascent, _ = passion_big_font.getmetrics()
        big_wy = TEXT_BASELINE_Y - big_ascent
        big_pre_x = W // 2 - big_pw // 2 - _bp[2]
        big_post_x = W // 2 + big_pw // 2 - _bq[0]

        for i in range(total):
            bg_visible = i >= passion_expand_start
            f = transformed_momentum_bg(scale=1.0, visibility=1.0) if bg_visible else base_frame()
            d = ImageDraw.Draw(f)

            if i < reflow_frames:
                t = (i + 1) / reflow_frames
                delayed_t = max(0.0, min(1.0, (t - 0.28) / 0.72))
                rt = eout_back(delayed_t, 1.18)
                rpx = round(cur_pre_x + (new_pre_x - cur_pre_x) * rt)
                rqx = round(cur_post_x + (new_post_x - cur_post_x) * rt)
            elif i < passion_expand_start:
                rpx = new_pre_x
                rqx = new_post_x
            elif i < passion_hold_large_start:
                t = (i - passion_expand_start + 1) / passion_expand_frames
                rt = eout_back(t, 1.10)
                rpx = round(new_pre_x + (big_pre_x - new_pre_x) * rt)
                rqx = round(new_post_x + (big_post_x - new_post_x) * rt)
            else:
                rpx = big_pre_x
                rqx = big_post_x

            draw_surrounding(d, rpx, rqx)

            if i < passion_expand_start:
                d.text((wx, wy), word, font=fnt, fill=(255, 255, 255, 255))
            elif i < passion_hold_large_start:
                t = (i - passion_expand_start + 1) / passion_expand_frames
                scale = 1.0 + 0.5 * eout_back(t, 1.05)
                temp_font = scaled_word_font(max(12, round(fnt.size * scale)))
                temp_bb = _dm.textbbox((0, 0), word, font=temp_font)
                temp_pw = temp_bb[2] - temp_bb[0]
                temp_wx = W // 2 - temp_pw // 2 - temp_bb[0]
                temp_ascent, _ = temp_font.getmetrics()
                temp_wy = TEXT_BASELINE_Y - temp_ascent
                d.text((temp_wx, temp_wy), word, font=temp_font, fill=(255, 255, 255, 255))
            else:
                d.text((big_wx, big_wy), word, font=passion_big_font, fill=(255, 255, 255, 255))
            emit(f)

    cur_pre_x  = new_pre_x
    cur_post_x = new_post_x
    prev_word  = word

# After the 4-beat passion hold, shrink the enlarged word back to normal while the
# surrounding text settles inward. The momentum background also contracts slightly
# during this shrink. Once the shrink finishes, cut both sentence and background to
# black immediately, then begin the next section from black.
_exit_word = WORDS[-1]
_exit_fnt, _exit_wx, _exit_wy, _exit_pre_x, _exit_post_x, _exit_pw = CONFIGS[_exit_word]
_exit_big_font = scaled_word_font(max(_exit_fnt.size + 1, round(_exit_fnt.size * 1.5)))
_exit_big_bb = _dm.textbbox((0, 0), _exit_word, font=_exit_big_font)
_exit_big_pw = _exit_big_bb[2] - _exit_big_bb[0]
_exit_big_wx = W // 2 - _exit_big_pw // 2 - _exit_big_bb[0]
_exit_big_ascent, _ = _exit_big_font.getmetrics()
_exit_big_wy = TEXT_BASELINE_Y - _exit_big_ascent
_exit_big_pre_x = W // 2 - _exit_big_pw // 2 - _bp[2]
_exit_big_post_x = W // 2 + _exit_big_pw // 2 - _bq[0]

PASSION_SHRINK_FRAMES = 7
PASSION_BG_SHRINK_SCALE = 1.0 / MOMENTUM_BG_BASE_SCALE

# Render the enlarged final word once, then scale that raster down over exactly
# 7 frames. Use strictly linear interpolation so the motion is spread across all
# 7 frames instead of visually finishing early.
_exit_big_pad = 8
_exit_big_word_img = Image.new(
    "RGBA",
    (_exit_big_bb[2] - _exit_big_bb[0] + 2 * _exit_big_pad,
     _exit_big_bb[3] - _exit_big_bb[1] + 2 * _exit_big_pad),
    (0, 0, 0, 0),
)
_exit_big_word_draw = ImageDraw.Draw(_exit_big_word_img)
_exit_big_word_draw.text(
    (_exit_big_pad - _exit_big_bb[0], _exit_big_pad - _exit_big_bb[1]),
    _exit_word,
    font=_exit_big_font,
    fill=(255, 255, 255, 255),
)

# Final raster size should match the original-sized word image, not just the
# font-size ratio. That keeps the last shrink frame aligned with the true
# original visual size.
_exit_final_word_img = Image.new(
    "RGBA",
    (_exit_pw, _exit_fnt.size + 2 * _exit_big_pad),
    (0, 0, 0, 0),
)
_exit_final_word_draw = ImageDraw.Draw(_exit_final_word_img)
_exit_final_word_draw.text(
    (-_dm.textbbox((0, 0), _exit_word, font=_exit_fnt)[0], _exit_big_pad),
    _exit_word,
    font=_exit_fnt,
    fill=(255, 255, 255, 255),
)
_exit_final_w = _exit_pw
_exit_final_h = _dm.textbbox((0, 0), _exit_word, font=_exit_fnt)[3] - _dm.textbbox((0, 0), _exit_word, font=_exit_fnt)[1] + 2 * _exit_big_pad

# Build exact integer size steps for all 7 emitted frames. Each frame gets a new
# size, and the 7th frame lands exactly on the original size.
_exit_widths = []
_exit_heights = []
for step in range(1, PASSION_SHRINK_FRAMES + 1):
    num = PASSION_SHRINK_FRAMES - step
    den = PASSION_SHRINK_FRAMES
    w = (_exit_big_word_img.width * num + _exit_final_w * step) / den
    h = (_exit_big_word_img.height * num + _exit_final_h * step) / den
    _exit_widths.append(max(1, round(w)))
    _exit_heights.append(max(1, round(h)))
for j in range(1, PASSION_SHRINK_FRAMES):
    if _exit_widths[j] >= _exit_widths[j - 1]:
        _exit_widths[j] = max(1, _exit_widths[j - 1] - 1)
    if _exit_heights[j] >= _exit_heights[j - 1]:
        _exit_heights[j] = max(1, _exit_heights[j - 1] - 1)
_exit_widths[-1] = _exit_final_w
_exit_heights[-1] = _exit_final_h

for i in range(PASSION_SHRINK_FRAMES):
    t = (i + 1) / PASSION_SHRINK_FRAMES

    # Linear position and background shrink over the same 7-frame arc.
    rpx = round(_exit_big_pre_x + (_exit_pre_x - _exit_big_pre_x) * t)
    rqx = round(_exit_big_post_x + (_exit_post_x - _exit_big_post_x) * t)

    target_w = _exit_widths[i]
    target_h = _exit_heights[i]
    temp_word = _exit_big_word_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    temp_wx = W // 2 - temp_word.width // 2
    temp_wy = TEXT_BASELINE_Y - round((_exit_big_ascent + _exit_big_pad) * (target_h / _exit_big_word_img.height))

    bg_scale = 1.0 + (PASSION_BG_SHRINK_SCALE - 1.0) * t
    f = transformed_momentum_bg(scale=bg_scale, visibility=1.0)
    d = ImageDraw.Draw(f)
    d.text((rpx, PRE_Y),  "There is a ", font=_fb, fill=(255, 255, 255, 255))
    f.alpha_composite(temp_word, (temp_wx, temp_wy))
    d.text((rqx, POST_Y), " in you.", font=_fb, fill=(255, 255, 255, 255))
    emit(f)

# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 4 — Alchemy card, word-by-word with subtle motion
# ══════════════════════════════════════════════════════════════════════════════
FS_PUNCH = 84
_fpu = ImageFont.truetype(FONT_BOLD, FS_PUNCH)
FS_SHOWCASE = 74
FS_SHOWCASE_BIG = 74
_fsh = ImageFont.truetype(FONT_BOLD, FS_SHOWCASE)
_fsh_big = ImageFont.truetype(FONT_BOLD, FS_SHOWCASE_BIG)
FS_DATE = 92
_fda = ImageFont.truetype(FONT_BOLD, FS_DATE)
FS_BIO = 72
_fbio = ImageFont.truetype(FONT_BOLD, FS_BIO)


def text_dims(text, fnt):
    bb = _dm.textbbox((0, 0), text, font=fnt)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def draw_text_center(draw, text, cy, fnt, fill, x_offset=0):
    bb = draw.textbbox((0, 0), text, font=fnt)
    x = (W - (bb[2] - bb[0])) // 2 - bb[0] + x_offset
    y = cy - (bb[3] - bb[1]) // 2 - bb[1]
    draw.text((x, y), text, font=fnt, fill=fill)


def word_line_layout(tokens, fonts, gap=28):
    widths = []
    heights = []
    bbs = []
    for tok, fnt in zip(tokens, fonts):
        bb = _dm.textbbox((0, 0), tok, font=fnt)
        widths.append(bb[2] - bb[0])
        heights.append(bb[3] - bb[1])
        bbs.append(bb)
    total_w = sum(widths) + gap * (len(tokens) - 1 if len(tokens) > 1 else 0)
    x = (W - total_w) // 2
    items = []
    for tok, fnt, w, h, bb in zip(tokens, fonts, widths, heights, bbs):
        items.append({"text": tok, "font": fnt, "x": x - bb[0], "w": w, "h": h, "bb": bb})
        x += w + gap
    return items, max(heights) if heights else 0


def subtle_word_build(tokens, fonts, y_center, hold_sec=1.0, in_sec=0.22, gap=24, color=None, slide_px=28):
    color = color or LOGO_COLOR
    items, line_h = word_line_layout(tokens, fonts, gap=gap)
    top_y = y_center - line_h // 2
    settled = []
    for item in items:
        start_x = item["x"] - slide_px
        for i in range(nf(in_sec)):
            t = eio((i + 1) / nf(in_sec))
            cur_x = round(start_x + (item["x"] - start_x) * t)
            alpha = round(255 * eout((i + 1) / nf(in_sec)))
            f = new_frame()
            d = ImageDraw.Draw(f)
            for prev in settled:
                py = top_y - prev["bb"][1]
                d.text((prev["x"], py), prev["text"], font=prev["font"], fill=(*color, 255))
            cy = top_y - item["bb"][1]
            d.text((cur_x, cy), item["text"], font=item["font"], fill=(*color, alpha))
            emit(f)
        settled.append(item)

    hold = new_frame()
    dh = ImageDraw.Draw(hold)
    for item in items:
        y = top_y - item["bb"][1]
        dh.text((item["x"], y), item["text"], font=item["font"], fill=(*color, 255))
    emit_n(hold, nf(hold_sec))
    return items, top_y


def subtle_word_exit(items, top_y, out_sec=0.24, color=None, slide_px=40):
    color = color or (255, 255, 255)
    for i in range(nf(out_sec)):
        t = eio((i + 1) / nf(out_sec))
        dx = round(slide_px * t)
        alpha = round(255 * (1.0 - t))
        f = new_frame()
        d = ImageDraw.Draw(f)
        for item in items:
            y = top_y - item["bb"][1]
            d.text((item["x"] + dx, y), item["text"], font=item["font"], fill=(*color, alpha))
        emit(f)


def vertical_phrase_build(text, font, y_center, hold_sec=0.34, in_sec=0.28, out_sec=0.24, color=None, slide_px=34,
                         bg_visibility_start=None, bg_visibility_end=None):
    color = color or LOGO_COLOR
    bb = _dm.textbbox((0, 0), text, font=font)
    x = W // 2 - (bb[2] - bb[0]) // 2 - bb[0]
    y = y_center - (bb[3] - bb[1]) // 2 - bb[1]
    start_y = y - slide_px
    in_frames = nf(in_sec)
    hold_frames = nf(hold_sec)
    out_frames = nf(out_sec)
    total_frames = max(1, in_frames + hold_frames + out_frames)
    frame_idx = 0

    def phrase_frame():
        nonlocal frame_idx
        if bg_visibility_start is None or bg_visibility_end is None:
            return new_frame()
        p = min(1.0, frame_idx / total_frames)
        vis = bg_visibility_start + (bg_visibility_end - bg_visibility_start) * eio(p)
        frame_idx += 1
        return darkened_momentum_bg(vis)

    for i in range(in_frames):
        t = eio((i + 1) / max(1, in_frames))
        cur_y = round(start_y + (y - start_y) * t)
        alpha = round(255 * eout((i + 1) / max(1, in_frames)))
        f = phrase_frame()
        d = ImageDraw.Draw(f)
        d.text((x, cur_y), text, font=font, fill=(*color, alpha))
        emit(f)
    hold = phrase_frame()
    dh = ImageDraw.Draw(hold)
    dh.text((x, y), text, font=font, fill=(*color, 255))
    emit_n(hold, hold_frames)
    frame_idx += max(0, hold_frames - 1)
    for i in range(out_frames):
        t = eio((i + 1) / max(1, out_frames))
        cur_y = round(y + slide_px * t)
        alpha = round(255 * (1.0 - t))
        f = phrase_frame()
        d = ImageDraw.Draw(f)
        d.text((x, cur_y), text, font=font, fill=(*color, alpha))
        emit(f)


def pop_word_build(tokens, fonts, y_center, hold_sec=0.90, in_sec=0.20, out_sec=0.22, gap=24, color=None,
                   base_scale=0.94, overshoot=1.03, slide_px=18, exit_slide_px=30):
    color = color or (255, 255, 255)
    items, line_h = word_line_layout(tokens, fonts, gap=gap)
    top_y = y_center - line_h // 2
    settled = []

    for item in items:
        base_bb = item["bb"]
        base_w = base_bb[2] - base_bb[0]
        base_h = base_bb[3] - base_bb[1]
        start_y = top_y - base_bb[1] - slide_px
        for i in range(nf(in_sec)):
            t = (i + 1) / nf(in_sec)
            scale = base_scale + (overshoot - base_scale) * eout_back(t, 0.72)
            if t > 0.80:
                settle_t = (t - 0.80) / 0.20
                scale = scale + (1.0 - scale) * eio(settle_t)
            temp_font = scaled_word_font(max(12, round(item["font"].size * scale)))
            temp_bb = _dm.textbbox((0, 0), item["text"], font=temp_font)
            temp_w = temp_bb[2] - temp_bb[0]
            temp_h = temp_bb[3] - temp_bb[1]
            cx = item["x"] + base_w / 2.0
            cy = top_y - base_bb[1] + base_h / 2.0
            settled_y = cy - temp_h / 2.0 - temp_bb[1]
            draw_x = round(cx - temp_w / 2.0 - temp_bb[0])
            draw_y = round(start_y + (settled_y - start_y) * eio(t))
            alpha = round(255 * (0.65 + 0.35 * eout(t)))
            f = new_frame()
            d = ImageDraw.Draw(f)
            for prev in settled:
                py = top_y - prev["bb"][1]
                d.text((prev["x"], py), prev["text"], font=prev["font"], fill=(*color, 255))
            d.text((draw_x, draw_y), item["text"], font=temp_font, fill=(*color, alpha))
            emit(f)
        settled.append(item)

    hold = new_frame()
    dh = ImageDraw.Draw(hold)
    for item in items:
        y = top_y - item["bb"][1]
        dh.text((item["x"], y), item["text"], font=item["font"], fill=(*color, 255))
    emit_n(hold, nf(hold_sec))

    for i in range(nf(out_sec)):
        t = (i + 1) / nf(out_sec)
        dy = round(exit_slide_px * eio(t))
        alpha = round(255 * (1.0 - 0.10 * t))
        f = new_frame()
        d = ImageDraw.Draw(f)
        for item in items:
            y = top_y - item["bb"][1] + dy
            d.text((item["x"], y), item["text"], font=item["font"], fill=(*color, alpha))
        emit(f)


def composite_logo_line_layout(logo_img, tokens, fonts, gap=24, line_gap=18):
    logo_w, logo_h = logo_img.size
    items, line_h = word_line_layout(tokens, fonts, gap=gap)

    if items:
        line_first_x = items[0]["x"]
        line_last = items[-1]
        line_w = (line_last["x"] + line_last["w"]) - line_first_x
    else:
        line_w = 1

    # Scale the fonts so the line width matches the logo width as closely as practical.
    target_scale = min(1.0, logo_w / max(1, line_w))
    if abs(1.0 - target_scale) > 0.01:
        scaled_fonts = [scaled_word_font(max(12, round(f.size * target_scale))) for f in fonts]
        scaled_gap = max(12, round(gap * target_scale))
        items, line_h = word_line_layout(tokens, scaled_fonts, gap=scaled_gap)
        fonts = scaled_fonts
        gap = scaled_gap
        line_first_x = items[0]["x"]
        line_last = items[-1]
        line_w = (line_last["x"] + line_last["w"]) - line_first_x

    total_h = logo_h + line_gap + line_h
    logo_cy = H // 2 - total_h // 2 + logo_h // 2
    line_top_y = logo_cy + logo_h // 2 + line_gap
    return items, fonts, logo_cy, line_top_y, line_h, line_w


def draw_word_items(draw, items, top_y, color=(255, 255, 255), alpha=255, x_shift=0, y_shift=0):
    for item in items:
        y = top_y - item["bb"][1] + y_shift
        draw.text((item["x"] + x_shift, y), item["text"], font=item["font"], fill=(*color, alpha))

def baseline_top_y_for_items(items):
    baseline = max((-item["bb"][1]) for item in items)
    return baseline


# First line: lower-case phrase arrives as a single centered unit, down in and down out
vertical_phrase_build("find yours at", _fpu, H // 2, hold_sec=0.62, in_sec=0.24, out_sec=0.22, color=LOGO_COLOR, slide_px=30)

# Alchemy enters by itself, then exits downward before the showcase line
for i in range(nf(0.26)):
    t = eio((i + 1) / nf(0.26))
    dy = round(-24 * (1.0 - t))
    a = round(255 * eout((i + 1) / nf(0.26)))
    f = new_frame()
    paste_on(f, alchemy_scaled, W // 2, H // 2 + dy, alpha=a / 255.0)
    emit(f)

_alchemy_hold = new_frame()
paste_on(_alchemy_hold, alchemy_scaled, W // 2, H // 2)
emit_n(_alchemy_hold, nf(1.425))

for i in range(nf(0.22)):
    t = eio((i + 1) / nf(0.22))
    dy = round((H + alchemy_scaled.height) * 0.5 * t)
    a = round(255 * (1.0 - 0.15 * t))
    f = new_frame()
    paste_on(f, alchemy_scaled, W // 2, H // 2 + dy, alpha=a / 255.0)
    emit(f)

emit_n(new_frame(), nf(0.05))

# Showcase line alone: slides in from top, one word at a time, truly baseline-aligned
show_tokens = ["Western's", "greatest", "project", "showcase"]
show_fonts = [_fsh, _fsh, _fsh, _fsh]
show_items, _, _, _, _, _ = composite_logo_line_layout(alchemy_scaled, show_tokens, show_fonts, gap=22, line_gap=18)

# Diagnose/fix:
# The previous version mixed a shared baseline idea with per-word bbox-top drawing,
# which makes different glyph shapes sit on slightly different visual rows.
# Here we use one shared ascent baseline for every word in the line and center
# the full text line vertically.
_show_ascent, _show_descent = _fsh.getmetrics()
_show_line_h = _show_ascent + _show_descent
show_baseline_y = H // 2 + (_show_line_h // 2 - _show_descent)
show_draw_y = show_baseline_y - _show_ascent

settled = []
for item in show_items:
    final_y = show_draw_y
    start_y = final_y - 18
    for i in range(nf(0.18)):
        t = (i + 1) / nf(0.18)
        cur_y = round(start_y + (final_y - start_y) * eio(t))
        if t > 0.80:
            settle = (t - 0.80) / 0.20
            cur_y += round(1.0 * math.exp(-8.0 * settle) * math.sin(settle * 7.0))
        alpha = round(255 * eout(t))
        f = new_frame()
        d = ImageDraw.Draw(f)
        for prev in settled:
            d.text((prev["x"], show_draw_y), prev["text"], font=prev["font"], fill=(255, 255, 255, 255))
        d.text((item["x"], cur_y), item["text"], font=item["font"], fill=(255, 255, 255, alpha))
        emit(f)
    settled.append(item)

_show_hold = new_frame()
_sd = ImageDraw.Draw(_show_hold)
for item in show_items:
    _sd.text((item["x"], show_draw_y), item["text"], font=item["font"], fill=(255, 255, 255, 255))
emit_n(_show_hold, nf(0.87))

# march 24 slides in as the showcase line slides out
DATE_TEXT = "march 24"
date_w, date_h, date_bb = text_dims(DATE_TEXT, _fda)
date_start_x = -date_w - 80 - date_bb[0]
date_end_x = W // 2 - date_w // 2 - date_bb[0]
date_y = H // 2 - date_h // 2 - date_bb[1]

SHOW_OUT_N = nf(0.24)
_overlap_dx = max(0, date_end_x - date_start_x)
for i in range(SHOW_OUT_N):
    t = eio((i + 1) / SHOW_OUT_N)
    line_shift_x = round(_overlap_dx * t)
    line_alpha = round(255 * (1.0 - 0.95 * t))
    date_x = round(date_start_x + _overlap_dx * t)
    f = new_frame()
    d = ImageDraw.Draw(f)
    for item in show_items:
        d.text((item["x"] + line_shift_x, show_draw_y), item["text"], font=item["font"], fill=(255, 255, 255, line_alpha))
    d.text((date_x, date_y), DATE_TEXT, font=_fda, fill=(*LOGO_COLOR, 255))
    emit(f)

DATE_CENTER_X = W // 2
DATE_END_X = W + date_w + 140
MOM_START_X = -momentum_scaled.width // 2 - 60
MOM_CENTER_X = W // 2
MOM_END_X = W + momentum_scaled.width // 2 + 60

# Show date briefly
_date_hold = new_frame()
_dd = ImageDraw.Draw(_date_hold)
draw_text_center(_dd, DATE_TEXT, H // 2, _fda, (*LOGO_COLOR, 255))
emit_n(_date_hold, nf(1.5))

MOVE_N = nf(0.30)
for i in range(MOVE_N):
    t = eio((i + 1) / MOVE_N)
    date_x = round(DATE_CENTER_X + (DATE_END_X - DATE_CENTER_X) * t)
    mom_x = round(MOM_START_X + (MOM_CENTER_X - MOM_START_X) * t)
    f = new_frame()
    d = ImageDraw.Draw(f)
    date_alpha = round(255 * (1.0 - min(1.0, t * 1.15)))
    d.text((date_x - date_w // 2 - date_bb[0], date_y), DATE_TEXT, font=_fda, fill=(*LOGO_COLOR, date_alpha))
    paste_on(f, momentum_scaled, mom_x, H // 2)
    emit(f)

_hold_mom = new_frame()
paste_on(_hold_mom, momentum_scaled, MOM_CENTER_X, H // 2)
emit_n(_hold_mom, nf(0.667))

# Hard cut to link in bio
_link = new_frame()
_dl = ImageDraw.Draw(_link)
draw_text_center(_dl, "link in bio", H // 2, _fbio, (255, 255, 255, 255))
emit_n(_link, nf(0.9))

# ── Finish ──────────────────────────────────────────────────────────────────────
proc.stdin.close()
proc.wait()
print(f"Done → {OUTPUT}")
