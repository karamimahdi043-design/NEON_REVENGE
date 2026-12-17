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

DB_FILE = os.environ.get('NEON_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'neon_online.db'))
TOKEN_TTL = 24 * 60 * 60
ADMIN_PASSWORD = os.environ.get('NEON_ADMIN_PASSWORD', 'CHANGE_THIS_ADMIN_PASSWORD_BEFORE_DEPLOY')

DB_LOCK = threading.Lock()
ROOM_LOCK = threading.Lock()
ROOMS = {}
ROOM_INVITES = {}
PLAY_SAVE_TIMES = {}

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
    # WAL lets readers continue while a short write transaction is committed.
    # busy_timeout avoids immediate SQLITE_BUSY failures under concurrent users.
    conn = sqlite3.connect(DB_FILE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout=15000')
    conn.execute('PRAGMA synchronous=NORMAL')
    conn.execute('PRAGMA foreign_keys=ON')
    return conn


def init_db():
    with DB_LOCK:
        conn = db()
        conn.execute('PRAGMA journal_mode=WAL')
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
        CREATE TABLE IF NOT EXISTS match_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, mode TEXT NOT NULL,
            result TEXT NOT NULL, xp_earned INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS daily_claims (
            user_id INTEGER NOT NULL, day_key INTEGER NOT NULL, reward INTEGER NOT NULL,
            PRIMARY KEY(user_id, day_key), FOREIGN KEY(user_id) REFERENCES users(id)
        );
        ''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_sessions_user_seen ON sessions(user_id, last_seen)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_match_history_user_created ON match_history(user_id, created_at DESC)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_friend_requests_receiver_status ON friend_requests(receiver_id, status, created_at DESC)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_friends_user ON friends(user_id)')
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
            pass
        migrations = {
            'avatar': "INTEGER NOT NULL DEFAULT 0", 'bio': "TEXT NOT NULL DEFAULT ''",
            'xp': "INTEGER NOT NULL DEFAULT 0", 'wins': "INTEGER NOT NULL DEFAULT 0",
            'losses': "INTEGER NOT NULL DEFAULT 0", 'kills': "INTEGER NOT NULL DEFAULT 0",
            'deaths': "INTEGER NOT NULL DEFAULT 0"
        }
        for col, definition in migrations.items():
            try:
                conn.execute(f'ALTER TABLE users ADD COLUMN {col} {definition}')
                conn.commit()
            except sqlite3.OperationalError:
                pass
        conn.close()


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), 180_000)
    return digest.hex(), salt


def valid_username(username):
    return bool(re.fullmatch(r'[A-Za-z0-9_]{3,20}', username or ''))


def get_user_by_token(token):
    if not token:
        return None
    now = time.time()
    with DB_LOCK:
        conn = db()
        row = conn.execute('''SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                              WHERE s.token=? AND s.last_seen>?''',
                           (token, now - TOKEN_TTL)).fetchone()
        if row:
            conn.execute('UPDATE sessions SET last_seen=? WHERE token=?', (now, token))
            conn.execute('UPDATE users SET last_seen=? WHERE id=?', (now, row['id']))
            conn.commit()
        conn.close()
    return row


def response(ok, message='', **extra):
    out = {'ok': ok, 'message': message}
    out.update(extra)
    return out


