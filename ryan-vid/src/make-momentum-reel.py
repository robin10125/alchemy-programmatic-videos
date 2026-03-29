#!/usr/bin/env python3
"""
src/make-momentum-reel.py
Generates the Momentum -> Alchemy promotional reel.
"""

import math, subprocess
from PIL import Image, ImageDraw, ImageFont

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
    "painter", "developer", "photographer", "hacker", "philosopher",
    "influencer", "poet", "maker", "passion",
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

_apx    = list(alchemy_src.getdata())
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

TEXT_CY      = H // 2
STARS_W_TOP  = 400
STARS_CY_TOP = round(STARS_W_TOP * stars_src.height / stars_src.width / 2) + 20
SLIDE_PX     = 42

# Fixed common baseline Y: derived from base word font (no-descender reference)
_bref    = _dm.textbbox((0, 0), "artist", font=_fw)
_ref_wy  = TEXT_CY - (_bref[3] - _bref[1]) // 2 - _bref[1]
WORD_BOT = _ref_wy + _bref[3]   # cap-bottom shared by all words and surrounding text

# Surrounding text Y: fixed forever
_bp   = _dm.textbbox((0, 0), "There is a ", font=_fb)
_bq   = _dm.textbbox((0, 0), " in you.",    font=_fb)
PRE_Y  = WORD_BOT - _bp[3]
POST_Y = WORD_BOT - _bq[3]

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
    # Vertical: bottom-aligned to shared WORD_BOT
    wy = WORD_BOT - bb[3]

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
DOT_Y  = WORD_BOT - _bd[3]   # dots bottom-aligned to shared baseline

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
#  New word: slides up from below with ease-out-back (slight overshoot → settles).
#  Old word: slides up and out with ease-out (clean exit).
#  Surrounding text: interpolates X positions with ease-in-out.
#
#  Transition length scales with period so fast words feel snappy and
#  slow words have a visible settle before the next arrives.
# ══════════════════════════════════════════════════════════════════════════════
cur_pre_x  = DOTS_PRE_X
cur_post_x = DOTS_POST_X
prev_word  = "..."

for wi, word in enumerate(WORDS):
    period = PERIODS[wi] if wi < N_CYCLE else PASSION_HOLD
    total  = nf(period)

    # Transition: 40–45 % of period, capped 3–9 frames so fast words snap
    # and slow words have a proper settle gap after landing.
    trans = max(3, min(9, round(total * 0.42)))

    fnt, wx, wy, new_pre_x, new_post_x, pw = CONFIGS[word]

    # Pre-bake hold frame for this word
    _wf = base_frame()
    _wd = ImageDraw.Draw(_wf)
    draw_surrounding(_wd, new_pre_x, new_post_x)
    _wd.text((wx, wy), word, font=fnt, fill=(255, 255, 255, 255))

    for i in range(total):
        if i < trans:
            tp = i / trans   # 0 → 1 over transition window

            # ── Surrounding text: ease-in-out reflow ──────────────────────
            rt   = eio(tp)
            rpx  = round(cur_pre_x  + (new_pre_x  - cur_pre_x)  * rt)
            rqx  = round(cur_post_x + (new_post_x - cur_post_x) * rt)

            f = base_frame()
            d = ImageDraw.Draw(f)
            draw_surrounding(d, rpx, rqx)

            # ── Old word / dots: ease-out slide upward ────────────────────
            old_dy = round(-SLIDE_PX * eout(tp))
            if prev_word == "...":
                for k in range(3):
                    d.text((dot_x(k), DOT_Y + old_dy), ".", font=_fw,
                           fill=(255, 255, 255, 255))
            else:
                pf, pwx, pwy, *_ = CONFIGS[prev_word]
                d.text((pwx, pwy + old_dy), prev_word, font=pf,
                       fill=(255, 255, 255, 255))

            # ── New word: ease-out-back slide in from below ───────────────
            new_dy = round(SLIDE_PX * (1.0 - eout_back(tp)))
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
#  PHASE 5 — Stars zoom (1× → 20×), dramatic expansion until screen goes black
# ══════════════════════════════════════════════════════════════════════════════
ZOOM_N = nf(0.9)
for i in range(ZOOM_N):
    scale = 1.0 + 19.0 * ((i / ZOOM_N) ** 2)
    f     = new_frame()
    paste_on(f, scale_stars(round(STARS_W_TOP * scale)), W // 2, STARS_CY_MID)
    emit(f)

emit_n(new_frame(), nf(0.15))


# ══════════════════════════════════════════════════════════════════════════════
#  PHASE 6 — Alchemy screen
# ══════════════════════════════════════════════════════════════════════════════
_bb_co = _dm.textbbox((0, 0), "Come to",      font=_fco)
_bb_ma = _dm.textbbox((0, 0), "on March 24.", font=_fco)
_bb_li = _dm.textbbox((0, 0), "Link in bio.", font=_fli)

COME_H  = _bb_co[3] - _bb_co[1]
MARCH_H = _bb_ma[3] - _bb_ma[1]
LINK_H  = _bb_li[3] - _bb_li[1]
LOGO_H  = alchemy_scaled.height

AGAP  = 55
LGAP  = 85
TOTAL_H = COME_H + AGAP + LOGO_H + AGAP + MARCH_H + LGAP + LINK_H
ATOP    = H // 2 - TOTAL_H // 2

ACY_COME  = ATOP + COME_H // 2
ACY_LOGO  = ATOP + COME_H + AGAP + LOGO_H // 2
ACY_MARCH = ATOP + COME_H + AGAP + LOGO_H + AGAP + MARCH_H // 2
ACY_LINK  = ATOP + COME_H + AGAP + LOGO_H + AGAP + MARCH_H + LGAP + LINK_H // 2


def alchemy_frame(alpha):
    f  = new_frame()
    d  = ImageDraw.Draw(f)
    lc = (*LOGO_COLOR, round(alpha * 255))
    draw_centered_cy(d, "Come to",      ACY_COME,  _fco, lc)
    paste_on(f, alchemy_scaled,         W // 2, ACY_LOGO, alpha=alpha)
    draw_centered_cy(d, "on March 24.", ACY_MARCH, _fco, lc)
    draw_centered_cy(d, "Link in bio.", ACY_LINK,  _fli, lc)
    return f


for i in range(nf(0.6)):
    emit(alchemy_frame(eout(i / nf(0.6))))
emit_n(alchemy_frame(1.0), nf(3.5))
for i in range(nf(0.6)):
    emit(alchemy_frame(1.0 - eout(i / nf(0.6))))


# ── Finish ──────────────────────────────────────────────────────────────────────
proc.stdin.close()
proc.wait()
print(f"Done → {OUTPUT}")
