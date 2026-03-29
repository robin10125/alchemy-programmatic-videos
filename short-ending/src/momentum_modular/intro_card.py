#!/usr/bin/env python3
from config import *
from helpers import *


def render(ctx):
    intro_logo_hold_frames = ctx.nf(3 * BEAT_SEC)
    star_wipe_frames = ctx.nf(1 * BEAT_SEC)

    logo_hold = ctx.intro_logo_frame()
    ctx.emit_n(logo_hold, intro_logo_hold_frames)

    intro_row_end_cy = H + max(ctx._s_top.height, ctx.rytech_scaled.height) // 2 + 40
    for i in range(star_wipe_frames):
        t = eio((i + 1) / star_wipe_frames)
        cy = round(ctx.INTRO_ROW_CY + (intro_row_end_cy - ctx.INTRO_ROW_CY) * t)
        ctx.emit(ctx.intro_logo_frame(row_cy=cy))