def handle(req, authenticated_user=None):
    action = req.get('action')

    if action == 'register':
        username = (req.get('username') or '').strip()
        password = req.get('password') or ''
        if not valid_username(username):
            return response(False, 'Username must be 3-20 letters, numbers, or _.')
        if len(password) < 6:
            return response(False, 'Password must be at least 6 characters.')
        pwd_hash, salt = hash_password(password)
        now = time.time()
        try:
            with DB_LOCK:
                conn = db()
                cur = conn.execute('''INSERT INTO users(username,password_hash,salt,created_at,last_seen)
                                     VALUES(?,?,?,?,?)''', (username, pwd_hash, salt, now, now))
                user_id = cur.lastrowid
                token = secrets.token_urlsafe(32)
                conn.execute('INSERT INTO sessions(token,user_id,created_at,last_seen) VALUES(?,?,?,?)',
                             (token, user_id, now, now))
                conn.commit()
                conn.close()
            return response(True, 'Account created.', username=username, token=token)
        except sqlite3.IntegrityError:
            return response(False, 'That username is already taken.')

    if action == 'login':
        username = (req.get('username') or '').strip()
        password = req.get('password') or ''
        with DB_LOCK:
            conn = db()
            row = conn.execute('SELECT * FROM users WHERE username=? COLLATE NOCASE', (username,)).fetchone()
            conn.close()
        if not row:
            return response(False, 'Username or password is incorrect.')
        digest, _ = hash_password(password, row['salt'])
        if not secrets.compare_digest(digest, row['password_hash']):
            return response(False, 'Username or password is incorrect.')
        now = time.time()
        token = secrets.token_urlsafe(32)
        with DB_LOCK:
            conn = db()
            conn.execute('INSERT INTO sessions(token,user_id,created_at,last_seen) VALUES(?,?,?,?)',
                         (token, row['id'], now, now))
            conn.execute('UPDATE users SET last_seen=? WHERE id=?', (now, row['id']))
            conn.commit()
            conn.close()
        return response(True, 'Login successful.', username=row['username'], token=token)

    # Developer authentication is independent from a normal player login.
    # The password is supplied by the host environment, never embedded here.
    if action == 'admin_login':
        supplied = str(req.get('admin_password') or '')
        if not ADMIN_PASSWORD or ADMIN_PASSWORD == 'CHANGE_THIS_ADMIN_PASSWORD_BEFORE_DEPLOY':
            return response(False, 'Developer password is not configured on the server.')
        if not secrets.compare_digest(supplied, ADMIN_PASSWORD):
            return response(False, 'Invalid developer password.')
        return response(True, 'Developer access granted.')

    if action == 'admin_players':
        supplied = str(req.get('admin_password') or '')
        if not ADMIN_PASSWORD or ADMIN_PASSWORD == 'CHANGE_THIS_ADMIN_PASSWORD_BEFORE_DEPLOY':
            return response(False, 'Developer password is not configured on the server.')
        if not secrets.compare_digest(supplied, ADMIN_PASSWORD):
            return response(False, 'Invalid developer password.')
        with DB_LOCK:
            conn = db()
            rows = conn.execute('''
                SELECT id, username, created_at, last_seen, rank_points, play_seconds,
                       avatar, bio, xp, wins, losses, kills, deaths
                FROM users ORDER BY id ASC
            ''').fetchall()
            history_rows = conn.execute('''
                SELECT user_id, mode, result, xp_earned, created_at
                FROM match_history
                ORDER BY id DESC
            ''').fetchall()
            conn.close()

        now = time.time()
        histories = {}
        for h in history_rows:
            bucket = histories.setdefault(int(h['user_id']), [])
            if len(bucket) < 10:
                bucket.append({
                    'mode': h['mode'], 'result': h['result'],
                    'xp_earned': int(h['xp_earned'] or 0),
                    'created_at': float(h['created_at'] or 0)
                })

        players = []
        total_play_seconds = 0
        online_count = 0
        for r in rows:
            seconds = int(max(0, float(r['play_seconds'] or 0)))
            online = (now - float(r['last_seen'] or 0)) < 90
            total_play_seconds += seconds
            online_count += int(online)
            xp = int(r['xp'] or 0)
            players.append({
                'id': int(r['id']), 'username': r['username'], 'online': online,
                'created_at': float(r['created_at'] or 0),
                'last_seen': float(r['last_seen'] or 0),
                'rank_points': int(r['rank_points'] or 0),
                'play_seconds': seconds, 'hours': seconds // 3600,
                'minutes': (seconds % 3600) // 60,
                'avatar': int(r['avatar'] or 0), 'bio': r['bio'] or '',
                'xp': xp, 'level': 1 + xp // 500,
                'wins': int(r['wins'] or 0), 'losses': int(r['losses'] or 0),
                'kills': int(r['kills'] or 0), 'deaths': int(r['deaths'] or 0),
                'match_history': histories.get(int(r['id']), [])
            })
        return response(
            True, players=players, total_players=len(players),
            online_players=online_count, total_play_seconds=total_play_seconds
        )

    user = authenticated_user or get_user_by_token(req.get('token'))
    if not user:
        return response(False, 'Please log in first.')

    if action == 'resume':
        return response(True, 'Session resumed.', username=user['username'], rank_points=int(user['rank_points']) if 'rank_points' in user.keys() else 0)

    if action == 'profile_get':
        with DB_LOCK:
            conn = db()
            row = conn.execute('''SELECT username, avatar, bio, xp, wins, losses, kills, deaths,
                                  rank_points, play_seconds, created_at FROM users WHERE id=?''', (user['id'],)).fetchone()
            recent = conn.execute('''SELECT mode, result, xp_earned, created_at FROM match_history
                                     WHERE user_id=? ORDER BY id DESC LIMIT 8''', (user['id'],)).fetchall()
            conn.close()
        if not row:
            return response(False, 'Profile not found.')
        xp = int(row['xp'] or 0)
        level = 1 + xp // 500
        return response(True, profile={
            'username': row['username'], 'avatar': int(row['avatar'] or 0), 'bio': row['bio'] or '',
            'xp': xp, 'level': level, 'level_progress': xp % 500,
            'wins': int(row['wins'] or 0), 'losses': int(row['losses'] or 0),
            'kills': int(row['kills'] or 0), 'deaths': int(row['deaths'] or 0),
            'rank_points': int(row['rank_points'] or 0),
            'play_seconds': int(row['play_seconds'] or 0), 'created_at': float(row['created_at'] or 0)
        }, history=[{'mode': r['mode'], 'result': r['result'], 'xp_earned': int(r['xp_earned']), 'created_at': float(r['created_at'])} for r in recent])

    if action == 'profile_update':
        try:
            avatar = int(req.get('avatar', 0))
        except (TypeError, ValueError):
            return response(False, 'Invalid avatar.')
        if avatar < 0 or avatar > 7:
            return response(False, 'Avatar must be between 0 and 7.')
        bio = re.sub(r'[\r\n\t]+', ' ', str(req.get('bio') or '')).strip()[:80]
        with DB_LOCK:
            conn = db()
            conn.execute('UPDATE users SET avatar=?, bio=? WHERE id=?', (avatar, bio, user['id']))
            conn.commit()
            conn.close()
        return response(True, 'Profile saved.', avatar=avatar, bio=bio)

    if action == 'daily_mission':
        now = time.time()
        day_key = int(now // 86400)
        day_start = day_key * 86400
        with DB_LOCK:
            conn = db()
            row = conn.execute('SELECT COUNT(*) AS n FROM match_history WHERE user_id=? AND created_at>=?',
                               (user['id'], day_start)).fetchone()
            claim = conn.execute('SELECT reward FROM daily_claims WHERE user_id=? AND day_key=?',
                                 (user['id'], day_key)).fetchone()
            conn.close()
        matches_today = int(row['n'] or 0)
        return response(True, mission={'title':'DAILY DEPLOYMENT', 'description':'Complete one online match',
            'progress':min(matches_today,1), 'target':1, 'reward':80,
            'complete':matches_today >= 1, 'claimed':claim is not None})

    if action == 'daily_claim':
        now = time.time()
        day_key = int(now // 86400)
        day_start = day_key * 86400
        with DB_LOCK:
            conn = db()
            row = conn.execute('SELECT COUNT(*) AS n FROM match_history WHERE user_id=? AND created_at>=?',
                               (user['id'], day_start)).fetchone()
            if int(row['n'] or 0) < 1:
                conn.close()
                return response(False, 'Complete one online match first.')
            try:
                conn.execute('INSERT INTO daily_claims(user_id,day_key,reward) VALUES(?,?,80)', (user['id'], day_key))
                conn.execute('UPDATE users SET xp=xp+80 WHERE id=?', (user['id'],))
                conn.commit()
            except sqlite3.IntegrityError:
                conn.close()
                return response(False, 'Daily reward already claimed.')
            conn.close()
        return response(True, 'Daily reward claimed: +80 XP.', reward=80)

    if action == 'leaderboard':
        with DB_LOCK:
            conn = db()
            rows = conn.execute('''SELECT username, avatar, xp, wins, losses, kills, rank_points
                                   FROM users ORDER BY rank_points DESC, xp DESC LIMIT 20''').fetchall()
            conn.close()
        return response(True, players=[{'username': r['username'], 'avatar': int(r['avatar'] or 0),
            'level': 1 + int(r['xp'] or 0)//500, 'wins': int(r['wins'] or 0),
            'losses': int(r['losses'] or 0), 'kills': int(r['kills'] or 0),
            'rank_points': int(r['rank_points'] or 0)} for r in rows])

    if action == 'search':
        query = (req.get('query') or '').strip()
        if not query:
            return response(False, 'Search text is empty.')
        with DB_LOCK:
            conn = db()
            rows = conn.execute('''SELECT username,last_seen FROM users
                                   WHERE username LIKE ? COLLATE NOCASE AND id != ?
                                   ORDER BY username LIMIT 10''', (f'%{query}%', user['id'])).fetchall()
            conn.close()
        now = time.time()
        results = [{'username': r['username'], 'online': (now - r['last_seen']) < 90} for r in rows]
        return response(True, results=results)

    if action == 'friend_request':
        target = (req.get('target') or '').strip()
        with DB_LOCK:
            conn = db()
            target_row = conn.execute('SELECT id,username FROM users WHERE username=? COLLATE NOCASE', (target,)).fetchone()
            if not target_row:
                conn.close()
                return response(False, 'Player not found.')
            if target_row['id'] == user['id']:
                conn.close()
                return response(False, 'You cannot add yourself.')
            existing_friend = conn.execute('''SELECT 1 FROM friends WHERE user_id=? AND friend_id=?''',
                                           (user['id'], target_row['id'])).fetchone()
            if existing_friend:
                conn.close()
                return response(False, 'You are already friends.')
            existing = conn.execute('''SELECT status FROM friend_requests
                                       WHERE sender_id=? AND receiver_id=?''',
                                    (user['id'], target_row['id'])).fetchone()
            if existing and existing['status'] == 'pending':
                conn.close()
                return response(False, 'Friend request already sent.')
            now = time.time()
            if existing:
                conn.execute('UPDATE friend_requests SET status="pending",created_at=? WHERE sender_id=? AND receiver_id=?',
                             (now, user['id'], target_row['id']))
            else:
                conn.execute('''INSERT INTO friend_requests(sender_id,receiver_id,status,created_at)
                                VALUES(?,?,"pending",?)''', (user['id'], target_row['id'], now))
            conn.commit()
            conn.close()
        return response(True, f'Friend request sent to {target_row["username"]}.')

    if action == 'pending':
        with DB_LOCK:
            conn = db()
            rows = conn.execute('''SELECT fr.id, u.username FROM friend_requests fr
                                   JOIN users u ON u.id=fr.sender_id
                                   WHERE fr.receiver_id=? AND fr.status="pending"
                                   ORDER BY fr.created_at DESC LIMIT 20''', (user['id'],)).fetchall()
            conn.close()
        return response(True, pending=[{'id': r['id'], 'username': r['username']} for r in rows])

    if action in ('accept_friend', 'decline_friend'):
        target = (req.get('username') or '').strip()
        with DB_LOCK:
            conn = db()
            sender = conn.execute('SELECT id,username FROM users WHERE username=? COLLATE NOCASE', (target,)).fetchone()
            if not sender:
                conn.close()
                return response(False, 'Player not found.')
            fr = conn.execute('''SELECT id FROM friend_requests
                                 WHERE sender_id=? AND receiver_id=? AND status="pending"''',
                              (sender['id'], user['id'])).fetchone()
            if not fr:
                conn.close()
                return response(False, 'No pending request from that player.')
            now = time.time()
            if action == 'accept_friend':
                conn.execute('UPDATE friend_requests SET status="accepted" WHERE id=?', (fr['id'],))
                conn.execute('INSERT OR IGNORE INTO friends(user_id,friend_id,created_at) VALUES(?,?,?)',
                             (user['id'], sender['id'], now))
                conn.execute('INSERT OR IGNORE INTO friends(user_id,friend_id,created_at) VALUES(?,?,?)',
                             (sender['id'], user['id'], now))
                message = f'You are now friends with {sender["username"]}.'
            else:
                conn.execute('UPDATE friend_requests SET status="declined" WHERE id=?', (fr['id'],))
                message = f'Friend request from {sender["username"]} declined.'
            conn.commit()
            conn.close()
        return response(True, message)

    if action == 'friends':
        with DB_LOCK:
            conn = db()
            rows = conn.execute('''SELECT u.username,u.last_seen FROM friends f
                                   JOIN users u ON u.id=f.friend_id
                                   WHERE f.user_id=? ORDER BY u.username LIMIT 50''', (user['id'],)).fetchall()
            conn.close()
        now = time.time()
        return response(True, friends=[{'username': r['username'], 'online': (now-r['last_seen']) < 90} for r in rows], rank_points=int(user['rank_points']) if 'rank_points' in user.keys() else 0)

    # ---------------------------------------------------------
    # ROOM LOBBY / INVITES / 1V1 / 2V2
    # ---------------------------------------------------------
    if action == 'create_room':
        mode = str(req.get('mode', '1V1')).upper()
        if mode not in ('1V1', '2V2', 'RANKED_COOP'):
            mode = '1V1'
        max_players = 2 if mode == '1V1' else 4
        min_players = 1 if mode == 'RANKED_COOP' else max_players
        with ROOM_LOCK:
            code = None
            for _ in range(50):
                candidate = secrets.token_hex(3).upper()
                if candidate not in ROOMS:
                    code = candidate
                    break
            if not code:
                return response(False, 'Could not create a room.')
            ROOMS[code] = {
                'host': user['username'],
                'mode': mode,
                'max_players': max_players,
                'min_players': min_players,
                'status': 'waiting',
                'winner_team': None,
                'created': time.time(),
                'last_tick': time.time(),
                'players': {},
                'bullets': [],
                'enemy_bullets': [],
                'boss_index': 0,
                'boss_hp': COOP_BOSSES[0][1] if mode == 'RANKED_COOP' else None,
                'boss_max_hp': COOP_BOSSES[0][1] if mode == 'RANKED_COOP' else None,
                'rank_score': 0,
                'coop_result': None,
                'stats_recorded': False,
            }
            ROOMS[code]['players'][user['username']] = {
                'x': 250.0, 'y': 300.0, 'hp': 100, 'angle': 0.0,
                'last': time.time(), 'cooldown': 0.0, 'slot': 1, 'team': 1,
                'stats_ready': False, 'max_hp': 100, 'damage': 18, 'fire_delay': 8, 'crit': 0.0, 'multishot': 0, 'speed': 5.2, 'kills': 0, 'deaths': 0
            }
        return response(True, code=code, status='waiting', mode=mode, max_players=max_players, min_players=min_players)

    if action == 'invite_to_room':
        code = (req.get('code') or '').strip().upper()
        target = (req.get('target') or '').strip()
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if not room:
                return response(False, 'Room not found.')
            if room['host'] != user['username']:
                return response(False, 'Only the host can invite players.')
            if room['status'] != 'waiting':
                return response(False, 'The match has already started.')
            if target == user['username'] or target in room['players']:
                return response(False, 'Player is already in the room.')
            if len(room['players']) >= room['max_players']:
                return response(False, 'Room is full.')
        with DB_LOCK:
            conn = db()
            me = conn.execute('SELECT id FROM users WHERE username=? COLLATE NOCASE', (user['username'],)).fetchone()
            target_row = conn.execute('SELECT id,username FROM users WHERE username=? COLLATE NOCASE', (target,)).fetchone()
            if not target_row:
                conn.close()
                return response(False, 'Player not found.')
            friend = conn.execute('''SELECT 1 FROM friends WHERE user_id=? AND friend_id=?''', (me['id'], target_row['id'])).fetchone()
            conn.close()
            if not friend:
                return response(False, 'You can invite friends only.')
        invite = {'code': code, 'host': user['username'], 'mode': room['mode'], 'created': time.time()}
        with ROOM_LOCK:
            existing = ROOM_INVITES.setdefault(target_row['username'], [])
            existing[:] = [i for i in existing if i.get('code') != code and time.time()-i.get('created',0) < 120]
            existing.append(invite)
        return response(True, 'Invite sent.')

    if action == 'room_invites':
        now = time.time()
        with ROOM_LOCK:
            items = ROOM_INVITES.get(user['username'], [])
            clean = []
            for inv in items:
                room = ROOMS.get(inv.get('code'))
                if room and room.get('status') == 'waiting' and now - inv.get('created', 0) < 120:
                    clean.append(inv)
            ROOM_INVITES[user['username']] = clean
            return response(True, invites=clean)

    if action == 'join_room':
        code = (req.get('code') or '').strip().upper()
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if not room:
                return response(False, 'Room not found.')
            if room['status'] not in ('waiting', 'finished'):
                return response(False, 'Match already started.')
            if user['username'] in room['players']:
                return response(True, code=code, status='waiting', mode=room['mode'], max_players=room['max_players'], min_players=room.get('min_players', room['max_players']))
            if len(room['players']) >= room['max_players']:
                return response(False, 'Room is full.')
            slot = len(room['players']) + 1
            team = 1 if slot <= 2 else 2
            if room['mode'] == '1V1':
                team = slot
            elif room['mode'] == 'RANKED_COOP':
                team = 1
            spawn = [(250,300),(850,300),(250,520),(850,520)][slot-1]
            angle = 0 if team == 1 else math.pi
            room['players'][user['username']] = {
                'x': float(spawn[0]), 'y': float(spawn[1]), 'hp': 100, 'angle': angle,
                'last': time.time(), 'cooldown': 0.0, 'slot': slot, 'team': team,
                    'stats_ready': False, 'max_hp': 100, 'damage': 18, 'fire_delay': 8, 'crit': 0.0, 'multishot': 0, 'speed': 5.2, 'kills': 0, 'deaths': 0
            }
            ROOM_INVITES.get(user['username'], [])[:] = [i for i in ROOM_INVITES.get(user['username'], []) if i.get('code') != code]
        return response(True, code=code, status='waiting', mode=room['mode'], max_players=room['max_players'])

    if action == 'start_room':
        code = (req.get('code') or '').strip().upper()
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if not room:
                return response(False, 'Room not found.')
            if room['host'] != user['username']:
                return response(False, 'Only the host can start the match.')
            required = room.get('min_players', room['max_players'])
            if len(room['players']) < required:
                return response(False, f"Need at least {required} player(s) to start.")
            if room['mode'] != 'RANKED_COOP' and len(room['players']) != room['max_players']:
                return response(False, f"Need {room['max_players']} players to start.")
            room['status'] = 'playing'
            room['winner_team'] = None
            room['bullets'] = []
            room['enemy_bullets'] = []
            room['boss_index'] = 0
            room['boss_hp'] = COOP_BOSSES[0][1] if room['mode'] == 'RANKED_COOP' else None
            room['boss_max_hp'] = COOP_BOSSES[0][1] if room['mode'] == 'RANKED_COOP' else None
            room['rank_score'] = 0
            room['coop_result'] = None
            room['stats_recorded'] = False
            room['boss_last_attack'] = 0
            room['boss_x'] = ROOM_WIDTH / 2
            room['boss_y'] = 130.0
            room['last_tick'] = time.time()
            for name, pdata in room['players'].items():
                slot = pdata['slot']
                spawn = [(250,300),(850,300),(250,520),(850,520)][slot-1]
                pdata.update({'x': float(spawn[0]), 'y': float(spawn[1]), 'hp': 100,
                              'angle': 0.0 if pdata['team']==1 else math.pi,
                              'last': time.time(), 'cooldown': 0.0})
        return response(True, status='playing')

    if action == 'room_state':
        code = (req.get('code') or '').strip().upper()
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if not room:
                return response(False, 'Room closed.', room_closed=True)
            if user['username'] not in room['players']:
                return response(False, 'You are not in this room.')
            now = time.time()
            room['players'][user['username']]['last'] = now
            for name, pdata in list(room['players'].items()):
                if now - pdata['last'] > 12:
                    del room['players'][name]
            if room['status'] == 'playing' and room['mode'] != 'RANKED_COOP' and len(room['players']) < room['max_players']:
                room['status'] = 'waiting'
                room['winner_team'] = None
                room['bullets'] = []
            players = {name: {k: pdata[k] for k in ('x','y','hp','angle','slot','team')} for name,pdata in room['players'].items()}
            return response(True, code=code, status=room['status'], mode=room['mode'], max_players=room['max_players'], min_players=room.get('min_players', room['max_players']), host=room['host'], winner_team=room['winner_team'], players=players, bullets=room['bullets'], enemy_bullets=room.get('enemy_bullets', []), boss_index=room.get('boss_index',0), boss_hp=room.get('boss_hp'), boss_max_hp=room.get('boss_max_hp'), rank_score=room.get('rank_score',0), coop_result=room.get('coop_result'), boss_x=room.get('boss_x', ROOM_WIDTH/2), boss_y=room.get('boss_y', 130.0))

    if action == 'match_update':
        code = (req.get('code') or '').strip().upper()
        try:
            x = float(req.get('x', 250)); y = float(req.get('y', 380)); angle = float(req.get('angle', 0))
        except (TypeError, ValueError):
            return response(False, 'Invalid player state.')
        shoot = bool(req.get('shoot'))
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if not room or user['username'] not in room['players']:
                return response(False, 'Room closed.', room_closed=True)
            if room['status'] != 'playing':
                players = {name: {k: pdata[k] for k in ('x','y','hp','angle','slot','team')} for name,pdata in room['players'].items()}
                return response(True, status=room['status'], mode=room['mode'], max_players=room['max_players'], players=players, bullets=room['bullets'], enemy_bullets=room.get('enemy_bullets', []), winner_team=room['winner_team'], boss_index=room.get('boss_index',0), boss_hp=room.get('boss_hp'), boss_max_hp=room.get('boss_max_hp'), rank_score=room.get('rank_score',0), coop_result=room.get('coop_result'), boss_x=room.get('boss_x', ROOM_WIDTH/2), boss_y=room.get('boss_y', 130.0))
            now = time.time()
            # Persist playtime at most once every 10 seconds, not on every
            # realtime packet. This keeps SQLite out of the hot match loop.
            last_saved = PLAY_SAVE_TIMES.get(user['id'], 0.0)
            if now - last_saved >= 10.0:
                with DB_LOCK:
                    ctime = db()
                    prow = ctime.execute('SELECT play_last FROM users WHERE id=?', (user['id'],)).fetchone()
                    prev_play = float(prow['play_last'] or 0) if prow else 0.0
                    delta_play = max(0.0, min(now - prev_play, 15.0)) if prev_play else 0.0
                    ctime.execute('UPDATE users SET play_seconds=play_seconds+?, play_last=? WHERE id=?', (delta_play, now, user['id']))
                    ctime.commit()
                    ctime.close()
                PLAY_SAVE_TIMES[user['id']] = now

            # Ranked co-op: server-authoritative boss combat.
            if room['mode'] == 'RANKED_COOP':
                me = room['players'][user['username']]
                me['x'] = max(30.0, min(ROOM_WIDTH-30.0, x))
                me['y'] = max(105.0, min(ROOM_HEIGHT-30.0, y))
                me['angle'] = angle
                me['last'] = now

                # Pull the player's saved upgrade stats from the client once per run.
                # These are the same upgrade formulas used by the offline Player class.
                try:
                    # Ranked rules: ONLY HP and Damage upgrades matter, each capped at LV10.
                    # All other offline upgrades are disabled in Ranked.
                    max_hp = max(100, min(300, int(req.get('max_hp', 100))))
                    damage = max(1, min(88, int(req.get('damage', 18))))
                    fire_delay = 8
                    crit = 0.0
                    multishot = 0
                    speed = 5.2
                except (TypeError, ValueError):
                    max_hp, damage, fire_delay, crit, multishot, speed = 100, 18, 8, 0.0, 0, 5.2
                if not me.get('stats_ready'):
                    me['max_hp'] = max_hp
                    me['damage'] = damage
                    me['fire_delay'] = fire_delay
                    me['crit'] = crit
                    me['multishot'] = multishot
                    me['speed'] = speed
                    me['hp'] = max_hp
                    me['stats_ready'] = True
                else:
                    me['max_hp'] = max_hp
                    me['damage'] = damage
                    me['fire_delay'] = fire_delay
                    me['crit'] = crit
                    me['multishot'] = multishot
                    me['speed'] = speed
                    me['hp'] = min(me['hp'], max_hp)

                dt = min(0.08, max(0.0, now - room['last_tick']))
                room['last_tick'] = now
                boss_index = room['boss_index']
                boss_name, boss_base_hp, reward, boss_radius = COOP_BOSSES[boss_index]

                # Boss movement: same basic chase behavior as offline Boss.update().
                living = [p for p in room['players'].values() if p['hp'] > 0]
                if living:
                    target = min(living, key=lambda p: math.hypot(p['x']-room['boss_x'], p['y']-room['boss_y']))
                    dx = target['x'] - room['boss_x']
                    dy = target['y'] - room['boss_y']
                    dist = math.hypot(dx, dy)
                    boss_speed = 1.25 + boss_index * 0.14
                    if dist > 250:
                        room['boss_x'] += dx / dist * boss_speed * (dt * 60.0)
                        room['boss_y'] += dy / dist * boss_speed * (dt * 60.0)
                    room['boss_x'] = max(boss_radius, min(ROOM_WIDTH-boss_radius, room['boss_x']))
                    room['boss_y'] = max(105+boss_radius, min(ROOM_HEIGHT-boss_radius, room['boss_y']))

                # Fire rate + real multi-shot + critical hits from the player's upgrades.
                if shoot and me['cooldown'] <= now and me['hp'] > 0:
                    bullet_count = 1 + me['multishot'] * 2
                    if bullet_count == 1:
                        spreads = [0.0]
                    elif bullet_count == 3:
                        spreads = [-0.24, 0.0, 0.24]
                    else:
                        spreads = [-0.42, -0.21, 0.0, 0.21, 0.42]
                    for spread in spreads:
                        a = angle + spread
                        damage_value = me['damage']
                        if random.random() < me['crit']:
                            damage_value *= 2
                        room['bullets'].append({
                            'owner': user['username'], 'team': me['team'],
                            'x': me['x'] + math.cos(a)*24, 'y': me['y'] + math.sin(a)*24,
                            'vx': math.cos(a)*BULLET_SPEED, 'vy': math.sin(a)*BULLET_SPEED,
                            'life': BULLET_LIFE, 'damage': damage_value
                        })
                    me['cooldown'] = now + (me['fire_delay'] / 60.0)

                for b in room['bullets'][:]:
                    b['x'] += b['vx'] * (dt * 60.0)
                    b['y'] += b['vy'] * (dt * 60.0)
                    b['life'] -= dt * 60.0
                    if math.hypot(b['x'] - room['boss_x'], b['y'] - room['boss_y']) <= boss_radius + 5:
                        room['boss_hp'] = max(0, room['boss_hp'] - int(b.get('damage', 18)))
                        room['bullets'].remove(b)
                        continue
                    if b['life'] <= 0 or b['x'] < -50 or b['x'] > ROOM_WIDTH+50 or b['y'] < 80 or b['y'] > ROOM_HEIGHT+50:
                        room['bullets'].remove(b)

                # Boss attacks originate from the moving boss, like offline boss attacks.
                attack_interval = max(0.53, (70 - boss_index * 4) / 60.0)
                if now - room.get('boss_last_attack', 0) >= attack_interval and living:
                    count = 10 + boss_index
                    for i in range(count):
                        a = i * math.tau / count
                        speed_b = 3.6 + boss_index * 0.25
                        room['enemy_bullets'].append({
                            'x': room['boss_x'], 'y': room['boss_y'],
                            'vx': math.cos(a)*speed_b, 'vy': math.sin(a)*speed_b,
                            'life': 140, 'damage': 7 + boss_index*2
                        })
                    room['boss_last_attack'] = now

                for eb in room['enemy_bullets'][:]:
                    eb['x'] += eb['vx'] * (dt * 60.0)
                    eb['y'] += eb['vy'] * (dt * 60.0)
                    eb['life'] -= dt * 60.0
                    hit = False
                    for pname, target in room['players'].items():
                        if target['hp'] <= 0:
                            continue
                        if math.hypot(eb['x']-target['x'], eb['y']-target['y']) <= PLAYER_RADIUS + 5:
                            target['hp'] = max(0, target['hp'] - eb['damage'])
                            room['enemy_bullets'].remove(eb)
                            hit = True
                            break
                    if hit:
                        continue
                    if eb['life'] <= 0 or eb['x'] < -50 or eb['x'] > ROOM_WIDTH+50 or eb['y'] < 70 or eb['y'] > ROOM_HEIGHT+50:
                        room['enemy_bullets'].remove(eb)

                if room['boss_hp'] <= 0:
                    room['rank_score'] += reward
                    room['boss_index'] += 1
                    room['bullets'] = []
                    room['enemy_bullets'] = []
                    room['boss_x'] = ROOM_WIDTH / 2
                    room['boss_y'] = 130.0
                    for pdata in room['players'].values():
                        if pdata['hp'] > 0:
                            pdata['hp'] = min(pdata.get('max_hp',100), pdata['hp'] + 35)
                    if room['boss_index'] >= len(COOP_BOSSES):
                        room['status'] = 'finished'
                        room['coop_result'] = 'VICTORY'
                        room['boss_hp'] = 0
                        room['boss_max_hp'] = COOP_BOSSES[-1][1]
                        points = room['rank_score']
                        with DB_LOCK:
                            conn = db()
                            for pname in room['players']:
                                conn.execute('UPDATE users SET rank_points=rank_points+? WHERE username=?', (points, pname))
                            conn.commit(); conn.close()
                    else:
                        room['boss_hp'] = COOP_BOSSES[room['boss_index']][1]
                        room['boss_max_hp'] = room['boss_hp']

                if not any(p['hp'] > 0 for p in room['players'].values()):
                    room['status'] = 'finished'
                    room['coop_result'] = 'DEFEAT'

                if room['status'] == 'finished' and not room.get('stats_recorded'):
                    room['stats_recorded'] = True
                    won = room.get('coop_result') == 'VICTORY'
                    earned = 250 + min(500, int(room.get('rank_score', 0) // 20)) if won else 40
                    with DB_LOCK:
                        conn = db()
                        for pname in room['players']:
                            conn.execute('''UPDATE users SET wins=wins+?, losses=losses+?, xp=xp+?, rank_points=rank_points+?
                                            WHERE username=? COLLATE NOCASE''',
                                         (int(won), int(not won), earned, 0, pname))
                            uidrow = conn.execute('SELECT id FROM users WHERE username=? COLLATE NOCASE', (pname,)).fetchone()
                            if uidrow:
                                conn.execute('INSERT INTO match_history(user_id,mode,result,xp_earned,created_at) VALUES(?,?,?,?,?)',
                                             (uidrow['id'], 'RANKED_COOP', 'VICTORY' if won else 'DEFEAT', earned, now))
                        conn.commit(); conn.close()

                players = {name: {k: pdata[k] for k in ('x','y','hp','angle','slot','team')} for name,pdata in room['players'].items()}
                return response(True, status=room['status'], mode=room['mode'], max_players=room['max_players'], min_players=room.get('min_players',1), winner_team=None, players=players, bullets=room['bullets'], enemy_bullets=room['enemy_bullets'], boss_index=room['boss_index'], boss_hp=room['boss_hp'], boss_max_hp=room['boss_max_hp'], boss_x=room['boss_x'], boss_y=room['boss_y'], boss_radius=COOP_BOSSES[min(room['boss_index'], len(COOP_BOSSES)-1)][3], rank_score=room['rank_score'], coop_result=room['coop_result'])
            dt = min(0.08, max(0.0, now - room['last_tick']))
            me = room['players'][user['username']]
            me['x'] = max(30.0, min(ROOM_WIDTH-30.0, x))
            me['y'] = max(105.0, min(ROOM_HEIGHT-30.0, y))
            me['angle'] = angle
            me['last'] = now
            dt = min(0.08, max(0.0, now - room['last_tick']))
            room['last_tick'] = now
            for b in room['bullets']:
                b['x'] += b['vx'] * (dt * 60.0)
                b['y'] += b['vy'] * (dt * 60.0)
                b['life'] -= dt * 60.0
            if shoot and me['cooldown'] <= now:
                speed = BULLET_SPEED
                room['bullets'].append({'owner': user['username'], 'team': me['team'], 'x': me['x'] + math.cos(angle)*24,
                                        'y': me['y'] + math.sin(angle)*24, 'vx': math.cos(angle)*speed,
                                        'vy': math.sin(angle)*speed, 'life': BULLET_LIFE})
                me['cooldown'] = now + FIRE_COOLDOWN
            for b in room['bullets'][:]:
                hit = False
                for target_name, target in room['players'].items():
                    if target_name == b['owner'] or target['team'] == b['team'] or target['hp'] <= 0:
                        continue
                    if math.hypot(b['x']-target['x'], b['y']-target['y']) <= PLAYER_RADIUS + 5:
                        old_hp = target['hp']
                        target['hp'] = max(0, target['hp'] - BULLET_DAMAGE)
                        if old_hp > 0 and target['hp'] <= 0:
                            killer = room['players'].get(b.get('owner'))
                            if killer is not None:
                                killer['kills'] = int(killer.get('kills', 0)) + 1
                            target['deaths'] = int(target.get('deaths', 0)) + 1
                        room['bullets'].remove(b)
                        hit = True
                        break
                if hit:
                    continue
                if b['life'] <= 0 or b['x'] < -50 or b['x'] > ROOM_WIDTH+50 or b['y'] < 80 or b['y'] > ROOM_HEIGHT+50:
                    room['bullets'].remove(b)
            alive = {1: 0, 2: 0}
            for pdata in room['players'].values():
                if pdata['hp'] > 0:
                    alive[pdata['team']] += 1
            if alive[1] == 0 or alive[2] == 0:
                room['winner_team'] = 1 if alive[1] > 0 else 2
                room['status'] = 'finished'
            if room['status'] == 'finished' and not room.get('stats_recorded'):
                room['stats_recorded'] = True
                with DB_LOCK:
                    conn = db()
                    for pname, pdata in room['players'].items():
                        won = int(pdata.get('team') == room['winner_team'])
                        earned = 120 if won else 35
                        conn.execute('''UPDATE users SET wins=wins+?, losses=losses+?, kills=kills+?, deaths=deaths+?,
                                        xp=xp+?, rank_points=rank_points+? WHERE username=? COLLATE NOCASE''',
                                     (won, 1-won, int(pdata.get('kills',0)), int(pdata.get('deaths',0)), earned, 20 if won else 0, pname))
                        uidrow = conn.execute('SELECT id FROM users WHERE username=? COLLATE NOCASE', (pname,)).fetchone()
                        if uidrow:
                            conn.execute('INSERT INTO match_history(user_id,mode,result,xp_earned,created_at) VALUES(?,?,?,?,?)',
                                         (uidrow['id'], room['mode'], 'VICTORY' if won else 'DEFEAT', earned, now))
                    conn.commit(); conn.close()
            players = {name: {k: pdata[k] for k in ('x','y','hp','angle','slot','team')} for name,pdata in room['players'].items()}
            return response(True, status=room['status'], mode=room['mode'], max_players=room['max_players'], winner_team=room['winner_team'], players=players, bullets=room['bullets'])

    if action == 'rematch_room':
        code = (req.get('code') or '').strip().upper()
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if not room:
                return response(False, 'Room not found.')
            if user['username'] not in room['players']:
                return response(False, 'You are not in this room.')
            if room['mode'] != 'RANKED_COOP' and len(room['players']) != room['max_players']:
                return response(False, f'Need {room["max_players"]} players to rematch.')
            if room['mode'] == 'RANKED_COOP' and len(room['players']) < 1:
                return response(False, 'Need at least one player to rematch.')
            room['status'] = 'waiting'
            room['winner_team'] = None
            room['bullets'] = []
            room['enemy_bullets'] = []
            room['boss_index'] = 0
            room['boss_hp'] = COOP_BOSSES[0][1] if room['mode'] == 'RANKED_COOP' else None
            room['boss_max_hp'] = COOP_BOSSES[0][1] if room['mode'] == 'RANKED_COOP' else None
            room['rank_score'] = 0
            room['coop_result'] = None
            room['stats_recorded'] = False
            room['boss_last_attack'] = 0
            room['boss_x'] = ROOM_WIDTH / 2
            room['boss_y'] = 130.0
            for name, pdata in room['players'].items():
                slot = pdata['slot']
                spawn = [(250,300),(850,300),(250,520),(850,520)][slot-1]
                pdata.update({'x': float(spawn[0]), 'y': float(spawn[1]), 'hp': 100,
                              'angle': 0.0 if pdata['team']==1 else math.pi,
                              'last': time.time(), 'cooldown': 0.0})
            players = {name: {k: pdata[k] for k in ('x','y','hp','angle','slot','team')} for name,pdata in room['players'].items()}
            return response(True, code=code, status='waiting', mode=room['mode'], max_players=room['max_players'], min_players=room.get('min_players', room['max_players']), host=room['host'], winner_team=None, players=players, bullets=[], enemy_bullets=[], boss_index=room.get('boss_index',0), boss_hp=room.get('boss_hp'), boss_max_hp=room.get('boss_max_hp'), rank_score=0, coop_result=None, boss_x=room.get('boss_x', ROOM_WIDTH/2), boss_y=room.get('boss_y', 130.0))

    if action == 'leave_room':
        code = (req.get('code') or '').strip().upper()
        with ROOM_LOCK:
            room = ROOMS.get(code)
            if room and user['username'] in room['players']:
                was_host = room['host'] == user['username']
                del room['players'][user['username']]
                if was_host:
                    if room['players']:
                        room['host'] = next(iter(room['players']))
                    else:
                        ROOMS.pop(code, None)
                        return response(True, 'Left room.')
                room['status'] = 'waiting'
                room['winner_team'] = None
                room['bullets'] = []
                room['enemy_bullets'] = []
        return response(True, 'Left room.')

def client_thread(conn, addr):
    try:
        data = b''
        while not data.endswith(b'\n') and len(data) < 65536:
            chunk = conn.recv(8192)
            if not chunk:
                break
            data += chunk
        if not data:
            return
        try:
            req = json.loads(data.decode('utf-8').strip())
            result = handle(req)
        except Exception:
            result = response(False, 'Server error.')
        conn.sendall((json.dumps(result, ensure_ascii=False) + '\n').encode('utf-8'))
    finally:
        conn.close()


def main():
    # Legacy TCP mode for local testing only. Render should use the FastAPI app:
    # uvicorn online_server:app --host 0.0.0.0 --port $PORT
    import socket
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', '5050'))
    init_db()
    print(f'NEON REVENGE legacy TCP server listening on {host}:{port}')
    print('Database:', DB_FILE)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((host, port))
        server_socket.listen(50)
        while True:
            conn, addr = server_socket.accept()
            threading.Thread(target=client_thread, args=(conn, addr), daemon=True).start()


if __name__ == '__main__':
    main()


# ---------------------------------------------------------
# RENDER / HTTP DEPLOYMENT ADAPTER
# Existing game logic above is retained; clients send the same
# JSON action payloads through this HTTP endpoint.
# ---------------------------------------------------------
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="NEON REVENGE ONLINE API", version="1.0.0")

@app.on_event("startup")
def startup_event():
    init_db()
    print("NEON REVENGE API started")
    print("Database:", DB_FILE)

@app.get("/")
def home():
    return {"game": "NEON REVENGE ONLINE", "mode": "PVP 2V2", "max_players": 4, "status": "ONLINE"}

@app.get("/health")
def health():
    return {"status": "ok", "service": "NEON REVENGE", "transport": "websocket"}

@app.post("/api")
async def api_action(request: Request):
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            return JSONResponse({"ok": False, "message": "Invalid request."}, status_code=400)
        result = await run_in_threadpool(handle, payload)
        return JSONResponse(result)
    except Exception as exc:
        # Keep implementation details out of public responses.
        print("API request error:", repr(exc))
        return JSONResponse({"ok": False, "message": "Server error."}, status_code=500)


# Persistent low-latency match transport. Authentication is checked once per
# connection; match packets then reuse the authenticated user record.
from fastapi import WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

@app.websocket("/ws/match")
async def websocket_match(websocket: WebSocket):
    await websocket.accept()
    user = None
    token = ""
    try:
        auth_msg = await websocket.receive_json()
        if not isinstance(auth_msg, dict) or auth_msg.get("action") != "auth":
            await websocket.send_json(response(False, "Authentication required."))
            await websocket.close(code=1008)
            return
        token = str(auth_msg.get("token") or "")
        user = await run_in_threadpool(get_user_by_token, token)
        if not user:
            await websocket.send_json(response(False, "Please log in first."))
            await websocket.close(code=1008)
            return
        await websocket.send_json(response(True, "Connected.", authenticated=True))
        last_auth_refresh = time.monotonic()
        last_match_process = 0.0
        match_interval = 1.0 / 25.0  # cap each connection at 25 processed updates/sec
        while True:
            payload = await websocket.receive_json()
            if not isinstance(payload, dict) or payload.get("action") != "match_update":
                await websocket.send_json(response(False, "Unsupported realtime action."))
                continue
            now_mono = time.monotonic()
            if now_mono - last_match_process < match_interval:
                continue
            last_match_process = now_mono

            # Refresh session activity infrequently rather than querying SQLite
            # for every position/shooting update.
            if now_mono - last_auth_refresh >= 60.0:
                refreshed = await run_in_threadpool(get_user_by_token, token)
                if not refreshed:
                    await websocket.send_json(response(False, "Session expired."))
                    await websocket.close(code=1008)
                    return
                user = refreshed
                last_auth_refresh = time.monotonic()
            result = await run_in_threadpool(handle, payload, user)
            await websocket.send_json(result)
    except WebSocketDisconnect:
        return
    except Exception as exc:
        print("WebSocket match error:", repr(exc))
        try:
            await websocket.close(code=1011)
        except Exception:
            pass
