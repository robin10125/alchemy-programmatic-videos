# Modular breakdown

This refactor splits the original reel generator into:

- `main.py`: orchestration only.
- `render_context.py`: shared assets, fonts, layout, ffmpeg pipe, and drawing helpers.
- `intro_card.py`: the logo intro row and slide-off.
- `word_segment.py`: the `There is a [word] in you` build, word cycle, passion expansion, and push-through.
- `outro.py`: the Alchemy card and remaining end-card sequence.
- `config.py`, `timing.py`, `helpers.py`: constants and pure helper logic.

Run it the same way as before:

```bash
python main.py
python main.py -music
```
