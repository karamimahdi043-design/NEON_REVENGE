import pygame
import random
import math
import json
import os
import urllib.request
import urllib.error
import hashlib
import secrets
import time
import threading

pygame.init()

# =========================================================
# NEON REVENGE - ULTIMATE LOBBY EDITION
# FIXED UPGRADES + REAL MULTI SHOT
# =========================================================

WIDTH = 1100
HEIGHT = 700
FPS = 60

# Fullscreen mode
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
WIDTH, HEIGHT = screen.get_size()
pygame.display.set_caption("NEON REVENGE")
clock = pygame.time.Clock()

FONT = pygame.font.SysFont("consolas", 20)
SMALL = pygame.font.SysFont("consolas", 16)
BIG = pygame.font.SysFont("consolas", 42, bold=True)
HUGE = pygame.font.SysFont("consolas", 65, bold=True)

WHITE = (240, 245, 255)
CYAN = (0, 230, 255)
BLUE = (50, 110, 255)
PURPLE = (190, 50, 255)
PINK = (255, 40, 150)
RED = (255, 65, 70)
GREEN = (50, 255, 130)
YELLOW = (255, 220, 60)
ORANGE = (255, 145, 40)

DARK = (7, 9, 20)
GRID = (18, 24, 45)
PANEL = (12, 17, 35)

SAVE_FILE = "neon_revenge_save.json"

# Music folder next to the game
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MUSIC_FOLDER = os.path.join(BASE_DIR, "Music")
SUPPORTED_MUSIC = (".mp3", ".ogg", ".wav")

os.makedirs(MUSIC_FOLDER, exist_ok=True)

def scan_music_folder():
    try:
        return sorted(
            [
                f for f in os.listdir(MUSIC_FOLDER)
                if f.lower().endswith(SUPPORTED_MUSIC)
            ],
            key=str.lower
        )
    except Exception:
        return []

MUSIC_FILES = scan_music_folder()
MUSIC_NAMES = [os.path.splitext(f)[0] for f in MUSIC_FILES]


# =========================================================
# MUSIC
# =========================================================

music_index = 0
music_volume = 0.45
music_enabled = True


def music_path():
    if not MUSIC_FILES:
        return None

    return os.path.join(
        MUSIC_FOLDER,
        MUSIC_FILES[music_index]
    )


def play_music():

    global music_enabled
