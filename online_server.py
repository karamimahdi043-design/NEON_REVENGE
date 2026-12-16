import hashlib
import math
import json
import os
import re
import random
import secrets
import sqlite3
import threading
import time

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'neon_online.db')
TOKEN_TTL = 24 * 60 * 60
ADMIN_PASSWORD = os.environ.get('NEON_ADMIN_PASSWORD', 'CHANGE_THIS_ADMIN_PASSWORD_BEFORE_DEPLOY')

DB_LOCK = threading.Lock()
ROOM_LOCK = threading.Lock()
ROOMS = {}
ROOM_INVITES = {}

ROOM_WIDTH = 1100
ROOM_HEIGHT = 700
PLAYER_RADIUS = 20
BULLET_SPEED = 12.0
BULLET_DAMAGE = 20
BULLET_LIFE = 70
FIRE_COOLDOWN = 0.18
COOP_BOSSES = [
    ('NEON OVERLORD', 1300, 300, 55),
    ('CYBER TITAN', 2500, 500, 65),
    ('THE NEON KING', 4500, 750, 72),
    ('VOID REAPER', 6500, 1100, 78),
    ('NEON DESTROYER', 9000, 1600, 85),
    ('FINAL OMEGA', 13000, 2500, 95),
]


def db():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with DB_LOCK:
        conn = db()
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at REAL NOT NULL,
            last_seen REAL NOT NULL DEFAULT 0,
            play_seconds REAL NOT NULL DEFAULT 0,
            play_last REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at REAL NOT NULL,
            last_seen REAL NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS friend_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at REAL NOT NULL,
            UNIQUE(sender_id, receiver_id),
            FOREIGN KEY(sender_id) REFERENCES users(id),
            FOREIGN KEY(receiver_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS friends (
            user_id INTEGER NOT NULL,
            friend_id INTEGER NOT NULL,
            created_at REAL NOT NULL,
            PRIMARY KEY(user_id, friend_id),
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(friend_id) REFERENCES users(id)
        );
        ''')
        conn.commit()
        # Lightweight migration for existing V1-V8 databases.
        for col, definition in (("play_seconds", "REAL NOT NULL DEFAULT 0"), ("play_last", "REAL NOT NULL DEFAULT 0")):
            try:
                conn.execute(f'ALTER TABLE users ADD COLUMN {col} {definition}')
                conn.commit()
            except sqlite3.OperationalError:
                pass

        try:
            conn.execute('ALTER TABLE users ADD COLUMN rank_points INTEGER NOT NULL DEFAULT 0')
            conn.commit()
        except sqlite3.OperationalError:
