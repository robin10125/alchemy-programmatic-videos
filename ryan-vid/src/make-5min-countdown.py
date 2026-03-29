#!/usr/bin/env python3
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FPS = 30
DURATION_SECONDS = 5 * 60
OUTPUT_PATH = "workspace/5-minute-countdown.mp4"
BG_COLOR = (0, 0, 0)
TEXT_COLOR = (255, 255, 255)


def load_font(size: int):
    candidates = [
        Path("workspace/assets/ZTFormom.otf"),
        Path("workspace/assets/ZT Formom.otf"),
        Path("workspace/assets/ZTFormom.ttf"),
        Path("workspace/assets/ZT Formom.ttf"),
        Path("assets/ZTFormom.otf"),
        Path("assets/ZT Formom.otf"),
        Path("assets/ZTFormom.ttf"),
        Path("assets/ZT Formom.ttf"),
        Path("/mnt/data/assets/ZTFormom.otf"),
        Path("/mnt/data/assets/ZT Formom.otf"),
        Path("/mnt/data/assets/ZTFormom.ttf"),
        Path("/mnt/data/assets/ZT Formom.ttf"),
    ]
    for path in candidates:
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def format_time(total_seconds: int) -> str:
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes}:{seconds:02d}"


def measure_fixed_slots(font):
    probe = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(probe)

    chars = "0123456789:"
    char_boxes = {ch: draw.textbbox((0, 0), ch, font=font) for ch in chars}
    slot_w = max(box[2] - box[0] for box in char_boxes.values())
    slot_h = max(box[3] - box[1] for box in char_boxes.values())

    spacing = max(10, int(slot_w * 0.08))
    total_w = slot_w * 4 + spacing * 3
    start_x = (W - total_w) // 2
    start_y = (H - slot_h) // 2

    return char_boxes, slot_w, slot_h, spacing, start_x, start_y


def make_frame(text: str, font, metrics) -> bytes:
    char_boxes, slot_w, slot_h, spacing, start_x, start_y = metrics
    img = Image.new("RGB", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(img)

    for i, ch in enumerate(text):
        bbox = char_boxes.get(ch)
        if bbox is None:
            bbox = draw.textbbox((0, 0), ch, font=font)
        cw = bbox[2] - bbox[0]
        ch_h = bbox[3] - bbox[1]

        slot_x = start_x + i * (slot_w + spacing)
        x = slot_x + (slot_w - cw) // 2 - bbox[0]
        y = start_y + (slot_h - ch_h) // 2 - bbox[1]
        draw.text((x, y), ch, font=font, fill=TEXT_COLOR)

    return img.tobytes()


def main():
    Path("workspace").mkdir(parents=True, exist_ok=True)
    font = load_font(300)
    metrics = measure_fixed_slots(font)

    cmd = [
        "ffmpeg",
        "-y",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        OUTPUT_PATH,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for remaining in range(DURATION_SECONDS, -1, -1):
            frame = make_frame(format_time(remaining), font, metrics)
            repeat = FPS if remaining > 0 else 1
            for _ in range(repeat):
                proc.stdin.write(frame)
    finally:
        if proc.stdin:
            proc.stdin.close()
        proc.wait()


if __name__ == "__main__":
    main()
