#!/usr/bin/env python3
"""
src/make-momentum-reel.py
Generates the Momentum -> Alchemy promotional reel.
"""

import math, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ── Config ─────────────────────────────────────────────────────────────────────
W, H = 1920, 1080
FPS  = 30

FONT_BOLD = "assets/Montserrat-Bold.ttf"
FONT_REG  = "assets/Montserrat-Regular.ttf"
FONT_SEMI = "assets/Montserrat-SemiBold.ttf"

STARS_PATH   = "workspace/momentum-stars.png"
ALCHEMY_PATH = "workspace/Alchemy-logo.png"
OUTPUT       = "workspace/momentum-reel.mp4"

WORDS = [
    "artist", "engineer", "filmmaker", "writer", "creator", "scientist",
    "entrepreneur", "musician", "founder", "designer", "researcher",
    "hacker", "philosopher",
    "influencer", "maker", "passion",
]
N_CYCLE      = len(WORDS) - 1
PASSION_HOLD = 1.5
PERIODS      = [max(0.1, 0.4 - 0.3 * min(i, 9) / 9) for i in range(N_CYCLE)]


# ── Assets ─────────────────────────────────────────────────────────────────────
stars_src   = Image.open(STARS_PATH).convert("RGBA")
alchemy_src = Image.open(ALCHEMY_PATH).convert("RGBA")

_ah = H // 2
_aw = round(_ah * alchemy_src.width / alchemy_src.height)
alchemy_scaled = alchemy_src.resize((_aw, _ah), Image.LANCZOS)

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
SLIDE_PX     = 42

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

# Dot slot: spread across the longest (widest) word's pixel width
_long_pw    = max(cfg[5] for cfg in CONFIGS.values())
DOTS_PRE_X  = W // 2 - _long_pw // 2 - _bp[2]
DOTS_POST_X = W // 2 + _long_pw // 2 - _bq[0]

_bd    = _dm.textbbox((0, 0), ".", font=_fw)
DOT_W  = _bd[2] - _bd[0]
DOT_Y  = TEXT_BASELINE_Y - _word_ascent

def dot_x(k, slot_w=None):
    sw = slot_w if slot_w is not None else _long_pw
    cx = W // 2 - sw // 2 + (2 * k + 1) * sw // 6
    return cx - DOT_W // 2 - _bd[0]


# ── Frame utilities ─────────────────────────────────────────────────────────────
def new_frame():
    return Image.new("RGBA", (W, H), (0, 0, 0, 255))

