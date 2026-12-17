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
import sys
try:
    import websocket  # provided by websocket-client
except ImportError:
    websocket = None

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
BASE_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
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

    path = music_path()

    if not path or not os.path.exists(path):
        music_enabled = False
        return

    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(music_volume)
        pygame.mixer.music.play(-1)
        music_enabled = True
    except Exception:
        music_enabled = False


def next_music():

    global music_index

    if not MUSIC_FILES:
        return

    music_index = (
        music_index + 1
    ) % len(MUSIC_FILES)

    play_music()


def previous_music():

    global music_index

    if not MUSIC_FILES:
        return

    music_index -= 1

    if music_index < 0:
        music_index = len(MUSIC_FILES) - 1

    play_music()


def toggle_music():

    global music_enabled

    try:

        if music_enabled:

            pygame.mixer.music.pause()
            music_enabled = False

        else:

            pygame.mixer.music.unpause()
            music_enabled = True

    except:
        pass


try:

    pygame.mixer.init()
    play_music()

except:
    pass


# =========================================================
# SAVE
# =========================================================

DEFAULT_SAVE = {

    "coins": 0,
    "best_score": 0,

    "upgrade_damage": 0,
    "upgrade_speed": 0,
    "upgrade_hp": 0,
    "upgrade_fire": 0,
    "upgrade_dash": 0,
    "upgrade_crit": 0,
    "upgrade_multishot": 0,

    "difficulty": 1,
    "story_complete": False,
    "tokens": 0
}


# Offline reward tokens. Tokens are saved permanently and capped at 90.
TOKEN_CAP = 90
SEASON_TOKEN_REWARDS = {
    1: {0: 5, 1: 10, 2: 15},
    2: {0: 10, 1: 15, 2: 30},
    3: {0: 15, 1: 20, 2: 45},
}

def award_offline_season_tokens(season):
    # Called only when an offline season is completed.
    difficulty_index = int(save_data.get("difficulty", 1))
    amount = SEASON_TOKEN_REWARDS.get(season, {}).get(difficulty_index, 0)
    before = int(save_data.get("tokens", 0))
    save_data["tokens"] = min(TOKEN_CAP, before + amount)
    return save_data["tokens"] - before

def ranked_stats():
    # Ranked ignores every upgrade except HP and Damage. Both are capped at LV3.
    hp_lv = min(3, int(save_data.get("upgrade_hp", 0)))
    dmg_lv = min(3, int(save_data.get("upgrade_damage", 0)))
    return {
        "max_hp": 100 + hp_lv * 20,
        "damage": 18 + dmg_lv * 7,
        "fire_delay": 8,
        "crit": 0.0,
        "multishot": 0,
        "speed": 5.2,
        "hp_level": hp_lv,
        "damage_level": dmg_lv,
    }

def select_offline_season(season):
    global OFFLINE_SEASON, current_boss, victory_boss_number, boss, game_state, score
    if not save_data.get("story_complete", False):
        return
    season = max(1, min(3, int(season)))
    OFFLINE_SEASON = season
    current_boss = 0
    victory_boss_number = 0
    boss = None
    score = 0
    enemies.clear()
    bullets.clear()
    enemy_bullets.clear()
    game_state = "lobby"
    save_game()


def load_save():

    data = DEFAULT_SAVE.copy()

    if os.path.exists(SAVE_FILE):

        try:

            with open(
                SAVE_FILE,
                "r",
                encoding="utf-8"
            ) as f:

                old = json.load(f)

            for key in data:

                if key in old:
                    data[key] = old[key]

        except:
            pass

    return data


save_data = load_save()


def save_game():

    try:

        with open(
            SAVE_FILE,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                save_data,
                f,
                ensure_ascii=False,
                indent=2
            )

    except:
        pass


# =========================================================
# DIFFICULTY
# =========================================================

DIFFICULTIES = [

    {
        "name": "EASY",
        "color": GREEN,

        "enemy_hp": 0.72,
        "enemy_speed": 0.78,
        "enemy_damage": 0.70,

        "boss_hp": 0.72,
        "boss_damage": 0.70,

        "spawn": 1.30,
        "reward": 1.35
    },

    {
        "name": "NORMAL",
        "color": YELLOW,

        "enemy_hp": 1.0,
        "enemy_speed": 1.0,
        "enemy_damage": 1.0,

        "boss_hp": 1.0,
        "boss_damage": 1.0,

        "spawn": 1.0,
        "reward": 1.0
    },

    {
        "name": "HARD",
        "color": RED,

        "enemy_hp": 1.35,
        "enemy_speed": 1.18,
        "enemy_damage": 1.30,

        "boss_hp": 1.35,
        "boss_damage": 1.30,

        "spawn": 0.72,
        "reward": 1.60
    }
]


def get_difficulty():

    index = int(
        save_data.get(
            "difficulty",
            1
        )
    )

    index = max(
        0,
        min(
            len(DIFFICULTIES) - 1,
            index
        )
    )

    return DIFFICULTIES[index]


# =========================================================
# HELPERS
# =========================================================

def clamp_value(v, a, b):

    return max(
        a,
        min(b, v)
    )


def draw_text(
    text,
    font,
    color,
    x,
    y,
    center=False
):

    img = font.render(
        str(text),
        True,
        color
    )

    rect = img.get_rect()

    if center:
        rect.center = (x, y)

    else:
        rect.topleft = (x, y)

    screen.blit(
        img,
        rect
    )


def glow_circle(
    x,
    y,
    radius,
    color
):

    for r, alpha in [

        (radius * 2.5, 20),
        (radius * 1.7, 35)

    ]:

        surf = pygame.Surface(
            (
                int(r * 2),
                int(r * 2)
            ),
            pygame.SRCALPHA
        )

        pygame.draw.circle(
            surf,
            (*color, alpha),
            (
                int(r),
                int(r)
            ),
            int(r)
        )

        screen.blit(
            surf,
            (
                x - r,
                y - r
            )
        )

    pygame.draw.circle(
        screen,
        color,
        (
            int(x),
            int(y)
        ),
        int(radius)
    )


def angle_to(
    x1,
    y1,
    x2,
    y2
):

    return math.atan2(
        y2 - y1,
        x2 - x1
    )


def particles_add(
    x,
    y,
    color,
    amount=10
):

    for _ in range(amount):

        a = random.random() * math.tau
        s = random.uniform(
            1,
            6
        )

        particles.append({

            "x": x,
            "y": y,

            "vx": math.cos(a) * s,
            "vy": math.sin(a) * s,

            "life": random.randint(
                20,
                45
            ),

            "color": color,

            "size": random.randint(
                2,
                5
            )
        })


# =========================================================
# COMPLETE RESET - P
# =========================================================

def FULL_RESET():

    global save_data
    global music_index

    save_data = DEFAULT_SAVE.copy()

    music_index = 0

    save_game()

    reset_run()

    play_music()

    print(
        "NEON REVENGE RESET COMPLETE"
    )


# =========================================================
# PROJECTILE
# =========================================================

class Projectile:

    def __init__(
        self,
        x,
        y,
        vx,
        vy,
        damage,
        color,
        enemy=False,
        life=100,
        radius=5
    ):

        self.x = x
        self.y = y

        self.vx = vx
        self.vy = vy

        self.damage = damage
        self.color = color
        self.enemy = enemy

        self.life = life
        self.radius = radius

    def update(self):

        self.x += self.vx
        self.y += self.vy

        self.life -= 1

    def draw(self):

        glow_circle(
            self.x,
            self.y,
            self.radius,
            self.color
        )


# =========================================================
# PLAYER
# =========================================================

