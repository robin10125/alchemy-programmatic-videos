#!/usr/bin/env python3
import sys

W, H = 1920, 1080
FPS  = 30

FONT_BOLD = "assets/ZT Formom.ttf"
FONT_REG  = "assets/ZT Formom.ttf"
FONT_SEMI = "assets/ZT Formom.ttf"

STARS_PATH   = "workspace/momentum-stars.png"
ALCHEMY_PATH = "workspace/Alchemy-logo.png"
MOMENTUM_PATH = "workspace/momentum-logo.png"
RYTECH_PATH   = "workspace/rytech.png"
MOMENTUM_BG_PATH = "workspace/momentum-background.png"
MOMENTUM_BG_BASE_SCALE = 1.10
OUTPUT = "workspace/momentum-reel.mp4"
AUDIO_PATH = "workspace/music.mp3"
WITH_MUSIC = "-music" in sys.argv[1:]

BEAT_SEC = 60.0 / 127.0

WORDS = [
    "artist", "engineer", "filmmaker", "writer", "creator", "scientist",
    "entrepreneur", "musician", "founder", "designer", "researcher",
    "painter", "developer", "photographer", "hacker", "philosopher",
    "influencer", "maker", "poet", "sculptor", "inventor", "choreographer",
    "architect", "animator", "biologist", "vocalist", "planner",
    "organizer", "geneticist", "playwright", "roboticist", "passion",
]
N_CYCLE = len(WORDS) - 1
PASSION_HOLD = 4 * BEAT_SEC
