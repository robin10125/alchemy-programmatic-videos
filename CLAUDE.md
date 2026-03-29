# Video Editing Project

## Project Overview
<!-- Describe the project purpose, goals, and scope here -->
I wish to use open source video editing software like FFMPEG to edit videos.  I will give a description of the editing that I want accomplished, and Claude will write a program using FFMPEG and other libraries to perform the edits described.

## Workflow & Conventions
<!-- Document your preferred workflow, naming conventions, folder structure, etc. -->
/footage holds the raw input footage. Do not mutate these files, instead, copy them and output the finished videos and segments to /workspace.  If I deem an edit finished, then it can be moved into /footage.
/workspace will be the main video working area in this project.
/src will hold all the source programs that edit each scene and file.
/workspace will hold video files, as well as a paired text file for each video.

## Behaviour Rules
- Write all editing scripts in Python, saved to `/src/`
- Script filenames should be descriptive, e.g. `trim-intro.py`, `color-grade-scene1.py`
- Scripts must not mutate files in `/footage/`. Read from `/footage/`, write outputs to `/workspace/`
- Default output format: H.264 MP4 unless otherwise specified
- After writing a script, always show the exact command to run it (e.g. `python src/trim-intro.py`)
- For each output file written to `/workspace/`, create a paired `<filename>.txt` containing:
  - A description of the video/asset contents (what is in it, what it shows)
  - If derived from a source file: what changed from the original, only where those changes meaningfully affect the content (e.g. "intro trimmed — video now begins at the first spoken word"; not "CRF set to 23")
  - Timestamps or cut points if relevant to understanding the content
- Never modify files in `/footage/` directly. Only move a file into `/footage/` when the user explicitly approves a finished edit.

## Notes
- Current footage assets: `footage/Ryan-base.mp4`
- Required tools: `ffmpeg` installed and on PATH
- Python libraries likely needed: `ffmpeg-python` (`pip install ffmpeg-python`)
