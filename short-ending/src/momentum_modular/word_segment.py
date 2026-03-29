#!/usr/bin/env python3
from PIL import ImageDraw
from config import *
from helpers import *
from timing import *


def render_opening_sentence(ctx):
    there_is_a_in_frames = ctx.nf(1 * BEAT_SEC)
    there_is_a_drop_px = 26
    for i in range(there_is_a_in_frames):
        t = (i + 1) / there_is_a_in_frames
        y = round((ctx.PRE_Y - there_is_a_drop_px) + there_is_a_drop_px * eout_back(t, 0.85))
        f = ctx.base_frame()
        d = ImageDraw.Draw(f)
        d.text((ctx.DOTS_PRE_X, y), "There is a ", font=ctx._fb, fill=(255,255,255,255))
        ctx.emit(f)

    dot_dur = ctx.nf(0.5 * BEAT_SEC)
    for dot_idx in range(3):
        for i in range(dot_dur):
            f = ctx.base_frame()
            d = ImageDraw.Draw(f)
            d.text((ctx.DOTS_PRE_X, ctx.PRE_Y), "There is a ", font=ctx._fb, fill=(255,255,255,255))
            ctx.draw_spread_dots(d, n_stable=dot_idx, bounce_t=i / dot_dur)
            ctx.emit(f)

    in_you_in_frames = ctx.nf(1 * BEAT_SEC)
    artist_beat_index = 9
    artist_start_frames = round((artist_beat_index - 1) * BEAT_SEC * FPS)
    intro_frames_before_in_you_hold = there_is_a_in_frames + 3 * dot_dur + in_you_in_frames + ctx.nf(4 * BEAT_SEC)
    in_you_hold_frames = max(1, artist_start_frames - intro_frames_before_in_you_hold)
    in_you_drop_px = 26

    for i in range(in_you_in_frames):
        t = (i + 1) / in_you_in_frames
        y = round((ctx.POST_Y - in_you_drop_px) + in_you_drop_px * eout_back(t, 0.85))
        f = ctx.base_frame()
        d = ImageDraw.Draw(f)
        d.text((ctx.DOTS_PRE_X, ctx.PRE_Y), "There is a ", font=ctx._fb, fill=(255,255,255,255))
        ctx.draw_spread_dots(d, 3, 1.0)
        d.text((ctx.DOTS_POST_X, y), " in you.", font=ctx._fb, fill=(255,255,255,255))
        ctx.emit(f)

    hold_f = ctx.base_frame()
    dh = ImageDraw.Draw(hold_f)
    ctx.draw_surrounding(dh, ctx.DOTS_PRE_X, ctx.DOTS_POST_X)
    ctx.draw_spread_dots(dh, 3, 1.0)
    ctx.emit_n(hold_f, in_you_hold_frames)


