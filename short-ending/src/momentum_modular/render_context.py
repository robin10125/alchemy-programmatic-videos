#!/usr/bin/env python3
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from config import *
from helpers import *
from timing import *

class RenderContext:
    def __init__(self):
        self._load_assets()
        self._load_fonts()
        self._build_layout()
        self._start_ffmpeg()

    def _load_assets(self):
        self.stars_src = Image.open(STARS_PATH).convert("RGBA")
        self.alchemy_src = Image.open(ALCHEMY_PATH).convert("RGBA")
        self.momentum_src = Image.open(MOMENTUM_PATH).convert("RGBA")
        self.rytech_src = Image.open(RYTECH_PATH).convert("RGBA")
        self.momentum_bg_src = Image.open(MOMENTUM_BG_PATH).convert("RGBA")

        ah = round(H * 0.42)
        aw = round(ah * self.alchemy_src.width / self.alchemy_src.height)
        self.alchemy_scaled = self.alchemy_src.resize((aw, ah), Image.LANCZOS)

        mh = round(H * 0.26)
        mw = round(mh * self.momentum_src.width / self.momentum_src.height)
        self.momentum_scaled = self.momentum_src.resize((mw, mh), Image.LANCZOS)

        rh = round(H * 0.16)
        rw = round(rh * self.rytech_src.width / self.rytech_src.height)
        self.rytech_scaled = self.rytech_src.resize((rw, rh), Image.LANCZOS)
        self.momentum_bg = self.momentum_bg_src.resize((W, H), Image.LANCZOS)

        flat = getattr(self.alchemy_src, "get_flattened_data", None)
        apx = list(flat() if flat else self.alchemy_src.getdata())
        bright = [p for p in apx if p[3] > 128 and max(p[0], p[1], p[2]) > 150]
        self.LOGO_COLOR = (
            round(sum(p[0] for p in bright) / len(bright)),
            round(sum(p[1] for p in bright) / len(bright)),
            round(sum(p[2] for p in bright) / len(bright)),
        ) if bright else (255, 255, 255)

    def _load_fonts(self):
        self.FS_BODY = 68
        self.FS_WORD = 104
        self.FS_COME = 42
        self.FS_LINK = 48
        self._fb = ImageFont.truetype(FONT_REG, self.FS_BODY)
        self._fw = ImageFont.truetype(FONT_BOLD, self.FS_WORD)
        self._fco = ImageFont.truetype(FONT_SEMI, self.FS_COME)
        self._fli = ImageFont.truetype(FONT_REG, self.FS_LINK)
        self._font_cache = {self.FS_WORD: self._fw}

    def scaled_word_font(self, size):
        if size not in self._font_cache:
            self._font_cache[size] = ImageFont.truetype(FONT_BOLD, size)
        return self._font_cache[size]

    def _build_layout(self):
        self._meas = Image.new("RGBA", (5000, 300))
        self._dm = ImageDraw.Draw(self._meas)
        self._bp = self._dm.textbbox((0, 0), "There is a ", font=self._fb)
        self._bq = self._dm.textbbox((0, 0), " in you.", font=self._fb)

        self.OPENING_SHIFT_Y = 60
        self.TEXT_CY = H // 2 + self.OPENING_SHIFT_Y
        self.STARS_W_TOP = 400
        self.STARS_CY_TOP = round(self.STARS_W_TOP * self.stars_src.height / self.stars_src.width / 2) + 20 + self.OPENING_SHIFT_Y

        word_ascent, word_descent = self._fw.getmetrics()
        self.TEXT_BASELINE_Y = self.TEXT_CY + round((word_ascent - word_descent) * 0.18)
        body_ascent, _ = self._fb.getmetrics()
        self.PRE_Y = self.TEXT_BASELINE_Y - body_ascent
        self.POST_Y = self.TEXT_BASELINE_Y - body_ascent

        self.COMFY_W = 580
        self.CONFIGS = {w: self.word_cfg(w) for w in WORDS}
        self._long_pw = max(cfg[5] for cfg in self.CONFIGS.values())

        self._bd = self._dm.textbbox((0, 0), ".", font=self._fw)
        self.DOT_W = self._bd[2] - self._bd[0]
        self.DOT_Y = self.TEXT_BASELINE_Y - word_ascent
        dots_bb = self._dm.textbbox((0, 0), ". . .", font=self._fw)
        self.NATURAL_DOT_SLOT_W = dots_bb[2] - dots_bb[0]
        self.DOTS_PRE_X = W // 2 - self.NATURAL_DOT_SLOT_W // 2 - self._bp[2]
        self.DOTS_POST_X = W // 2 + self.NATURAL_DOT_SLOT_W // 2 - self._bq[0]

        self._s_top = self.scale_stars(self.STARS_W_TOP)
        self.INTRO_ROW_CY = H // 2
        self.INTRO_GAP = 44
        self.INTRO_PLUS_TEXT = "+"
        self._intro_plus_bb = self._dm.textbbox((0, 0), self.INTRO_PLUS_TEXT, font=self._fw)
        self.INTRO_PLUS_W = self._intro_plus_bb[2] - self._intro_plus_bb[0]
        self.INTRO_TOTAL_W = self._s_top.width + self.INTRO_GAP + self.INTRO_PLUS_W + self.INTRO_GAP + self.rytech_scaled.width
        self.INTRO_LEFT_X = W // 2 - self.INTRO_TOTAL_W // 2
        self.INTRO_STARS_CX = self.INTRO_LEFT_X + self._s_top.width // 2
        self.INTRO_PLUS_CX = self.INTRO_LEFT_X + self._s_top.width + self.INTRO_GAP + self.INTRO_PLUS_W // 2
        self.INTRO_RYTECH_CX = self.INTRO_LEFT_X + self._s_top.width + self.INTRO_GAP + self.INTRO_PLUS_W + self.INTRO_GAP + self.rytech_scaled.width // 2

    def word_cfg(self, w):
        base_bb = self._dm.textbbox((0, 0), w, font=self._fw)
        base_w = base_bb[2] - base_bb[0]
        fnt = self._fw if base_w <= self.COMFY_W else self.scaled_word_font(round(self.FS_WORD * max(0.83, self.COMFY_W / base_w)))
        bb = self._dm.textbbox((0, 0), w, font=fnt)
        pw = bb[2] - bb[0]
        wx = W // 2 - pw // 2 - bb[0]
        ascent, _ = fnt.getmetrics()
        wy = self.TEXT_BASELINE_Y - ascent
        pre_x = W // 2 - pw // 2 - self._bp[2]
        post_x = W // 2 + pw // 2 - self._bq[0]
        return fnt, wx, wy, pre_x, post_x, pw

    def _start_ffmpeg(self):
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgba", "-r", str(FPS),
            "-i", "pipe:0",
        ]
        if WITH_MUSIC:
            ffmpeg_cmd += [
                "-i", AUDIO_PATH, "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k", "-shortest", OUTPUT,
            ]
        else:
            ffmpeg_cmd += ["-map", "0:v:0", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", OUTPUT]
        self.proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()
        print(f"Done → {OUTPUT}")

    def emit(self, img):
        self.proc.stdin.write(img.tobytes())

    def emit_n(self, img, n):
        data = img.tobytes()
        for _ in range(max(0, n)):
            self.proc.stdin.write(data)

    def nf(self, sec):
        return max(1, round(sec * FPS))

    def new_frame(self):
        return Image.new("RGBA", (W, H), (0, 0, 0, 255))

    def base_frame(self):
        return self.new_frame()

    def paste_on(self, base, img, cx, cy, alpha=1.0):
        if alpha < 1.0:
            r, g, b, a = img.split()
            a = a.point(lambda p: round(p * alpha))
            img = Image.merge("RGBA", (r, g, b, a))
        base.paste(img, (cx - img.width // 2, cy - img.height // 2), img)

    def scale_stars(self, px_w):
        w = max(1, round(px_w))
        h = round(w * self.stars_src.height / self.stars_src.width)
        return self.stars_src.resize((w, h), Image.LANCZOS)

    def transformed_momentum_bg(self, scale=1.0, visibility=1.0):
        visibility = max(0.0, min(1.0, float(visibility)))
        scale = max(0.01, float(scale)) * MOMENTUM_BG_BASE_SCALE
        base = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        sw = max(1, round(W * scale))
        sh = max(1, round(H * scale))
        bg = self.momentum_bg.resize((sw, sh), Image.LANCZOS)
        base.alpha_composite(bg, ((W - sw) // 2, (H - sh) // 2))
        if visibility >= 1.0: return base
        if visibility <= 0.0: return Image.new("RGBA", (W, H), (0, 0, 0, 255))
        return Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), base, visibility)

    def darkened_momentum_bg(self, visibility):
        visibility = max(0.0, min(1.0, float(visibility)))
        if visibility <= 0.0: return Image.new("RGBA", (W, H), (0, 0, 0, 255))
        if visibility >= 1.0: return self.momentum_bg.copy()
        return Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), self.momentum_bg, visibility)

    def draw_surrounding(self, draw, pre_x, post_x, alpha=1.0):
        a = round(alpha * 255)
        draw.text((pre_x, self.PRE_Y), "There is a ", font=self._fb, fill=(255,255,255,a))
        draw.text((post_x, self.POST_Y), " in you.", font=self._fb, fill=(255,255,255,a))

    def dot_x(self, k, slot_w=None):
        sw = slot_w if slot_w is not None else self.NATURAL_DOT_SLOT_W
        left = W // 2 - sw // 2
        centers = [left + sw / 6.0, left + sw / 2.0, left + 5.0 * sw / 6.0]
        cx = centers[k]
        return round(cx - self.DOT_W / 2.0 - self._bd[0])

    def draw_spread_dots(self, draw, n_stable, bounce_t, slot_w=None):
        slot_w = slot_w if slot_w is not None else self.NATURAL_DOT_SLOT_W
        for k in range(n_stable):
            draw.text((self.dot_x(k, slot_w), self.DOT_Y), ".", font=self._fw, fill=(255,255,255,255))
        k = n_stable
        if k < 3:
            by = round(damped_spring(bounce_t))
            draw.text((self.dot_x(k, slot_w), self.DOT_Y + by), ".", font=self._fw, fill=(255,255,255,255))

    def intro_logo_frame(self, row_cy=None):
        if row_cy is None: row_cy = self.INTRO_ROW_CY
        f = self.new_frame()
        self.paste_on(f, self._s_top, self.INTRO_STARS_CX, row_cy)
        self.paste_on(f, self.rytech_scaled, self.INTRO_RYTECH_CX, row_cy)
        d = ImageDraw.Draw(f)
        plus_y = row_cy - (self._intro_plus_bb[3] - self._intro_plus_bb[1]) // 2 - self._intro_plus_bb[1]
        plus_x = self.INTRO_PLUS_CX - self.INTRO_PLUS_W // 2 - self._intro_plus_bb[0]
        d.text((plus_x, plus_y), self.INTRO_PLUS_TEXT, font=self._fw, fill=(255,255,255,255))
        return f

    def text_dims(self, text, fnt):
        bb = self._dm.textbbox((0, 0), text, font=fnt)
        return bb[2] - bb[0], bb[3] - bb[1], bb

    def draw_text_center(self, draw, text, cy, fnt, fill, x_offset=0):
        bb = draw.textbbox((0, 0), text, font=fnt)
        x = (W - (bb[2] - bb[0])) // 2 - bb[0] + x_offset
        y = cy - (bb[3] - bb[1]) // 2 - bb[1]
        draw.text((x, y), text, font=fnt, fill=fill)

    def word_line_layout(self, tokens, fonts, gap=28):
        widths, heights, bbs = [], [], []
        for tok, fnt in zip(tokens, fonts):
            bb = self._dm.textbbox((0,0), tok, font=fnt)
            widths.append(bb[2] - bb[0]); heights.append(bb[3]-bb[1]); bbs.append(bb)
        total_w = sum(widths) + gap * (len(tokens) - 1 if len(tokens) > 1 else 0)
        x = (W - total_w) // 2
        items = []
        for tok, fnt, w, h, bb in zip(tokens, fonts, widths, heights, bbs):
            items.append({"text": tok, "font": fnt, "x": x - bb[0], "w": w, "h": h, "bb": bb})
            x += w + gap
        return items, max(heights) if heights else 0

    def composite_logo_line_layout(self, logo_img, tokens, fonts, gap=24, line_gap=18):
        logo_w, logo_h = logo_img.size
        items, line_h = self.word_line_layout(tokens, fonts, gap=gap)
        if items:
            line_first_x = items[0]["x"]
            line_last = items[-1]
            line_w = (line_last["x"] + line_last["w"]) - line_first_x
        else:
            line_w = 1
        target_scale = min(1.0, logo_w / max(1, line_w))
        if abs(1.0 - target_scale) > 0.01:
            scaled_fonts = [self.scaled_word_font(max(12, round(f.size * target_scale))) for f in fonts]
            scaled_gap = max(12, round(gap * target_scale))
            items, line_h = self.word_line_layout(tokens, scaled_fonts, gap=scaled_gap)
            fonts = scaled_fonts
            gap = scaled_gap
            line_first_x = items[0]["x"]
            line_last = items[-1]
            line_w = (line_last["x"] + line_last["w"]) - line_first_x
        total_h = logo_h + line_gap + line_h
        logo_cy = H // 2 - total_h // 2 + logo_h // 2
        line_top_y = logo_cy + logo_h // 2 + line_gap
        return items, fonts, logo_cy, line_top_y, line_h, line_w