class Player:

    def __init__(self):

        self.x = WIDTH // 2
        self.y = HEIGHT // 2

        self.radius = 18

        # -------------------------------------------------
        # BASE VALUES
        # -------------------------------------------------

        self.max_hp = 100
        self.hp = 100

        self.damage = 18
        self.speed = 5.2

        self.fire_delay = 8

        self.dash_max = 70

        self.crit = 0.0

        self.multishot = 0

        # -------------------------------------------------
        # TIMERS
        # -------------------------------------------------

        self.fire_timer = 0
        self.dash_timer = 0
        self.dash_time = 0
        self.invincible = 0

        self.angle = 0

        self.coins = 0

        # -------------------------------------------------
        # APPLY SAVED UPGRADES
        # -------------------------------------------------

        self.refresh_stats(
            full_heal=True
        )

    # =====================================================
    # REFRESH ALL UPGRADE STATS
    # =====================================================

    def refresh_stats(
        self,
        full_heal=False
    ):

        old_max_hp = getattr(
            self,
            "max_hp",
            100
        )

        old_hp = getattr(
            self,
            "hp",
            100
        )

        # -------------------------------------------------
        # MAX HP
        # Level 0 = 100
        # Level 1 = 120
        # Level 2 = 140
        # -------------------------------------------------

        self.max_hp = (
            100 +
            save_data["upgrade_hp"] * 20
        )

        # -------------------------------------------------
        # DAMAGE
        # Level 0 = 18
        # Level 1 = 25
        # Level 2 = 32
        # -------------------------------------------------

        self.damage = (
            18 +
            save_data["upgrade_damage"] * 7
        )

        # -------------------------------------------------
        # SPEED
        # -------------------------------------------------

        self.speed = (
            5.2 +
            save_data["upgrade_speed"] * 0.55
        )

        # -------------------------------------------------
        # FIRE RATE
        # Lower delay = faster shooting
        # -------------------------------------------------

        self.fire_delay = max(
            2,
            8 -
            save_data["upgrade_fire"]
        )

        # -------------------------------------------------
        # DASH
        # Lower cooldown = faster dash
        # -------------------------------------------------

        self.dash_max = max(
            20,
            70 -
            save_data["upgrade_dash"] * 7
        )

        # -------------------------------------------------
        # CRITICAL
        # -------------------------------------------------

        self.crit = min(
            0.60,
            save_data["upgrade_crit"] * 0.06
        )

        # -------------------------------------------------
        # MULTI SHOT
        #
        # 0 = 1 bullet
        # 1 = 3 bullets
        # 2 = 5 bullets
        # -------------------------------------------------

        self.multishot = min(
            2,
            save_data["upgrade_multishot"]
        )

        # -------------------------------------------------
        # HP UPDATE
        # -------------------------------------------------

        if full_heal:

            self.hp = self.max_hp

        else:

            hp_difference = (
                self.max_hp -
                old_max_hp
            )

            self.hp = old_hp + hp_difference

            self.hp = min(
                self.hp,
                self.max_hp
            )

    # =====================================================
    # UPDATE
    # =====================================================

    def update(self):

        keys = pygame.key.get_pressed()

        keyboard_dx = (
            keys[pygame.K_d] -
            keys[pygame.K_a]
        )

        keyboard_dy = (
            keys[pygame.K_s] -
            keys[pygame.K_w]
        )

        # THE GLITCH can temporarily scramble movement controls in offline mode.
        if time.time() < glitch_controls_until and boss is not None:
            keyboard_dx, keyboard_dy = keyboard_dy, -keyboard_dx

        # Keyboard controls remain available on PC.
        if keyboard_dx or keyboard_dy:
            dx = keyboard_dx
            dy = keyboard_dy
        else:
            # On mobile, use the virtual joystick.
            dx, dy = touch_move

        if dx or dy:

            length = math.hypot(
                dx,
                dy
            )

            if length > 0:
                dx /= length
                dy /= length

                speed = self.speed

                if self.dash_time > 0:
                    speed = 15

                # Joystick strength controls walking speed.
                if not (keyboard_dx or keyboard_dy):
                    strength = min(1.0, length)
                    self.x += dx * speed * strength
                    self.y += dy * speed * strength
                else:
                    self.x += dx * speed
                    self.y += dy * speed

        self.x = clamp_value(
            self.x,
            30,
            WIDTH - 30
        )

        self.y = clamp_value(
            self.y,
            80,
            HEIGHT - 30
        )

        mx, my = pygame.mouse.get_pos()

        # Keep mouse aiming on PC. On mobile, aim toward the current boss.
        if boss is not None and touch_joystick_active:
            self.angle = angle_to(
                self.x,
                self.y,
                boss.x,
                boss.y
            )
        else:
            self.angle = angle_to(
                self.x,
                self.y,
                mx,
                my
            )

        self.fire_timer = max(
            0,
            self.fire_timer - 1
        )

        self.dash_timer = max(
            0,
            self.dash_timer - 1
        )

        self.dash_time = max(
            0,
            self.dash_time - 1
        )

        self.invincible = max(
            0,
            self.invincible - 1
        )

    # =====================================================
    # SHOOT
    # =====================================================

    def shoot(self):

        if self.fire_timer > 0:
            return []

        self.fire_timer = self.fire_delay

        result = []

        # -------------------------------------------------
        # REAL MULTI SHOT
        #
        # 0 -> 1
        # 1 -> 3
        # 2 -> 5
        # -------------------------------------------------

        bullet_count = (
            1 +
            self.multishot * 2
        )

        # Wider spread so bullets are clearly separated

        if bullet_count == 1:

            spreads = [0.0]

        elif bullet_count == 3:

            spreads = [
                -0.24,
                0.0,
                0.24
            ]

        else:

            spreads = [
                -0.42,
                -0.21,
                0.0,
                0.21,
                0.42
            ]

        for spread in spreads:

            a = self.angle + spread

            damage = self.damage

            # Critical hit

            if random.random() < self.crit:

                damage *= 2

            result.append(
                Projectile(

                    self.x,
                    self.y,

                    math.cos(a) * 13,
                    math.sin(a) * 13,

                    damage,

                    YELLOW,

                    False,

                    100,

                    5
                )
            )

        return result

    # =====================================================
    # DASH
    # =====================================================

    def dash(self):

        if self.dash_timer <= 0:

            self.dash_timer = self.dash_max

            self.dash_time = 8

            self.invincible = 14

    # =====================================================
    # TAKE DAMAGE
    # =====================================================

    def damage_player(self, amount):

        if self.invincible > 0:
            return

        self.hp -= amount

        self.invincible = 15

    # =====================================================
    # DRAW
    # =====================================================

    def draw(self):

        if (
            self.invincible > 0
            and
            (self.invincible // 2) % 2 == 0
        ):

            return

        skin_code = (feature_dashboard_data.get('equipped_skin', 'NEON') if 'feature_dashboard_data' in globals() else 'NEON')
        skin_color = {'NEON': CYAN, 'VOLT': YELLOW, 'VOID': PURPLE, 'OVERLORD': PINK}.get(skin_code, CYAN)
        glow_circle(
            self.x,
            self.y,
            self.radius,
            skin_color
        )

        gx = (
            self.x +
            math.cos(self.angle) * 30
        )

        gy = (
            self.y +
            math.sin(self.angle) * 30
        )

        pygame.draw.line(
            screen,
            WHITE,
            (
                self.x,
                self.y
            ),
            (
                gx,
                gy
            ),
            6
        )


# =========================================================
# ENEMY
# =========================================================

class Enemy:

    def __init__(self, kind):

        difficulty = get_difficulty()

        side = random.choice([
            "top",
            "bottom",
            "left",
            "right"
        ])

        if side == "top":

            self.x = random.randint(
                30,
                WIDTH - 30
            )

            self.y = -30

        elif side == "bottom":

            self.x = random.randint(
                30,
                WIDTH - 30
            )

            self.y = HEIGHT + 30

        elif side == "left":

            self.x = -30

            self.y = random.randint(
                80,
                HEIGHT - 30
            )

        else:

            self.x = WIDTH + 30

            self.y = random.randint(
                80,
                HEIGHT - 30
            )

        stats = {

            "normal": (
                55,
                1.8,
                15,
                18,
                RED,
                14
            ),

            "fast": (
                30,
                3.2,
                10,
                13,
                PINK,
                18
            ),

            "tank": (
                110,
                1.25,
                22,
                25,
                PURPLE,
                28
            ),

            "shooter": (
                45,
                1.1,
                8,
                17,
                ORANGE,
                22
            ),

            "exploder": (
                70,
                2.1,
                30,
                19,
                YELLOW,
                30
            )
        }

        (
            hp,
            speed,
            damage,
            radius,
            color,
            coins
        ) = stats[kind]

        self.hp = int(
            hp *
            difficulty["enemy_hp"]
        )

        self.speed = (
            speed *
            difficulty["enemy_speed"]
        )

        self.damage = int(
            damage *
            difficulty["enemy_damage"]
        )

        self.radius = radius

        self.color = color

        self.coins = int(
            coins *
            difficulty["reward"]
        )

        self.kind = kind

        self.max_hp = self.hp

        self.timer = random.randint(
            40,
            100
        )

    def update(self):

        dx = player.x - self.x
        dy = player.y - self.y

        dist = math.hypot(
            dx,
            dy
        )

        if dist > 0:

            nx = dx / dist
            ny = dy / dist

            if self.kind == "shooter":

                if dist > 300:

                    self.x += (
                        nx *
                        self.speed
                    )

                    self.y += (
                        ny *
                        self.speed
                    )

                elif dist < 220:

                    self.x -= (
                        nx *
                        self.speed
                    )

                    self.y -= (
                        ny *
                        self.speed
                    )

            else:

                self.x += (
                    nx *
                    self.speed
                )

                self.y += (
                    ny *
                    self.speed
                )

        self.timer -= 1

        if (
            self.kind == "shooter"
            and
            self.timer <= 0
        ):

            self.timer = 115

            a = angle_to(
                self.x,
                self.y,
                player.x,
                player.y
            )

            enemy_bullets.append(
                Projectile(

                    self.x,
                    self.y,

                    math.cos(a) * 5,
                    math.sin(a) * 5,

                    self.damage,

                    ORANGE,

                    True
                )
            )

        if (
            dist <
            self.radius +
            player.radius
            and
            self.timer <= 0
        ):

            player.damage_player(
                self.damage
            )

            self.timer = 45

    def draw(self):

        glow_circle(
            self.x,
            self.y,
            self.radius,
            self.color
        )


# =========================================================
# BOSSES
# =========================================================

BOSSES = [

    {
        "name": "NEON OVERLORD",
        "hp": 1300,
        "color": PURPLE,
        "reward": 300,
        "radius": 55
    },

    {
        "name": "CYBER TITAN",
        "hp": 2500,
        "color": RED,
        "reward": 500,
        "radius": 65
    },

    {
        "name": "THE NEON KING",
        "hp": 4500,
        "color": CYAN,
        "reward": 750,
        "radius": 72
    },

    {
        "name": "VOID REAPER",
        "hp": 6500,
        "color": (110, 40, 255),
        "reward": 1100,
        "radius": 78
    },

    {
        "name": "NEON DESTROYER",
        "hp": 9000,
        "color": ORANGE,
        "reward": 1600,
        "radius": 85
    },

    {
        "name": "FINAL OMEGA",
        "hp": 13000,
        "color": PINK,
        "reward": 2500,
        "radius": 95
    }
]


# =========================================================
# OFFLINE BOSSES - independent from ONLINE/RANKED bosses
# =========================================================
OFFLINE_BOSSES = [
    {"name":"CYBER PHANTOM", "hp":3200, "color":PURPLE, "reward":450, "radius":52},
    {"name":"NEON COLOSSUS", "hp":5200, "color":RED, "reward":700, "radius":88},
    {"name":"VOID QUEEN", "hp":7000, "color":(110,40,255), "reward":950, "radius":66},
    {"name":"ROGUE AI", "hp":8500, "color":CYAN, "reward":1200, "radius":60},
    {"name":"NEON DRAGON", "hp":10500, "color":ORANGE, "reward":1550, "radius":74},
    {"name":"THE GLITCH", "hp":12500, "color":PINK, "reward":1850, "radius":62},
    {"name":"THE EXECUTOR", "hp":14500, "color":RED, "reward":2200, "radius":58},
    {"name":"OMEGA CORE", "hp":18000, "color":YELLOW, "reward":3000, "radius":92},
]

glitch_controls_until = 0.0

# Season 2 is OFFLINE ONLY. Online/Ranked uses BOSSES in its own code path.
OFFLINE_SEASON = 1
SEASON2_BOSSES = [
    {"name":"RADIOACTIVE BEAST", "hp":12500, "color":(110,255,80), "reward":2600, "radius":62},
    {"name":"CYBER SPIDER", "hp":14500, "color":(180,70,255), "reward":2900, "radius":76},
    {"name":"DARK MATTER", "hp":17000, "color":(35,35,80), "reward":3300, "radius":68},
    {"name":"MAGNETRON", "hp":19500, "color":(70,180,255), "reward":3700, "radius":72},
    {"name":"FROZEN TITAN", "hp":22000, "color":(120,220,255), "reward":4100, "radius":90},
    {"name":"THE WATCHER", "hp":24500, "color":(255,80,180), "reward":4500, "radius":66},
    {"name":"HELLFIRE ENGINE", "hp":27500, "color":(255,100,40), "reward":5000, "radius":94},
    {"name":"NEON APOCALYPSE", "hp":33000, "color":(255,40,90), "reward":7000, "radius":105},
]

SEASON3_BOSSES = [
    {"name":"BLOODBYTE", "hp":22000, "color":(255,55,90), "reward":6000, "radius":64},
    {"name":"THE ABYSS", "hp":25000, "color":(55,45,120), "reward":6800, "radius":72},
    {"name":"WAR MACHINE X", "hp":28500, "color":(180,190,205), "reward":7600, "radius":92},
    {"name":"THE INFINITE EYE", "hp":31500, "color":(255,80,190), "reward":8500, "radius":68},
    {"name":"TIME BREAKER", "hp":35000, "color":(90,220,255), "reward":9500, "radius":70},
    {"name":"MUTATION", "hp":39000, "color":(180,70,255), "reward":10500, "radius":82},
    {"name":"DIMENSION ZERO", "hp":44000, "color":(70,120,255), "reward":12000, "radius":76},
    {"name":"ETERNITY CORE", "hp":52000, "color":(255,40,100), "reward":18000, "radius":108},
]

def get_offline_bosses():
    if OFFLINE_SEASON == 1:
        return OFFLINE_BOSSES
    if OFFLINE_SEASON == 2:
        return SEASON2_BOSSES
    return SEASON3_BOSSES

def offline_season_name():
    return f"SEASON {OFFLINE_SEASON}"


class Boss:

    def __init__(self, index):
        data = get_offline_bosses()[index]
        difficulty = get_difficulty()
        self.index = index
        self.season = OFFLINE_SEASON
        self.name = data["name"]
        self.max_hp = int(data["hp"] * difficulty["boss_hp"])
        self.hp = self.max_hp
        self.color = data["color"]
        self.reward = int(data["reward"] * difficulty["reward"])
        self.radius = data["radius"]
        self.x = WIDTH / 2
        self.y = 130
        self.speed = (1.35 + index * 0.10) * difficulty["enemy_speed"]
        self.attack_timer = 48
        self.special_timer = 130
        self.hazard_timer = 0
        self.teleport_timer = 115
        self.clone_timer = 0
        self.clones = []
        self.parts = []
        self.rotation = 0.0
        self.stage = 0
        self.last_player_pos = (player.x, player.y)
        self.glitch_timer = 0
        self.missiles = []

        if self.season == 1 and self.index == 1:
            self.parts = [
                {"name":"HEAD","ox":0,"oy":-55,"r":30,"mult":1.15},
                {"name":"LEFT HAND","ox":-105,"oy":35,"r":28,"mult":0.75},
                {"name":"RIGHT HAND","ox":105,"oy":35,"r":28,"mult":0.75},
                {"name":"CORE","ox":0,"oy":25,"r":48,"mult":1.0},
            ]

    def phase(self):
        ratio = self.hp / max(1, self.max_hp)
        return 1 if ratio > 0.66 else (2 if ratio > 0.33 else 3)

    def _bullet(self, angle, speed, damage, color=None, life=150, radius=6):
        difficulty = get_difficulty()
        enemy_bullets.append(Projectile(
            self.x, self.y, math.cos(angle)*speed, math.sin(angle)*speed,
            int(damage*difficulty["boss_damage"]), color or self.color, True, life, radius))

    def _targeted(self, count=3, spread=0.13, speed=5.2, damage=12, predicted=False):
        if predicted:
            px, py = player.x, player.y
            # Small prediction from the player's recent movement; this is intentionally bounded.
            vx = player.x - self.last_player_pos[0]
            vy = player.y - self.last_player_pos[1]
            px += clamp_value(vx * 7.0, -90, 90)
            py += clamp_value(vy * 7.0, -90, 90)
            base = angle_to(self.x, self.y, px, py)
        else:
            base = angle_to(self.x, self.y, player.x, player.y)
        mid=(count-1)/2
        for i in range(count):
            self._bullet(base+(i-mid)*spread, speed, damage, RED)

    def _ring(self, count, speed, damage, offset=0.0):
        for i in range(count):
            a=offset+i*math.tau/count
            self._bullet(a,speed,damage,self.color)

    def hit_test(self, bx, by):
        if not (self.season == 1 and self.index == 1):
            return math.hypot(bx-self.x, by-self.y) < self.radius
        for part in self.parts:
            px=self.x+part["ox"]; py=self.y+part["oy"]
            if math.hypot(bx-px,by-py) < part["r"]:
                return True
        return False

    def take_damage(self, damage, bx=None, by=None):
        if self.season == 1 and self.index == 1 and bx is not None and by is not None:
            for part in self.parts:
                px=self.x+part["ox"]; py=self.y+part["oy"]
                if math.hypot(bx-px,by-py) < part["r"]:
                    damage *= part["mult"]
                    break
        self.hp -= damage

    def update(self):
        global glitch_controls_until
        difficulty=get_difficulty()
        ph=self.phase()
        self.stage=ph
        self.attack_timer-=1
        self.special_timer-=1
        self.hazard_timer=max(0,self.hazard_timer-1)
        self.teleport_timer-=1
        self.clone_timer=max(0,self.clone_timer-1)
        self.rotation += 0.045 + ph*0.008

        dx=player.x-self.x; dy=player.y-self.y
        dist=max(0.001,math.hypot(dx,dy))

        # ================= SEASON 2 BOSS AI =================
        # These mechanics are intentionally stronger than Season 1.
        if self.season == 2:
            if self.index == 0:  # RADIOACTIVE BEAST: toxic zones + enraged rush
                if self.attack_timer <= 0:
                    self.attack_timer = max(20, 48 - ph*6)
                    self._targeted(3+ph, 0.12, 6.2+ph*0.7, 15+ph*3)
                if self.hazard_timer <= 0:
                    self.hazard_timer = max(35, 70-ph*8)
                    self.missiles.append([random.randint(90,WIDTH-90), random.randint(150,HEIGHT-80), 0,0,90])
                if dist > 170:
                    self.x += dx/dist*self.speed*(1.45 if ph>=2 else 1.2)
                    self.y += dy/dist*self.speed*(1.45 if ph>=2 else 1.2)
                if ph >= 3 and dist < 155 and self.hazard_timer <= 0:
                    player.damage_player(int(12*difficulty["boss_damage"])); self.hazard_timer=28
            elif self.index == 1:  # CYBER SPIDER: web barriers + minions
                if self.attack_timer <= 0:
                    self.attack_timer=max(22,52-ph*7)
                    self._ring(10+ph*3,4.0+ph*.35,12+ph*2,self.rotation)
                if self.special_timer <= 0:
                    self.special_timer=max(65,115-ph*12)
                    for _ in range(ph+1): enemies.append(Enemy(random.choice(["fast","normal","shooter"])))
                    self.missiles.append([random.randint(100,WIDTH-100), random.randint(130,HEIGHT-100), 1,1,100])
            elif self.index == 2:  # DARK MATTER: darkness + clones
                if self.attack_timer <= 0:
                    self.attack_timer=max(21,50-ph*7)
                    self._ring(12+ph*4,4.3+ph*.4,13+ph*2,self.rotation)
                    self._targeted(3+ph,0.14,6.0,15+ph*2)
                if self.clone_timer <= 0:
                    self.clones=[]
                    for a in range(2+ph): self.clones.append((random.randint(100,WIDTH-100),random.randint(130,HEIGHT-100)))
                    self.clone_timer=max(55,100-ph*12)
            elif self.index == 3:  # MAGNETRON: pulls player/projectiles
                if self.attack_timer <= 0:
                    self.attack_timer=max(20,46-ph*6)
                    self._ring(14+ph*3,4.1+ph*.45,14+ph*2,self.rotation)
                if ph >= 2 and dist > 140:
                    self.x += dx/dist*self.speed*0.9; self.y += dy/dist*self.speed*0.9
                    if dist < 360:
                        player.x += dx/dist*(1.5+ph*.5); player.y += dy/dist*(1.5+ph*.5)
            elif self.index == 4:  # FROZEN TITAN: slowing arena + ice waves
                if self.attack_timer <= 0:
                    self.attack_timer=max(22,52-ph*7)
                    self._ring(8+ph*2,3.8+ph*.5,16+ph*3,self.rotation)
                    self._targeted(2+ph,0.16,5.8,16+ph*3)
                if self.hazard_timer <= 0:
                    self.hazard_timer=max(35,75-ph*8)
                    if dist < 300: player.damage_player(int(7*difficulty["boss_damage"]))
            elif self.index == 5:  # THE WATCHER: tracking laser + gaze zones
                if self.attack_timer <= 0:
                    self.attack_timer=max(18,42-ph*6)
                    self._targeted(4+ph,0.07,6.5+ph*.5,17+ph*3,True)
                if self.special_timer <= 0:
                    self.special_timer=max(55,105-ph*10)
                    self.missiles.append([player.x,player.y,0,0,70])
                    if ph >= 2: self._ring(10+ph*2,4.8,13,self.rotation+.2)
            elif self.index == 6:  # HELLFIRE ENGINE: missile barrages + core zones
                if self.attack_timer <= 0:
                    self.attack_timer=max(18,44-ph*6)
                    base=angle_to(self.x,self.y,player.x,player.y)
                    for off in (-.18,-.09,0,.09,.18): self._bullet(base+off,7.0+ph*.5,18+ph*3,ORANGE,150,8)
                if self.special_timer <= 0:
                    self.special_timer=max(60,110-ph*10)
                    for _ in range(2+ph): enemies.append(Enemy(random.choice(["tank","shooter","exploder"])))
            elif self.index == 7:  # NEON APOCALYPSE: combines Season 1 mechanics
                if self.attack_timer <= 0:
                    self.attack_timer=max(15,38-ph*5)
                    self._ring(16+ph*4,4.5+ph*.5,18+ph*3,self.rotation)
                    self._targeted(5+ph,0.09,7.0,20+ph*3,True)
                if self.special_timer <= 0:
                    self.special_timer=max(50,90-ph*9)
                    self.clones=[(random.randint(100,WIDTH-100),random.randint(130,HEIGHT-100)) for _ in range(2+ph)]
                    for _ in range(2+ph): enemies.append(Enemy(random.choice(["fast","shooter","tank","exploder"])))
            self.last_player_pos=(player.x,player.y)

        # ================= SEASON 3 BOSS AI =================
        # Final current season: substantially harder than Season 2.
        if self.season == 3:
            if self.index == 0:  # BLOODBYTE
                if self.attack_timer <= 0:
                    self.attack_timer=max(12,34-ph*5)
                    self._targeted(5+ph,0.10,7.0+ph*.8,22+ph*4,True)
                    if ph >= 2: self._ring(12+ph*3,4.8+ph*.4,15+ph*3,self.rotation)
                if self.teleport_timer <= 0 and ph >= 2:
                    self.x=random.randint(100,WIDTH-100); self.y=random.randint(125,HEIGHT-130)
                    self.teleport_timer=max(35,70-ph*8)
            elif self.index == 1:  # THE ABYSS
                if self.attack_timer <= 0:
                    self.attack_timer=max(13,36-ph*5)
                    self._ring(14+ph*4,4.6+ph*.5,18+ph*3,self.rotation)
                    self._targeted(4+ph,0.12,6.8,20+ph*3)
                if self.hazard_timer <= 0:
                    self.hazard_timer=max(25,50-ph*5)
                    if math.hypot(player.x-WIDTH/2,player.y-HEIGHT/2) > 210-ph*25:
                        player.damage_player(int((10+ph*4)*difficulty["boss_damage"]))
            elif self.index == 2:  # WAR MACHINE X
                if self.attack_timer <= 0:
                    self.attack_timer=max(11,31-ph*5)
                    base=angle_to(self.x,self.y,player.x,player.y)
                    for off in (-.28,-.14,0,.14,.28):
                        self._bullet(base+off,7.2+ph*.5,20+ph*4,ORANGE,150,8)
                    if ph >= 2: self._ring(10+ph*2,4.2,15,self.rotation)
                if self.special_timer <= 0:
                    self.special_timer=max(45,85-ph*8)
                    for _ in range(ph): enemies.append(Enemy(random.choice(["tank","shooter","exploder"])))
            elif self.index == 3:  # THE INFINITE EYE
                if self.attack_timer <= 0:
                    self.attack_timer=max(10,29-ph*5)
                    self._targeted(6+ph,0.055,7.4+ph*.5,21+ph*4,True)
                    if ph >= 2: self._ring(10+ph*3,5.0,16,self.rotation)
                if self.special_timer <= 0:
                    self.special_timer=max(38,75-ph*7)
                    self.missiles.append([player.x,player.y,0,0,55])
            elif self.index == 4:  # TIME BREAKER
                if self.attack_timer <= 0:
                    self.attack_timer=max(10,30-ph*5)
                    self._ring(12+ph*3,3.5+ph*.8,18+ph*3,self.rotation)
                    self._targeted(4+ph,0.09,8.0,22+ph*4,True)
                if ph >= 2 and self.hazard_timer <= 0:
                    self.hazard_timer=max(25,48-ph*5)
                    # Brief forced movement makes the fight feel like time distortion.
                    player.x += (1 if int(time.time()*8)%2==0 else -1)*(10+ph*4)
                    player.y += (1 if int(time.time()*6)%2==0 else -1)*(7+ph*3)
            elif self.index == 5:  # MUTATION
                if self.attack_timer <= 0:
                    self.attack_timer=max(11,32-ph*5)
                    self._ring(13+ph*3,4.4+ph*.45,19+ph*3,self.rotation)
                    self._targeted(4+ph,0.13,7.0,21+ph*3)
                if self.special_timer <= 0:
                    self.special_timer=max(42,82-ph*8)
                    for _ in range(ph+1): enemies.append(Enemy(random.choice(["fast","normal","shooter"])))
            elif self.index == 6:  # DIMENSION ZERO
                if self.attack_timer <= 0:
                    self.attack_timer=max(10,28-ph*5)
                    self._ring(16+ph*4,4.7+ph*.5,20+ph*3,self.rotation)
                    self._targeted(5+ph,0.08,7.5,23+ph*4,True)
                if self.teleport_timer <= 0:
                    self.teleport_timer=max(40,80-ph*8)
                    self.x=random.randint(110,WIDTH-110); self.y=random.randint(125,HEIGHT-150)
            elif self.index == 7:  # ETERNITY CORE
                if self.attack_timer <= 0:
                    self.attack_timer=max(8,24-ph*4)
                    self._ring(20+ph*5,4.8+ph*.55,22+ph*4,self.rotation)
                    self._targeted(6+ph,0.065,8.0+ph*.5,25+ph*4,True)
                if self.special_timer <= 0:
                    self.special_timer=max(35,70-ph*7)
                    self.clones=[(random.randint(90,WIDTH-90),random.randint(120,HEIGHT-90)) for _ in range(2+ph)]
                    for _ in range(ph+1): enemies.append(Enemy(random.choice(["fast","shooter","tank","exploder"])))
            self.last_player_pos=(player.x,player.y)

        # Common movement; Omega Core stays fixed.
        if self.index != 7 or self.season == 2:

            if self.index == 0 and ph >= 2 and self.teleport_timer <= 0:
                self.x=random.randint(110,WIDTH-110); self.y=random.randint(125,HEIGHT-150)
                self.teleport_timer=max(65,120-ph*12)
            elif self.index in (4,6):
                if dist > (210 if self.index==6 else 250):
                    self.x += dx/dist*self.speed*(1.35 if ph>=2 else 1.0)
                    self.y += dy/dist*self.speed*(1.35 if ph>=2 else 1.0)
            elif self.index != 1:
                if dist>260:
                    self.x += dx/dist*self.speed
                    self.y += dy/dist*self.speed

        # Generic attack cadence, intensified by phase.
        if self.attack_timer<=0:
            self.attack_timer=max(25,62-self.index*2-ph*7)
            if self.index==0:
                self._targeted(2+ph,0.16,5.5+ph*0.7,10+ph*2)
                if ph>=2: self._ring(8+ph*2,3.2,7,self.rotation)
            elif self.index==1:
                self._ring(10+ph*2,3.2+ph*0.35,9,self.rotation)
                self._targeted(2+ph,0.18,5.0,11+ph*2)
            elif self.index==2:
                self._ring(12+ph*2,3.5+ph*0.4,9,self.rotation)
                self._targeted(3,0.22,5.3,13)
            elif self.index==3:
                self._targeted(3+ph,0.09,5.4+ph*0.6,13+ph*2,True)
                if ph>=2: self._targeted(3,0.20,6.0,10)
            elif self.index==4:
                base=angle_to(self.x,self.y,player.x,player.y)
                for off in (-0.10,0,0.10): self._bullet(base+off,7.0,15,ORANGE,120,8)
                if ph>=2: self._ring(6,3.0,8,self.rotation)
            elif self.index==5:
                self._ring(7+ph*2,4.0,8,self.rotation)
                self._targeted(2+ph,0.26,6.0,12)
                if ph>=2: glitch_controls_until=max(glitch_controls_until,time.time()+2.2)
            elif self.index==6:
                self._targeted(2+ph,0.08,5.0+ph*0.8,15+ph*3)
                # Heavy, readable melee warning ring around the boss.
                if dist < 185 and self.hazard_timer<=0:
                    player.damage_player(int((12+ph*6)*difficulty["boss_damage"])); self.hazard_timer=48
            elif self.index==7:
                self._ring(16+ph*4,3.2+ph*0.35,10,self.rotation)
                self._targeted(4+ph,0.10,5.8,14+ph*3)

        # Boss-specific specials.
        if self.index==0 and ph>=2 and self.clone_timer<=0:
            self.clones=[]
            for a in (0.0, math.pi*2/3, math.pi*4/3):
                self.clones.append((self.x+math.cos(a)*145,self.y+math.sin(a)*95))
            self.clone_timer=105 if ph==2 else 78

        if self.index==2:
            # Dangerous rotating ground sections.
            if self.hazard_timer<=0:
                self.hazard_timer=55 if ph==1 else 40
                for i in range(3+ph):
                    a=self.rotation+i*math.tau/(3+ph)
                    zx=WIDTH/2+math.cos(a)*250; zy=HEIGHT/2+math.sin(a)*170
                    if math.hypot(player.x-zx,player.y-zy)<75:
                        player.damage_player(int(7*difficulty["boss_damage"]))
            if self.special_timer<=0:
                self.special_timer=max(75,135-ph*12)
                for _ in range(ph):
                    enemies.append(Enemy(random.choice(["fast","normal","shooter"])))

        if self.index==4 and ph>=2:
            # Smaller arena: touching the inner boundary hurts.
            margin=105 if ph==2 else 145
            if not (margin<player.x<WIDTH-margin and 100+margin/2<player.y<HEIGHT-margin):
                if self.hazard_timer<=0:
                    player.damage_player(int(8*difficulty["boss_damage"])); self.hazard_timer=30

        if self.index==5 and self.special_timer<=0:
            self.special_timer=max(80,145-ph*15)
            if ph>=2:
                glitch_controls_until=max(glitch_controls_until,time.time()+2.5)
            # Fake bullets are harmless visual decoys mixed with real shots.
            for i in range(5+ph):
                a=random.random()*math.tau
                self.missiles.append([self.x,self.y,math.cos(a)*random.uniform(2,5),math.sin(a)*random.uniform(2,5),35])

        if self.index==6 and self.special_timer<=0:
            self.special_timer=max(80,150-ph*12)
            # A predictable melee charge: boss moves toward the player quickly.
            self.x += dx/dist * (75+ph*20)
            self.y += dy/dist * (75+ph*20)
            if math.hypot(player.x-self.x,player.y-self.y)<130:
                player.damage_player(int((18+ph*7)*difficulty["boss_damage"]))

        if self.index==7 and self.special_timer<=0:
            self.special_timer=max(70,125-ph*10)
            # Energy wave + missiles + minion control.
            self._ring(10+ph*3,5.0,12,self.rotation+0.2)
            for _ in range(ph): enemies.append(Enemy(random.choice(["fast","shooter","tank"])))

        self.last_player_pos=(player.x,player.y)

        # Keep boss on screen.
        self.x=clamp_value(self.x,self.radius+35,WIDTH-self.radius-35)
        self.y=clamp_value(self.y,110,HEIGHT-self.radius-45)

    def draw(self):
        ph=self.phase()
        # Arena effects.
        if self.season == 2:
            if self.index == 0:
                for x,y,_,_,life in self.missiles:
                    if life > 0: pygame.draw.circle(screen,(70,180,60),(int(x),int(y)),38,2)
            elif self.index == 1:
                for i in range(4+ph):
                    x=80+i*(WIDTH-160)/max(1,3+ph)
                    pygame.draw.line(screen,(170,60,240),(int(x),100),(int(x+80),HEIGHT-40),2)
            elif self.index == 2 and ph >= 2:
                overlay=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); overlay.fill((5,5,30,85 if ph==2 else 125)); screen.blit(overlay,(0,0))
            elif self.index == 3:
                pygame.draw.circle(screen,(50,150,255),(int(self.x),int(self.y)),220 if ph==1 else 280,2)
            elif self.index == 4:
                for i in range(5+ph):
                    yy=120+i*85
                    pygame.draw.line(screen,(120,220,255),(0,yy),(WIDTH,yy),3)
            elif self.index == 5:
                pygame.draw.line(screen,(255,60,170),(int(self.x),int(self.y)),(int(player.x),int(player.y)),5)
            elif self.index == 6:
                for i in range(3+ph):
                    pygame.draw.circle(screen,(255,80,30),(WIDTH//2,HEIGHT//2),80+i*55,3)
            elif self.index == 7:
                pygame.draw.circle(screen,(255,40,90),(WIDTH//2,HEIGHT//2),260+ph*35,4)
        if self.season == 3:
            if self.index == 0:
                pygame.draw.circle(screen,(255,40,80),(int(self.x),int(self.y)),self.radius+18,3)
            elif self.index == 1:
                overlay=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA); overlay.fill((8,4,28,45+ph*18)); screen.blit(overlay,(0,0))
            elif self.index == 2:
                for r in (120,210,300): pygame.draw.circle(screen,(180,190,205),(int(self.x),int(self.y)),r,2)
            elif self.index == 3:
                pygame.draw.line(screen,(255,70,180),(int(self.x),int(self.y)),(int(player.x),int(player.y)),6)
            elif self.index == 4:
                for i in range(4+ph): pygame.draw.arc(screen,(80,220,255),(80+i*55,120+i*25,WIDTH-160-i*110,HEIGHT-190-i*50),self.rotation,self.rotation+2.2,3)
            elif self.index == 5:
                pygame.draw.circle(screen,(180,70,255),(int(self.x),int(self.y)),self.radius+25+ph*12,3)
            elif self.index == 6:
                for i in range(3+ph):
                    pygame.draw.line(screen,(70,120,255),(0,120+i*70),(WIDTH,120+i*70),2)
            elif self.index == 7:
                for r in (190,260,330,400): pygame.draw.circle(screen,(255,40,100),(WIDTH//2,HEIGHT//2),r+ph*12,3)
        if self.index==2:
            for i in range(3+ph):
                a=self.rotation+i*math.tau/(3+ph)
                zx=WIDTH/2+math.cos(a)*250; zy=HEIGHT/2+math.sin(a)*170
                pygame.draw.circle(screen,(75,30,110),(int(zx),int(zy)),48,3)
        if self.index==4 and ph>=2:
            margin=105 if ph==2 else 145
            pygame.draw.rect(screen,ORANGE,(margin,100+margin/2,WIDTH-2*margin,HEIGHT-(100+margin/2)-margin),3)
        if self.index==5 and ph>=2:
            for i in range(8):
                y=random.randint(90,HEIGHT-40)
                pygame.draw.line(screen,(90,20,90),(0,y),(WIDTH,y),1)

        # Main boss.
        glow_circle(self.x,self.y,self.radius,self.color)
        if self.season == 1 and self.index==1:
            for part in self.parts:
                px=self.x+part["ox"]; py=self.y+part["oy"]
                pygame.draw.circle(screen,self.color,(int(px),int(py)),part["r"])
                pygame.draw.circle(screen,WHITE,(int(px),int(py)),part["r"],2)
            pygame.draw.circle(screen,WHITE,(int(self.x),int(self.y)),48,2)
        elif self.index==7:
            for r in (self.radius+18,self.radius+35):
                pygame.draw.circle(screen,self.color,(int(self.x),int(self.y)),r,3)
            for a in (self.rotation,self.rotation+math.pi/2):
                pygame.draw.line(screen,self.color,(int(self.x-math.cos(a)*120),int(self.y-math.sin(a)*120)),(int(self.x+math.cos(a)*120),int(self.y+math.sin(a)*120)),4)
        else:
            pygame.draw.circle(screen,WHITE,(int(self.x),int(self.y)),self.radius,2)

        # Cyber Phantom clones.
        for cx,cy in self.clones:
            pygame.draw.circle(screen,PURPLE,(int(cx),int(cy)),self.radius//2,2)
            draw_text("DECOY",SMALL,PURPLE,int(cx),int(cy),True)

        # Glitch fake bullets.
        for m in self.missiles:
            pygame.draw.circle(screen,PINK,(int(m[0]),int(m[1])),4)

        width=720; x=(WIDTH-width)/2
        pygame.draw.rect(screen,(50,20,30),(x,20,width,22))
        pygame.draw.rect(screen,RED,(x,20,width*max(self.hp,0)/self.max_hp,22))
        draw_text(self.name,FONT,WHITE,WIDTH//2,65,True)
        draw_text(f"PHASE {ph} / 3",SMALL,self.color,WIDTH//2,88,True)


# =========================================================
# UPGRADES
# =========================================================

UPGRADES = [

    (
        "DAMAGE",
        "upgrade_damage",
        50
    ),

    (
        "SPEED",
        "upgrade_speed",
        65
    ),

    (
        "MAX HP",
        "upgrade_hp",
        60
    ),

    (
        "FIRE RATE",
        "upgrade_fire",
        90
    ),

    (
        "DASH",
        "upgrade_dash",
        85
    ),

    (
        "CRITICAL",
        "upgrade_crit",
        110
    ),

    (
        "MULTI SHOT",
        "upgrade_multishot",
        220
    )
]


def upgrade_cost(i):

    name, key, base = UPGRADES[i]

    return (
        base +
        save_data[key] *
        int(base * 0.65)
    )


def buy_upgrade(i):

    global player

    if i < 0 or i >= len(UPGRADES):
        return

    name, key, base = UPGRADES[i]

    # -----------------------------------------------------
    # MULTI SHOT MAX LEVEL = 2
    # -----------------------------------------------------

    if (
        key == "upgrade_multishot"
        and
        save_data[key] >= 2
    ):

        return

    cost = upgrade_cost(i)

    if save_data["coins"] < cost:
        return

    # -----------------------------------------------------
    # PAY
    # -----------------------------------------------------

    save_data["coins"] -= cost

    # -----------------------------------------------------
    # LEVEL UP
    # -----------------------------------------------------

    save_data[key] += 1

    # -----------------------------------------------------
    # APPLY IMMEDIATELY
    # -----------------------------------------------------

    player.refresh_stats()

    # -----------------------------------------------------
    # HP UPGRADE:
    # Fill HP completely after buying Max HP
    # -----------------------------------------------------

    if key == "upgrade_hp":

        player.hp = player.max_hp

    save_game()

    print(
        f"UPGRADE: {name} -> "
        f"LV {save_data[key]}"
    )


# =========================================================
# LOBBY
# =========================================================

def draw_lobby():

    screen.fill(DARK)

    draw_text(
        "NEON LOBBY",
        HUGE,
        CYAN,
        WIDTH // 2,
        50,
        True
    )

    draw_text(
        "MAHDI STUDIO",
        BIG,
        PURPLE,
        WIDTH // 2,
        105,
        True
    )

    draw_text(
        f"COINS: {save_data['coins']}",
        BIG,
        YELLOW,
        WIDTH // 2,
        145,
        True
    )

    if save_data.get("story_complete", False):
        draw_text("STORY COMPLETE - PROGRESS SAVED", SMALL, GREEN, WIDTH // 2, 178, True)

    draw_text(f"TOKENS: {save_data.get('tokens', 0)} / {TOKEN_CAP}", SMALL, ORANGE, WIDTH - 165, 35, True)

    # -----------------------------------------------------
    # BOSS PANEL
    # -----------------------------------------------------

    pygame.draw.rect(
        screen,
        PANEL,
        (
            55,
            180,
            470,
            205
        ),
        border_radius=12
    )

    pygame.draw.rect(
        screen,
        CYAN,
        (
            55,
            180,
            470,
            205
        ),
        2,
        border_radius=12
    )

    offline_bosses = get_offline_bosses()

    if current_boss < len(offline_bosses):

        data = offline_bosses[current_boss]

        draw_text(
            f"{offline_season_name()}  •  BOSS {current_boss + 1} / 8",
            FONT,
            PINK,
            290,
            205,
            True
        )

        draw_text(
            data["name"],
            BIG,
            data["color"],
            290,
            250,
            True
        )

        diff = get_difficulty()

        boss_hp = int(
            data["hp"] *
            diff["boss_hp"]
        )

        draw_text(
            f"HP: {boss_hp}",
            SMALL,
            WHITE,
            290,
            300,
            True
        )

        draw_text(
            (
                f"REWARD: "
                f"{int(data['reward'] * diff['reward'])} COINS"
            ),
            SMALL,
            YELLOW,
            290,
            330,
            True
        )

        draw_text(
            "ENTER = FIGHT",
            FONT,
            GREEN,
            290,
            360,
            True
        )

    else:

        draw_text(
            f"{offline_season_name()} COMPLETE!",
            BIG,
            GREEN,
            290,
            270,
            True
        )

    # -----------------------------------------------------
    # UPGRADES
    # -----------------------------------------------------

    draw_text(
        "UPGRADES",
        FONT,
        CYAN,
        570,
        165
    )

    for i, (
        name,
        key,
        base
    ) in enumerate(UPGRADES):

        col = i % 2
        row = i // 2

        x = (
            570 +
            col * 250
        )

        y = (
            200 +
            row * 42
        )

        level = save_data[key]

        if (
            key == "upgrade_multishot"
            and
            level >= 2
        ):

            price = "MAX"

        else:

            price = (
                f"{upgrade_cost(i)} C"
            )

        draw_text(
            f"{i + 1}. {name}",
            SMALL,
            WHITE,
            x,
            y
        )

        draw_text(
            f"LV.{level} [{price}]",
            SMALL,
            YELLOW,
            x,
            y + 19
        )

    # -----------------------------------------------------
    # PLAYER BUILD PANEL
    # -----------------------------------------------------

    panel_x = max(835, WIDTH - 340)
    panel_y = 145
    panel_w = 285
    panel_h = 505

    pygame.draw.rect(
        screen,
        PANEL,
        (panel_x, panel_y, panel_w, panel_h),
        border_radius=14
    )

    pygame.draw.rect(
        screen,
        GREEN,
        (panel_x, panel_y, panel_w, panel_h),
        2,
        border_radius=14
    )

    draw_text(
        "PLAYER BUILD",
        FONT,
        GREEN,
        panel_x + panel_w // 2,
        panel_y + 28,
        True
    )

    draw_text(
        "UPGRADE TABLE",
        SMALL,
        WHITE,
        panel_x + panel_w // 2,
        panel_y + 54,
        True
    )

    # Every upgrade gets its own row in the table.
    # The rows below include DASH and MULTI SHOT too.

    def draw_level_dots(label, level, y, value, accent):
        draw_text(
            label,
            SMALL,
            WHITE,
            panel_x + 20,
            y
        )

        draw_text(
            f"LV.{level}",
            SMALL,
            accent,
            panel_x + panel_w - 55,
            y
        )

        dot_start_x = panel_x + 22
        dot_y = y + 24

        # Five visual level slots: filled = unlocked,
        # hollow = locked.
        for dot in range(5):
            cx = dot_start_x + dot * 42
            if dot < min(level, 5):
                pygame.draw.circle(
                    screen,
                    accent,
                    (cx, dot_y),
                    7
                )
            else:
                pygame.draw.circle(
                    screen,
                    accent,
                    (cx, dot_y),
                    7,
                    2
                )

        draw_text(
            value,
            SMALL,
            accent,
            panel_x + panel_w - 58,
            dot_y,
            True
        )

    # All 7 upgrades now have their own level dots.
    draw_level_dots(
        "DAMAGE",
        save_data["upgrade_damage"],
        panel_y + 82,
        f"{player.damage}",
        PINK
    )

    draw_level_dots(
        "MAX HP",
        save_data["upgrade_hp"],
        panel_y + 137,
        f"{player.max_hp}",
        CYAN
    )

    draw_level_dots(
        "SPEED",
        save_data["upgrade_speed"],
        panel_y + 192,
        f"{player.speed:.1f}",
        GREEN
    )

    draw_level_dots(
        "FIRE RATE",
        save_data["upgrade_fire"],
        panel_y + 247,
        f"{player.fire_delay}",
        YELLOW
    )

    draw_level_dots(
        "DASH",
        save_data["upgrade_dash"],
        panel_y + 302,
        f"{player.dash_max}",
        ORANGE
    )

    draw_level_dots(
        "CRITICAL",
        save_data["upgrade_crit"],
        panel_y + 357,
        f"{int(player.crit * 100)}%",
        PURPLE
    )

    draw_level_dots(
        "MULTI SHOT",
        save_data["upgrade_multishot"],
        panel_y + 412,
        f"{1 + player.multishot * 2}B",
        CYAN
    )

    # -----------------------------------------------------
    # STORY SEASON SELECT
    # -----------------------------------------------------
    if save_data.get("story_complete", False):
        draw_text("REPLAY SEASON", SMALL, ORANGE, 55, 390)
        for season_num, bx in enumerate((55, 205, 355), start=1):
            btn = pygame.Rect(bx, 400, 130, 42)
            active = OFFLINE_SEASON == season_num
            pygame.draw.rect(screen, GREEN if active else ORANGE, btn, border_radius=8)
            draw_text(f"SEASON {season_num}", SMALL, DARK, btn.centerx, btn.centery, True)
        draw_text("F1 / F2 / F3 = SELECT SEASON", SMALL, WHITE, 55, 450)

    # -----------------------------------------------------
    # ONLINE
    # -----------------------------------------------------
    online_btn = pygame.Rect(55, 605, 225, 45)
    ranked_btn = pygame.Rect(300, 605, 225, 45)
    features_btn = pygame.Rect(545, 605, 225, 45)
    pygame.draw.rect(screen, CYAN, online_btn, border_radius=9)
    pygame.draw.rect(screen, ORANGE, ranked_btn, border_radius=9)
    pygame.draw.rect(screen, PURPLE, features_btn, border_radius=9)
    draw_text("O / ONLINE NETWORK", SMALL, DARK, online_btn.centerx, online_btn.centery, True)
    draw_text("R / RANKED CO-OP", SMALL, DARK, ranked_btn.centerx, ranked_btn.centery, True)
    draw_text("F4 / FEATURE HUB", SMALL, WHITE, features_btn.centerx, features_btn.centery, True)

    # -----------------------------------------------------
    # MUSIC
    # -----------------------------------------------------

    # -----------------------------------------------------

    pygame.draw.rect(
        screen,
        PANEL,
        (
            55,
            420,
            470,
            170
        ),
        border_radius=12
    )

    pygame.draw.rect(
        screen,
        PURPLE,
        (
            55,
            420,
            470,
            170
        ),
        2,
        border_radius=12
    )

    draw_text(
        "MUSIC",
        FONT,
        PURPLE,
        75,
        415
    )

    if MUSIC_FILES:
        draw_text(
            f"{music_index + 1}. {MUSIC_NAMES[music_index]}",
            SMALL,
            WHITE,
            75,
            455
        )
    else:
        draw_text(
            "No music found - add songs to Music/",
            SMALL,
            RED,
            75,
            455
        )

    draw_text(
        "J = Previous",
        SMALL,
        CYAN,
        75,
        490
    )

    draw_text(
        "K = Play / Pause",
        SMALL,
        CYAN,
        75,
        515
    )

    draw_text(
        "L = Next",
        SMALL,
        CYAN,
        75,
        540
    )

    status = (
        "PLAYING"
        if music_enabled
        else
        "PAUSED"
    )

    draw_text(
        status,
        SMALL,
        (
            GREEN
            if music_enabled
            else RED
        ),
        370,
        515
    )

    # -----------------------------------------------------
    # CONTROLS
    # -----------------------------------------------------

    draw_text(
        "1-7 BUY UPGRADE",
        SMALL,
        CYAN,
        WIDTH // 2,
        610,
        True
    )

    draw_text(
        "S = SETTINGS",
        SMALL,
        ORANGE,
        WIDTH // 2,
        635,
        True
    )

    draw_text(
        "P = FULL RESET",
        SMALL,
        RED,
        WIDTH // 2,
        660,
        True
    )


# =========================================================
# SETTINGS
# =========================================================

def draw_settings():

    screen.fill(DARK)

    draw_text(
        "SETTINGS",
        HUGE,
        CYAN,
        WIDTH // 2,
        80,
        True
    )

    draw_text(
        "DIFFICULTY",
        BIG,
        WHITE,
        WIDTH // 2,
        190,
        True
    )

    diff = get_difficulty()

    draw_text(
        diff["name"],
        HUGE,
        diff["color"],
        WIDTH // 2,
        285,
        True
    )

    draw_text(
        "LEFT / RIGHT = CHANGE",
        FONT,
        WHITE,
        WIDTH // 2,
        365,
        True
    )

    draw_text(
        "ENTER = SAVE & LOBBY",
        FONT,
        GREEN,
        WIDTH // 2,
        400,
        True
    )

    draw_text(
        "ESC = BACK",
        FONT,
        YELLOW,
        WIDTH // 2,
        435,
        True
    )

    if save_data["difficulty"] == 0:

        draw_text(
            "Enemies and bosses are weaker.",
            SMALL,
            GREEN,
            WIDTH // 2,
            490,
            True
        )

    elif save_data["difficulty"] == 1:

        draw_text(
            "Standard NEON REVENGE difficulty.",
            SMALL,
            YELLOW,
            WIDTH // 2,
            490,
            True
        )

    else:

        draw_text(
            "Enemies and bosses are stronger.",
            SMALL,
            RED,
            WIDTH // 2,
            490,
            True
        )

    draw_text(
        "P = FULL RESET",
        SMALL,
        RED,
        WIDTH // 2,
        600,
        True
    )



# =========================================================
# ONLINE SYSTEM - PC
# =========================================================
# The game talks to the Render HTTP API.
# Set NEON_SERVER_URL to https://YOUR-SERVICE.onrender.com/api for online play.
NEON_SERVER_URL = os.environ.get("NEON_SERVER_URL", "https://neon-revenge.onrender.com/api")
ONLINE_SESSION_FILE = os.path.join(BASE_DIR, "online_session.json")

online_username = ""
online_token = ""
online_mode = "login"
online_focus = "username"
online_password = ""
online_message = ""
online_search = ""
online_results = []
online_pending = []
online_friends = []
online_rank_points = 0
online_room_invites = []
online_room_code_input = ""
online_room_mode = "1V1"
online_room = None
online_room_message = ""
online_profile = {}
online_profile_history = []
online_daily_mission = {}
online_profile_bio_edit = ""
online_profile_avatar_edit = 0
online_leaderboard = []
pvp_visual_players = {}
pvp_ping_ms = None
online_poll_started = False
online_poll_lock = threading.Lock()
pvp_x = 250.0
pvp_y = 380.0
pvp_hp = 100
pvp_angle = 0.0
pvp_last_send = 0.0
pvp_message = ""
online_match_busy = False
pvp_winner = None
# Persistent match connection: one WebSocket per player, instead of a new
# HTTPS request/thread for every movement update.
pvp_ws_thread = None
pvp_ws_running = False
pvp_ws_payload = None
pvp_ws_lock = threading.Lock()
pvp_ws_status = "DISCONNECTED"
pvp_ws_code = ""
admin_password_input = ''
admin_message = ''
admin_players = []
admin_unlocked = False
admin_focus = 'password'
admin_refresh_timer = 0.0
feature_dashboard_data = {}
feature_shop_items = []
feature_boss_data = {}
feature_clans = []
feature_message = ''
feature_admin_stats = {}
feature_clan_tag_input = ''
feature_clan_join_mode = False
admin_selected_player = ''


def online_request(action, **payload):
    data = {"action": action, **payload}
    try:
        body = json.dumps(data).encode("utf-8")
        request = urllib.request.Request(
            NEON_SERVER_URL,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(request, timeout=6.0) as response:
            raw = response.read().decode("utf-8")
        if not raw:
            return {"ok": False, "message": "No response from server."}
        return json.loads(raw)
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8")[:300]
        except Exception:
            detail = str(exc)
        return {"ok": False, "message": f"Server HTTP error {exc.code}: {detail}"}
    except Exception as exc:
        return {"ok": False, "message": f"Server unavailable: {exc}"}


def start_online_poll_thread():
    global online_poll_started
    with online_poll_lock:
        if online_poll_started:
            return
        online_poll_started = True

    def poll_loop():
        global online_pending, online_friends, online_room, online_room_invites, online_rank_points
        while True:
            time.sleep(1.5)
            if not online_token:
                continue
            try:
                result = online_request("pending", token=online_token)
                if result.get("ok"):
                    online_pending = result.get("pending", [])
                result = online_request("friends", token=online_token)
                if result.get("ok"):
                    online_friends = result.get("friends", [])
                    online_rank_points = int(result.get("rank_points", online_rank_points))
                result = online_request("room_invites", token=online_token)
                if result.get("ok"):
                    online_room_invites = result.get("invites", [])
                # During a match, the WebSocket is the live source of room state.
                if online_room and online_room.get("status") != "playing":
                    result = online_request("room_state", token=online_token, code=online_room.get("code", ""))
                    if result.get("ok"):
                        online_room.update(result)
                    elif result.get("room_closed"):
                        online_room = None
            except Exception:
                pass

    threading.Thread(target=poll_loop, daemon=True).start()


def online_login_or_register():
    global online_username, online_token, online_message, online_mode, online_rank_points

    username = online_username_input.strip()
    password = online_password_input

    if not username or not password:
        online_message = "Username and password are required."
        return

    if online_mode == "register":
        result = online_request("register", username=username, password=password)
    else:
        result = online_request("login", username=username, password=password)

    if result.get("ok"):
        online_username = result.get("username", username)
        online_token = result.get("token", "")
        online_message = "Welcome, " + online_username + "!"
        online_mode = "login"
        try:
            with open(ONLINE_SESSION_FILE, "w", encoding="utf-8") as f:
                json.dump({"username": online_username, "token": online_token}, f)
        except Exception:
            pass
        online_load_pending()
        start_online_poll_thread()
    else:
        online_message = result.get("message", "Online action failed.")


def online_search_players():
    global online_results, online_message
    if not online_token:
        online_message = "Login first."
        return
    query = online_search.strip()
    if not query:
        online_message = "Type a username to search."
        return
    result = online_request("search", token=online_token, query=query)
    if result.get("ok"):
        online_results = result.get("results", [])
        online_message = f"Found {len(online_results)} player(s)."
    else:
        online_message = result.get("message", "Search failed.")


def online_send_friend_request(target):
    global online_message
    result = online_request("friend_request", token=online_token, target=target)
    online_message = result.get("message", "Friend request sent.")


def online_accept_friend(target):
    global online_message
    result = online_request("accept_friend", token=online_token, username=target)
    online_message = result.get("message", "Friend request accepted.")
    if result.get("ok"):
        online_load_pending()


def online_decline_friend(target):
    global online_message
    result = online_request("decline_friend", token=online_token, username=target)
    online_message = result.get("message", "Friend request declined.")
    if result.get("ok"):
        online_load_pending()


def online_load_pending():
    global online_pending, online_message
    if not online_token:
        return
    result = online_request("pending", token=online_token)
    if result.get("ok"):
        online_pending = result.get("pending", [])
    else:
        online_message = result.get("message", "Could not load friend requests.")


def online_create_room(mode="1V1"):
    global online_room, online_room_message, pvp_x, pvp_y, pvp_hp, pvp_winner, online_room_mode
    online_room_mode = mode
    result = online_request("create_room", token=online_token, mode=mode)
    if result.get("ok"):
        online_room = {"code": result.get("code", ""), "status": "waiting", "mode": mode,
                       "max_players": result.get("max_players", 2), "min_players": result.get("min_players", 2), "host": online_username,
                       "players": {online_username: {"slot": 1, "team": 1, "hp": 100}}, "bullets": [], "winner_team": None}
        pvp_x, pvp_y, pvp_hp = 250.0, 300.0, 100
        pvp_winner = None
        online_room_message = "Room created. Invite your friends below."
    else:
        online_room_message = result.get("message", "Could not create room.")


def online_join_room(code=None):
    global online_room, online_room_message, pvp_x, pvp_y, pvp_hp, pvp_winner
    code = (code if code is not None else online_room_code_input).strip().upper()
    if not code:
        online_room_message = "Enter a room code."
        return
    result = online_request("join_room", token=online_token, code=code)
    if result.get("ok"):
        online_room = {"code": code, "status": "waiting", "mode": result.get("mode", "1V1"),
                       "max_players": result.get("max_players", 2), "min_players": result.get("min_players", 2), "host": "", "players": {}, "bullets": [], "winner_team": None}
        pvp_x, pvp_y, pvp_hp = 850.0, 300.0, 100
        pvp_winner = None
        online_room_message = "Joined room. Waiting for the host to start."
    else:
        online_room_message = result.get("message", "Could not join room.")


def online_invite_friend(target):
    global online_room_message
    if not online_room:
        return
    result = online_request("invite_to_room", token=online_token, code=online_room.get("code", ""), target=target)
    online_room_message = result.get("message", "Invite sent.")


def online_start_room():
    global online_room_message
    if not online_room:
        return
    result = online_request("start_room", token=online_token, code=online_room.get("code", ""))
    if result.get("ok"):
        online_room["status"] = "playing"
        online_room_message = "MATCH STARTED!"
    else:
        online_room_message = result.get("message", "Could not start match.")

def online_leave_room():
    global online_room, online_room_message
    if online_room and online_token:
        online_request("leave_room", token=online_token, code=online_room.get("code", ""))
    online_room = None
    online_room_message = ""


def update_pvp_local():
    global pvp_x, pvp_y, pvp_angle
    keys = pygame.key.get_pressed()
    dx = keys[pygame.K_d] - keys[pygame.K_a]
    dy = keys[pygame.K_s] - keys[pygame.K_w]
    if dx or dy:
        length = math.hypot(dx, dy)
        dx /= length
        dy /= length
        pvp_x += dx * player.speed
        pvp_y += dy * player.speed
    pvp_x = clamp_value(pvp_x, 35, WIDTH - 35)
    pvp_y = clamp_value(pvp_y, 100, HEIGHT - 35)
    mx, my = pygame.mouse.get_pos()
    pvp_angle = angle_to(pvp_x, pvp_y, mx, my)


def _pvp_ws_url():
    base = NEON_SERVER_URL.rstrip("/")
    if base.endswith("/api"):
        base = base[:-4]
    if base.startswith("https://"):
        base = "wss://" + base[len("https://"):]
    elif base.startswith("http://"):
        base = "ws://" + base[len("http://"):]
    return base + "/ws/match"


def _apply_pvp_snapshot(result, code):
    global online_room, pvp_hp, pvp_winner, pvp_message
    if not isinstance(result, dict):
        return
    if result.get("room_closed"):
        if online_room and online_room.get("code") == code:
            online_room = None
            pvp_message = "Room closed."
        return
    if not result.get("ok"):
        return
    if online_room and online_room.get("code") == code:
        online_room.update(result)
        me = result.get("players", {}).get(online_username)
        if me:
            pvp_hp = me.get("hp", pvp_hp)
        pvp_winner = result.get("winner", result.get("winner_team"))
        if result.get("status") == "finished":
            if result.get("mode") == "RANKED_COOP":
                pvp_message = result.get("coop_result", "MATCH FINISHED")
            else:
                pvp_message = "MATCH FINISHED"


def _pvp_ws_worker(code, token):
    global pvp_ws_running, pvp_ws_status, pvp_ws_thread, pvp_ping_ms
    if websocket is None:
        pvp_ws_status = "MISSING websocket-client"
        pvp_ws_running = False
        return
    url = _pvp_ws_url()
    while online_token == token and online_room and online_room.get("code") == code:
        ws = None
        try:
            pvp_ws_status = "CONNECTING"
            ws = websocket.create_connection(url, timeout=4, enable_multithread=True,
                                             origin="https://neon-revenge.onrender.com")
            ws.send(json.dumps({"action": "auth", "token": token}))
            auth_raw = ws.recv()
            auth_result = json.loads(auth_raw)
            if not auth_result.get("ok"):
                pvp_ws_status = "AUTH FAILED"
                break
            pvp_ws_status = "CONNECTED"
            next_send = time.monotonic()
            while online_token == token and online_room and online_room.get("code") == code:
                now = time.monotonic()
                if now < next_send:
                    time.sleep(min(0.004, next_send-now))
                    continue
                with pvp_ws_lock:
                    payload = dict(pvp_ws_payload) if pvp_ws_payload and pvp_ws_payload.get("code") == code else None
                if payload is None:
                    time.sleep(0.01)
                    next_send = time.monotonic() + (1.0/30.0)
                    continue
                sent_at = time.monotonic()
                ws.send(json.dumps(payload, separators=(",", ":")))
                raw = ws.recv()
                pvp_ping_ms = int((time.monotonic() - sent_at) * 1000)
                if raw:
                    _apply_pvp_snapshot(json.loads(raw), code)
                next_send = max(next_send + (1.0/30.0), time.monotonic())
        except Exception as exc:
            pvp_ws_status = "RECONNECTING: " + str(exc)[:90]
            time.sleep(1.0)
        finally:
            try:
                if ws:
                    ws.close()
            except Exception:
                pass
        if pvp_ws_status == "AUTH FAILED":
            break
    pvp_ws_status = "DISCONNECTED"
    pvp_ws_running = False
    pvp_ws_thread = None


def online_match_tick():
    global pvp_last_send, pvp_ws_thread, pvp_ws_running, pvp_ws_payload, pvp_ws_code, pvp_ws_status
    if not online_room or not online_token:
        return
    if websocket is None:
        pvp_ws_status = "Install websocket-client"
        return
    code = online_room.get("code", "")
    shoot = pygame.mouse.get_pressed()[0] or pygame.key.get_pressed()[pygame.K_SPACE]
    rs = ranked_stats() if online_room.get("mode") == "RANKED_COOP" else {
        "max_hp": player.max_hp, "damage": player.damage,
        "fire_delay": player.fire_delay, "crit": player.crit,
        "multishot": player.multishot, "speed": player.speed,
    }
    payload = dict(action="match_update", token=online_token, code=code,
                   x=pvp_x, y=pvp_y, angle=pvp_angle, shoot=bool(shoot),
                   max_hp=rs["max_hp"], damage=rs["damage"],
                   fire_delay=rs["fire_delay"], crit=rs["crit"],
                   multishot=rs["multishot"], speed=rs["speed"])
    with pvp_ws_lock:
        pvp_ws_payload = payload
    pvp_last_send = time.time()
    if not pvp_ws_running or pvp_ws_code != code:
        pvp_ws_code = code
        pvp_ws_running = True
        pvp_ws_thread = threading.Thread(target=_pvp_ws_worker, args=(code, online_token), daemon=True)
        pvp_ws_thread.start()

def admin_login():
    global admin_message, admin_unlocked, admin_players
    result = online_request('admin_login', token=online_token, admin_password=admin_password_input)
    if result.get('ok'):
        admin_unlocked = True
        admin_message = 'Developer access granted.'
        admin_load_players()
    else:
        admin_message = result.get('message', 'Access denied.')

def admin_load_players():
    global admin_players, admin_message, feature_admin_stats
    result = online_request('admin_players', token=online_token, admin_password=admin_password_input)
    if result.get('ok'):
        admin_players = result.get('players', [])
        admin_message = f'{len(admin_players)} players found.'
        stats=online_request('admin_feature_stats',token=online_token,admin_password=admin_password_input)
        feature_admin_stats=stats.get('stats',{}) if stats.get('ok') else {}
    else:
        admin_message = result.get('message', 'Could not load players.')

def admin_draw():
    screen.fill(DARK)
    draw_text('DEVELOPER PANEL', HUGE, CYAN, WIDTH//2, 45, True)
    draw_text('MAHDI STUDIO • PLAYER DATABASE', SMALL, PURPLE, WIDTH//2, 82, True)
    if not admin_unlocked:
        pygame.draw.rect(screen, PANEL, (WIDTH//2-300, 150, 600, 250), border_radius=14)
        draw_text('DEVELOPER PASSWORD', FONT, YELLOW, WIDTH//2, 195, True)
        r=pygame.Rect(WIDTH//2-220,225,440,48)
        pygame.draw.rect(screen,DARK,r,border_radius=7); pygame.draw.rect(screen,CYAN,r,2,border_radius=7)
        draw_text('*'*len(admin_password_input) if admin_password_input else 'Enter password', SMALL, WHITE if admin_password_input else (110,120,140), r.x+12,r.centery,False)
        b=pygame.Rect(WIDTH//2-100,295,200,48); pygame.draw.rect(screen,GREEN,b,border_radius=8); draw_text('UNLOCK',FONT,DARK,b.centerx,b.centery,True)
        draw_text(admin_message,SMALL,RED if 'denied' in admin_message.lower() or 'invalid' in admin_message.lower() else YELLOW,WIDTH//2,365,True)
    else:
        headers=[('ID',35),('USERNAME',85),('STATUS',250),('RANK',340),('RP',465),('PLAY TIME',545),('COINS',680),('XP',790),('SKIN',900)]
        for label,x in headers: draw_text(label,SMALL,CYAN,x,120)
        y=150
        for p in admin_players[:22]:
            draw_text(str(p.get('id','')),SMALL,WHITE,45,y)
            draw_text(p.get('username','?'),SMALL,WHITE,110,y)
            online=p.get('online',False)
            draw_text('ONLINE' if online else 'OFFLINE',SMALL,GREEN if online else (120,130,150),310,y)
            rp=int(p.get('rank_points',0) or 0)
            draw_text(rank_title(rp),SMALL,YELLOW,420,y)
            draw_text(str(rp),SMALL,WHITE,600,y)
            sec=int(p.get('play_seconds',0) or 0); h=sec//3600; mm=(sec%3600)//60
            draw_text(f'{h}h {mm:02d}m',SMALL,WHITE,710,y)
            draw_text(str(p.get('coins',0)),SMALL,YELLOW,680,y)
            draw_text(str(p.get('xp',0)),SMALL,CYAN,790,y)
            draw_text(str(p.get('equipped_skin','NEON'))[:12],SMALL,PINK,900,y)
            y+=23
        if admin_selected_player:
            draw_text('SELECTED: '+admin_selected_player+'  |  G: GRANT 100 COINS  |  B: RESET BOSS  |  S: ADVANCE SEASON',SMALL,ORANGE,WIDTH//2,625,True)
        if feature_admin_stats:
            draw_text(f"ECONOMY {feature_admin_stats.get('coins_in_circulation',0)} COINS  •  CLANS {feature_admin_stats.get('clans',0)}  •  COSMETICS {feature_admin_stats.get('cosmetics_owned',0)}",SMALL,PURPLE,WIDTH//2,600,True)
        b=pygame.Rect(850,650,150,40); pygame.draw.rect(screen,PURPLE,b,border_radius=7); draw_text('REFRESH',SMALL,WHITE,b.centerx,b.centery,True)
        draw_text(f'TOTAL PLAYERS: {len(admin_players)}',SMALL,YELLOW,45,660)
    draw_text('ESC = BACK',SMALL,WHITE,WIDTH-80,675,True)

def rank_title(points):
    points = int(points or 0)
    if points >= 15000:
        return "NEON MASTER"
    if points >= 9000:
        return "DIAMOND"
    if points >= 5000:
        return "PLATINUM"
    if points >= 2500:
        return "GOLD"
    if points >= 1000:
        return "SILVER"
    return "BRONZE"


def load_saved_online_session():
    global online_username, online_token, online_rank_points, online_message
    try:
        with open(ONLINE_SESSION_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
        token = saved.get("token", "")
        if not token:
            return
        result = online_request("resume", token=token)
        if result.get("ok"):
            online_username = result.get("username", saved.get("username", ""))
            online_token = token
            online_rank_points = int(result.get("rank_points", 0))
            online_message = "Welcome back, " + online_username + "!"
            start_online_poll_thread()
    except Exception:
        pass


def online_field_rect(name):
    if name == "username":
        return pygame.Rect(WIDTH // 2 - 230, 235, 460, 48)
    return pygame.Rect(WIDTH // 2 - 230, 305, 460, 48)


def draw_room_lobby():
    screen.fill(DARK)
    mode = online_room.get("mode", "1V1") if online_room else "1V1"
    max_players = online_room.get("max_players", 2) if online_room else 2
    players = online_room.get("players", {}) if online_room else {}
    draw_text("ROOM LOBBY", HUGE, CYAN, WIDTH // 2, 48, True)
    draw_text(f"{mode}  •  {len(players)}/{max_players} PLAYERS", BIG, PURPLE, WIDTH // 2, 105, True)
    draw_text(f"ROOM {online_room.get('code','')}", SMALL, YELLOW, WIDTH // 2, 145, True)

    # Four fixed player slots, like a modern multiplayer lobby.
    slot_w, slot_h = 245, 155
    positions = [(55,190),(320,190),(585,190),(850,190)]
    names_by_slot = {}
    for name, data in players.items():
        names_by_slot[int(data.get("slot", 0))] = (name, data)
    for i, (sx, sy) in enumerate(positions, start=1):
        filled = i in names_by_slot
        team = names_by_slot[i][1].get("team", 1) if filled else (1 if mode == "RANKED_COOP" else (1 if i <= 2 else 2))
        border = CYAN if mode == "RANKED_COOP" else (CYAN if team == 1 else PINK)
        pygame.draw.rect(screen, PANEL, (sx, sy, slot_w, slot_h), border_radius=12)
        pygame.draw.rect(screen, border, (sx, sy, slot_w, slot_h), 3, border_radius=12)
        draw_text(f"SLOT {i}", SMALL, border, sx+18, sy+22)
        if filled:
            name = names_by_slot[i][0]
            draw_text(name, FONT, WHITE, sx+slot_w//2, sy+72, True)
            draw_text("CO-OP TEAM" if mode == "RANKED_COOP" else ("TEAM 1" if team == 1 else "TEAM 2"), SMALL, border, sx+slot_w//2, sy+105, True)
            if name == online_username:
                draw_text("YOU", SMALL, GREEN, sx+slot_w//2, sy+133, True)
        else:
            draw_text("+ INVITE FRIEND", FONT, (120,130,150), sx+slot_w//2, sy+78, True)
            draw_text("EMPTY", SMALL, (90,100,115), sx+slot_w//2, sy+108, True)

    # Friends available for direct invite.
    draw_text("FRIENDS — INVITE", SMALL, GREEN, 60, 390)
    fy = 420
    for item in online_friends[:6]:
        name = item.get("username", "?")
        if name in players:
            continue
        draw_text(name, SMALL, WHITE, 70, fy)
        online_txt = "ONLINE" if item.get("online") else "OFFLINE"
        draw_text(online_txt, SMALL, GREEN if item.get("online") else (110,120,135), 205, fy)
        friend_rp = int(item.get("rank_points", 0) or 0)
        draw_text(f"RANK: {rank_title(friend_rp)}", SMALL, YELLOW, 70, fy + 18)
        draw_text(f"{friend_rp} RP", SMALL, (170,180,195), 205, fy + 18)
        btn = pygame.Rect(320, fy-14, 125, 30)
        pygame.draw.rect(screen, PINK if item.get("online") else (70,75,85), btn, border_radius=6)
        draw_text("INVITE", SMALL, WHITE if item.get("online") else (160,165,175), btn.centerx, btn.centery, True)
        fy += 36

    start_btn = pygame.Rect(610, 410, 220, 58)
    min_players = online_room.get("min_players", max_players)
    can_start = online_username == online_room.get("host") and len(players) >= min_players and (mode == "RANKED_COOP" or len(players) == max_players) and online_room.get("status") == "waiting"
    pygame.draw.rect(screen, GREEN if can_start else (65,75,82), start_btn, border_radius=9)
    draw_text("START MATCH", FONT, DARK if can_start else (150,155,160), start_btn.centerx, start_btn.centery, True)
    if mode == "RANKED_COOP":
        ready_text = "SOLO READY" if len(players) == 1 else f"{len(players)} CO-OP PLAYERS READY"
    else:
        ready_text = f"Need {max_players} players" if len(players) < max_players else "READY TO FIGHT"
    draw_text(ready_text, SMALL, YELLOW, start_btn.centerx, start_btn.bottom+22, True)

    leave_btn = pygame.Rect(850, 410, 180, 48)
    pygame.draw.rect(screen, RED, leave_btn, border_radius=8)
    draw_text("LEAVE ROOM", SMALL, WHITE, leave_btn.centerx, leave_btn.centery, True)
    draw_text(online_room_message, SMALL, YELLOW, WIDTH//2, 620, True)
    draw_text("ESC = LEAVE", SMALL, WHITE, WIDTH-90, 675, True)


def online_load_profile():
    global online_profile, online_profile_history, online_profile_bio_edit, online_profile_avatar_edit, online_daily_mission
    if not online_token:
        return
    result = online_request("profile_get", token=online_token)
    if result.get("ok"):
        online_profile = result.get("profile", {})
        online_profile_history = result.get("history", [])
        online_profile_bio_edit = online_profile.get("bio", "")
        online_profile_avatar_edit = int(online_profile.get("avatar", 0))
    mission = online_request("daily_mission", token=online_token)
    if mission.get("ok"):
        online_daily_mission = mission.get("mission", {})


def online_claim_daily():
    global online_message
    result = online_request("daily_claim", token=online_token)
    online_message = result.get("message", "Daily reward unavailable.")
    online_load_profile()


def online_save_profile():
    global online_message, online_profile
    result = online_request("profile_update", token=online_token,
                            avatar=online_profile_avatar_edit, bio=online_profile_bio_edit)
    online_message = result.get("message", "Profile save failed.")
    if result.get("ok"):
        online_load_profile()


def online_load_leaderboard():
    global online_leaderboard
    result = online_request("leaderboard", token=online_token)
    if result.get("ok"):
        online_leaderboard = result.get("players", [])


def draw_profile_screen():
    screen.fill((9, 13, 27))
    draw_text("PLAYER PROFILE", HUGE, CYAN, WIDTH//2, 55, True)
    pygame.draw.rect(screen, (19, 27, 47), (WIDTH//2-410, 115, 820, 540), border_radius=18)
    pygame.draw.rect(screen, CYAN, (WIDTH//2-410, 115, 820, 540), 2, border_radius=18)
    p = online_profile or {}
    avatar_colors = [CYAN, PINK, PURPLE, GREEN, ORANGE, BLUE, YELLOW, (210,220,235)]
    ax, ay = WIDTH//2-285, 235
    pygame.draw.circle(screen, avatar_colors[online_profile_avatar_edit % len(avatar_colors)], (ax, ay), 65)
    pygame.draw.circle(screen, WHITE, (ax, ay), 65, 3)
    draw_text(f"{online_profile_avatar_edit+1:02d}", BIG, DARK, ax, ay, True)
    draw_text("AVATAR", SMALL, CYAN, ax, ay+92, True)
    draw_text("LEFT / RIGHT TO CHANGE", SMALL, WHITE, ax, ay+120, True)
    draw_text(p.get("username", online_username), BIG, WHITE, WIDTH//2+100, 160, True)
    draw_text(f"LEVEL {p.get('level',1)}   •   {p.get('xp',0)} XP", FONT, YELLOW, WIDTH//2+100, 205, True)
    pygame.draw.rect(screen, (50,60,78), (WIDTH//2-5, 230, 330, 14), border_radius=7)
    pygame.draw.rect(screen, GREEN, (WIDTH//2-5, 230, int(330*min(1,p.get('level_progress',0)/500)), 14), border_radius=7)
    stats = [("WINS",p.get('wins',0)),("LOSSES",p.get('losses',0)),("KILLS",p.get('kills',0)),("DEATHS",p.get('deaths',0)),("RANK POINTS",p.get('rank_points',0))]
    for i,(label,value) in enumerate(stats):
        col=i%3; row=i//3
        x=WIDTH//2-250+col*205; y=330+row*75
        pygame.draw.rect(screen,(12,19,35),(x,y,180,58),border_radius=9)
        draw_text(label,SMALL,(150,170,195),x+90,y+17,True)
        draw_text(str(value),FONT,CYAN,x+90,y+41,True)
    history_items = online_profile_history[:2]
    for i, item in enumerate(history_items):
        draw_text(f"RECENT: {item.get('mode','MATCH')}  {item.get('result','--')}  +{item.get('xp_earned',0)} XP", SMALL, GREEN if item.get('result') == 'VICTORY' else (170,180,195), WIDTH//2-350, 475+i*20)
    mission = online_daily_mission or {}
    mission_text = f"DAILY: {mission.get('title','Complete one online match')}  {mission.get('progress',0)}/{mission.get('target',1)}  +{mission.get('reward',80)} XP"
    draw_text(mission_text, SMALL, YELLOW, WIDTH//2+15, 475)
    if mission.get('complete') and not mission.get('claimed'):
        claim_btn=pygame.Rect(WIDTH//2+330,495,120,28)
        pygame.draw.rect(screen,GREEN,claim_btn,border_radius=6)
        draw_text("CLAIM XP",SMALL,DARK,claim_btn.centerx,claim_btn.centery,True)
    draw_text("BIO (MAX 80 CHARACTERS)", SMALL, CYAN, WIDTH//2-350, 525)
    pygame.draw.rect(screen, DARK, (WIDTH//2-350, 545, 700, 38), border_radius=7)
    pygame.draw.rect(screen, PURPLE, (WIDTH//2-350, 545, 700, 38), 2, border_radius=7)
    draw_text(online_profile_bio_edit or "Write a short bio...", SMALL, WHITE if online_profile_bio_edit else (105,115,135), WIDTH//2-335, 564)
    save_btn=pygame.Rect(WIDTH//2+190,590,150,42)
    back_btn=pygame.Rect(WIDTH//2-340,590,150,42)
    pygame.draw.rect(screen,GREEN,save_btn,border_radius=8); draw_text("SAVE PROFILE",SMALL,DARK,save_btn.centerx,save_btn.centery,True)
    pygame.draw.rect(screen,(70,80,100),back_btn,border_radius=8); draw_text("BACK",SMALL,WHITE,back_btn.centerx,back_btn.centery,True)
    draw_text("Click the bio field to edit it. Your profile is stored on the game server.",SMALL,(150,165,185),WIDTH//2,650,True)


def draw_leaderboard_screen():
    screen.fill((9, 13, 27))
    draw_text("GLOBAL LEADERBOARD", HUGE, CYAN, WIDTH//2, 55, True)
    draw_text("TOP 20 PLAYERS  •  RANK POINTS", SMALL, YELLOW, WIDTH//2, 105, True)
    pygame.draw.rect(screen,(19,27,47),(WIDTH//2-450,135,900,475),border_radius=16)
    for i,item in enumerate(online_leaderboard[:12]):
        y=160+i*34
        if i==0: color=YELLOW
        elif i<3: color=CYAN
        else: color=WHITE
        draw_text(f"#{i+1:02d}",SMALL,color,WIDTH//2-400,y)
        draw_text(item.get('username','?')[:20],FONT,color,WIDTH//2-320,y)
        draw_text(f"LV {item.get('level',1)}",SMALL,WHITE,WIDTH//2+5,y)
        draw_text(f"W {item.get('wins',0)}",SMALL,GREEN,WIDTH//2+110,y)
        draw_text(f"{item.get('rank_points',0)} RP",SMALL,YELLOW,WIDTH//2+260,y)
    back_btn=pygame.Rect(WIDTH//2-90,630,180,42)
    pygame.draw.rect(screen,(70,80,100),back_btn,border_radius=8)
    draw_text("BACK",SMALL,WHITE,back_btn.centerx,back_btn.centery,True)



def feature_refresh():
    global feature_dashboard_data, feature_shop_items, feature_boss_data, feature_clans, feature_message
    if not online_token:
        feature_message = 'Sign in to use online features.'
        return
    d=online_request('feature_dashboard',token=online_token)
    if d.get('ok'):
        feature_dashboard_data=d; feature_shop_items=d.get('shop',[])
    else: feature_message=d.get('message','Could not load feature data.')
    b=online_request('world_boss_state',token=online_token)
    if b.get('ok'): feature_boss_data=b
    c=online_request('clan_leaderboard',token=online_token)
    if c.get('ok'): feature_clans=c.get('clans',[])

def feature_action(action, **payload):
    global feature_message
    result=online_request(action,token=online_token,**payload)
    feature_message=result.get('message','')
    feature_refresh()
    return result

def draw_feature_hub():
    screen.fill(DARK)
    draw_text('NEON REVENGE // LIVE OPERATIONS', BIG, CYAN, WIDTH//2, 34, True)
    draw_text('ECONOMY  •  SEASON  •  CLANS  •  WORLD BOSS', SMALL, PURPLE, WIDTH//2, 68, True)
    d=feature_dashboard_data or {}
    season=d.get('season',{})
    pygame.draw.rect(screen,PANEL,(35,95,1030,65),border_radius=10)
    pygame.draw.rect(screen,CYAN,(35,95,1030,65),2,border_radius=10)
    draw_text(f"COINS: {d.get('coins',0)}",FONT,YELLOW,60,115)
    draw_text(f"SKIN: {d.get('equipped_skin','NEON')}",SMALL,GREEN,300,120)
    draw_text(f"{season.get('name','SEASON 1')}  •  TIER {season.get('level',0)}/10  •  XP {season.get('xp',0)}",SMALL,ORANGE,600,120)
    # store
    pygame.draw.rect(screen,PANEL,(35,180,500,215),border_radius=12); pygame.draw.rect(screen,PURPLE,(35,180,500,215),2,border_radius=12)
    draw_text('01 // NEON STORE',FONT,PURPLE,55,195)
    inv=set(d.get('inventory',[])); equipped=d.get('equipped_skin','NEON')
    for i,item in enumerate(feature_shop_items[:4]):
        y=230+i*38; code=item.get('code',''); owned=code=='NEON' or code in inv
        draw_text(f"{item.get('name')}  [{item.get('rarity')}]",SMALL,WHITE,55,y)
        draw_text('EQUIPPED' if code==equipped else ('OWNED' if owned else f"{item.get('price')} C"),SMALL,GREEN if owned else YELLOW,330,y)
        pygame.draw.rect(screen,CYAN if owned else PINK,(420,y-9,95,27),border_radius=6)
        draw_text('EQUIP' if owned else 'BUY',SMALL,DARK,467,y+4,True)
    # missions / battlepass
    pygame.draw.rect(screen,PANEL,(555,180,510,215),border_radius=12); pygame.draw.rect(screen,GREEN,(555,180,510,215),2,border_radius=12)
    draw_text('02 // MISSIONS & ACHIEVEMENTS',FONT,GREEN,575,195)
    missions=d.get('missions',[])
    for i,m in enumerate(missions[:3]):
        y=232+i*38
        draw_text(f"{m['title']}  {m['progress']}/{m['target']}",SMALL,WHITE,575,y)
        status='CLAIM' if m['complete'] and not m['claimed'] else ('DONE' if m['claimed'] else 'IN PROGRESS')
        pygame.draw.rect(screen,GREEN if status=='CLAIM' else (65,75,90),(900,y-10,135,27),border_radius=6)
        draw_text(status,SMALL,DARK if status=='CLAIM' else WHITE,967,y+3,True)
    # world boss
    pygame.draw.rect(screen,PANEL,(35,415,500,190),border_radius=12); pygame.draw.rect(screen,RED,(35,415,500,190),2,border_radius=12)
    boss=feature_boss_data.get('boss',{})
    draw_text('03 // GLOBAL WORLD BOSS',FONT,RED,55,432)
    draw_text(boss.get('name','VOID COLOSSUS'),BIG,PINK,285,480,True)
    hp=max(0,int(boss.get('hp',100000))); mx=max(1,int(boss.get('max_hp',100000)))
    pygame.draw.rect(screen,(55,35,50),(60,515,450,18),border_radius=7); pygame.draw.rect(screen,RED,(60,515,int(450*hp/mx),18),border_radius=7)
    draw_text(f"HP {hp:,} / {mx:,}  •  YOUR DAMAGE {feature_boss_data.get('my_damage',0)}",SMALL,WHITE,60,545)
    draw_text('CLICK TO ATTACK  (+100 DAMAGE / 10 SEC)',SMALL,YELLOW,60,575)
    # clan / season
    pygame.draw.rect(screen,PANEL,(555,415,510,190),border_radius=12); pygame.draw.rect(screen,ORANGE,(555,415,510,190),2,border_radius=12)
    draw_text('04 // CLAN WAR & SEASON PASS',FONT,ORANGE,575,432)
    clan=d.get('clan')
    draw_text((f"CLAN: {clan['name']} [{clan['tag']}] • {clan['role']}" if clan else 'NO CLAN  •  CREATE: PRESS C'),SMALL,WHITE,575,468)
    draw_text('BATTLE PASS: each 500 Season XP unlocks a tier.',SMALL,CYAN,575,495)
    draw_text('Press B to claim highest unlocked reward.',SMALL,YELLOW,575,520)
    ach=d.get('achievements',[])
    if ach:
        a=next((x for x in ach if x.get('complete') and not x.get('claimed')),None)
        draw_text(('A: CLAIM '+a['title'] if a else 'A: ACHIEVEMENTS CHECKED'),SMALL,GREEN if a else (130,140,155),575,540)
    if feature_clan_join_mode: draw_text('ENTER CLAN TAG: '+feature_clan_tag_input,SMALL,YELLOW,820,468)
    draw_text('TOP CLANS',SMALL,PURPLE,575,550)
    for i,c in enumerate(feature_clans[:3]): draw_text(f"{i+1}. [{c['tag']}] {c['name']}  •  {c['score']} PTS",SMALL,WHITE,575,572+i*18)
    draw_text(feature_message or '1-4: BUY/EQUIP SHOP ITEM  |  M: CLAIM MISSION  |  A: ACHIEVEMENT  |  B: BATTLE PASS  |  C: CREATE CLAN  |  V: JOIN CLAN  |  X: LEAVE CLAN  |  ESC: BACK',SMALL,YELLOW,WIDTH//2,640,True)
    draw_text('WORLD BOSS: CLICK PANEL  •  CLAN CREATE/JOIN USES SIMPLE DEFAULTS',SMALL,(140,150,170),WIDTH//2,666,True)


def draw_online():
    if online_room:
        draw_room_lobby()
        return
    screen.fill(DARK)
    draw_text("ONLINE", HUGE, CYAN, WIDTH // 2, 55, True)
    draw_text("NEON NETWORK", BIG, PURPLE, WIDTH // 2, 110, True)

    if online_token:
        pygame.draw.rect(screen, PANEL, (35, 145, WIDTH - 70, 490), border_radius=14)
        pygame.draw.rect(screen, GREEN, (35, 145, WIDTH - 70, 490), 2, border_radius=14)
        draw_text(f"SIGNED IN: {online_username}", FONT, GREEN, 60, 175)
        draw_text(f"RANK: {rank_title(online_rank_points)}  •  {online_rank_points} RP", SMALL, YELLOW, 60, 195)
        profile_btn = pygame.Rect(820, 160, 125, 34)
        board_btn = pygame.Rect(955, 160, 125, 34)
        pygame.draw.rect(screen, PURPLE, profile_btn, border_radius=7)
        pygame.draw.rect(screen, BLUE, board_btn, border_radius=7)
        draw_text("MY PROFILE", SMALL, WHITE, profile_btn.centerx, profile_btn.centery, True)
        draw_text("RANKINGS", SMALL, WHITE, board_btn.centerx, board_btn.centery, True)

        draw_text("SEARCH PLAYER", SMALL, CYAN, 60, 215)
        search_rect = pygame.Rect(60, 235, 300, 42)
        pygame.draw.rect(screen, DARK, search_rect, border_radius=7)
        pygame.draw.rect(screen, CYAN, search_rect, 2, border_radius=7)
        draw_text(online_search or "username...", SMALL, WHITE if online_search else (110,120,140), search_rect.x+12, search_rect.centery, False)
        search_btn = pygame.Rect(370, 235, 100, 42)
        pygame.draw.rect(screen, CYAN, search_btn, border_radius=7)
        draw_text("SEARCH", SMALL, DARK, search_btn.centerx, search_btn.centery, True)

        draw_text("ROOM INVITES", SMALL, YELLOW, 500, 215)
        iy = 245
        if online_room_invites:
            for inv in online_room_invites[:5]:
                draw_text(f"{inv.get('host','?')} • {inv.get('mode','1V1')}", SMALL, WHITE, 500, iy)
                btn = pygame.Rect(790, iy-13, 85, 30)
                pygame.draw.rect(screen, GREEN, btn, border_radius=6)
                draw_text("JOIN", SMALL, DARK, btn.centerx, btn.centery, True)
                iy += 38
        else:
            draw_text("No room invites", SMALL, (120,130,150), 500, iy)

        draw_text("RESULTS", SMALL, PURPLE, 60, 305)
        y = 335
        for result in online_results[:4]:
            name = result.get("username", "?")
            draw_text(name, FONT, WHITE, 70, y)
            draw_text("ONLINE" if result.get("online") else "OFFLINE", SMALL, GREEN if result.get("online") else (120,130,150), 235, y)
            req = pygame.Rect(315, y-12, 150, 32)
            pygame.draw.rect(screen, PINK, req, border_radius=7)
            draw_text("ADD FRIEND", SMALL, WHITE, req.centerx, req.centery, True)
            y += 42

        draw_text("FRIEND REQUESTS", SMALL, YELLOW, 500, 305)
        ry = 335
        if online_pending:
            for item in online_pending[:4]:
                pname = item.get("username", "?")
                draw_text(pname, SMALL, WHITE, 500, ry)
                acc = pygame.Rect(650, ry-13, 90, 30)
                dec = pygame.Rect(750, ry-13, 90, 30)
                pygame.draw.rect(screen, GREEN, acc, border_radius=6)
                pygame.draw.rect(screen, RED, dec, border_radius=6)
                draw_text("ACCEPT", SMALL, DARK, acc.centerx, acc.centery, True)
                draw_text("DECLINE", SMALL, WHITE, dec.centerx, dec.centery, True)
                ry += 38
        else:
            draw_text("No incoming requests", SMALL, (120,130,150), 500, ry)

        draw_text("FRIENDS", SMALL, GREEN, 500, 450)
        fy = 480
        for item in online_friends[:4]:
            draw_text(item.get("username", "?"), SMALL, WHITE, 500, fy)
            draw_text("ONLINE" if item.get("online") else "OFFLINE", SMALL, GREEN if item.get("online") else (120,130,150), 650, fy)
            fy += 30

        draw_text("CREATE A ROOM", SMALL, CYAN, 60, 500)
        b1 = pygame.Rect(60, 525, 180, 45)
        b2 = pygame.Rect(250, 525, 180, 45)
        b3 = pygame.Rect(440, 525, 240, 45)
        pygame.draw.rect(screen, GREEN, b1, border_radius=7)
        pygame.draw.rect(screen, PURPLE, b2, border_radius=7)
        pygame.draw.rect(screen, ORANGE, b3, border_radius=7)
        draw_text("CREATE 1V1", SMALL, DARK, b1.centerx, b1.centery, True)
        draw_text("CREATE 2V2", SMALL, WHITE, b2.centerx, b2.centery, True)
        draw_text("RANKED CO-OP", SMALL, DARK, b3.centerx, b3.centery, True)
        feature_btn=pygame.Rect(760,565,270,34)
        pygame.draw.rect(screen,PURPLE,feature_btn,border_radius=7)
        draw_text('FEATURE HUB / F4',SMALL,WHITE,feature_btn.centerx,feature_btn.centery,True)
        draw_text("JOIN BY CODE", SMALL, CYAN, 60, 590)
        room_rect = pygame.Rect(60, 610, 170, 38)
        join_btn = pygame.Rect(240, 610, 130, 38)
        pygame.draw.rect(screen, DARK, room_rect, border_radius=7)
        pygame.draw.rect(screen, PURPLE, room_rect, 2, border_radius=7)
        draw_text(online_room_code_input or "ROOM CODE", SMALL, WHITE if online_room_code_input else (110,120,140), room_rect.x+10, room_rect.centery, False)
        pygame.draw.rect(screen, PURPLE, join_btn, border_radius=7)
        draw_text("JOIN", SMALL, WHITE, join_btn.centerx, join_btn.centery, True)
        dev_btn = pygame.Rect(760,610,270,38)
        pygame.draw.rect(screen, PURPLE, dev_btn, border_radius=7)
        draw_text('DEVELOPER PANEL', SMALL, WHITE, dev_btn.centerx, dev_btn.centery, True)
        draw_text(online_message, SMALL, YELLOW, 390, 675, True)
        return

    pygame.draw.rect(screen, PANEL, (WIDTH // 2 - 300, 150, 600, 430), border_radius=14)
    pygame.draw.rect(screen, CYAN, (WIDTH // 2 - 300, 150, 600, 430), 2, border_radius=14)
    draw_text("REGISTER" if online_mode == "register" else "LOGIN", BIG, CYAN, WIDTH // 2, 185, True)
    for name, label in (("username", "USERNAME"),("password","PASSWORD")):
        rect=online_field_rect(name)
        pygame.draw.rect(screen,DARK,rect,border_radius=8)
        pygame.draw.rect(screen,GREEN if online_focus==name else CYAN,rect,2,border_radius=8)
        value=online_username_input if name=="username" else online_password_input
        if name=="password": value="*"*len(value)
        draw_text(value or label,FONT,WHITE if value else (100,110,130),rect.x+14,rect.centery,False)
    action=pygame.Rect(WIDTH//2-115,380,230,52)
    pygame.draw.rect(screen,GREEN,action,border_radius=9)
    draw_text("CREATE ACCOUNT" if online_mode=="register" else "LOGIN",FONT,DARK,action.centerx,action.centery,True)
    switch=pygame.Rect(WIDTH//2-170,450,340,42)
    pygame.draw.rect(screen,PURPLE,switch,border_radius=8)
    draw_text("USE LOGIN" if online_mode=="register" else "CREATE ACCOUNT",SMALL,WHITE,switch.centerx,switch.centery,True)
    draw_text(online_message,SMALL,YELLOW,WIDTH//2,525,True)
    draw_text("ENTER = SUBMIT   ESC = BACK",SMALL,WHITE,WIDTH//2,565,True)

def draw_pvp_match():
    global pvp_hp, pvp_visual_players
    screen.fill(DARK)
    for x in range(0, WIDTH, 50):
        pygame.draw.line(screen, GRID, (x, 80), (x, HEIGHT), 1)
    for y in range(80, HEIGHT, 50):
        pygame.draw.line(screen, GRID, (0, y), (WIDTH, y), 1)
    pygame.draw.rect(screen, CYAN, (15,85,WIDTH-30,HEIGHT-105),2,border_radius=12)
    draw_text("NEON BATTLE", BIG, CYAN, WIDTH//2, 35, True)
    draw_text(f"YOU: {max(0,pvp_hp)} HP", FONT, GREEN, 80, 45)
    draw_text(f"{online_room.get('mode','1V1') if online_room else ''}", SMALL, PURPLE, WIDTH-70, 45, True)
    draw_text(f"PING: {pvp_ping_ms if pvp_ping_ms is not None else '--'} ms", SMALL, GREEN if pvp_ping_ms is not None and pvp_ping_ms < 100 else YELLOW, WIDTH-135, 72, True)
    players=online_room.get("players",{}) if online_room else {}
    me=players.get(online_username)
    if me: pvp_hp=me.get("hp",pvp_hp)
    for b in online_room.get("bullets",[]) if online_room else []:
        pygame.draw.circle(screen, CYAN if b.get('owner')==online_username else PINK, (int(b['x']),int(b['y'])), 5)
    frame_dt = min(0.1, max(0.001, clock.get_time() / 1000.0))
    for name,pd in players.items():
        target_x, target_y = float(pd['x']), float(pd['y'])
        if name == online_username:
            x, y = int(target_x), int(target_y)
        else:
            visual = pvp_visual_players.get(name)
            if visual is None:
                visual = [target_x, target_y]
                pvp_visual_players[name] = visual
            smooth = min(1.0, frame_dt * 14.0)
            visual[0] += (target_x - visual[0]) * smooth
            visual[1] += (target_y - visual[1]) * smooth
            x, y = int(visual[0]), int(visual[1])
        team=pd.get('team',1)
        col=CYAN if team==1 else PINK
        if name==online_username:
            skin_code=feature_dashboard_data.get('equipped_skin','NEON')
            col={'NEON':CYAN,'VOLT':YELLOW,'VOID':PURPLE,'OVERLORD':PINK}.get(skin_code,WHITE)
        pygame.draw.circle(screen,col,(x,y),20)
        pygame.draw.circle(screen,WHITE,(x,y),20,2)
        draw_text(name,SMALL,col,x,y-35,True)
        draw_text(f"{max(0,int(pd.get('hp',0)))} HP",SMALL,WHITE,x,y+32,True)
        pygame.draw.line(screen,col,(x,y),(x+math.cos(pd.get('angle',0))*32,y+math.sin(pd.get('angle',0))*32),4)
    if online_room and online_room.get("status")=="finished":
        wt=online_room.get("winner_team")
        my_team=me.get("team",1) if me else 1
        win=(wt==my_team)
        draw_text("VICTORY" if win else "DEFEAT", HUGE, GREEN if win else RED, WIDTH//2, HEIGHT//2-35, True)
        again_btn = pygame.Rect(WIDTH//2-220, HEIGHT//2+30, 200, 48)
        exit_btn = pygame.Rect(WIDTH//2+20, HEIGHT//2+30, 200, 48)
        pygame.draw.rect(screen, GREEN, again_btn, border_radius=8)
        pygame.draw.rect(screen, RED, exit_btn, border_radius=8)
        draw_text("PLAY AGAIN", SMALL, DARK, again_btn.centerx, again_btn.centery, True)
        draw_text("EXIT ROOM", SMALL, WHITE, exit_btn.centerx, exit_btn.centery, True)
        draw_text("ENTER = PLAY AGAIN   ESC = EXIT ROOM", SMALL, WHITE, WIDTH//2, HEIGHT//2+100, True)
    else:
        draw_text("WASD MOVE | MOUSE AIM + LEFT CLICK FIRE | SPACE FIRE | ESC LEAVE", SMALL, WHITE, WIDTH//2, HEIGHT-25, True)

# =========================================================
# RANKED CO-OP BOSS RUN
# =========================================================

def draw_ranked_coop():
    screen.fill(DARK)
    for x in range(0, WIDTH, 50):
        pygame.draw.line(screen, GRID, (x, 80), (x, HEIGHT), 1)
    for y in range(80, HEIGHT, 50):
        pygame.draw.line(screen, GRID, (0, y), (WIDTH, y), 1)
    pygame.draw.rect(screen, CYAN, (15, 85, WIDTH-30, HEIGHT-105), 2, border_radius=12)

    idx = int(online_room.get("boss_index", 0)) if online_room else 0
    idx = max(0, min(idx, len(BOSSES)-1))
    data = BOSSES[idx]
    hp = int(online_room.get("boss_hp", 0) or 0) if online_room else 0
    max_hp = int(online_room.get("boss_max_hp", data["hp"]) or data["hp"]) if online_room else data["hp"]
    ratio = max(0.0, min(1.0, hp / max(1, max_hp)))

    draw_text("RANKED CO-OP", BIG, CYAN, WIDTH//2, 32, True)
    draw_text(f"BOSS {idx+1} / 6  •  {data['name']}", FONT, data["color"], WIDTH//2, 62, True)
    pygame.draw.rect(screen, (35, 40, 50), (250, 78, 600, 18), border_radius=9)
    pygame.draw.rect(screen, data["color"], (250, 78, int(600*ratio), 18), border_radius=9)
    draw_text(f"{hp} / {max_hp} HP", SMALL, WHITE, WIDTH//2, 108, True)
    draw_text(f"RANK POINTS: {online_room.get('rank_score',0)}  •  {rank_title(online_rank_points)}", SMALL, YELLOW, WIDTH//2, 132, True)

    # Boss
    boss_x = int(online_room.get('boss_x', WIDTH//2)) if online_room else WIDTH//2
    boss_y = int(online_room.get('boss_y', 130)) if online_room else 130
    boss_radius = int(online_room.get('boss_radius', data['radius'])) if online_room else data['radius']
    pygame.draw.circle(screen, data["color"], (boss_x, boss_y), boss_radius)
    pygame.draw.circle(screen, WHITE, (boss_x, boss_y), boss_radius, 2)
    draw_text(data["name"], SMALL, WHITE, boss_x, boss_y, True)

    players = online_room.get("players", {}) if online_room else {}
    for b in online_room.get("bullets", []) if online_room else []:
        pygame.draw.circle(screen, CYAN, (int(b["x"]), int(b["y"])), 5)
    for b in online_room.get("enemy_bullets", []) if online_room else []:
        pygame.draw.circle(screen, data["color"], (int(b["x"]), int(b["y"])), 6)

    spawn_colors = [CYAN, PURPLE, GREEN, ORANGE]
    for n, pd in players.items():
        x, y = int(pd["x"]), int(pd["y"])
        col = spawn_colors[(int(pd.get("slot",1))-1) % len(spawn_colors)]
        if n == online_username:
            skin_code=feature_dashboard_data.get('equipped_skin','NEON')
            col={'NEON':CYAN,'VOLT':YELLOW,'VOID':PURPLE,'OVERLORD':PINK}.get(skin_code,WHITE)
        pygame.draw.circle(screen, col, (x, y), 20)
        pygame.draw.circle(screen, WHITE, (x, y), 20, 2)
        draw_text(n, SMALL, col, x, y-35, True)
        draw_text(f"{max(0,int(pd.get('hp',0)))} HP", SMALL, WHITE, x, y+32, True)
        pygame.draw.line(screen, col, (x,y), (x+math.cos(pd.get("angle",0))*30, y+math.sin(pd.get("angle",0))*30), 4)

    if online_room and online_room.get("status") == "finished":
        win = online_room.get("coop_result") == "VICTORY"
        draw_text("RANKED RUN COMPLETE" if win else "TEAM DEFEATED", HUGE, GREEN if win else RED, WIDTH//2, HEIGHT//2+10, True)
        draw_text(f"+{online_room.get('rank_score',0)} RP" if win else "NO RP AWARDED", FONT, YELLOW, WIDTH//2, HEIGHT//2+55, True)
        again_btn = pygame.Rect(WIDTH//2-220, HEIGHT//2+95, 200, 48)
        exit_btn = pygame.Rect(WIDTH//2+20, HEIGHT//2+95, 200, 48)
        pygame.draw.rect(screen, GREEN, again_btn, border_radius=8)
        pygame.draw.rect(screen, RED, exit_btn, border_radius=8)
        draw_text("PLAY AGAIN", SMALL, DARK, again_btn.centerx, again_btn.centery, True)
        draw_text("EXIT ROOM", SMALL, WHITE, exit_btn.centerx, exit_btn.centery, True)
    else:
        rs = ranked_stats()
        draw_text(f"RANK BUILD: DMG LV{rs['damage_level']} / HP LV{rs['hp_level']}  •  DMG {rs['damage']}  HP {rs['max_hp']}  •  NO MULTI SHOT", SMALL, YELLOW, WIDTH//2, HEIGHT-47, True)
        draw_text("WASD MOVE | MOUSE AIM + LEFT CLICK FIRE | ESC LEAVE", SMALL, WHITE, WIDTH//2, HEIGHT-25, True)


# =========================================================
# RESET RUN
# =========================================================

def reset_run():

    global player
    global bullets
    global enemy_bullets
    global enemies
    global particles
    global boss
    global score
    global current_boss
    global victory_boss_number
    global game_state
    global spawn_timer
    global OFFLINE_SEASON

    OFFLINE_SEASON = 1

    player = Player()

    bullets = []
    enemy_bullets = []
    enemies = []
    particles = []

    boss = None

    score = 0

    current_boss = 0

    victory_boss_number = 0

    spawn_timer = 0

    game_state = "lobby"


# =========================================================
# START BOSS
# =========================================================

def start_boss():

    global boss
    global game_state
    global enemies
    global enemy_bullets

    if current_boss >= len(get_offline_bosses()):
        return

    # -----------------------------------------------------
    # IMPORTANT:
    # Sync all upgrades before entering battle
    # -----------------------------------------------------

    player.refresh_stats(
        full_heal=True
    )

    enemies.clear()
    enemy_bullets.clear()
    bullets.clear()

    player.hp = player.max_hp

    player.x = WIDTH // 2
    player.y = HEIGHT // 2

    boss = Boss(
        current_boss
    )

    game_state = "boss"


# =========================================================
# INITIAL
# =========================================================

player = Player()

bullets = []
enemy_bullets = []
enemies = []
particles = []

boss = None

score = 0

current_boss = 0

victory_boss_number = 0

spawn_timer = 0

# =========================================================
# MOBILE TOUCH CONTROLS
# =========================================================
touch_joystick_active = False
touch_joystick_id = None
touch_joystick_pos = (0, 0)
touch_move = (0.0, 0.0)
touch_fire = False
touch_dash = False

JOYSTICK_CENTER = (125, HEIGHT - 125)
JOYSTICK_RADIUS = 75
FIRE_BUTTON_CENTER = (WIDTH - 125, HEIGHT - 135)
FIRE_BUTTON_RADIUS = 62
DASH_BUTTON_CENTER = (WIDTH - 255, HEIGHT - 95)
DASH_BUTTON_RADIUS = 45

def point_in_circle(pos, center, radius):
    return math.hypot(pos[0] - center[0], pos[1] - center[1]) <= radius

def update_touch_joystick(pos):
    global touch_move, touch_joystick_pos

    cx, cy = JOYSTICK_CENTER
    dx = pos[0] - cx
    dy = pos[1] - cy
    dist = math.hypot(dx, dy)

    if dist > JOYSTICK_RADIUS:
        dx = dx / dist * JOYSTICK_RADIUS
        dy = dy / dist * JOYSTICK_RADIUS
        dist = JOYSTICK_RADIUS

    touch_joystick_pos = (cx + dx, cy + dy)

    if JOYSTICK_RADIUS > 0:
        touch_move = (dx / JOYSTICK_RADIUS, dy / JOYSTICK_RADIUS)

def reset_touch_controls():
    global touch_joystick_active, touch_joystick_id
    global touch_joystick_pos, touch_move, touch_fire, touch_dash

    touch_joystick_active = False
    touch_joystick_id = None
    touch_joystick_pos = JOYSTICK_CENTER
    touch_move = (0.0, 0.0)
    touch_fire = False
    touch_dash = False

# Start with the joystick knob centered.
touch_joystick_pos = JOYSTICK_CENTER

online_username_input = ""
online_password_input = ""

game_state = "lobby"

load_saved_online_session()

running = True


# =========================================================
# MAIN LOOP
# =========================================================

while running:

    clock.tick(FPS)

    # =====================================================
    # EVENTS
    # =====================================================

    for event in pygame.event.get():

        if event.type == pygame.TEXTINPUT and game_state == 'features' and feature_clan_join_mode:
            if len(feature_clan_tag_input) < 5 and event.text.isalnum():
                feature_clan_tag_input += event.text.upper()

        if event.type == pygame.TEXTINPUT and game_state == "admin":
            if admin_focus == 'password' and len(admin_password_input) < 40:
                admin_password_input += event.text

        if event.type == pygame.TEXTINPUT and game_state == "profile":
            if len(online_profile_bio_edit) < 80 and event.text not in "\r\n\t":
                online_profile_bio_edit += event.text

        if event.type == pygame.TEXTINPUT and game_state == "online":
            if online_token and online_focus == "search":
                if len(online_search) < 20:
                    online_search += event.text
            elif online_token and online_focus == "room_code":
                if len(online_room_code_input) < 6 and event.text.isalnum():
                    online_room_code_input += event.text.upper()
            elif not online_token:
                if online_focus == "username":
                    if len(online_username_input) < 20:
                        online_username_input += event.text
                else:
                    if len(online_password_input) < 40:
                        online_password_input += event.text

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos

            if game_state == "lobby":
                if save_data.get("story_complete", False):
                    season_buttons = [pygame.Rect(55, 400, 130, 42), pygame.Rect(205, 400, 130, 42), pygame.Rect(355, 400, 130, 42)]
                    for season_num, btn in enumerate(season_buttons, start=1):
                        if btn.collidepoint(mx, my):
                            select_offline_season(season_num)
                            break
                    else:
                        season_num = None
                    if season_num is not None:
                        continue
                online_btn = pygame.Rect(55, 605, 225, 45)
                ranked_btn = pygame.Rect(300, 605, 225, 45)
                features_btn = pygame.Rect(545, 605, 225, 45)
                if features_btn.collidepoint(mx,my):
                    if online_token:
                        feature_refresh(); game_state='features'
                    else:
                        game_state='online'; online_focus='username'; online_load_pending()
                elif online_btn.collidepoint(mx, my) or ranked_btn.collidepoint(mx, my):
                    game_state = "online"
                    online_focus = "username"
                    online_load_pending()
                    if ranked_btn.collidepoint(mx, my) and online_token:
                        online_create_room("RANKED_COOP")

            elif game_state == "admin":
                unlock_btn = pygame.Rect(WIDTH//2-100,295,200,48)
                refresh_btn = pygame.Rect(850,650,150,40)
                if not admin_unlocked and unlock_btn.collidepoint(mx,my):
                    admin_login()
                elif admin_unlocked and refresh_btn.collidepoint(mx,my):
                    admin_load_players()
                elif admin_unlocked:
                    for idx,pdata in enumerate(admin_players[:22]):
                        if pygame.Rect(25,138+idx*23,1040,22).collidepoint(mx,my):
                            admin_selected_player=pdata.get('username',''); admin_message='Selected '+admin_selected_player; break
            elif game_state == 'features':
                # Store buttons are bound to server catalog entries.
                for i,item in enumerate(feature_shop_items[:4]):
                    if pygame.Rect(420,221+i*38,95,27).collidepoint(mx,my):
                        code=item.get('code','')
                        if code in set(feature_dashboard_data.get('inventory',[])) or code=='NEON': feature_action('shop_equip',item_code=code)
                        else: feature_action('shop_buy',item_code=code)
                        break
                else:
                    for i,m in enumerate(feature_dashboard_data.get('missions',[])[:3]):
                        if pygame.Rect(900,222+i*38,135,27).collidepoint(mx,my) and m.get('complete') and not m.get('claimed'):
                            feature_action('mission_claim',code=m['code']); break
                    else:
                        if pygame.Rect(35,415,500,190).collidepoint(mx,my): feature_action('world_boss_attack')
            elif game_state == "profile":
                save_btn=pygame.Rect(WIDTH//2+190,590,150,42)
                back_btn=pygame.Rect(WIDTH//2-340,590,150,42)
                bio_rect=pygame.Rect(WIDTH//2-350,545,700,38)
                claim_btn=pygame.Rect(WIDTH//2+330,495,120,28)
                if claim_btn.collidepoint(mx,my) and online_daily_mission.get("complete") and not online_daily_mission.get("claimed"):
                    online_claim_daily()
                elif save_btn.collidepoint(mx,my):
                    online_save_profile()
                elif back_btn.collidepoint(mx,my):
                    game_state="online"
                elif bio_rect.collidepoint(mx,my):
                    online_profile_focus="bio"

            elif game_state == "leaderboard":
                if pygame.Rect(WIDTH//2-90,630,180,42).collidepoint(mx,my):
                    game_state="online"

            elif game_state == "online":
                if online_token:
                    if online_room:
                        positions = [(55,190),(320,190),(585,190),(850,190)]
                        fy = 420
                        for item in online_friends[:6]:
                            name = item.get("username", "?")
                            if name in online_room.get("players", {}):
                                continue
                            btn = pygame.Rect(320, fy-14, 125, 30)
                            if btn.collidepoint(mx, my) and item.get("online"):
                                online_invite_friend(name)
                                break
                            fy += 36
                        start_btn = pygame.Rect(610,410,220,58)
                        if start_btn.collidepoint(mx,my):
                            online_start_room()
                        leave_btn = pygame.Rect(850,410,180,48)
                        if leave_btn.collidepoint(mx,my):
                            online_leave_room()
                    else:
                        profile_btn = pygame.Rect(820,160,125,34)
                        board_btn = pygame.Rect(955,160,125,34)
                        if profile_btn.collidepoint(mx,my):
                            online_load_profile()
                            game_state = "profile"
                        elif board_btn.collidepoint(mx,my):
                            online_load_leaderboard()
                            game_state = "leaderboard"
                        else:
                            search_rect=pygame.Rect(60,235,300,42)
                            search_btn=pygame.Rect(370,235,100,42)
                            b1=pygame.Rect(60,525,180,45)
                            b2=pygame.Rect(250,525,180,45)
                            b3=pygame.Rect(440,525,240,45)
                            room_rect=pygame.Rect(60,610,170,38)
                            join_btn=pygame.Rect(240,610,130,38)
                            if search_rect.collidepoint(mx,my):
                                online_focus="search"
                            elif search_btn.collidepoint(mx,my):
                                online_search_players()
                            elif b1.collidepoint(mx,my):
                                online_create_room("1V1")
                            elif b2.collidepoint(mx,my):
                                online_create_room("2V2")
                            elif b3.collidepoint(mx,my):
                                online_create_room("RANKED_COOP")
                            elif pygame.Rect(760,565,270,38).collidepoint(mx,my):
                                feature_refresh(); game_state='features'
                            elif pygame.Rect(760,610,270,38).collidepoint(mx,my):
                                game_state = 'admin'
                                admin_focus = 'password'
                                admin_password_input = ''
                                admin_unlocked = False
                                admin_players = []
                                admin_message = ''
                            elif room_rect.collidepoint(mx,my):
                                online_focus="room_code"
                            elif join_btn.collidepoint(mx,my):
                                online_join_room()
                            else:
                                y=335
                                for result in online_results[:4]:
                                    req=pygame.Rect(315,y-12,150,32)
                                    if req.collidepoint(mx,my):
                                        online_send_friend_request(result.get("username","")); break
                                    y+=42
                                iy=245
                                for inv in online_room_invites[:5]:
                                    btn=pygame.Rect(790,iy-13,85,30)
                                    if btn.collidepoint(mx,my):
                                        online_join_room(inv.get("code","")); break
                                    iy+=38
                                ry=335
                                for item in online_pending[:4]:
                                    acc=pygame.Rect(650,ry-13,90,30)
                                    dec=pygame.Rect(750,ry-13,90,30)
                                    if acc.collidepoint(mx,my):
                                        online_accept_friend(item.get("username","")); break
                                    if dec.collidepoint(mx,my):
                                        online_decline_friend(item.get("username","")); break
                                    ry+=38
                else:
                    user_rect = online_field_rect("username")
                    pass_rect = online_field_rect("password")
                    action = pygame.Rect(WIDTH // 2 - 115, 380, 230, 52)
                    switch = pygame.Rect(WIDTH // 2 - 170, 450, 340, 42)
                    if user_rect.collidepoint(mx, my):
                        online_focus = "username"
                    elif pass_rect.collidepoint(mx, my):
                        online_focus = "password"
                    elif action.collidepoint(mx, my):
                        online_username = online_username_input
                        online_login_or_register()
                    elif switch.collidepoint(mx, my):
                        online_mode = "login" if online_mode == "register" else "register"
                        online_message = ""

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and game_state == "coop" and online_room and online_room.get("status") == "finished":
            again_btn = pygame.Rect(WIDTH//2-220, HEIGHT//2+95, 200, 48)
            exit_btn = pygame.Rect(WIDTH//2+20, HEIGHT//2+95, 200, 48)
            if again_btn.collidepoint(event.pos):
                result = online_request("rematch_room", token=online_token, code=online_room.get("code", ""))
                if result.get("ok"):
                    online_room.update(result)
                    game_state = "online"
                else:
                    online_message = result.get("message", "Could not restart ranked run.")
            elif exit_btn.collidepoint(event.pos):
                online_leave_room()
                game_state = "online"

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and game_state == "match" and online_room and online_room.get("status") == "finished":
            again_btn = pygame.Rect(WIDTH//2-220, HEIGHT//2+30, 200, 48)
            exit_btn = pygame.Rect(WIDTH//2+20, HEIGHT//2+30, 200, 48)
            if again_btn.collidepoint(event.pos):
                result = online_request("rematch_room", token=online_token, code=online_room.get("code", ""))
                if result.get("ok"):
                    online_room.update(result)
                    pvp_hp = 100
                    pvp_winner = None
                    pvp_message = "BACK IN ROOM LOBBY"
                    game_state = "online"
                else:
                    pvp_message = result.get("message", "Could not return to room lobby.")
            elif exit_btn.collidepoint(event.pos):
                online_leave_room()
                game_state = "online"
                pvp_message = ""

        if event.type == pygame.QUIT:

            save_game()

            running = False

        # =================================================
        # MOBILE TOUCH EVENTS
        # =================================================

        if event.type == pygame.FINGERDOWN:

            tx = int(event.x * WIDTH)
            ty = int(event.y * HEIGHT)

            if game_state == "boss":

                if point_in_circle((tx, ty), JOYSTICK_CENTER, JOYSTICK_RADIUS * 1.35):
                    touch_joystick_active = True
                    touch_joystick_id = event.finger_id
                    update_touch_joystick((tx, ty))

                elif point_in_circle((tx, ty), FIRE_BUTTON_CENTER, FIRE_BUTTON_RADIUS):
                    touch_fire = True

                elif point_in_circle((tx, ty), DASH_BUTTON_CENTER, DASH_BUTTON_RADIUS):
                    touch_dash = True
                    player.dash()

        elif event.type == pygame.FINGERMOTION:

            if event.finger_id == touch_joystick_id:
                update_touch_joystick((int(event.x * WIDTH), int(event.y * HEIGHT)))

        elif event.type == pygame.FINGERUP:

            if event.finger_id == touch_joystick_id:
                touch_joystick_active = False
                touch_joystick_id = None
                touch_move = (0.0, 0.0)
                touch_joystick_pos = JOYSTICK_CENTER

            tx = int(event.x * WIDTH)
            ty = int(event.y * HEIGHT)

            if point_in_circle((tx, ty), FIRE_BUTTON_CENTER, FIRE_BUTTON_RADIUS):
                touch_fire = False

            if point_in_circle((tx, ty), DASH_BUTTON_CENTER, DASH_BUTTON_RADIUS):
                touch_dash = False

        if event.type == pygame.KEYDOWN:
            if game_state == 'features':
                if event.key == pygame.K_ESCAPE: game_state='lobby'
                elif event.key == pygame.K_1 and feature_shop_items: feature_action('shop_buy' if feature_shop_items[0]['code'] not in feature_dashboard_data.get('inventory',[]) else 'shop_equip',item_code=feature_shop_items[0]['code'])
                elif event.key == pygame.K_2 and len(feature_shop_items)>1: feature_action('shop_buy' if feature_shop_items[1]['code'] not in feature_dashboard_data.get('inventory',[]) else 'shop_equip',item_code=feature_shop_items[1]['code'])
                elif event.key == pygame.K_3 and len(feature_shop_items)>2: feature_action('shop_buy' if feature_shop_items[2]['code'] not in feature_dashboard_data.get('inventory',[]) else 'shop_equip',item_code=feature_shop_items[2]['code'])
                elif event.key == pygame.K_4 and len(feature_shop_items)>3: feature_action('shop_buy' if feature_shop_items[3]['code'] not in feature_dashboard_data.get('inventory',[]) else 'shop_equip',item_code=feature_shop_items[3]['code'])
                elif event.key == pygame.K_m:
                    m=next((x for x in feature_dashboard_data.get('missions',[]) if x.get('complete') and not x.get('claimed')),None)
                    if m: feature_action('mission_claim',code=m['code'])
                elif event.key == pygame.K_a:
                    a=next((x for x in feature_dashboard_data.get('achievements',[]) if x.get('complete') and not x.get('claimed')),None)
                    if a: feature_action('achievement_claim',code=a['code'])
                elif event.key == pygame.K_b:
                    lvl=int(feature_dashboard_data.get('season',{}).get('level',0))
                    if lvl: feature_action('battlepass_claim',level=lvl)
                elif event.key == pygame.K_c:
                    tag=(online_username[:5] or 'NEON').upper(); feature_action('clan_create',name=(online_username+' Squad')[:24],tag=tag)
                elif event.key == pygame.K_v:
                    feature_clan_join_mode=True; feature_clan_tag_input=''; feature_message='Type clan tag and press ENTER.'
                elif event.key == pygame.K_x:
                    feature_action('clan_leave')
                elif feature_clan_join_mode and event.key == pygame.K_BACKSPACE:
                    feature_clan_tag_input=feature_clan_tag_input[:-1]
                elif feature_clan_join_mode and event.key == pygame.K_RETURN:
                    if feature_clan_tag_input: feature_action('clan_join',tag=feature_clan_tag_input)
                    feature_clan_join_mode=False; feature_clan_tag_input=''
                continue

            if game_state == 'admin':
                if event.key == pygame.K_ESCAPE:
                    game_state = 'online'
                elif event.key == pygame.K_BACKSPACE and not admin_unlocked:
                    admin_password_input = admin_password_input[:-1]
                elif event.key == pygame.K_RETURN and not admin_unlocked:
                    admin_login()
                elif admin_unlocked and event.key == pygame.K_g and admin_selected_player:
                    result=online_request('admin_feature_grant',token=online_token,admin_password=admin_password_input,username=admin_selected_player,amount=100)
                    admin_message=result.get('message',''); admin_load_players()
                elif admin_unlocked and event.key == pygame.K_b:
                    result=online_request('admin_boss_reset',token=online_token,admin_password=admin_password_input)
                    admin_message=result.get('message',''); admin_load_players()
                elif admin_unlocked and event.key == pygame.K_s:
                    result=online_request('admin_advance_season',token=online_token,admin_password=admin_password_input)
                    admin_message=result.get('message',''); admin_load_players()
                continue

            # -------------------------------------------------
            # FULL RESET
            # -------------------------------------------------

            if event.key == pygame.K_p:

                FULL_RESET()

                continue

            # -------------------------------------------------
            # MUSIC
            # -------------------------------------------------

            if event.key == pygame.K_j:

                previous_music()

            elif event.key == pygame.K_k:

                toggle_music()

            elif event.key == pygame.K_l:

                next_music()

            # =================================================
            # LOBBY
            # =================================================

            elif game_state == "lobby":

                if save_data.get("story_complete", False) and event.key in (pygame.K_F1, pygame.K_F2, pygame.K_F3):
                    select_offline_season({pygame.K_F1: 1, pygame.K_F2: 2, pygame.K_F3: 3}[event.key])

                elif (
                    pygame.K_1
                    <= event.key
                    <= pygame.K_7
                ):

                    buy_upgrade(
                        event.key -
                        pygame.K_1
                    )

                elif event.key == pygame.K_RETURN:

                    start_boss()

                elif event.key == pygame.K_F10:
                    game_state='admin'; admin_focus='password'; admin_password_input=''; admin_unlocked=False; admin_players=[]; admin_message=''

                elif event.key == pygame.K_F4:
                    if online_token: feature_refresh(); game_state='features'
                    else: game_state='online'; online_focus='username'; online_load_pending()

                elif event.key == pygame.K_o:

                    game_state = "online"
                    online_focus = "username"
                    online_load_pending()

                elif event.key == pygame.K_r:

                    if online_token:
                        online_create_room("RANKED_COOP")
                        game_state = "online"
                    else:
                        game_state = "online"
                        online_focus = "username"
                        online_load_pending()

                elif event.key == pygame.K_s:

                    game_state = "settings"

            # =================================================
            # ONLINE
            # =================================================

            elif game_state == "profile":
                if event.key == pygame.K_ESCAPE:
                    game_state = "online"
                elif event.key == pygame.K_LEFT:
                    online_profile_avatar_edit = (online_profile_avatar_edit - 1) % 8
                elif event.key == pygame.K_RIGHT:
                    online_profile_avatar_edit = (online_profile_avatar_edit + 1) % 8
                elif event.key == pygame.K_BACKSPACE:
                    online_profile_bio_edit = online_profile_bio_edit[:-1]

            elif game_state == "leaderboard":
                if event.key == pygame.K_ESCAPE:
                    game_state = "online"

            elif game_state == 'online' and event.key == pygame.K_F10:
                game_state='admin'; admin_focus='password'; admin_password_input=''; admin_unlocked=False; admin_players=[]; admin_message=''

            elif game_state == 'online' and event.key == pygame.K_F4:
                if online_token: feature_refresh(); game_state='features'

            elif game_state == "online":

                if event.key == pygame.K_ESCAPE:
                    if online_room:
                        online_leave_room()
                    else:
                        game_state = "lobby"

                elif event.key == pygame.K_TAB and online_token:
                    online_focus = "room_code" if online_focus == "search" else "search"

                elif event.key == pygame.K_TAB and not online_token:
                    online_focus = "password" if online_focus == "username" else "username"

                elif event.key == pygame.K_BACKSPACE and online_token and online_focus == "search":
                    online_search = online_search[:-1]

                elif event.key == pygame.K_BACKSPACE and online_token and online_focus == "room_code":
                    online_room_code_input = online_room_code_input[:-1]

                elif event.key == pygame.K_BACKSPACE and not online_token:
                    if online_focus == "username":
                        online_username_input = online_username_input[:-1]
                    else:
                        online_password_input = online_password_input[:-1]

                elif event.key == pygame.K_RETURN and not online_token:
                    online_username = online_username_input
                    online_login_or_register()

            # =================================================
            # PVP MATCH
            # =================================================

            elif game_state == "match":

                if event.key == pygame.K_ESCAPE:
                    online_leave_room()
                    game_state = "online"
                    pvp_message = ""
                elif event.key == pygame.K_RETURN and online_room and online_room.get("status") == "finished":
                    result = online_request("rematch_room", token=online_token, code=online_room.get("code", ""))
                    if result.get("ok"):
                        online_room.update(result)
                        pvp_hp = 100
                        pvp_winner = None
                        pvp_message = "BACK IN ROOM LOBBY"
                        game_state = "online"
                    else:
                        pvp_message = result.get("message", "Could not return to room lobby.")

            # =================================================
            # RANKED CO-OP
            # =================================================

            elif game_state == "coop":
                if event.key == pygame.K_ESCAPE:
                    online_leave_room()
                    game_state = "online"
                elif event.key == pygame.K_RETURN and online_room and online_room.get("status") == "finished":
                    result = online_request("rematch_room", token=online_token, code=online_room.get("code", ""))
                    if result.get("ok"):
                        online_room.update(result)
                        game_state = "online"

            # =================================================
            # SETTINGS
            # =================================================

            elif game_state == "settings":

                if event.key == pygame.K_LEFT:

                    save_data["difficulty"] -= 1

                    if save_data["difficulty"] < 0:

                        save_data["difficulty"] = 2

                    save_game()

                elif event.key == pygame.K_RIGHT:

                    save_data["difficulty"] += 1

                    if save_data["difficulty"] > 2:

                        save_data["difficulty"] = 0

                    save_game()

                elif event.key == pygame.K_RETURN:

                    save_game()

                    game_state = "lobby"

                elif event.key == pygame.K_ESCAPE:

                    game_state = "lobby"

            # =================================================
            # BOSS
            # =================================================

            elif game_state == "boss":

                if event.key == pygame.K_SPACE:

                    bullets.extend(
                        player.shoot()
                    )

                elif event.key == pygame.K_LSHIFT:

                    player.dash()

                elif event.key == pygame.K_ESCAPE:

                    boss = None

                    enemy_bullets.clear()

                    enemies.clear()

                    bullets.clear()

                    game_state = "lobby"

            # =================================================
            # VICTORY
            # =================================================

            elif game_state == "victory":

                if event.key == pygame.K_RETURN:

                    if current_boss >= len(get_offline_bosses()):

                        if OFFLINE_SEASON < 3:
                            # Advance season without touching coins or upgrades.
                            OFFLINE_SEASON += 1
                            current_boss = 0
                            victory_boss_number = 0
                            boss = None
                            game_state = "lobby"
                            save_game()
                        else:
                            # Final current season: keep the entire save forever.
                            save_data["story_complete"] = True
                            save_game()
                            current_boss = 0
                            victory_boss_number = 0
                            boss = None
                            game_state = "lobby"

                    else:

                        game_state = "lobby"

    # =====================================================
    # ONLINE ROOM / PVP UPDATE
    # =====================================================

    if game_state == "online" and online_room:
        if online_room.get("status") == "playing":
            game_state = "coop" if online_room.get("mode") == "RANKED_COOP" else "match"

    if game_state == "coop":
        if not online_room:
            game_state = "online"
        elif online_room.get("status") == "waiting":
            game_state = "online"
        elif online_room.get("status") == "finished":
            pass
        else:
            update_pvp_local()
            online_match_tick()

    if game_state == "match":
        if not online_room:
            game_state = "online"
        elif online_room.get("status") == "waiting":
            # A player returned to the room or someone left; keep everyone in the room lobby.
            game_state = "online"
            pvp_hp = 100
            pvp_winner = None
        elif online_room.get("status") == "finished":
            pass
        else:
            update_pvp_local()
            online_match_tick()
            if online_room and online_room.get("status") == "finished":
                pvp_winner = online_room.get("winner")

    # =====================================================
    # BOSS UPDATE
    # =====================================================

    if game_state == "boss":

        player.update()

        # -------------------------------------------------
        # Mouse shooting
        # -------------------------------------------------

        mouse = pygame.mouse.get_pressed()

        if mouse[0] or touch_fire:

            bullets.extend(
                player.shoot()
            )

        if touch_dash:
            player.dash()

        # -------------------------------------------------
        # Boss
        # -------------------------------------------------

        if boss:

            boss.update()

        # =================================================
        # PLAYER BULLETS
        # =================================================

        for bullet in bullets[:]:

            bullet.update()

            if (
                bullet.life <= 0
                or
                bullet.x < -100
                or
                bullet.x > WIDTH + 100
                or
                bullet.y < -100
                or
                bullet.y > HEIGHT + 100
            ):

                if bullet in bullets:

                    bullets.remove(
                        bullet
                    )

                continue

            # -------------------------------------------------
            # Boss collision
            # -------------------------------------------------

            if boss:

                if boss.hit_test(bullet.x, bullet.y):

                    boss.take_damage(bullet.damage, bullet.x, bullet.y)

                    particles_add(
                        bullet.x,
                        bullet.y,
                        boss.color,
                        4
                    )

                    if bullet in bullets:

                        bullets.remove(
                            bullet
                        )

                    if boss.hp <= 0:

                        # =================================
                        # BOSS DEFEATED
                        # =================================

                        save_data["coins"] += (
                            player.coins
                        )

                        save_data["coins"] += (
                            boss.reward
                        )

                        player.coins = 0

                        score += (
                            2500 +
                            current_boss * 1000
                        )

                        victory_boss_number = current_boss + 1

                        save_data["best_score"] = max(
                            save_data["best_score"],
                            score
                        )

                        particles_add(
                            boss.x,
                            boss.y,
                            boss.color,
                            180
                        )

                        boss = None

                        current_boss += 1

                        # Offline season-completion tokens only. The hard cap is 90.
                        if current_boss >= len(get_offline_bosses()):
                            award_offline_season_tokens(OFFLINE_SEASON)

                        save_game()

                        # Show VICTORY after EVERY boss.
                        # The victory screen tells the player which boss
                        # number was just defeated, then Enter continues
                        # to the next boss through the lobby.
                        game_state = "victory"

                    continue

        # =================================================
        # ENEMY SPAWN
        # =================================================

        difficulty = get_difficulty()

        spawn_timer -= 1

        base_max = (
            2 +
            current_boss
        )

        max_enemies = int(
            base_max /
            difficulty["spawn"]
        )

        if (
            spawn_timer <= 0
            and
            len(enemies) < max_enemies
        ):

            kinds = [
                "normal",
                "fast"
            ]

            if current_boss >= 1:

                kinds.append(
                    "shooter"
                )

            if current_boss >= 2:

                kinds.append(
                    "tank"
                )

            if current_boss >= 3:

                kinds.append(
                    "exploder"
                )

            enemies.append(
                Enemy(
                    random.choice(kinds)
                )
            )

            spawn_timer = int(
                85 *
                difficulty["spawn"]
            )

        # =================================================
        # ENEMIES
        # =================================================

        for enemy in enemies[:]:

            enemy.update()

            if enemy.hp <= 0:

                if enemy in enemies:

                    enemies.remove(
                        enemy
                    )

                continue

            for bullet in bullets[:]:

                if math.hypot(
                    bullet.x - enemy.x,
                    bullet.y - enemy.y
                ) < enemy.radius:

                    enemy.hp -= bullet.damage

                    if bullet in bullets:

                        bullets.remove(
                            bullet
                        )

                    if enemy.hp <= 0:

                        player.coins += (
                            enemy.coins
                        )

                        score += (
                            enemy.coins * 5
                        )

                        particles_add(
                            enemy.x,
                            enemy.y,
                            enemy.color,
                            15
                        )

                        if enemy in enemies:

                            enemies.remove(
                                enemy
                            )

                    break

        # =================================================
        # ENEMY BULLETS
        # =================================================

        for bullet in enemy_bullets[:]:

            bullet.update()

            if bullet.life <= 0:

                if bullet in enemy_bullets:

                    enemy_bullets.remove(
                        bullet
                    )

                continue

            if math.hypot(
                bullet.x - player.x,
                bullet.y - player.y
            ) < (
                player.radius +
                bullet.radius
            ):

                player.damage_player(
                    bullet.damage
                )

                particles_add(
                    player.x,
                    player.y,
                    RED,
                    8
                )

                if bullet in enemy_bullets:

                    enemy_bullets.remove(
                        bullet
                    )

        # =================================================
        # PARTICLES
        # =================================================

        for p in particles[:]:

            p["x"] += p["vx"]
            p["y"] += p["vy"]

            p["vx"] *= 0.96
            p["vy"] *= 0.96

            p["life"] -= 1

            if p["life"] <= 0:

                particles.remove(
                    p
                )

        # =================================================
        # PLAYER DEAD
        # =================================================

        if player.hp <= 0:

            save_data["coins"] += (
                player.coins
            )

            player.coins = 0

            save_data["best_score"] = max(
                save_data["best_score"],
                score
            )

            save_game()

            boss = None

            enemies.clear()

            enemy_bullets.clear()

            bullets.clear()

            game_state = "lobby"

    # =====================================================
    # DRAW BACKGROUND
    # =====================================================

    screen.fill(DARK)

    for x in range(
        0,
        WIDTH,
        50
    ):

        pygame.draw.line(
            screen,
            GRID,
            (x, 0),
            (x, HEIGHT)
        )

    for y in range(
        0,
        HEIGHT,
        50
    ):

        pygame.draw.line(
            screen,
            GRID,
            (0, y),
            (WIDTH, y)
        )

    # =====================================================
    # BOSS
    # =====================================================

    if game_state == "boss":

        pygame.draw.rect(
            screen,
            (10, 13, 28),
            (
                0,
                0,
                WIDTH,
                65
            )
        )

        pygame.draw.line(
            screen,
            CYAN,
            (
                0,
                64
            ),
            (
                WIDTH,
                64
            ),
            2
        )

        for enemy in enemies:

            enemy.draw()

        if boss:

            boss.draw()

        for bullet in bullets:

            bullet.draw()

        for bullet in enemy_bullets:

            bullet.draw()

        for p in particles:

            pygame.draw.circle(
                screen,
                p["color"],
                (
                    int(p["x"]),
                    int(p["y"])
                ),
                p["size"]
            )

        player.draw()

        # -------------------------------------------------
        # MOBILE TOUCH CONTROLS
        # -------------------------------------------------

        # Joystick
        pygame.draw.circle(
            screen,
            (25, 35, 60),
            JOYSTICK_CENTER,
            JOYSTICK_RADIUS
        )
        pygame.draw.circle(
            screen,
            CYAN,
            JOYSTICK_CENTER,
            JOYSTICK_RADIUS,
            3
        )
        pygame.draw.circle(
            screen,
            (30, 220, 255),
            (int(touch_joystick_pos[0]), int(touch_joystick_pos[1])),
            28
        )
        draw_text(
            "MOVE",
            SMALL,
            WHITE,
            JOYSTICK_CENTER[0],
            JOYSTICK_CENTER[1] - 8,
            True
        )

        # Fire button
        pygame.draw.circle(
            screen,
            (70, 20, 55),
            FIRE_BUTTON_CENTER,
            FIRE_BUTTON_RADIUS
        )
        pygame.draw.circle(
            screen, PINK, FIRE_BUTTON_CENTER, FIRE_BUTTON_RADIUS, 4
        )
        draw_text(
            "FIRE",
            SMALL,
            WHITE,
            FIRE_BUTTON_CENTER[0],
            FIRE_BUTTON_CENTER[1],
            True
        )

        # Dash button
        pygame.draw.circle(
            screen,
            (25, 45, 70),
            DASH_BUTTON_CENTER,
            DASH_BUTTON_RADIUS
        )
        pygame.draw.circle(
            screen, CYAN, DASH_BUTTON_CENTER, DASH_BUTTON_RADIUS, 3
        )
        draw_text(
            "DASH",
            SMALL,
            WHITE,
            DASH_BUTTON_CENTER[0],
            DASH_BUTTON_CENTER[1],
            True
        )

        # -------------------------------------------------
        # HP BAR
        # -------------------------------------------------

        pygame.draw.rect(
            screen,
            (50, 40, 50),
            (
                20,
                80,
                240,
                18
            )
        )

        hp_ratio = 0

        if player.max_hp > 0:

            hp_ratio = (
                max(
                    player.hp,
                    0
                ) /
                player.max_hp
            )

        pygame.draw.rect(
            screen,
            GREEN,
            (
                20,
                80,
                int(
                    240 *
                    hp_ratio
                ),
                18
            )
        )

        draw_text(
            (
                f"HP "
                f"{max(0, int(player.hp))}/"
                f"{player.max_hp}"
            ),
            SMALL,
            WHITE,
            20,
            104
        )

        draw_text(
            f"{offline_season_name()}  BOSS {current_boss + 1}/8",
            FONT,
            PINK,
            300,
            20
        )

        draw_text(
            (
                f"COINS "
                f"{save_data['coins'] + player.coins}"
            ),
            FONT,
            YELLOW,
            500,
            20
        )

        draw_text(
            (
                f"DIFFICULTY: "
                f"{get_difficulty()['name']}"
            ),
            SMALL,
            get_difficulty()["color"],
            760,
            22
        )

        draw_text(
            "SHIFT DASH | SPACE / MOUSE SHOOT | ESC LOBBY",
            SMALL,
            WHITE,
            WIDTH // 2,
            HEIGHT - 25,
            True
        )

    # =====================================================
    # LOBBY
    # =====================================================

    elif game_state == "lobby":

        draw_lobby()

    # =====================================================
    # ONLINE
    # =====================================================

    elif game_state == "online":

        draw_online()

    elif game_state == 'features':

        draw_feature_hub()

    elif game_state == 'admin':

        admin_draw()

    elif game_state == "profile":

        draw_profile_screen()

    elif game_state == "leaderboard":

        draw_leaderboard_screen()

    # =====================================================
    # PVP MATCH
    # =====================================================

    elif game_state == "match":

        draw_pvp_match()

    # =====================================================
    # RANKED CO-OP
    # =====================================================

    elif game_state == "coop":

        draw_ranked_coop()

    # =====================================================
    # SETTINGS
    # =====================================================

    elif game_state == "settings":

        draw_settings()

    # =====================================================
    # VICTORY
    # =====================================================

    elif game_state == "victory":

        screen.fill(DARK)

        draw_text(
            "VICTORY",
            HUGE,
            CYAN,
            WIDTH // 2,
            150,
            True
        )

        draw_text(
            f"BOSS {victory_boss_number} DEFEATED",
            BIG,
            PINK,
            WIDTH // 2,
            250,
            True
        )

        if victory_boss_number >= 8:

            draw_text(
                f"{offline_season_name()} COMPLETE!",
                FONT,
                GREEN,
                WIDTH // 2,
                320,
                True
            )

            if OFFLINE_SEASON == 1:
                draw_text("SEASON 2 UNLOCKED", SMALL, CYAN, WIDTH // 2, 350, True)
            elif OFFLINE_SEASON == 2:
                draw_text("SEASON 3 UNLOCKED", SMALL, CYAN, WIDTH // 2, 350, True)
            else:
                draw_text("ALL CURRENT STORY SEASONS COMPLETE", SMALL, CYAN, WIDTH // 2, 350, True)
                draw_text("YOUR COINS AND UPGRADES ARE SAVED", SMALL, YELLOW, WIDTH // 2, 375, True)

            token_reward = SEASON_TOKEN_REWARDS.get(OFFLINE_SEASON, {}).get(int(save_data.get("difficulty", 1)), 0)
            draw_text(f"TOKENS: {save_data.get('tokens', 0)} / {TOKEN_CAP}   (+{token_reward} THIS SEASON)", SMALL, ORANGE, WIDTH // 2, 400, True)

        else:

            draw_text(
                f"BOSS {victory_boss_number} COMPLETE",
                FONT,
                GREEN,
                WIDTH // 2,
                320,
                True
            )

        draw_text(
            f"FINAL SCORE: {score}",
            FONT,
            YELLOW,
            WIDTH // 2,
            365,
            True
        )

        draw_text(
            (
                f"TOTAL COINS: "
                f"{save_data['coins']}"
            ),
            FONT,
            CYAN,
            WIDTH // 2,
            405,
            True
        )

        draw_text(
            (
                "PRESS ENTER TO CONTINUE"
                if victory_boss_number < 8
                else ("PRESS ENTER FOR SEASON 2" if OFFLINE_SEASON == 1 else ("PRESS ENTER FOR SEASON 3" if OFFLINE_SEASON == 2 else "PRESS ENTER TO RETURN TO LOBBY"))
            ),
            FONT,
            WHITE,
            WIDTH // 2,
            500,
            True
        )

        draw_text(
            "P = FULL RESET",
            SMALL,
            RED,
            WIDTH // 2,
            550,
            True
        )

    pygame.display.flip()


# =========================================================
# EXIT
# =========================================================

save_game()

try:

    pygame.mixer.music.stop()

except:
    pass

pygame.quit()
