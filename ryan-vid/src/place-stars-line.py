from PIL import Image
from pathlib import Path
import math

# ===== Paths =====
WORKSPACE = Path('workspace')
YELLOW_PATH = WORKSPACE / 'yellow.png'
RED_PATH    = WORKSPACE / 'red.png'
GREEN_PATH  = WORKSPACE / 'green.png'

OUT_GIF  = WORKSPACE / 'stars-line-square-bounce-16f.gif'
OUT_DIR  = WORKSPACE / 'stars-line-square-bounce-frames'

# ===== Video settings =====
W, H = 1080, 1080
FPS = 30
TOTAL_FRAMES = 12
BG = (0, 0, 0, 255)
GAP = 60
FINAL_SCALE = 1.0

# each star comes in sequentially across the 16-frame shot
WINDOWS = [
    (0, 3),   # yellow
    (4, 7),  # red
    (8, 11), # green
]


def clamp01(t: float) -> float:
    return max(0.0, min(1.0, t))


def smoothstep(t: float) -> float:
    t = clamp01(t)
    return t * t * (3.0 - 2.0 * t)


def ease_out_back(t: float, s: float = 1.22) -> float:
    """Small overshoot bounce near the end."""
    t = clamp01(t)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def alpha_bbox(im: Image.Image):
    rgba = im.convert('RGBA')
    alpha = rgba.getchannel('A')
    box = alpha.getbbox()
    return rgba.crop(box) if box else rgba


def fit_scale(images, max_height=250, max_width=250):
    scale = FINAL_SCALE
    for im in images:
        scale = min(scale, max_height / im.height, max_width / im.width)
    return scale


def resize(im: Image.Image, scale: float) -> Image.Image:
    return im.resize(
        (max(1, round(im.width * scale)), max(1, round(im.height * scale))),
        Image.LANCZOS,
    )


def paste_centered(dst: Image.Image, src: Image.Image, cx: float, cy: float):
    x = int(round(cx - src.width / 2))
    y = int(round(cy - src.height / 2))
    dst.alpha_composite(src, (x, y))


def star_state(frame_idx: int, i: int, start, target):
    f0, f1 = WINDOWS[i]
    if frame_idx < f0:
        return None
    if frame_idx >= f1:
        t = 1.0
    else:
        t = (frame_idx - f0) / max(1, (f1 - f0))

    move_t = ease_out_back(t, 1.12)
    pop_t = ease_out_back(min(1.0, t * 1.08), 1.18)

    sx, sy = start
    tx, ty = target
    x = lerp(sx, tx, move_t)
    y = lerp(sy, ty, move_t) - math.sin(clamp01(t) * math.pi) * 24

    # pop in with a small bounce: undersized -> slight overshoot -> settle
    scale = 0.72 + (1.0 - 0.72) * pop_t
    return x, y, scale


def make_frame(frame_idx: int, stars, targets, starts):
    canvas = Image.new('RGBA', (W, H), BG)
    for i, star in enumerate(stars):
        state = star_state(frame_idx, i, starts[i], targets[i])
        if state is None:
            continue
        x, y, scale = state
        star_now = resize(star, scale)
        paste_centered(canvas, star_now, x, y)
    return canvas


def main():
    paths = [YELLOW_PATH, RED_PATH, GREEN_PATH]
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        raise FileNotFoundError(
            'Missing required files: ' + ', '.join(missing) + '\n'
            'Put yellow.png, red.png, and green.png in the workspace/ folder.'
        )

    raw = [alpha_bbox(Image.open(p)) for p in paths]
    base_scale = fit_scale(raw)
    stars = [resize(im, base_scale) for im in raw]

    total_width = sum(im.width for im in stars) + GAP * 2
    x0 = W / 2 - total_width / 2
    centers_x = []
    cursor = x0
    for im in stars:
        centers_x.append(cursor + im.width / 2)
        cursor += im.width + GAP

    line_y = H / 2
    targets = [
        (centers_x[0], line_y),
        (centers_x[1], line_y),
        (centers_x[2], line_y),
    ]

    starts = [
        (centers_x[0], line_y - 110),
        (centers_x[1], line_y - 110),
        (centers_x[2], line_y - 110),
    ]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    frames = []
    for f in range(TOTAL_FRAMES):
        frame = make_frame(f, stars, targets, starts)
        frame.save(OUT_DIR / f'frame_{f:02d}.png')
        frames.append(frame)

    frames[0].save(
        OUT_GIF,
        save_all=True,
        append_images=frames[1:],
        duration=round(1000 / FPS),
        loop=0,
        disposal=2,
    )

    print(f'Wrote {OUT_GIF}')
    print(f'Wrote frames to {OUT_DIR}')


if __name__ == '__main__':
    main()
