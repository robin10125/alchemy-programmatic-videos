#!/usr/bin/env python3
from PIL import ImageDraw, ImageFont
from config import *
from helpers import *


def vertical_phrase_build(ctx, text, font, y_center, hold_sec=0.34, in_sec=0.28, out_sec=0.24, color=None, slide_px=34):
    color = color or ctx.LOGO_COLOR
    bb = ctx._dm.textbbox((0, 0), text, font=font)
    x = W // 2 - (bb[2] - bb[0]) // 2 - bb[0]
    y = y_center - (bb[3] - bb[1]) // 2 - bb[1]
    start_y = y - slide_px
    for i in range(ctx.nf(in_sec)):
        t = eio((i + 1) / max(1, ctx.nf(in_sec)))
        cur_y = round(start_y + (y - start_y) * t)
        alpha = round(255 * eout((i + 1) / max(1, ctx.nf(in_sec))))
        f = ctx.new_frame(); d = ImageDraw.Draw(f)
        d.text((x, cur_y), text, font=font, fill=(*color, alpha))
        ctx.emit(f)
    hold = ctx.new_frame(); dh = ImageDraw.Draw(hold)
    dh.text((x, y), text, font=font, fill=(*color, 255))
    ctx.emit_n(hold, ctx.nf(hold_sec))
    for i in range(ctx.nf(out_sec)):
        t = eio((i + 1) / max(1, ctx.nf(out_sec)))
        cur_y = round(y + slide_px * t)
        alpha = round(255 * (1.0 - t))
        f = ctx.new_frame(); d = ImageDraw.Draw(f)
        d.text((x, cur_y), text, font=font, fill=(*color, alpha))
        ctx.emit(f)


def render(ctx):
    fpu = ImageFont.truetype(FONT_BOLD, 84)
    fsh = ImageFont.truetype(FONT_BOLD, 74)
    fda = ImageFont.truetype(FONT_BOLD, 92)
    fbio = ImageFont.truetype(FONT_BOLD, 72)

    vertical_phrase_build(ctx, "find yours at", fpu, H // 2, hold_sec=0.62, in_sec=0.24, out_sec=0.22, color=ctx.LOGO_COLOR, slide_px=30)

    for i in range(ctx.nf(0.26)):
        t = eio((i + 1) / ctx.nf(0.26))
        dy = round(-24 * (1.0 - t))
        a = round(255 * eout((i + 1) / ctx.nf(0.26)))
        f = ctx.new_frame()
        ctx.paste_on(f, ctx.alchemy_scaled, W // 2, H // 2 + dy, alpha=a / 255.0)
        ctx.emit(f)
    hold = ctx.new_frame(); ctx.paste_on(hold, ctx.alchemy_scaled, W // 2, H // 2)
    ctx.emit_n(hold, ctx.nf(1.425))
    for i in range(ctx.nf(0.22)):
        t = eio((i + 1) / ctx.nf(0.22))
        dy = round((H + ctx.alchemy_scaled.height) * 0.5 * t)
        a = round(255 * (1.0 - 0.15 * t))
        f = ctx.new_frame(); ctx.paste_on(f, ctx.alchemy_scaled, W // 2, H // 2 + dy, alpha=a / 255.0)
        ctx.emit(f)
    ctx.emit_n(ctx.new_frame(), ctx.nf(0.05))

    show_tokens = ["Western's", "greatest", "project", "showcase"]
    show_fonts = [fsh, fsh, fsh, fsh]
    show_items, _, _, _, _, _ = ctx.composite_logo_line_layout(ctx.alchemy_scaled, show_tokens, show_fonts, gap=22, line_gap=18)
    show_ascent, show_descent = fsh.getmetrics()
    show_line_h = show_ascent + show_descent
    show_baseline_y = H // 2 + (show_line_h // 2 - show_descent)
    show_draw_y = show_baseline_y - show_ascent

    settled = []
    for item in show_items:
        final_y = show_draw_y; start_y = final_y - 18
        for i in range(ctx.nf(0.18)):
            t = (i + 1) / ctx.nf(0.18)
            cur_y = round(start_y + (final_y - start_y) * eio(t))
            alpha = round(255 * eout(t))
            f = ctx.new_frame(); d = ImageDraw.Draw(f)
            for prev in settled:
                d.text((prev["x"], show_draw_y), prev["text"], font=prev["font"], fill=(255,255,255,255))
            d.text((item["x"], cur_y), item["text"], font=item["font"], fill=(255,255,255,alpha))
            ctx.emit(f)
        settled.append(item)

    show_hold = ctx.new_frame(); sd = ImageDraw.Draw(show_hold)
    for item in show_items:
        sd.text((item["x"], show_draw_y), item["text"], font=item["font"], fill=(255,255,255,255))
    ctx.emit_n(show_hold, ctx.nf(0.87))

    date_text = "march 24"
    date_w, date_h, date_bb = ctx.text_dims(date_text, fda)
    date_start_x = -date_w - 80 - date_bb[0]
    date_end_x = W // 2 - date_w // 2 - date_bb[0]
    date_y = H // 2 - date_h // 2 - date_bb[1]
    show_out_n = ctx.nf(0.24)
    overlap_dx = max(0, date_end_x - date_start_x)
    for i in range(show_out_n):
        t = eio((i + 1) / show_out_n)
        line_shift_x = round(overlap_dx * t)
        line_alpha = round(255 * (1.0 - 0.95 * t))
        date_x = round(date_start_x + overlap_dx * t)
        f = ctx.new_frame(); d = ImageDraw.Draw(f)
        for item in show_items:
            d.text((item["x"] + line_shift_x, show_draw_y), item["text"], font=item["font"], fill=(255,255,255,line_alpha))
        d.text((date_x, date_y), date_text, font=fda, fill=(*ctx.LOGO_COLOR, 255))
        ctx.emit(f)

    date_center_x = W // 2
    date_end_x = W + date_w + 140
    mom_start_x = -ctx.momentum_scaled.width // 2 - 60
    mom_center_x = W // 2
    move_n = ctx.nf(0.30)
    date_hold = ctx.new_frame(); dd = ImageDraw.Draw(date_hold)
    ctx.draw_text_center(dd, date_text, H // 2, fda, (*ctx.LOGO_COLOR, 255))
    ctx.emit_n(date_hold, ctx.nf(1.5))
    for i in range(move_n):
        t = eio((i + 1) / move_n)
        date_x = round(date_center_x + (date_end_x - date_center_x) * t)
        mom_x = round(mom_start_x + (mom_center_x - mom_start_x) * t)
        f = ctx.new_frame(); d = ImageDraw.Draw(f)
        date_alpha = round(255 * (1.0 - min(1.0, t * 1.15)))
        d.text((date_x - date_w // 2 - date_bb[0], date_y), date_text, font=fda, fill=(*ctx.LOGO_COLOR, date_alpha))
        ctx.paste_on(f, ctx.momentum_scaled, mom_x, H // 2)
        ctx.emit(f)
    hold_mom = ctx.new_frame(); ctx.paste_on(hold_mom, ctx.momentum_scaled, mom_center_x, H // 2)
    ctx.emit_n(hold_mom, ctx.nf(0.667))
    link = ctx.new_frame(); dl = ImageDraw.Draw(link)
    ctx.draw_text_center(dl, "link in bio", H // 2, fbio, (255,255,255,255))
    ctx.emit_n(link, ctx.nf(0.9))
