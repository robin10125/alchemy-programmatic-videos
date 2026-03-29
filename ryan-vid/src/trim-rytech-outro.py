import ffmpeg

INPUT  = "footage/Ryan-base.mp4"
OUTPUT = "workspace/ryan-end-base.mp4"

# Logo scene starts at ~25.03s; keep 1 second of it → cut at 26.03s
CUT_END = 26.03

(
    ffmpeg
    .input(INPUT, to=CUT_END)
    .output(OUTPUT, vcodec="libx264", acodec="aac", crf=18)
    .overwrite_output()
    .run()
)

print(f"Done: {OUTPUT}")
