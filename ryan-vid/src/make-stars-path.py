#!/usr/bin/env python3
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image

try:
    import imageio.v2 as imageio
except Exception as e:  # pragma: no cover
    raise SystemExit("This script needs imageio installed to write the output video/gif.") from e

# ------------------------------------------------------------
# Config
# ------------------------------------------------------------
SRC_PATH = Path("workspace/momentum-stars.png")
OUT_PATH = Path("workspace/momentum-stars-winding.mp4")
FALLBACK_GIF_PATH = Path("workspace/momentum-stars-winding.gif")

W, H = 1080, 1920
FPS = 30
DURATION = 5.0
TOTAL_FRAMES = int(FPS * DURATION)
BACKGROUND = (0, 0, 0, 255)

# Per-star sizing after isolation
TARGET_STAR_HEIGHTS = [250, 310, 280]
START_OFFSETS = [0.00, 0.14, 0.28]  # stagger each star along the flow
PATH_SWAY = [170, 215, 190]
PATH_TWIST = [0.8, 1.0, 1.25]
ROTATION_SWAY = [16, -12, 10]
SCALE_PULSE = [0.08, 0.06, 0.07]

# ------------------------------------------------------------
# Isolation
# ------------------------------------------------------------
@dataclass
class Component:
    bbox: Tuple[int, int, int, int]
    rgba: Image.Image
    centroid: Tuple[float, float]
    area: int


def load_rgba(path: Path) -> np.ndarray:
    img = Image.open(path).convert("RGBA")
    return np.array(img, dtype=np.uint8)


def nonblack_mask(arr: np.ndarray, threshold: int = 20) -> np.ndarray:
    rgb = arr[..., :3].astype(np.int16)
    return np.any(rgb > threshold, axis=2)


def connected_components(mask: np.ndarray) -> List[List[Tuple[int, int]]]:
    h, w = mask.shape
    seen = np.zeros((h, w), dtype=bool)
    comps: List[List[Tuple[int, int]]] = []
    nbrs = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

    for y in range(h):
        for x in range(w):
            if not mask[y, x] or seen[y, x]:
                continue
            q = deque([(x, y)])
            seen[y, x] = True
            comp: List[Tuple[int, int]] = []
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for dx, dy in nbrs:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((nx, ny))
            comps.append(comp)
    return comps


def extract_components(arr: np.ndarray) -> List[Component]:
    mask = nonblack_mask(arr)
    comps = connected_components(mask)
    out: List[Component] = []

    for pts in comps:
        if len(pts) < 1000:
            continue
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        crop = arr[y0:y1 + 1, x0:x1 + 1].copy()

        local_mask = nonblack_mask(crop)
        alpha = np.where(local_mask, 255, 0).astype(np.uint8)
        crop[..., 3] = alpha

        cx = float(np.mean(xs))
        cy = float(np.mean(ys))
        out.append(
            Component(
                bbox=(x0, y0, x1, y1),
                rgba=Image.fromarray(crop, mode="RGBA"),
                centroid=(cx, cy),
                area=len(pts),
            )
        )

    # top-left to bottom-right ordering, so the isolated stars are stable
    out.sort(key=lambda c: (c.centroid[0] + c.centroid[1]))
    return out


# ------------------------------------------------------------
# Motion / rendering
# ------------------------------------------------------------
def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 0.5 - 0.5 * math.cos(math.pi * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def resize_to_height(img: Image.Image, target_h: int) -> Image.Image:
    w, h = img.size
    scale = target_h / h
    return img.resize((max(1, round(w * scale)), target_h), Image.Resampling.LANCZOS)


def build_star_layers(stars: List[Component]) -> List[Image.Image]:
    layers: List[Image.Image] = []
    for i, star in enumerate(stars):
        target_h = TARGET_STAR_HEIGHTS[min(i, len(TARGET_STAR_HEIGHTS) - 1)]
        layers.append(resize_to_height(star.rgba, target_h))
    return layers


def star_position(idx: int, t: float) -> Tuple[float, float, float, float]:
    """Return x, y, rotation_deg, scale_mul."""
    local_t = (t + START_OFFSETS[idx]) % 1.0
    p = ease_in_out(local_t)

    # Main diagonal flow from top-left to bottom-right.
    x_base = lerp(-180, W + 180, p)
    y_base = lerp(-220, H + 220, p)

    # Curved winding motion layered over the diagonal.
    phase = 2.0 * math.pi * (PATH_TWIST[idx] * p + 0.17 * idx)
    x = x_base + PATH_SWAY[idx] * math.sin(phase)
    y = y_base + 130 * math.sin(phase * 0.55 + idx * 0.8)

    rot = ROTATION_SWAY[idx] * math.sin(phase * 1.15)
    scale = 1.0 + SCALE_PULSE[idx] * math.sin(phase * 0.9 + 0.4 * idx)
    return x, y, rot, scale


def paste_center(dst: Image.Image, sprite: Image.Image, cx: float, cy: float) -> None:
    x = int(round(cx - sprite.width / 2))
    y = int(round(cy - sprite.height / 2))
    dst.alpha_composite(sprite, (x, y))


def render_frame(layers: List[Image.Image], frame_idx: int) -> np.ndarray:
    t = frame_idx / max(1, TOTAL_FRAMES - 1)
    canvas = Image.new("RGBA", (W, H), BACKGROUND)

    # Draw in a stable order so overlaps feel intentional.
    for idx, layer in enumerate(layers):
        x, y, rot, scale = star_position(idx, t)
        tw = max(1, round(layer.width * scale))
        th = max(1, round(layer.height * scale))
        sprite = layer.resize((tw, th), Image.Resampling.LANCZOS)
        sprite = sprite.rotate(rot, resample=Image.Resampling.BICUBIC, expand=True)
        paste_center(canvas, sprite, x, y)

    return np.array(canvas.convert("RGB"), dtype=np.uint8)


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------
def main() -> None:
    arr = load_rgba(SRC_PATH)
    stars = extract_components(arr)

    if len(stars) != 3:
        raise SystemExit(f"Expected to isolate 3 stars, but found {len(stars)} components.")

    layers = build_star_layers(stars)

    # Try MP4 first. Fall back to GIF if ffmpeg is unavailable.
    try:
        with imageio.get_writer(OUT_PATH, fps=FPS, codec="libx264", quality=8, pixelformat="yuv420p") as writer:
            for i in range(TOTAL_FRAMES):
                writer.append_data(render_frame(layers, i))
        print(f"Wrote {OUT_PATH}")
    except Exception as mp4_err:
        print(f"MP4 write failed ({mp4_err}). Falling back to GIF...")
        frames = [render_frame(layers, i) for i in range(TOTAL_FRAMES)]
        imageio.mimsave(FALLBACK_GIF_PATH, frames, duration=1000 / FPS, loop=0)
        print(f"Wrote {FALLBACK_GIF_PATH}")


if __name__ == "__main__":
    main()
