#!/usr/bin/env python3
from render_context import RenderContext
import intro_card
import word_segment
import outro


def main():
    ctx = RenderContext()
    intro_card.render(ctx)
    word_segment.render(ctx)
    outro.render(ctx)
    ctx.close()


if __name__ == "__main__":
    main()