def paste_on(base, img, cx, cy, alpha=1.0):
    if alpha < 1.0:
        r, g, b, a = img.split()
        a = a.point(lambda p: round(p * alpha))
        img = Image.merge("RGBA", (r, g, b, a))
    base.paste(img, (cx - img.width // 2, cy - img.height // 2), img)

def scale_stars(px_w):
    w = max(1, round(px_w))
    h = round(w * stars_src.height / stars_src.width)
    return stars_src.resize((w, h), Image.LANCZOS)

def render_zoomed_stars(scale, blur_r=0.0):
    """Render the centered star zoom directly into a frame-sized image.
    This avoids allocating gigantic intermediate images at very high zoom.
    """
    src_w, src_h = stars_src.size
    src_cx = (src_w - 1) / 2.0
    src_cy = (src_h - 1) / 2.0

    a = 1.0 / scale
    c = src_cx - (W / 2.0) * a
    f = src_cy - (H / 2.0) * a

    img = stars_src.transform(
        (W, H),
        Image.AFFINE,
        (a, 0.0, c, 0.0, a, f),
        resample=Image.LANCZOS,
        fillcolor=(0, 0, 0, 0),
    )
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
    for k in range(n_stable):
        draw.text((dot_x(k, slot_w), DOT_Y), ".", font=_fw, fill=(255, 255, 255, 255))
    k = n_stable
    if k < 3:
        by = round(damped_spring(bounce_t))
        draw.text((dot_x(k, slot_w), DOT_Y + by), ".", font=_fw, fill=(255, 255, 255, 255))

_s_top = scale_stars(STARS_W_TOP)

def base_frame(stars_cy=None):
    f = new_frame()
    paste_on(f, _s_top, W // 2, stars_cy or STARS_CY_TOP)
    return f


# ── ffmpeg pipe ─────────────────────────────────────────────────────────────────
proc = subprocess.Popen([
    "ffmpeg", "-y",
    "-f", "rawvideo", "-vcodec", "rawvideo",
    "-s", f"{W}x{H}", "-pix_fmt", "rgba", "-r", str(FPS),
    "-i", "pipe:0",
    "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
    OUTPUT,
], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

def emit(img):  proc.stdin.write(img.tobytes())
def emit_n(img, n):
    data = img.tobytes()
    for _ in range(max(0, n)): proc.stdin.write(data)
def nf(sec): return max(1, round(sec * FPS))


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 0 — Stars fade in
# ══════════════════════════════════════════════════════════════════════════════
for i in range(nf(0.3)):
    f = new_frame()
    paste_on(f, _s_top, W // 2, STARS_CY_TOP, alpha=eout(i / nf(0.3)))
    emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 1a — "There is a" fades in (positioned at dots slot)
# ══════════════════════════════════════════════════════════════════════════════
for i in range(nf(0.3)):
    a = eout(i / nf(0.3))
    f = base_frame()
    d = ImageDraw.Draw(f)
    d.text((DOTS_PRE_X, PRE_Y), "There is a ", font=_fb,
           fill=(255, 255, 255, round(a * 255)))
    emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 1b — Three dots bounce in one by one, spread across longest-word slot
# ══════════════════════════════════════════════════════════════════════════════
DOT_DUR = nf(0.4)
for dot_idx in range(3):
    for i in range(DOT_DUR):
        f = base_frame()
        d = ImageDraw.Draw(f)
        d.text((DOTS_PRE_X, PRE_Y), "There is a ", font=_fb, fill=(255, 255, 255, 255))
        draw_spread_dots(d, n_stable=dot_idx, bounce_t=i / DOT_DUR)
        emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 1c — " in you." fades in, hold
# ══════════════════════════════════════════════════════════════════════════════
for i in range(nf(0.3)):
    a = eout(i / nf(0.3))
    f = base_frame()
    d = ImageDraw.Draw(f)
    d.text((DOTS_PRE_X,  PRE_Y),  "There is a ", font=_fb, fill=(255, 255, 255, 255))
    draw_spread_dots(d, 3, 1.0)
    d.text((DOTS_POST_X, POST_Y), " in you.",    font=_fb,
           fill=(255, 255, 255, round(a * 255)))
    emit(f)

_hold_f = base_frame()
_dh = ImageDraw.Draw(_hold_f)
draw_surrounding(_dh, DOTS_PRE_X, DOTS_POST_X)
draw_spread_dots(_dh, 3, 1.0)
emit_n(_hold_f, nf(0.2))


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

MIN_HOLD_FRAMES = 5
MIN_TRANS_FRAMES = 5
MAX_TRANS_FRAMES = 9
MIN_TOTAL_FRAMES = MIN_HOLD_FRAMES + MIN_TRANS_FRAMES
NEW_WORD_DELAY = 0.42   # wait until 42% of the slide has elapsed before drawing incoming word

for wi, word in enumerate(WORDS):
    period = PERIODS[wi] if wi < N_CYCLE else PASSION_HOLD
    total  = max(nf(period), MIN_TOTAL_FRAMES)

    # Keep enough frames for the slide to complete and for the landed word
    # to remain legible before the next transition begins.
    trans = min(MAX_TRANS_FRAMES, round(total * 0.38))
    trans = max(MIN_TRANS_FRAMES, trans)
    trans = min(trans, total - MIN_HOLD_FRAMES)

    fnt, wx, wy, new_pre_x, new_post_x, pw = CONFIGS[word]

    # Pre-bake hold frame for this word
    _wf = base_frame()
    _wd = ImageDraw.Draw(_wf)
    draw_surrounding(_wd, new_pre_x, new_post_x)
    _wd.text((wx, wy), word, font=fnt, fill=(255, 255, 255, 255))

    for i in range(total):
        if i < trans:
            tp = (i + 1) / trans   # 0 → 1 over transition window; reaches rest exactly

            # ── Surrounding text: ease-in-out reflow ──────────────────────
            rt   = eio(tp)
            rpx  = round(cur_pre_x  + (new_pre_x  - cur_pre_x)  * rt)
            rqx  = round(cur_post_x + (new_post_x - cur_post_x) * rt)

            f = base_frame()
            d = ImageDraw.Draw(f)
            draw_surrounding(d, rpx, rqx)

            # ── Old word / dots: clear downward exit, front-loaded to reduce overlap ──
            old_dy = round(SLIDE_PX * (eout(tp) ** 0.8))
            if prev_word == "...":
                for k in range(3):
                    d.text((dot_x(k), DOT_Y + old_dy), ".", font=_fw,
                           fill=(255, 255, 255, 255))
            else:
                pf, pwx, pwy, *_ = CONFIGS[prev_word]
                d.text((pwx, pwy + old_dy), prev_word, font=pf,
                       fill=(255, 255, 255, 255))

            # ── New word: wait, then slide in from above and land on the shared baseline ──
            if tp >= NEW_WORD_DELAY:
                enter_t = (tp - NEW_WORD_DELAY) / (1.0 - NEW_WORD_DELAY)
                new_dy = round(-SLIDE_PX * (1.0 - eout_back(enter_t)))
                d.text((wx, wy + new_dy), word, font=fnt, fill=(255, 255, 255, 255))

        else:
            f = _wf   # hold at rest

        emit(f)

    cur_pre_x  = new_pre_x
    cur_post_x = new_post_x
    prev_word  = word


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 3 — Text fades out
# ══════════════════════════════════════════════════════════════════════════════
_pfnt, _pwx, _pwy, _ppx, _pqx, _ = CONFIGS["passion"]
for i in range(nf(0.5)):
    a = 1.0 - eout(i / nf(0.5))
    f = base_frame()
    d = ImageDraw.Draw(f)
    draw_surrounding(d, _ppx, _pqx, alpha=a)
    d.text((_pwx, _pwy), "passion", font=_pfnt,
           fill=(255, 255, 255, round(a * 255)))
    emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 4 — Stars move top → center
# ══════════════════════════════════════════════════════════════════════════════
STARS_CY_MID = H // 2
for i in range(nf(0.6)):
    t  = eio(i / nf(0.6))
    cy = round(STARS_CY_TOP + (STARS_CY_MID - STARS_CY_TOP) * t)
    f  = new_frame()
    paste_on(f, _s_top, W // 2, cy)
    emit(f)


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 5 — Stars zoom harder, faster, and progressively blur
# ══════════════════════════════════════════════════════════════════════════════
ZOOM_N = nf(0.75)
MAX_SCALE = 90.0   # 100% more zoom so the inner negative space overtakes the frame much harder
MAX_BLUR  = 28.0
BLUR_START_SCALE = 3.0

for i in range(ZOOM_N):
    tp = (i + 1) / ZOOM_N
    zt = eout(tp)
    scale = 1.0 + (MAX_SCALE - 1.0) * (zt ** 1.18)

    blur_r = 0.0
    if scale > BLUR_START_SCALE:
        blur_t = (scale - BLUR_START_SCALE) / (MAX_SCALE - BLUR_START_SCALE)
        blur_r = MAX_BLUR * (blur_t ** 1.35)

    f = new_frame()
    stars_zoom = render_zoomed_stars(scale, blur_r)
    paste_on(f, stars_zoom, W // 2, STARS_CY_MID)
    emit(f)

emit_n(new_frame(), nf(0.10))


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 6 — Alchemy card: "Find yours at" + logo
# ══════════════════════════════════════════════════════════════════════════════
_bb_fy = _dm.textbbox((0, 0), "Find yours at", font=_fco)
FIND_H = _bb_fy[3] - _bb_fy[1]
LOGO_H = alchemy_scaled.height

AGAP = 70
TOTAL_H = FIND_H + AGAP + LOGO_H
ATOP = H // 2 - TOTAL_H // 2

ACY_FIND = ATOP + FIND_H // 2
ACY_LOGO = ATOP + FIND_H + AGAP + LOGO_H // 2


def alchemy_frame(alpha):
    f = new_frame()
    d = ImageDraw.Draw(f)
    lc = (*LOGO_COLOR, round(alpha * 255))
    draw_centered_cy(d, "Find yours at", ACY_FIND, _fco, lc)
    paste_on(f, alchemy_scaled, W // 2, ACY_LOGO, alpha=alpha)
    return f


for i in range(nf(0.45)):
    emit(alchemy_frame(eout(i / nf(0.45))))
emit_n(alchemy_frame(1.0), nf(2.0))
for i in range(nf(0.35)):
    emit(alchemy_frame(1.0 - eout(i / nf(0.35))))


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 7 — Date card slides in
# ══════════════════════════════════════════════════════════════════════════════
DATE_TEXT = "March 24"
DATE_SLIDE_PX = 140


def date_frame(y_offset=0):
    f = new_frame()
    d = ImageDraw.Draw(f)
    bb = d.textbbox((0, 0), DATE_TEXT, font=_fco)
    x = (W - (bb[2] - bb[0])) // 2 - bb[0]
    y = H // 2 - (bb[3] - bb[1]) // 2 - bb[1] + y_offset
    d.text((x, y), DATE_TEXT, font=_fco, fill=(*LOGO_COLOR, 255))
    return f


DATE_IN_N = nf(0.45)
for i in range(DATE_IN_N):
    tp = (i + 1) / DATE_IN_N
    dy = round(DATE_SLIDE_PX * (1.0 - eout(tp)))
    emit(date_frame(dy))

emit_n(date_frame(0), nf(1.8))

DATE_OUT_N = nf(0.28)
for i in range(DATE_OUT_N):
    tp = (i + 1) / DATE_OUT_N
    dy = round(-90 * eout(tp))
    emit(date_frame(dy))


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 8 — Final Momentum star tag
#  Slides up from below, holds briefly, then slides back down offscreen.
# ══════════════════════════════════════════════════════════════════════════════
FINAL_STAR = scale_stars(round(STARS_W_TOP * 1.22))
FINAL_START_CY = H + FINAL_STAR.height // 2 + 30
FINAL_REST_CY  = H // 2
FINAL_END_CY   = H + FINAL_STAR.height // 2 + 30

for i in range(nf(0.35)):
    tp = (i + 1) / nf(0.35)
    cy = round(FINAL_START_CY + (FINAL_REST_CY - FINAL_START_CY) * eout(tp))
    f = new_frame()
    paste_on(f, FINAL_STAR, W // 2, cy)
    emit(f)

_hold_star = new_frame()
paste_on(_hold_star, FINAL_STAR, W // 2, FINAL_REST_CY)
emit_n(_hold_star, nf(0.28))

for i in range(nf(0.35)):
    tp = (i + 1) / nf(0.35)
    cy = round(FINAL_REST_CY + (FINAL_END_CY - FINAL_REST_CY) * eio(tp))
    f = new_frame()
    paste_on(f, FINAL_STAR, W // 2, cy)
    emit(f)


# ── Finish ──────────────────────────────────────────────────────────────────────
proc.stdin.close()
proc.wait()
print(f"Done → {OUTPUT}")