def render_word_cycle(ctx):
    cur_pre_x = ctx.DOTS_PRE_X
    cur_post_x = ctx.DOTS_POST_X

    for wi, word in enumerate(WORDS):
        total = PASSION_HOLD_FRAMES if wi == N_CYCLE else WORD_FRAMES[wi]
        if total <= 0:
            cur_pre_x = ctx.CONFIGS[word][3]
            cur_post_x = ctx.CONFIGS[word][4]
            continue

        fnt, wx, wy, new_pre_x, new_post_x, _ = ctx.CONFIGS[word]
        reflow_sec = total / FPS
        reflow_frames = min(total, max(2, round(min(0.18, reflow_sec * 0.65) * FPS)))

        if word != "passion":
            for i in range(total):
                f = ctx.base_frame()
                d = ImageDraw.Draw(f)
                if i < reflow_frames:
                    t = (i + 1) / reflow_frames
                    delayed_t = max(0.0, min(1.0, (t - 0.28) / 0.72))
                    rt = eout_back(delayed_t, 1.18)
                    rpx = round(cur_pre_x + (new_pre_x - cur_pre_x) * rt)
                    rqx = round(cur_post_x + (new_post_x - cur_post_x) * rt)
                else:
                    rpx, rqx = new_pre_x, new_post_x
                ctx.draw_surrounding(d, rpx, rqx)
                d.text((wx, wy), word, font=fnt, fill=(255,255,255,255))
                ctx.emit(f)
        else:
            passion_expand_start = ctx.nf(2 * BEAT_SEC)
            passion_expand_frames = max(2, ctx.nf(1 * BEAT_SEC))
            passion_hold_large_start = min(total, passion_expand_start + passion_expand_frames)
            passion_big_font = ctx.scaled_word_font(max(fnt.size + 1, round(fnt.size * 1.5)))
            big_bb = ctx._dm.textbbox((0,0), word, font=passion_big_font)
            big_pw = big_bb[2] - big_bb[0]
            big_wx = W // 2 - big_pw // 2 - big_bb[0]
            big_ascent, _ = passion_big_font.getmetrics()
            big_wy = ctx.TEXT_BASELINE_Y - big_ascent
            big_pre_x = W // 2 - big_pw // 2 - ctx._bp[2]
            big_post_x = W // 2 + big_pw // 2 - ctx._bq[0]
            for i in range(total):
                bg_visible = i >= passion_expand_start
                f = ctx.transformed_momentum_bg(scale=1.0, visibility=1.0) if bg_visible else ctx.base_frame()
                d = ImageDraw.Draw(f)
                if i < reflow_frames:
                    t = (i + 1) / reflow_frames
                    delayed_t = max(0.0, min(1.0, (t - 0.28) / 0.72))
                    rt = eout_back(delayed_t, 1.18)
                    rpx = round(cur_pre_x + (new_pre_x - cur_pre_x) * rt)
                    rqx = round(cur_post_x + (new_post_x - cur_post_x) * rt)
                elif i < passion_expand_start:
                    rpx, rqx = new_pre_x, new_post_x
                elif i < passion_hold_large_start:
                    t = (i - passion_expand_start + 1) / passion_expand_frames
                    rt = eout_back(t, 1.10)
                    rpx = round(new_pre_x + (big_pre_x - new_pre_x) * rt)
                    rqx = round(new_post_x + (big_post_x - new_post_x) * rt)
                else:
                    rpx, rqx = big_pre_x, big_post_x
                ctx.draw_surrounding(d, rpx, rqx)
                if i < passion_expand_start:
                    d.text((wx, wy), word, font=fnt, fill=(255,255,255,255))
                elif i < passion_hold_large_start:
                    t = (i - passion_expand_start + 1) / passion_expand_frames
                    scale = 1.0 + 0.5 * eout_back(t, 1.05)
                    temp_font = ctx.scaled_word_font(max(12, round(fnt.size * scale)))
                    temp_bb = ctx._dm.textbbox((0,0), word, font=temp_font)
                    temp_pw = temp_bb[2] - temp_bb[0]
                    temp_wx = W // 2 - temp_pw // 2 - temp_bb[0]
                    temp_ascent, _ = temp_font.getmetrics()
                    temp_wy = ctx.TEXT_BASELINE_Y - temp_ascent
                    d.text((temp_wx, temp_wy), word, font=temp_font, fill=(255,255,255,255))
                else:
                    d.text((big_wx, big_wy), word, font=passion_big_font, fill=(255,255,255,255))
                ctx.emit(f)
        cur_pre_x, cur_post_x = new_pre_x, new_post_x


def render_passion_push(ctx):
    exit_word = WORDS[-1]
    exit_fnt, _, _, _, _, _ = ctx.CONFIGS[exit_word]
    push_start_scale = 1.5
    push_word_scale = 6.2
    push_bg_scale = 1.95
    push_frames = 7
    side_margin = 40
    pre_w = ctx._bp[2] - ctx._bp[0]
    post_w = ctx._bq[2] - ctx._bq[0]
    big_pw = ctx._dm.textbbox((0,0), exit_word, font=ctx.scaled_word_font(max(exit_fnt.size + 1, round(exit_fnt.size * 1.5))))
    exit_big_pw = big_pw[2] - big_pw[0]
    exit_big_pre_x = W // 2 - exit_big_pw // 2 - ctx._bp[2]
    exit_big_post_x = W // 2 + exit_big_pw // 2 - ctx._bq[0]
    pre_offscreen_x = -pre_w - side_margin
    post_offscreen_x = W + side_margin
    for i in range(push_frames):
        t = (i + 1) / push_frames
        rt = eio(t)
        rpx = round(exit_big_pre_x + (pre_offscreen_x - exit_big_pre_x) * rt)
        rqx = round(exit_big_post_x + (post_offscreen_x - exit_big_post_x) * rt)
        scale = push_start_scale + (push_word_scale - push_start_scale) * rt
        temp_font = ctx.scaled_word_font(max(12, round(exit_fnt.size * scale)))
        temp_bb = ctx._dm.textbbox((0,0), exit_word, font=temp_font)
        temp_pw = temp_bb[2] - temp_bb[0]
        temp_wx = W // 2 - temp_pw // 2 - temp_bb[0]
        temp_ascent, _ = temp_font.getmetrics()
        temp_wy = ctx.TEXT_BASELINE_Y - temp_ascent
        bg_scale = 1.0 + (push_bg_scale - 1.0) * rt
        f = ctx.transformed_momentum_bg(scale=bg_scale, visibility=1.0)
        d = ImageDraw.Draw(f)
        d.text((rpx, ctx.PRE_Y), "There is a ", font=ctx._fb, fill=(255,255,255,255))
        d.text((temp_wx, temp_wy), exit_word, font=temp_font, fill=(255,255,255,255))
        d.text((rqx, ctx.POST_Y), " in you.", font=ctx._fb, fill=(255,255,255,255))
        ctx.emit(f)


def render(ctx):
    render_opening_sentence(ctx)
    render_word_cycle(ctx)
    render_passion_push(ctx)
