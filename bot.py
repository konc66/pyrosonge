import discord
from discord.ext import commands, tasks
from discord import app_commands
import sqlite3
import base64
import re
import os
import json
import random
import asyncio
import hashlib
from datetime import datetime, timedelta
import pytz

# Charger .env si présent (local), sinon utilise les variables système (Railway)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# --- Config ---
DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]

# Support multi-clés Gemini (rotation si quota dépassé)
_gemini_keys_raw = os.environ.get("GEMINI_API_KEYS", os.environ.get("GEMINI_API_KEY", ""))
GEMINI_API_KEYS = [k.strip() for k in _gemini_keys_raw.split(",") if k.strip()]
_current_key_index = 0

# Support multi-channels
_channels_raw = os.environ.get("ALLOWED_CHANNEL_IDS", os.environ.get("ALLOWED_CHANNEL_ID", ""))
ALLOWED_CHANNEL_IDS = [int(c.strip()) for c in _channels_raw.split(",") if c.strip()]

ADMIN_ROLE = os.environ.get("ADMIN_ROLE_NAME", os.environ.get("ADMIN_ROLE", "PyroAdmin"))
BACKUP_CHANNEL_ID = int(os.environ.get("BACKUP_CHANNEL_ID", "0")) or None
CASINO_CHANNEL_ID = int(os.environ.get("CASINO_CHANNEL_ID", "0")) or None
SHOP_CHANNEL_ID = int(os.environ.get("SHOP_CHANNEL_ID", "0")) or None
ADMIN_NOTIFY_CHANNEL_ID = int(os.environ.get("ADMIN_NOTIFY_CHANNEL_ID", "0")) or None
DIVERS_CHANNEL_ID = int(os.environ.get("DIVERS_CHANNEL_ID", "0")) or None
CHANGELOG_CHANNEL_ID = int(os.environ.get("CHANGELOG_CHANNEL_ID", "0")) or None
GUILD_MEMBER_ROLE_ID = int(os.environ.get("GUILD_MEMBER_ROLE_ID", "0")) or None
FUN_CHANNEL_ID = int(os.environ.get("FUN_CHANNEL_ID", "0")) or None
ENTRAIDE_CHANNEL_ID = int(os.environ.get("ENTRAIDE_CHANNEL_ID", "0")) or None
ENTRAIDE_CATEGORY_ID = int(os.environ.get("ENTRAIDE_CATEGORY_ID", "0")) or None
RAID_FORUM_ID = int(os.environ.get("RAID_FORUM_ID", "0")) or None

# Salons/catégories où l'écrit rapporte des Flamtons
_text_channels_raw = os.environ.get("TEXT_COIN_CHANNEL_IDS", "")
TEXT_COIN_CHANNEL_IDS = [int(c.strip()) for c in _text_channels_raw.split(",") if c.strip()]
_text_categories_raw = os.environ.get("TEXT_COIN_CATEGORY_IDS", "")
TEXT_COIN_CATEGORY_IDS = [int(c.strip()) for c in _text_categories_raw.split(",") if c.strip()]

FLAMTON = os.environ.get("FLAMTON_EMOJI", "🪙")
TIMEZONE = pytz.timezone("Europe/Paris")

# --- Casino config ---
COIN_PER_TICK = 1
TICK_MINUTES = 2
AFK_MUTE_TIMEOUT = 15 * 60
DAILY_CAP = 750
SLOTS_MIN_BET = 10
SLOTS_MAX_BET = 500
ROULETTE_MIN_BET = 10
ROULETTE_MAX_BET = 500
COINFLIP_MAX_BET = 500

# --- Solo voice config ---
SOLO_VOICE_MULTIPLIER = 0.75
SOLO_VOICE_DAILY_CAP = 45    # 2h max solo = 60 ticks × 0.75

# --- Text coins config ---
TEXT_COIN_PAYOUT = 2          # Flamtons par message éligible
TEXT_COIN_GAP = 180           # Secondes minimum entre 2 gains par message
TEXT_DAILY_CAP = 200          # Sous-plafond écrit (dans le DAILY_CAP global)
TEXT_MIN_LENGTH = 4           # Longueur minimum du message (hors espaces)

# --- Don config ---
DON_MIN = 50
DON_MAX_DAILY = 500
ENTRAIDE_MIN = 50
ENTRAIDE_MAX = 200
ENTRAIDE_THRESHOLD = 200

# --- Raid & Event rewards ---
RAID_REWARD = 100
RAID_DAILY_LIMIT = 1
EVENT_BASE_PARTICIPATION = 15
EVENT_VICTORY_BONUS = 20
EVENT_END_BONUS = 200
EVENT_DIFFICULTY_MULTIPLIERS = {
    "paradoxe iii": 1.0,
    "paradoxe iv": 1.25,
    "cauchemar i": 1.5,
    "cauchemar ii": 1.75,
    "cauchemar iii": 2.0,
}

# --- Changelog auto (mis à jour à chaque deploy) ---
BOT_VERSION = "2.6"
CHANGELOG_ENTRIES = [
    "Nouveau système `!event` : création, participation avec screenshot + analyse IA, stats",
    "Fusion des salons Casino & Boutique en un seul canal",
    "Système de streak vocale (bonus aux paliers 3/7/14/30 jours, hors cap)",
    "Anniversaires de guilde automatiques (+Flamtons selon ancienneté)",
    "Résumé hebdomadaire chaque mardi à 8h30",
    "Nettoyage auto des messages > 7 jours (#roast-compliment, #casino)",
    "Changelog automatique à chaque mise à jour",
    "Commande `!streak` pour voir sa progression",
    "Logs d'erreurs et de maintenance vers #admin-notif",
]

# --- Streak vocal config ---
STREAK_MIN_MINUTES = 15
STREAK_CYCLE_DAYS = 30
STREAK_TIERS = {3: 10, 7: 25, 14: 50, 30: 100}

# --- Anniversary config ---
ANNIVERSARY_REWARDS = {1: 100, 2: 200, 3: 300}

# --- Event config ---
EVENT_DEFAULT_REWARD = 50

# --- Shop config ---
SHOP_ROLES = {
    "bronze": {"price": 300, "days": 30, "discount": 0.05, "role_name": "🥉 • Bronze"},
    "argent": {"price": 750, "days": 30, "discount": 0.10, "role_name": "🥈 • Argent"},
    "or": {"price": 1500, "days": 30, "discount": 0.20, "role_name": "🥇 • Or"},
    "diamant": {"price": 3000, "days": 30, "discount": 0.30, "role_name": "💎 • Diamant"},
}
SHOP_ITEMS = {
    "8ball": 50, "devinette": 75, "rename": 150, "avatar": 75,
    "immunity": 250, "banner": 500, "nidas": 5000, "kamas1m": 6000, "kamas5m": 25000,
}

# --- Events config ---
EVENTS = {
    "songe": {
        "name": "Speed Rush Songe",
        "start": os.environ.get("SONGE_START", "2026-10-26"),
        "end": os.environ.get("SONGE_END", "2026-11-01"),
        "prompt": """Analyse ce screenshot de fin de Songe Dofus. Extrais les données suivantes en JSON strict :
{
  "intensite": "ex: Paradoxe IV, Cauchemar I, Ardu III...",
  "temps": "le temps affiché sur le récap, format MM:SS ou HH:MM:SS",
  "resultat": "Victoire ou Défaite",
  "palier": "le palier atteint si visible, sinon null",
  "score": null,
  "tours": le nombre de tours si visible sinon null,
  "songeur": "le nom du songeur si visible, sinon null",
  "date_ingame": "la date/heure visible dans le tchat en bas de l'écran (via /time ou /whois), sinon null"
}
Réponds UNIQUEMENT avec le JSON, rien d'autre.""",
    },
    "bolgrot": {
        "name": "Speed Rush Bolgrot",
        "start": os.environ.get("BOLGROT_START", "2099-01-01"),
        "end": os.environ.get("BOLGROT_END", "2099-01-07"),
        "prompt": """Analyse ce screenshot de fin de combat Dofus (donjon Bolgrot ou autre). Extrais les données suivantes en JSON strict :
{
  "intensite": "le niveau de difficulté ou mode si visible, sinon 'Normal'",
  "temps": "le temps de combat affiché, format MM:SS ou HH:MM:SS",
  "resultat": "Victoire ou Défaite",
  "palier": null,
  "score": null,
  "tours": le nombre de tours si visible sinon null,
  "songeur": null,
  "date_ingame": "la date/heure visible dans le tchat en bas de l'écran (via /time ou /whois), sinon null"
}
Réponds UNIQUEMENT avec le JSON, rien d'autre.""",
    },
}

# --- DB ---
def init_db():
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL DEFAULT 'songe',
            timestamp TEXT NOT NULL,
            intensite TEXT NOT NULL,
            intensite_rank INTEGER NOT NULL,
            temps_seconds INTEGER NOT NULL,
            temps_display TEXT NOT NULL,
            resultat TEXT NOT NULL,
            palier TEXT,
            score INTEGER,
            tours INTEGER,
            songeur TEXT,
            date_ingame TEXT,
            submitted_by INTEGER NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS run_players (
            run_id INTEGER NOT NULL,
            discord_id INTEGER NOT NULL,
            discord_name TEXT NOT NULL,
            FOREIGN KEY (run_id) REFERENCES runs(id),
            UNIQUE(run_id, discord_id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS wallets (
            discord_id INTEGER PRIMARY KEY,
            balance INTEGER NOT NULL DEFAULT 0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS coin_daily (
            discord_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            earned INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (discord_id, date)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS coin_text_daily (
            discord_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            earned INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (discord_id, date)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS solo_voice_daily (
            discord_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            earned INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (discord_id, date)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS raid_daily (
            discord_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (discord_id, date)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS active_roles (
            discord_id INTEGER NOT NULL,
            role_key TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            PRIMARY KEY (discord_id, role_key)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS active_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            discord_id INTEGER NOT NULL,
            item_type TEXT NOT NULL,
            data TEXT,
            expires_at TEXT NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS don_daily (
            discord_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            donated INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (discord_id, date)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS bot_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS guild_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            date_start TEXT NOT NULL,
            date_end TEXT,
            description TEXT,
            reward INTEGER NOT NULL DEFAULT 50,
            status TEXT NOT NULL DEFAULT 'upcoming',
            created_by INTEGER
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS event_participations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER NOT NULL,
            discord_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            image_url TEXT,
            FOREIGN KEY (event_id) REFERENCES guild_events(id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS vocal_daily_minutes (
            discord_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            minutes REAL NOT NULL DEFAULT 0,
            PRIMARY KEY (discord_id, date)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS vocal_streaks (
            discord_id INTEGER PRIMARY KEY,
            current_streak INTEGER NOT NULL DEFAULT 0,
            cycle_start TEXT NOT NULL,
            tiers_claimed TEXT NOT NULL DEFAULT ''
        )
    """)
    # Migration : ajouter event_type si la colonne n'existe pas
    try:
        c.execute("ALTER TABLE runs ADD COLUMN event_type TEXT NOT NULL DEFAULT 'songe'")
    except:
        pass
    try:
        c.execute("ALTER TABLE runs ADD COLUMN date_ingame TEXT")
    except:
        pass
    try:
        c.execute("ALTER TABLE runs ADD COLUMN message_id INTEGER")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE runs ADD COLUMN image_hash TEXT")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()

# --- Intensité ranking ---
INTENSITE_ORDER = {
    "normal": 0,
    "ardu i": 1, "ardu ii": 2, "ardu iii": 3, "ardu iv": 4, "ardu v": 5,
    "difficile i": 6, "difficile ii": 7, "difficile iii": 8, "difficile iv": 9, "difficile v": 10,
    "cauchemar i": 11, "cauchemar ii": 12, "cauchemar iii": 13, "cauchemar iv": 14, "cauchemar v": 15,
    "paradoxe i": 16, "paradoxe ii": 17, "paradoxe iii": 18, "paradoxe iv": 19, "paradoxe v": 20,
}

def get_intensite_rank(intensite: str) -> int:
    return INTENSITE_ORDER.get(intensite.lower().strip(), -1)

def parse_time_to_seconds(time_str: str) -> int:
    parts = time_str.strip().split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    elif len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    return 0

def format_seconds(s: int) -> str:
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    if h > 0:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m}:{sec:02d}"

# --- Titres auto ---
def get_title(temps_seconds: int, victoires: int, streak: int) -> str:
    titles = []
    if temps_seconds > 0 and temps_seconds < 600:
        titles.append("⚡ Le Flash")
    elif temps_seconds > 0 and temps_seconds < 1200:
        titles.append("🏃 Le Rapide")
    elif temps_seconds > 3600:
        titles.append("🐢 Le Patient")

    if victoires >= 20:
        titles.append("👑 Le Vétéran")
    elif victoires >= 10:
        titles.append("⭐ L'Expérimenté")
    elif victoires >= 5:
        titles.append("🔥 L'Assidu")

    if streak >= 5:
        titles.append("🔥🔥🔥 L'Inarrêtable")
    elif streak >= 3:
        titles.append("🔥🔥 En Série")

    return " | ".join(titles) if titles else "🌱 Débutant"

def get_streak(discord_id: int, event_type: str = "songe") -> int:
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("""
        SELECT r.resultat FROM runs r
        JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ? AND r.event_type = ?
        ORDER BY r.id DESC
    """, (discord_id, event_type))
    streak = 0
    for (resultat,) in c.fetchall():
        if resultat == "Victoire":
            streak += 1
        else:
            break
    conn.close()
    return streak

# --- Gemini Vision ---
def analyze_screenshot(image_bytes: bytes, media_type: str, event_type: str = "songe") -> dict:
    global _current_key_index
    import google.generativeai as genai
    import PIL.Image
    import io

    prompt = EVENTS[event_type]["prompt"]
    image = PIL.Image.open(io.BytesIO(image_bytes))

    # Rotation clés + modèles Gemini (quota/dispo)
    MODELS = ["gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash"]
    last_error = None
    for model_name in MODELS:
        for attempt in range(len(GEMINI_API_KEYS)):
            key_index = (_current_key_index + attempt) % len(GEMINI_API_KEYS)
            try:
                genai.configure(api_key=GEMINI_API_KEYS[key_index])
                model = genai.GenerativeModel(model_name)
                response = model.generate_content([prompt, image])
                text = response.text.strip()
                _current_key_index = key_index
                match = re.search(r'\{.*\}', text, re.DOTALL)
                if match:
                    return json.loads(match.group())
                raise ValueError("Impossible de parser la réponse de l'IA.")
            except Exception as e:
                last_error = e
                err_str = str(e).lower()
                if "quota" in err_str or "429" in str(e) or "resource" in err_str:
                    _current_key_index = (key_index + 1) % len(GEMINI_API_KEYS)
                    continue
                if "404" in str(e) or "not found" in err_str or "not available" in err_str:
                    break  # modèle indispo, passer au suivant
                raise
    raise last_error

def _analyze_event_screenshot(image_bytes: bytes, media_type: str, event_name: str) -> str | None:
    global _current_key_index
    import google.generativeai as genai
    import PIL.Image
    import io

    prompt = (
        f"Ce screenshot provient d'un événement de guilde Dofus appelé \"{event_name}\". "
        "Décris brièvement ce que tu vois en 1-2 phrases courtes en français. "
        "Mentionne les éléments clés visibles (résultat, score, participants, contexte). "
        "Si c'est un screenshot de jeu, décris la scène. Sois concis."
    )
    image = PIL.Image.open(io.BytesIO(image_bytes))
    MODELS = ["gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash"]
    for model_name in MODELS:
        for attempt in range(len(GEMINI_API_KEYS)):
            key_index = (_current_key_index + attempt) % len(GEMINI_API_KEYS)
            try:
                genai.configure(api_key=GEMINI_API_KEYS[key_index])
                model = genai.GenerativeModel(model_name)
                response = model.generate_content([prompt, image])
                _current_key_index = key_index
                return response.text.strip()[:300]
            except Exception:
                _current_key_index = (key_index + 1) % len(GEMINI_API_KEYS)
                continue
    return None


# --- Check event dates ---
def check_event_dates(event_type: str) -> str | None:
    """Retourne un message d'erreur si hors dates, None si OK."""
    event = EVENTS.get(event_type)
    if not event:
        return "❌ Événement inconnu."
    now_paris = datetime.now(TIMEZONE)
    start = TIMEZONE.localize(datetime.strptime(event["start"], "%Y-%m-%d"))
    end = TIMEZONE.localize(datetime.strptime(event["end"], "%Y-%m-%d").replace(hour=23, minute=59, second=59))
    if now_paris < start:
        return f"❌ L'événement **{event['name']}** n'a pas encore commencé ! Début le {event['start']}."
    if now_paris > end:
        return f"❌ L'événement **{event['name']}** est terminé depuis le {event['end']}."
    return None

# --- Check previous record ---
def get_previous_best_time(discord_id: int, event_type: str) -> int | None:
    """Retourne le meilleur temps (en secondes) du joueur, ou None si aucune victoire."""
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("""
        SELECT MIN(r.temps_seconds)
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ? AND r.event_type = ? AND r.resultat = 'Victoire'
    """, (discord_id, event_type))
    result = c.fetchone()
    conn.close()
    return result[0] if result and result[0] is not None else None

# --- Wallet helpers ---
# Drapeau : passe à True dès qu'un solde change → la boucle backup_flush sauvegarde dans les 60 s
_backup_dirty = False


def get_balance(discord_id: int) -> int:
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT balance FROM wallets WHERE discord_id = ?", (discord_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def add_coins(discord_id: int, amount: int) -> int:
    global _backup_dirty
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("INSERT INTO wallets (discord_id, balance) VALUES (?, ?) ON CONFLICT(discord_id) DO UPDATE SET balance = balance + ?",
              (discord_id, max(amount, 0), amount))
    c.execute("SELECT balance FROM wallets WHERE discord_id = ?", (discord_id,))
    new_balance = c.fetchone()[0]
    conn.commit()
    conn.close()
    _backup_dirty = True
    return new_balance


def get_daily_earned(discord_id: int) -> int:
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT earned FROM coin_daily WHERE discord_id = ? AND date = ?", (discord_id, today))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def add_daily_earned(discord_id: int, amount: int):
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("INSERT INTO coin_daily (discord_id, date, earned) VALUES (?, ?, ?) ON CONFLICT(discord_id, date) DO UPDATE SET earned = earned + ?",
              (discord_id, today, amount, amount))
    conn.commit()
    conn.close()


# --- Vocal daily minutes (streak) ---
def _add_vocal_daily_minutes(discord_id: int, minutes: float):
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute(
        "INSERT INTO vocal_daily_minutes (discord_id, date, minutes) VALUES (?, ?, ?) "
        "ON CONFLICT(discord_id, date) DO UPDATE SET minutes = minutes + ?",
        (discord_id, today, minutes, minutes))
    conn.commit()
    conn.close()


# --- Admin log helper ---
async def admin_log(message: str):
    if not ADMIN_NOTIFY_CHANNEL_ID:
        return
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return
    ch = guild.get_channel(ADMIN_NOTIFY_CHANNEL_ID)
    if ch:
        try:
            await ch.send(f"🤖 {message}")
        except discord.Forbidden:
            pass


# --- Donation tracking ---
def get_daily_donated(discord_id: int) -> int:
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT donated FROM don_daily WHERE discord_id = ? AND date = ?", (discord_id, today))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def add_daily_donated(discord_id: int, amount: int):
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("INSERT INTO don_daily (discord_id, date, donated) VALUES (?, ?, ?) ON CONFLICT(discord_id, date) DO UPDATE SET donated = donated + ?",
              (discord_id, today, amount, amount))
    conn.commit()
    conn.close()


# --- Role/shop helpers ---
def get_user_discount(discord_id: int) -> float:
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    now = datetime.now(TIMEZONE).isoformat()
    c.execute("SELECT role_key FROM active_roles WHERE discord_id = ? AND expires_at > ?", (discord_id, now))
    rows = c.fetchall()
    conn.close()
    best = 0
    for (role_key,) in rows:
        d = SHOP_ROLES.get(role_key, {}).get("discount", 0)
        if d > best:
            best = d
    return best


def apply_discount(base_price: int, discord_id: int) -> tuple[int, float]:
    discount = get_user_discount(discord_id)
    final = int(base_price * (1 - discount))
    return final, discount


def has_active_item(discord_id: int, item_type: str) -> bool:
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    now = datetime.now(TIMEZONE).isoformat()
    c.execute("SELECT 1 FROM active_items WHERE discord_id = ? AND item_type = ? AND expires_at > ?",
              (discord_id, item_type, now))
    result = c.fetchone() is not None
    conn.close()
    return result


def add_active_item(discord_id: int, item_type: str, data: str, hours: int):
    expires = (datetime.now(TIMEZONE) + timedelta(hours=hours)).isoformat()
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("INSERT INTO active_items (discord_id, item_type, data, expires_at) VALUES (?, ?, ?, ?)",
              (discord_id, item_type, data, expires))
    conn.commit()
    conn.close()


# --- Gemini text generation ---
def generate_text_gemini(prompt: str) -> str:
    global _current_key_index
    import google.generativeai as genai

    MODELS = ["gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash"]
    last_error = None
    for model_name in MODELS:
        for attempt in range(len(GEMINI_API_KEYS)):
            key_index = (_current_key_index + attempt) % len(GEMINI_API_KEYS)
            try:
                genai.configure(api_key=GEMINI_API_KEYS[key_index])
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                _current_key_index = key_index
                return response.text.strip()
            except Exception as e:
                last_error = e
                err_str = str(e).lower()
                if "quota" in err_str or "429" in str(e) or "resource" in err_str:
                    _current_key_index = (key_index + 1) % len(GEMINI_API_KEYS)
                    continue
                if "404" in str(e) or "not found" in err_str or "not available" in err_str:
                    break
                raise
    raise last_error


# --- Vocal tracking ---
# {user_id: {"channel_id": int, "joined_at": float, "last_active": float, "mute_since": float|None}}
voice_sessions = {}

# {user_id: {"last_rewarded": float (timestamp), "last_content": str}}
text_coin_sessions = {}


def get_voice_multiplier(channel) -> float:
    if not channel:
        return 0
    active_members = []
    for m in channel.members:
        if m.bot:
            continue
        session = voice_sessions.get(m.id)
        if session and session.get("afk"):
            continue
        active_members.append(m)
    count = len(active_members)
    if count < 2:
        return SOLO_VOICE_MULTIPLIER if count == 1 else 0
    if count >= 5:
        return 2.0
    if count >= 3:
        return 1.5
    return 1.0


# --- Bot ---
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)


async def auto_restore():
    """Cherche le dernier backup dans le channel dédié et restaure la DB."""
    search_channels = [BACKUP_CHANNEL_ID] if BACKUP_CHANNEL_ID else ALLOWED_CHANNEL_IDS
    for channel_id in search_channels:
        channel = bot.get_channel(channel_id)
        if not channel:
            continue
        try:
            async for message in channel.history(limit=200):
                if message.author != bot.user:
                    continue
                for att in message.attachments:
                    if att.filename in ("save.db", "songe.db"):
                        print(f"[AUTO-RESTORE] Backup trouvé dans #{channel.name} ({att.filename}, {att.size} bytes)")
                        db_bytes = await att.read()
                        with open("save.db", "wb") as f:
                            f.write(db_bytes)
                        conn_test = sqlite3.connect("save.db", timeout=10)
                        conn_test.execute("SELECT count(*) FROM runs")
                        conn_test.close()
                        print("[AUTO-RESTORE] Base restaurée avec succès.")
                        return True
        except Exception as e:
            print(f"[AUTO-RESTORE] Erreur sur channel {channel_id}: {e}")
    print("[AUTO-RESTORE] Aucun backup trouvé, utilisation de la DB locale.")
    return False


async def auto_backup(source_channel):
    """Envoie la DB dans le channel backup dédié, puis purge les anciens backups."""
    target = bot.get_channel(BACKUP_CHANNEL_ID) if BACKUP_CHANNEL_ID else source_channel
    if not target:
        print("[AUTO-BACKUP] Channel backup introuvable.")
        return
    try:
        old_backups = []
        async for message in target.history(limit=200):
            if message.author == bot.user and any(att.filename in ("save.db", "songe.db") for att in message.attachments):
                old_backups.append(message)

        await target.send(
            "💾 Backup auto",
            file=discord.File("save.db", filename="save.db")
        )

        for old_msg in old_backups:
            try:
                await old_msg.delete()
            except Exception:
                pass
    except Exception as e:
        print(f"[AUTO-BACKUP] Erreur: {e}")


@tasks.loop(minutes=5)
async def periodic_backup():
    """Backup de sécurité toutes les 5 min (couvre runs, tickets, items même sans activité éco)."""
    target = bot.get_channel(BACKUP_CHANNEL_ID) if BACKUP_CHANNEL_ID else None
    if not target:
        print("[PERIODIC-BACKUP] BACKUP_CHANNEL_ID non configuré, skip.")
        return
    await auto_backup(target)


@periodic_backup.before_loop
async def before_periodic_backup():
    await bot.wait_until_ready()


@tasks.loop(seconds=60)
async def backup_flush():
    """Sauvegarde dans les 60 s dès qu'un solde a changé (casino, boutique, don, vocal...).
    1 upload/minute maximum → pas de spam de l'API Discord."""
    global _backup_dirty
    if not _backup_dirty:
        return
    target = bot.get_channel(BACKUP_CHANNEL_ID) if BACKUP_CHANNEL_ID else None
    if not target:
        return
    _backup_dirty = False  # reset avant l'upload : une modif pendant le backup sera reprise au tick suivant
    await auto_backup(target)


@backup_flush.before_loop
async def before_backup_flush():
    await bot.wait_until_ready()


def _get_channels_info():
    channels = {}
    if CASINO_CHANNEL_ID:
        channels[CASINO_CHANNEL_ID] = {
            "title": "🎰 Casino & Boutique Pyrosonge",
            "desc": (
                "**🎰 Casino :**\n"
                f"🎰 `!slots <mise>` — Machine à sous ({SLOTS_MIN_BET}-{SLOTS_MAX_BET} {FLAMTON})\n"
                f"{FLAMTON} `!coinflip @joueur <mise>` — Pile ou face PvP (10-{COINFLIP_MAX_BET} {FLAMTON})\n"
                f"🎡 `!roulette <mise> <choix>` — Roulette multi-mise ({ROULETTE_MIN_BET}-{ROULETTE_MAX_BET} {FLAMTON})\n"
                f"💥 **All-in** : remplace la mise par `all` pour tout miser !\n\n"
                "**🛒 Boutique :**\n"
                "🛒 `!shop` — Voir le catalogue et les prix\n"
                "🛍️ `!buy <item>` — Acheter un article\n"
                f"🎁 `!don @joueur <montant>` — Don direct (max {DON_MAX_DAILY}/jour)\n\n"
                "**💰 Infos :**\n"
                f"💰 `!solde` — Voir ton solde\n"
                f"🏆 `!classement-coins` — Top 15 des fortunes\n\n"
                f"🚫 Toute tentative de génération abusive de {FLAMTON} (AFK, exploit, multicompte...) sera sanctionnée."
            ),
            "color": discord.Color.gold(),
        }
    if SHOP_CHANNEL_ID and SHOP_CHANNEL_ID != CASINO_CHANNEL_ID:
        channels[SHOP_CHANNEL_ID] = {
            "title": "🛒 Boutique Pyrosonge",
            "desc": (
                "**Commandes disponibles ici :**\n"
                "🛒 `!shop` — Voir le catalogue et les prix\n"
                "🛍️ `!buy <item>` — Acheter un article\n"
                f"🎁 `!don @joueur <montant>` — Don direct (max {DON_MAX_DAILY}/jour)\n\n"
                "Tape `!shop` pour voir tous les articles !\n\n"
                f"🚫 Toute tentative de génération abusive de {FLAMTON} (AFK, exploit, multicompte...) sera sanctionnée."
            ),
            "color": discord.Color.purple(),
        }
    return channels


@tasks.loop(hours=12)
async def channel_help_reminder():
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    for channel_id, info in _get_channels_info().items():
        if not channel_id:
            continue
        channel = guild.get_channel(channel_id)
        if not channel:
            continue

        # Supprimer l'ancien rappel s'il existe
        meta_key = f"help_reminder_{channel_id}"
        c.execute("SELECT value FROM bot_meta WHERE key = ?", (meta_key,))
        row = c.fetchone()
        if row:
            try:
                old_msg = await channel.fetch_message(int(row[0]))
                await old_msg.delete()
            except Exception:
                pass

        embed = discord.Embed(title=info["title"], description=info["desc"], color=info["color"])
        embed.set_footer(text="Pyrosonge Bot — tape !aide n'importe où pour la liste complète")
        try:
            new_msg = await channel.send(embed=embed)
            c.execute("INSERT INTO bot_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
                      (meta_key, str(new_msg.id), str(new_msg.id)))
        except Exception as e:
            print(f"[HELP-REMINDER] Erreur envoi {channel.name}: {e}")
            await admin_log(f"⚠️ [HELP-REMINDER] Erreur envoi {channel.name}: {e}")
    conn.commit()
    conn.close()
    print("[HELP-REMINDER] Rappels commandes envoyés (anciens supprimés).")


@channel_help_reminder.before_loop
async def before_channel_help_reminder():
    await bot.wait_until_ready()


CLEANUP_DAYS = 7
CLEANUP_CHANNEL_IDS = list(filter(None, {FUN_CHANNEL_ID, CASINO_CHANNEL_ID}))


@tasks.loop(hours=24)
async def cleanup_old_messages():
    from datetime import timedelta
    cutoff = discord.utils.utcnow() - timedelta(days=CLEANUP_DAYS)
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return
    for cid in CLEANUP_CHANNEL_IDS:
        ch = guild.get_channel(cid)
        if not ch:
            continue
        deleted = 0
        async for msg in ch.history(limit=500, before=cutoff):
            try:
                await msg.delete()
                deleted += 1
            except (discord.NotFound, discord.Forbidden):
                pass
        if deleted:
            print(f"[CLEANUP] {deleted} message(s) > {CLEANUP_DAYS}j supprimé(s) dans #{ch.name}")
            await admin_log(f"[CLEANUP] {deleted} message(s) supprimé(s) dans #{ch.name}")


@cleanup_old_messages.before_loop
async def before_cleanup_old_messages():
    await bot.wait_until_ready()
    import pytz
    from datetime import timedelta
    now = datetime.now(pytz.timezone("Europe/Paris"))
    target = now.replace(hour=3, minute=0, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    wait = (target - now).total_seconds()
    print(f"[CLEANUP] Prochain nettoyage dans {wait/3600:.1f}h (à 3h)")
    await asyncio.sleep(wait)


@tasks.loop(hours=24)
async def daily_streak_check():
    """Vérifie les streaks vocales et verse les bonus aux paliers."""
    from datetime import timedelta
    yesterday = (datetime.now(TIMEZONE) - timedelta(days=1)).strftime("%Y-%m-%d")
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()

    c.execute("SELECT discord_id, minutes FROM vocal_daily_minutes WHERE date = ?", (yesterday,))
    active_users = {row[0]: row[1] for row in c.fetchall()}

    c.execute("SELECT discord_id, current_streak, cycle_start, tiers_claimed FROM vocal_streaks")
    all_streaks = {row[0]: {"streak": row[1], "cycle_start": row[2], "tiers": row[3]} for row in c.fetchall()}

    notify_channel = None
    if DIVERS_CHANNEL_ID:
        notify_channel = guild.get_channel(DIVERS_CHANNEL_ID)
    if not notify_channel and FUN_CHANNEL_ID:
        notify_channel = guild.get_channel(FUN_CHANNEL_ID)

    for member in guild.members:
        if member.bot:
            continue
        uid = member.id
        minutes = active_users.get(uid, 0)
        info = all_streaks.get(uid, {"streak": 0, "cycle_start": today, "tiers": ""})

        cycle_start = info["cycle_start"]
        days_in_cycle = (datetime.strptime(today, "%Y-%m-%d") - datetime.strptime(cycle_start, "%Y-%m-%d")).days
        if days_in_cycle >= STREAK_CYCLE_DAYS:
            info = {"streak": 0, "cycle_start": today, "tiers": ""}

        if minutes >= STREAK_MIN_MINUTES:
            info["streak"] += 1
        else:
            info["streak"] = 0

        claimed_tiers = set(info["tiers"].split(",")) if info["tiers"] else set()
        for tier_days, bonus in sorted(STREAK_TIERS.items()):
            if info["streak"] >= tier_days and str(tier_days) not in claimed_tiers:
                add_coins(uid, bonus)
                claimed_tiers.add(str(tier_days))
                if notify_channel:
                    try:
                        await notify_channel.send(
                            f"🔥 **{member.display_name}** a atteint **{tier_days} jours** de streak vocale ! "
                            f"+{bonus} {FLAMTON} bonus !")
                    except discord.Forbidden:
                        pass

        tiers_str = ",".join(sorted(claimed_tiers))
        c.execute(
            "INSERT INTO vocal_streaks (discord_id, current_streak, cycle_start, tiers_claimed) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(discord_id) DO UPDATE SET "
            "current_streak = ?, cycle_start = ?, tiers_claimed = ?",
            (uid, info["streak"], info["cycle_start"], tiers_str,
             info["streak"], info["cycle_start"], tiers_str))

    conn.commit()
    conn.close()
    print(f"[STREAK] Check streaks terminé — {len(active_users)} membres actifs hier")


@daily_streak_check.before_loop
async def before_daily_streak_check():
    await bot.wait_until_ready()
    import pytz
    from datetime import timedelta
    now = datetime.now(pytz.timezone("Europe/Paris"))
    target = now.replace(hour=3, minute=5, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    wait = (target - now).total_seconds()
    print(f"[STREAK] Prochain check dans {wait/3600:.1f}h (à 3h05)")
    await asyncio.sleep(wait)


@tasks.loop(hours=24)
async def daily_anniversary_check():
    """Félicite les membres qui fêtent leur anniversaire de guilde."""
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return

    notify_channel = None
    if DIVERS_CHANNEL_ID:
        notify_channel = guild.get_channel(DIVERS_CHANNEL_ID)
    if not notify_channel and FUN_CHANNEL_ID:
        notify_channel = guild.get_channel(FUN_CHANNEL_ID)
    if not notify_channel:
        return

    today = datetime.now(TIMEZONE)
    for member in guild.members:
        if member.bot or not member.joined_at:
            continue
        joined = member.joined_at
        if joined.month == today.month and joined.day == today.day and joined.year < today.year:
            years = today.year - joined.year
            reward = ANNIVERSARY_REWARDS.get(years, ANNIVERSARY_REWARDS.get(3, 300))
            add_coins(member.id, reward)
            try:
                await notify_channel.send(
                    f"🎂 **{member.display_name}** fête ses **{years} an{'s' if years > 1 else ''}** "
                    f"dans La Flame ! +{reward} {FLAMTON} 🔥")
            except discord.Forbidden:
                pass
    print("[ANNIVERSARY] Check anniversaires terminé")


@daily_anniversary_check.before_loop
async def before_daily_anniversary_check():
    await bot.wait_until_ready()
    import pytz
    from datetime import timedelta
    now = datetime.now(pytz.timezone("Europe/Paris"))
    target = now.replace(hour=10, minute=0, second=0, microsecond=0)
    if now >= target:
        target += timedelta(days=1)
    wait = (target - now).total_seconds()
    print(f"[ANNIVERSARY] Prochain check dans {wait/3600:.1f}h (à 10h)")
    await asyncio.sleep(wait)


@tasks.loop(hours=168)
async def weekly_summary():
    """Résumé hebdomadaire posté le mardi à 8h30."""
    from datetime import timedelta
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return

    notify_channel = None
    if DIVERS_CHANNEL_ID:
        notify_channel = guild.get_channel(DIVERS_CHANNEL_ID)
    if not notify_channel:
        return

    now = datetime.now(TIMEZONE)
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    today_str = now.strftime("%d/%m")
    week_ago_str = (now - timedelta(days=7)).strftime("%d/%m")

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()

    # Total Flamtons distribués cette semaine
    c.execute("SELECT COALESCE(SUM(earned), 0) FROM coin_daily WHERE date >= ?", (week_ago,))
    total_distributed = c.fetchone()[0]

    # Top 3 vocal (via vocal_daily_minutes)
    c.execute(
        "SELECT discord_id, SUM(minutes) as total FROM vocal_daily_minutes WHERE date >= ? "
        "GROUP BY discord_id ORDER BY total DESC LIMIT 3", (week_ago,))
    top_vocal = c.fetchall()

    # Plus grosse fortune
    c.execute("SELECT discord_id, balance FROM wallets ORDER BY balance DESC LIMIT 1")
    top_rich = c.fetchone()

    # Streaks actives
    c.execute("SELECT COUNT(*) FROM vocal_streaks WHERE current_streak > 0")
    active_streaks = c.fetchone()[0]
    c.execute("SELECT discord_id, current_streak FROM vocal_streaks ORDER BY current_streak DESC LIMIT 1")
    best_streak = c.fetchone()

    # Messages écrits cette semaine (via coin_text_daily)
    c.execute(
        "SELECT discord_id, SUM(earned) as total FROM coin_text_daily WHERE date >= ? "
        "GROUP BY discord_id ORDER BY total DESC LIMIT 1", (week_ago,))
    top_text = c.fetchone()

    conn.close()

    # Build embed
    embed = discord.Embed(
        title=f"📊 Résumé de la semaine — {week_ago_str} → {today_str}",
        color=discord.Color.blue()
    )

    # Vocal
    vocal_lines = []
    medals = ["👑", "🥈", "🥉"]
    for i, (uid, mins) in enumerate(top_vocal):
        member = guild.get_member(uid)
        name = member.display_name if member else f"<@{uid}>"
        h, m = divmod(int(mins), 60)
        vocal_lines.append(f"{medals[i]} {name} ({h}h{m:02d})")
    if vocal_lines:
        embed.add_field(name="🎙️ Vocal", value="\n".join(vocal_lines), inline=False)

    # Streaks
    streak_text = f"Streaks actives : **{active_streaks}** membres"
    if best_streak:
        m = guild.get_member(best_streak[0])
        name = m.display_name if m else f"<@{best_streak[0]}>"
        streak_text = f"🔥 Meilleure : **{name}** ({best_streak[1]}j)\n" + streak_text
    embed.add_field(name="🔥 Streaks", value=streak_text, inline=False)

    # Tchat
    if top_text and top_text[1]:
        m = guild.get_member(top_text[0])
        name = m.display_name if m else f"<@{top_text[0]}>"
        msgs_approx = top_text[1] // TEXT_COIN_PAYOUT if TEXT_COIN_PAYOUT else top_text[1]
        embed.add_field(name="✍️ Tchat", value=f"💬 Plus actif : **{name}** (~{msgs_approx} messages)", inline=False)

    # Économie
    eco_text = f"{FLAMTON} distribués : **{total_distributed}**"
    if top_rich:
        m = guild.get_member(top_rich[0])
        name = m.display_name if m else f"<@{top_rich[0]}>"
        eco_text += f"\n💰 Plus grosse fortune : **{name}** ({top_rich[1]} {FLAMTON})"
    embed.add_field(name="💰 Économie", value=eco_text, inline=False)

    # Nouveaux membres (joined this week)
    new_members = [m for m in guild.members if m.joined_at and m.joined_at.date() >= (now - timedelta(days=7)).date() and not m.bot]
    if new_members:
        embed.add_field(name="🆕 Nouveaux", value=f"**{len(new_members)}** nouveau{'x' if len(new_members) > 1 else ''} cette semaine", inline=False)

    embed.set_footer(text="Pyrosonge — Résumé hebdomadaire")
    await notify_channel.send(embed=embed)
    print("[WEEKLY] Résumé hebdomadaire posté")


@weekly_summary.before_loop
async def before_weekly_summary():
    await bot.wait_until_ready()
    import pytz
    from datetime import timedelta
    now = datetime.now(pytz.timezone("Europe/Paris"))
    # Trouver le prochain mardi à 8h30
    days_until_tuesday = (1 - now.weekday()) % 7
    if days_until_tuesday == 0 and (now.hour > 8 or (now.hour == 8 and now.minute >= 30)):
        days_until_tuesday = 7
    target = (now + timedelta(days=days_until_tuesday)).replace(hour=8, minute=30, second=0, microsecond=0)
    wait = (target - now).total_seconds()
    print(f"[WEEKLY] Prochain résumé dans {wait/3600:.1f}h (mardi 8h30)")
    await asyncio.sleep(wait)


async def _auto_changelog():
    """Poste le changelog automatiquement si la version a changé."""
    if not CHANGELOG_CHANNEL_ID or not CHANGELOG_ENTRIES:
        return
    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key = 'last_changelog_version'")
    row = c.fetchone()
    last_version = row[0] if row else None
    if last_version == BOT_VERSION:
        conn.close()
        return
    ch = guild.get_channel(CHANGELOG_CHANNEL_ID)
    if not ch:
        conn.close()
        return
    today = datetime.now(TIMEZONE).strftime("%d/%m/%Y")
    body = "\n".join(f"> {entry}" for entry in CHANGELOG_ENTRIES)
    embed = discord.Embed(
        title=f"📋 Mise à jour v{BOT_VERSION} — {today}",
        description=body,
        color=discord.Color.blue()
    )
    embed.set_footer(text="Pyrosonge Bot")
    try:
        await ch.send(embed=embed)
        c.execute(
            "INSERT INTO bot_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
            ("last_changelog_version", BOT_VERSION, BOT_VERSION))
        conn.commit()
        print(f"[CHANGELOG] v{BOT_VERSION} posté dans #{ch.name}")
    except discord.Forbidden:
        print(f"[CHANGELOG] Impossible de poster dans #{ch.name}")
    conn.close()


async def first_boot_intro():
    """Envoie un message d'intro dans chaque salon dédié — une seule fois, jamais après."""
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key='first_boot_done'")
    row = c.fetchone()
    if row:
        conn.close()
        return
    c.execute("INSERT INTO bot_meta (key, value) VALUES ('first_boot_done', '1')")
    conn.commit()
    conn.close()

    guild = bot.guilds[0] if bot.guilds else None
    if not guild:
        return

    for channel_id, info in _get_channels_info().items():
        if not channel_id:
            continue
        channel = guild.get_channel(channel_id)
        if not channel:
            continue
        embed = discord.Embed(title=info["title"], description=info["desc"], color=info["color"])
        embed.set_footer(text="Pyrosonge Bot — tape !aide n'importe où pour la liste complète")
        try:
            await channel.send(embed=embed)
        except Exception as e:
            print(f"[FIRST-BOOT] Erreur envoi {channel.name}: {e}")

    print("[FIRST-BOOT] Messages d'intro envoyés dans tous les salons.")


@bot.event
async def on_ready():
    await auto_restore()
    init_db()
    print(f"Bot connecté: {bot.user}")
    await first_boot_intro()
    await _auto_changelog()
    if not periodic_backup.is_running():
        periodic_backup.start()
        print("[PERIODIC-BACKUP] Backup de sécurité toutes les 5 min.")
    if not backup_flush.is_running():
        backup_flush.start()
        print("[BACKUP-FLUSH] Sauvegarde sous 60 s après chaque mouvement de coins.")
    now = datetime.now(TIMEZONE).timestamp()
    for guild in bot.guilds:
        afk_channel_id = guild.afk_channel.id if guild.afk_channel else None
        for vc in guild.voice_channels:
            if afk_channel_id and vc.id == afk_channel_id:
                continue
            for m in vc.members:
                if m.bot or m.id in voice_sessions:
                    continue
                vs = m.voice
                voice_sessions[m.id] = {
                    "channel_id": vc.id,
                    "joined_at": now,
                    "last_active": now,
                    "mute_since": now if (vs and (vs.self_mute or vs.self_deaf)) else None,
                    "afk": False,
                }
    if voice_sessions:
        print(f"[VOCAL-COINS] {len(voice_sessions)} membre(s) déjà en vocal récupéré(s).")
    if not vocal_coin_tick.is_running():
        vocal_coin_tick.start()
        print(f"[VOCAL-COINS] Tick toutes les {TICK_MINUTES} min.")
    if not check_expired_roles.is_running():
        check_expired_roles.start()
        print("[ROLES] Vérification expiration toutes les heures.")
    if not check_expired_items.is_running():
        check_expired_items.start()
        print("[ITEMS] Vérification effets temporaires toutes les 2 min.")
    if not daily_roast.is_running():
        daily_roast.start()
        print("[ROAST] Roast quotidien activé (12h).")
    if not daily_compliment.is_running():
        daily_compliment.start()
        print("[COMPLIMENT] Compliment quotidien activé (18h).")
    if not channel_help_reminder.is_running():
        channel_help_reminder.start()
    if CLEANUP_CHANNEL_IDS and not cleanup_old_messages.is_running():
        cleanup_old_messages.start()
        print(f"[CLEANUP] Nettoyage auto > {CLEANUP_DAYS}j activé pour {len(CLEANUP_CHANNEL_IDS)} salon(s).")
    if not daily_streak_check.is_running():
        daily_streak_check.start()
        print("[STREAK] Streak vocale activée (check quotidien à 3h05).")
    if not daily_anniversary_check.is_running():
        daily_anniversary_check.start()
        print("[ANNIVERSARY] Anniversaires de guilde activés (check quotidien à 10h).")
    if not weekly_summary.is_running():
        weekly_summary.start()
        print("[WEEKLY] Résumé hebdomadaire activé (mardi 8h30).")
        print("[HELP-REMINDER] Rappels commandes toutes les 12h activé.")
    if not check_event_end_bonus.is_running():
        check_event_end_bonus.start()
        print("[EVENT-BONUS] Vérification fin d'event activée (00h05).")
    try:
        synced = await bot.tree.sync()
        print(f"{len(synced)} commandes slash synchronisées")
    except Exception as e:
        print(f"Erreur sync: {e}")


@bot.event
async def on_command_error(ctx, error):
    """Gestion propre des erreurs de commandes (retour utilisateur + pas de spam console)."""
    error = getattr(error, "original", error)
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.reply(f"⏳ Doucement ! Réessaie dans {error.retry_after:.1f}s.", delete_after=5)
        return
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.reply("❌ Il manque un argument. Tape `!aide` pour la syntaxe.", delete_after=8)
        return
    if isinstance(error, (commands.BadArgument, commands.BadUnionArgument, commands.MemberNotFound)):
        await ctx.reply("❌ Argument invalide (ex : la mise doit être un nombre, mentionne un joueur valide). Tape `!aide`.", delete_after=8)
        return
    if isinstance(error, commands.CheckFailure):
        return
    # Erreur inattendue : log console + message générique
    print(f"[CMD-ERROR] {ctx.command} : {type(error).__name__}: {error}")
    try:
        await ctx.reply("❌ Une erreur est survenue. Les admins ont été prévenus dans les logs.", delete_after=8)
    except Exception:
        pass


# --- Text coin tracking ---

@bot.event
async def on_message(message: discord.Message):
    """Récompense les messages texte avec des Flamtons (2/msg, gap 180s, cap 200/j)."""
    # Toujours traiter les commandes
    await bot.process_commands(message)

    # Filtres de base
    if message.author.bot:
        return
    if not message.guild:
        return
    # Salons éligibles au gain écrit : par salon, par catégorie, ou ALLOWED_CHANNEL_IDS par défaut
    in_eligible_channel = message.channel.id in TEXT_COIN_CHANNEL_IDS if TEXT_COIN_CHANNEL_IDS else False
    in_eligible_category = (
        hasattr(message.channel, "category_id")
        and message.channel.category_id
        and message.channel.category_id in TEXT_COIN_CATEGORY_IDS
    ) if TEXT_COIN_CATEGORY_IDS else False
    # Fallback sur ALLOWED_CHANNEL_IDS si aucune config text spécifique
    if not TEXT_COIN_CHANNEL_IDS and not TEXT_COIN_CATEGORY_IDS:
        in_eligible_channel = message.channel.id in ALLOWED_CHANNEL_IDS
    if not in_eligible_channel and not in_eligible_category:
        return

    # Ignorer les commandes bot
    if message.content.startswith("!"):
        return

    # Vérifier rôle membre de guilde (même logique que le vocal)
    if GUILD_MEMBER_ROLE_ID:
        member = message.guild.get_member(message.author.id)
        if not member or not any(r.id == GUILD_MEMBER_ROLE_ID for r in member.roles):
            return

    # Longueur minimum (hors espaces)
    clean = message.content.strip()
    if len(clean) < TEXT_MIN_LENGTH:
        return

    # Ignorer les messages qui ne sont que des emojis, liens ou mentions
    text_only = re.sub(r'<a?:\w+:\d+>|https?://\S+|<@!?\d+>|<#\d+>|<@&\d+>', '', clean).strip()
    if len(text_only) < TEXT_MIN_LENGTH:
        return

    now = datetime.now(TIMEZONE).timestamp()
    user_id = message.author.id
    session = text_coin_sessions.get(user_id)

    # Anti-copier-coller : ignorer si identique au dernier message récompensé
    if session and session.get("last_content") == clean:
        return

    # Gap de 90 secondes entre deux gains
    if session and (now - session["last_rewarded"]) < TEXT_COIN_GAP:
        return

    # Vérifier le cap journalier global
    daily = get_daily_earned(user_id)
    if daily >= DAILY_CAP:
        return

    # Vérifier le sous-plafond écrit
    text_today = _get_text_daily(user_id)
    if text_today >= TEXT_DAILY_CAP:
        return

    # Créditer
    coins = min(TEXT_COIN_PAYOUT, DAILY_CAP - daily, TEXT_DAILY_CAP - text_today)
    if coins > 0:
        add_coins(user_id, coins)
        add_daily_earned(user_id, coins)
        _add_text_daily(user_id, coins)
        text_coin_sessions[user_id] = {
            "last_rewarded": now,
            "last_content": clean,
        }


def _get_text_daily(discord_id: int) -> int:
    """Sous-plafond écrit du jour."""
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT earned FROM coin_text_daily WHERE discord_id = ? AND date = ?", (discord_id, today))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def _add_text_daily(discord_id: int, amount: int):
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute(
        "INSERT INTO coin_text_daily (discord_id, date, earned) VALUES (?, ?, ?) "
        "ON CONFLICT(discord_id, date) DO UPDATE SET earned = earned + ?",
        (discord_id, today, amount, amount)
    )
    conn.commit()
    conn.close()


def _get_solo_daily(discord_id: int) -> int:
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT earned FROM solo_voice_daily WHERE discord_id = ? AND date = ?", (discord_id, today))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def _add_solo_daily(discord_id: int, amount: int):
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute(
        "INSERT INTO solo_voice_daily (discord_id, date, earned) VALUES (?, ?, ?) "
        "ON CONFLICT(discord_id, date) DO UPDATE SET earned = earned + ?",
        (discord_id, today, amount, amount)
    )
    conn.commit()
    conn.close()


def _get_raid_daily_count(discord_id: int) -> int:
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT count FROM raid_daily WHERE discord_id = ? AND date = ?", (discord_id, today))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0


def _add_raid_daily(discord_id: int):
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute(
        "INSERT INTO raid_daily (discord_id, date, count) VALUES (?, ?, 1) "
        "ON CONFLICT(discord_id, date) DO UPDATE SET count = count + 1",
        (discord_id, today)
    )
    conn.commit()
    conn.close()


# --- Vocal coin tracking ---
@bot.event
async def on_voice_state_update(member, before, after):
    if member.bot:
        return
    now = datetime.now(TIMEZONE).timestamp()
    guild = member.guild
    afk_channel_id = guild.afk_channel.id if guild.afk_channel else None

    # Quitte le vocal ou rejoint le salon AFK
    if after.channel is None or (afk_channel_id and after.channel.id == afk_channel_id):
        if member.id in voice_sessions:
            del voice_sessions[member.id]
        return

    # Rejoint un vocal
    if before.channel is None or (afk_channel_id and before.channel and before.channel.id == afk_channel_id):
        voice_sessions[member.id] = {
            "channel_id": after.channel.id,
            "joined_at": now,
            "last_active": now,
            "mute_since": now if (after.self_mute or after.self_deaf) else None,
            "afk": False,
        }
        return

    # Changement d'état (mute/unmute/deaf/undeaf/changement de salon)
    session = voice_sessions.get(member.id)
    if not session:
        voice_sessions[member.id] = {
            "channel_id": after.channel.id,
            "joined_at": now,
            "last_active": now,
            "mute_since": now if (after.self_mute or after.self_deaf) else None,
            "afk": False,
        }
        return

    session["channel_id"] = after.channel.id

    if after.self_mute or after.self_deaf:
        if session["mute_since"] is None:
            session["mute_since"] = now
    else:
        session["mute_since"] = None
        session["last_active"] = now
        session["afk"] = False


# --- Raid Forum auto-tracking ---

RAID_REACTION = "⚔️"

@bot.event
async def on_thread_create(thread: discord.Thread):
    """Quand un post est créé dans le forum raids, le bot poste le message d'inscription."""
    if not RAID_FORUM_ID:
        return
    if thread.parent_id != RAID_FORUM_ID:
        return
    try:
        await asyncio.sleep(1)
        starter = thread.starter_message
        if not starter:
            starter = await thread.fetch_message(thread.id)
        content_text = starter.content if starter else ""

        role_ping = ""
        if GUILD_MEMBER_ROLE_ID:
            role_ping = f"\n\n<@&{GUILD_MEMBER_ROLE_ID}>"

        desc_footer = (
            f"**Réagis {RAID_REACTION} ci-dessous pour confirmer ta participation !**\n"
            f"Les {FLAMTON} seront distribués automatiquement à la fermeture du post.\n\n"
            f"📌 *Un admin doit fermer ce post une fois le raid terminé pour créditer les Flamtons.*"
        )
        embed = discord.Embed(
            title=f"⚔️ {thread.name}",
            description=f"{content_text}\n\n{desc_footer}" if content_text else desc_footer,
            color=discord.Color.blue()
        )
        embed.set_footer(text=f"+{RAID_REWARD} Flamtons par participant")
        msg = await thread.send(content=role_ping if role_ping else None, embed=embed)
        await msg.add_reaction(RAID_REACTION)


        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("INSERT INTO bot_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
                  (f"raid_msg_{thread.id}", str(msg.id), str(msg.id)))
        conn.commit()
        conn.close()
        print(f"[RAID] Post détecté : {thread.name} — message d'inscription posté.")
    except Exception as e:
        print(f"[RAID] Erreur on_thread_create : {e}")


@bot.event
async def on_thread_update(before: discord.Thread, after: discord.Thread):
    """Quand un post raid est archivé, distribue les Flamtons aux participants."""
    if not RAID_FORUM_ID:
        return
    if after.parent_id != RAID_FORUM_ID:
        return
    if before.archived or not after.archived:
        return

    try:
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        meta_key = f"raid_msg_{after.id}"
        c.execute("SELECT value FROM bot_meta WHERE key = ?", (meta_key,))
        row = c.fetchone()
        conn.close()
        if not row:
            print(f"[RAID] Post archivé {after.name} mais pas de message d'inscription trouvé.")
            return

        msg_id = int(row[0])
        msg = await after.fetch_message(msg_id)

        participants = []
        for reaction in msg.reactions:
            if str(reaction.emoji) == RAID_REACTION:
                async for user in reaction.users():
                    if not user.bot:
                        participants.append(user)
                break

        if not participants:
            print(f"[RAID] Post archivé {after.name} — aucun participant.")
            return

        rewarded = []
        skipped = []
        for user in participants:
            if _get_raid_daily_count(user.id) >= RAID_DAILY_LIMIT:
                skipped.append(user)
            else:
                add_coins(user.id, RAID_REWARD)
                _add_raid_daily(user.id)
                rewarded.append(user)

        desc_parts = []
        if rewarded:
            names = ", ".join(u.mention for u in rewarded)
            desc_parts.append(
                f"**+{RAID_REWARD} {FLAMTON}** distribués à **{len(rewarded)}** participant{'s' if len(rewarded) > 1 else ''} !\n\n"
                f"👥 {names}"
            )
        if skipped:
            skip_names = ", ".join(u.mention for u in skipped)
            desc_parts.append(f"\n⚠️ Déjà récompensé aujourd'hui : {skip_names}")

        embed = discord.Embed(
            title=f"⚔️ Raid terminé — {after.name}",
            description="\n".join(desc_parts) if desc_parts else "Aucun participant éligible.",
            color=discord.Color.blue()
        )
        embed.set_footer(text=f"Pyrosonge — Récompense raid automatique (max {RAID_DAILY_LIMIT}/jour)")

        if SHOP_CHANNEL_ID:
            shop = bot.get_channel(SHOP_CHANNEL_ID)
            if shop:
                await shop.send(embed=embed)

        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("DELETE FROM bot_meta WHERE key = ?", (meta_key,))
        conn.commit()
        conn.close()

        print(f"[RAID] {after.name} — {len(participants)} participant(s) récompensé(s).")
    except Exception as e:
        print(f"[RAID] Erreur on_thread_update : {e}")


@tasks.loop(minutes=2)
async def vocal_coin_tick():
    """Crédite les Flamtons pour les membres actifs en vocal."""
    now = datetime.now(TIMEZONE).timestamp()
    to_remove = []

    for user_id, session in voice_sessions.items():
        # Vérifier timeout mute/deaf → AFK
        if session["mute_since"] and (now - session["mute_since"]) >= AFK_MUTE_TIMEOUT:
            session["afk"] = True

        if session["afk"]:
            continue

        _add_vocal_daily_minutes(user_id, TICK_MINUTES)

        # Trouver le channel
        channel = bot.get_channel(session["channel_id"])
        if not channel:
            to_remove.append(user_id)
            continue

        # Seuls les membres de la guilde gagnent des Flamtons (même en vocal avec des non-membres)
        if GUILD_MEMBER_ROLE_ID:
            member = channel.guild.get_member(user_id) if channel.guild else None
            if not member or not any(r.id == GUILD_MEMBER_ROLE_ID for r in member.roles):
                continue

        multiplier = get_voice_multiplier(channel)
        if multiplier <= 0:
            continue

        is_solo = (multiplier == SOLO_VOICE_MULTIPLIER)

        if is_solo:
            solo_daily = _get_solo_daily(user_id)
            if solo_daily >= SOLO_VOICE_DAILY_CAP:
                continue

        # Vérifier le cap journalier
        daily = get_daily_earned(user_id)
        if daily >= DAILY_CAP:
            continue

        raw = COIN_PER_TICK * multiplier
        session.setdefault("coin_remainder", 0.0)
        session["coin_remainder"] += raw
        coins = int(session["coin_remainder"])
        if coins <= 0:
            continue
        session["coin_remainder"] -= coins

        remaining = DAILY_CAP - daily
        coins = min(coins, remaining)
        if is_solo:
            coins = min(coins, SOLO_VOICE_DAILY_CAP - solo_daily)

        if coins > 0:
            add_coins(user_id, coins)
            add_daily_earned(user_id, coins)
            if is_solo:
                _add_solo_daily(user_id, coins)

    for uid in to_remove:
        del voice_sessions[uid]


@vocal_coin_tick.before_loop
async def before_vocal_coin_tick():
    await bot.wait_until_ready()


@tasks.loop(hours=1)
async def check_expired_roles():
    now = datetime.now(TIMEZONE).isoformat()
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT discord_id, role_key FROM active_roles WHERE expires_at <= ?", (now,))
    expired = c.fetchall()
    for discord_id, role_key in expired:
        c.execute("DELETE FROM active_roles WHERE discord_id = ? AND role_key = ?", (discord_id, role_key))
        for guild in bot.guilds:
            member = guild.get_member(discord_id)
            if not member:
                continue
            role_display = SHOP_ROLES.get(role_key, {}).get("role_name", role_key.capitalize())
            role = discord.utils.get(guild.roles, name=role_display)
            if role and role in member.roles:
                try:
                    await member.remove_roles(role)
                    print(f"[ROLES] Rôle {role_key} expiré retiré de {member.display_name}")
                except Exception as e:
                    print(f"[ROLES] Erreur retrait rôle {role_key} de {member.display_name}: {e}")
    conn.commit()
    conn.close()


@check_expired_roles.before_loop
async def before_check_expired_roles():
    await bot.wait_until_ready()


@tasks.loop(minutes=2)
async def check_expired_items():
    """Rétablit côté Discord les effets temporaires expirés (rename/avatar/banner) puis purge la DB.
    Piloté par la DB → survit aux redémarrages du bot (contrairement à un asyncio.sleep)."""
    now = datetime.now(TIMEZONE).isoformat()
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT id, discord_id, item_type, data FROM active_items WHERE expires_at <= ?", (now,))
    expired = c.fetchall()
    conn.close()

    for item_id, discord_id, item_type, data in expired:
        try:
            if item_type == "rename":
                for guild in bot.guilds:
                    member = guild.get_member(discord_id)
                    if member:
                        try:
                            await member.edit(nick=data or None)
                        except Exception as e:
                            print(f"[ITEMS] Erreur revert rename {discord_id}: {e}")
                        break
            elif item_type in ("avatar_pin", "banner_pin"):
                if data and ":" in data:
                    ch_id, msg_id = data.split(":", 1)
                    channel = bot.get_channel(int(ch_id))
                    if channel:
                        try:
                            pinned = await channel.fetch_message(int(msg_id))
                            await pinned.unpin()
                        except Exception as e:
                            print(f"[ITEMS] Erreur unpin {item_type} {msg_id}: {e}")
        except Exception as e:
            print(f"[ITEMS] Erreur expiration item {item_id} ({item_type}): {e}")
        # Purge la ligne une fois traitée
        conn2 = sqlite3.connect("save.db", timeout=10)
        c2 = conn2.cursor()
        c2.execute("DELETE FROM active_items WHERE id = ?", (item_id,))
        conn2.commit()
        conn2.close()


@check_expired_items.before_loop
async def before_check_expired_items():
    await bot.wait_until_ready()


# --- Récompense event ---
def compute_event_reward(intensite: str, resultat: str) -> int:
    """Flamtons attribués à chaque joueur d'une run selon l'intensité/résultat (0 si intensité hors barème)."""
    multiplier = EVENT_DIFFICULTY_MULTIPLIERS.get((intensite or "").lower().strip())
    if multiplier is None:
        return 0
    reward = int(EVENT_BASE_PARTICIPATION * multiplier)
    if resultat == "Victoire":
        reward += EVENT_VICTORY_BONUS
    return reward


# --- Commande générique pour enregistrer une run ---
async def handle_run(ctx: commands.Context, event_type: str):
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    if not ctx.message.attachments:
        await ctx.reply("❌ Attache un screenshot de fin de combat.")
        return

    attachment = ctx.message.attachments[0]
    if not attachment.content_type or not attachment.content_type.startswith("image/"):
        await ctx.reply("❌ Le fichier attaché n'est pas une image.")
        return

    mentioned = ctx.message.mentions
    if not mentioned:
        await ctx.reply(f"❌ Mentionne les joueurs. Ex: `!{event_type} @joueur1 @joueur2`")
        return

    # Vérifier les dates
    date_error = check_event_dates(event_type)
    if date_error:
        await ctx.reply(date_error)
        return

    msg = await ctx.reply("🔍 Analyse du screenshot en cours...")

    try:
        image_bytes = await attachment.read()
        media_type = attachment.content_type

        # Anti-triche : refuser une capture déjà enregistrée (évite le farm par re-soumission)
        image_hash = hashlib.sha256(image_bytes).hexdigest()
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("SELECT id FROM runs WHERE image_hash = ?", (image_hash,))
        dup = c.fetchone()
        conn.close()
        if dup:
            await msg.edit(
                content=f"❌ **Run refusée** — Cette capture a déjà été enregistrée (run #{dup[0]}).\n"
                        "Une même capture ne peut pas être soumise deux fois."
            )
            return

        data = await asyncio.to_thread(analyze_screenshot, image_bytes, media_type, event_type)

        intensite = data.get("intensite", "Inconnu")
        temps_display = data.get("temps", "00:00")
        resultat = data.get("resultat", "Inconnu")
        palier = data.get("palier")
        score = data.get("score")
        tours = data.get("tours")
        songeur = data.get("songeur")
        date_ingame = data.get("date_ingame")

        intensite_rank = get_intensite_rank(intensite)
        temps_seconds = parse_time_to_seconds(temps_display)

        # Vérifier que la date in-game est visible (obligatoire pour songe)
        if event_type == "songe" and (not date_ingame or date_ingame.lower() in ["null", "none", ""]):
            await msg.edit(
                content="❌ **Run refusée** — La date et l'heure in-game ne sont pas visibles sur le screenshot.\n\n"
                        "📋 **Règle** : tu dois avoir le `/time` ou `/whois` visible dans le tchat en bas de ton écran "
                        "pour prouver que la run a été faite pendant la période de l'événement (26/10 → 01/11).\n\n"
                        "👉 Refais un screen avec la date visible et retente !"
            )
            return

        # Récupérer les meilleurs temps avant insertion
        previous_best_times = {}
        for member in mentioned:
            previous_best_times[member.id] = get_previous_best_time(member.id, event_type)

        # Sauvegarder en DB
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("""
            INSERT INTO runs (event_type, timestamp, intensite, intensite_rank, temps_seconds, temps_display,
                            resultat, palier, score, tours, songeur, date_ingame, submitted_by, image_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            event_type, datetime.now(TIMEZONE).isoformat(), intensite, intensite_rank, temps_seconds,
            temps_display, resultat, palier, score, tours, songeur, date_ingame, ctx.author.id, image_hash
        ))
        run_id = c.lastrowid

        for member in mentioned:
            c.execute("INSERT OR IGNORE INTO run_players (run_id, discord_id, discord_name) VALUES (?, ?, ?)",
                      (run_id, member.id, member.display_name))

        conn.commit()
        conn.close()

        # Embed de réponse
        event_name = EVENTS[event_type]["name"]
        embed = discord.Embed(
            title=f"{'✅ Victoire' if resultat == 'Victoire' else '❌ Défaite'} — {event_name}",
            color=discord.Color.green() if resultat == "Victoire" else discord.Color.red()
        )
        embed.add_field(name="Intensité", value=intensite, inline=True)
        embed.add_field(name="Temps", value=temps_display, inline=True)
        if palier:
            embed.add_field(name="Palier", value=palier, inline=True)
        if tours:
            embed.add_field(name="Tours", value=str(tours), inline=True)
        if songeur:
            embed.add_field(name="Songeur", value=songeur, inline=True)
        if date_ingame:
            embed.add_field(name="Date in-game", value=date_ingame, inline=True)
        embed.add_field(name="Joueurs", value=" ".join(m.mention for m in mentioned), inline=False)
        embed.set_footer(text=f"Run #{run_id}")

        # Récompense Flamtons pour event
        difficulty_key = intensite.lower().strip()
        multiplier = EVENT_DIFFICULTY_MULTIPLIERS.get(difficulty_key)
        reward = compute_event_reward(intensite, resultat)
        if reward > 0:
            for member in mentioned:
                add_coins(member.id, reward)
            reward_text = f"\n\n{FLAMTON} **+{reward} Flamtons** par joueur"
            if resultat == "Victoire":
                reward_text += f" (participation x{multiplier} + victoire)"
            else:
                reward_text += f" (participation, x{multiplier})"
            embed.add_field(name="Récompense", value=reward_text, inline=False)

        await msg.edit(content=None, embed=embed)

        # Stocker le message_id pour suppression par reply
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("UPDATE runs SET message_id = ? WHERE id = ?", (msg.id, run_id))
        conn.commit()
        conn.close()

        # Vérifier les nouveaux records de temps
        if resultat == "Victoire":
            record_holders = []
            for member in mentioned:
                prev_time = previous_best_times[member.id]
                if prev_time is not None and temps_seconds < prev_time:
                    record_holders.append(member)

            if record_holders:
                if len(record_holders) == 1:
                    names = record_holders[0].mention
                    msg_record = f"🚨 **NOUVEAU RECORD !** {names} vient de battre son record personnel ! **{temps_display}** 🔥"
                else:
                    names = ", ".join(m.mention for m in record_holders)
                    msg_record = f"🚨 **NOUVEAU RECORD !** {names} viennent de battre leur record personnel ! **{temps_display}** 🔥"
                await ctx.channel.send(msg_record)

        await auto_backup(ctx.channel)

    except Exception as e:
        await msg.edit(content=f"❌ Erreur: {e}")


@bot.command(name="songe")
@commands.cooldown(1, 10, commands.BucketType.user)
async def songe(ctx: commands.Context):
    """!songe @joueur1 @joueur2 ... + screenshot"""
    await handle_run(ctx, "songe")


@bot.command(name="bolgrot")
@commands.cooldown(1, 10, commands.BucketType.user)
async def bolgrot(ctx: commands.Context):
    """!bolgrot @joueur1 @joueur2 ... + screenshot"""
    await handle_run(ctx, "bolgrot")


@bot.command(name="raid")
async def raid(ctx: commands.Context):
    """!raid @joueur1 @joueur2 ... — Récompense les participants d'un raid (admin only)."""
    allowed = list(ALLOWED_CHANNEL_IDS)
    if SHOP_CHANNEL_ID:
        allowed.append(SHOP_CHANNEL_ID)
    if ctx.channel.id not in allowed:
        return
    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Seul un **{ADMIN_ROLE}** ou administrateur peut utiliser `!raid`.")
        return
    mentioned = [m for m in ctx.message.mentions if not m.bot]
    if not mentioned:
        await ctx.reply("❌ Mentionne les participants. Ex: `!raid @joueur1 @joueur2 @joueur3`")
        return
    for member in mentioned:
        add_coins(member.id, RAID_REWARD)
    names = ", ".join(m.mention for m in mentioned)
    embed = discord.Embed(
        title="⚔️ Récompense Raid",
        description=(
            f"**+{RAID_REWARD} {FLAMTON}** distribués à {len(mentioned)} participant{'s' if len(mentioned) > 1 else ''} !\n\n"
            f"👥 {names}"
        ),
        color=discord.Color.blue()
    )
    embed.set_footer(text=f"Par {ctx.author.display_name}")
    await ctx.reply(embed=embed)


@bot.command(name="classement")
async def classement(ctx: commands.Context, event_type: str = "songe"):
    """!classement [songe|bolgrot]"""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    if event_type not in EVENTS:
        await ctx.reply(f"❌ Événement inconnu. Choix : {', '.join(EVENTS.keys())}")
        return

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()

    c.execute("""
        SELECT rp.discord_id, rp.discord_name,
               r.intensite, r.temps_display, r.temps_seconds, r.intensite_rank, r.id
        FROM run_players rp
        JOIN runs r ON r.id = rp.run_id
        WHERE r.resultat = 'Victoire' AND r.event_type = ?
          AND (rp.discord_id, r.intensite_rank, r.temps_seconds) IN (
              SELECT rp2.discord_id, MAX(r2.intensite_rank), MIN(r2.temps_seconds)
              FROM run_players rp2
              JOIN runs r2 ON r2.id = rp2.run_id
              WHERE r2.resultat = 'Victoire' AND r2.event_type = ?
                AND r2.intensite_rank = (
                    SELECT MAX(r3.intensite_rank)
                    FROM run_players rp3
                    JOIN runs r3 ON r3.id = rp3.run_id
                    WHERE rp3.discord_id = rp2.discord_id AND r3.resultat = 'Victoire' AND r3.event_type = ?
                )
              GROUP BY rp2.discord_id
          )
        GROUP BY rp.discord_id
        ORDER BY r.intensite_rank DESC, r.temps_seconds ASC
        LIMIT 15
    """, (event_type, event_type, event_type))
    rows = c.fetchall()
    conn.close()

    if not rows:
        await ctx.reply("📭 Aucune run enregistrée.")
        return

    event_name = EVENTS[event_type]["name"]
    embed = discord.Embed(
        title=f"🏆 Classement {event_name}",
        description="Meilleure intensité puis meilleur temps par joueur",
        color=discord.Color.gold()
    )

    for i, (did, dname, intensite, temps, _, _, run_id) in enumerate(rows, 1):
        medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"**{i}.**"
        embed.add_field(
            name=f"{medal} {dname}",
            value=f"{intensite} — {temps}\n`Run #{run_id}`",
            inline=False
        )

    await ctx.reply(embed=embed)


@bot.command(name="stats")
async def stats(ctx: commands.Context):
    """!stats @joueur"""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    if not ctx.message.mentions:
        await ctx.reply("❌ Mentionne un joueur. Ex: `!stats @joueur`")
        return

    target = ctx.message.mentions[0]
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()

    # Stats globales
    c.execute("""
        SELECT COUNT(*), SUM(CASE WHEN r.resultat='Victoire' THEN 1 ELSE 0 END)
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ?
    """, (target.id,))
    total, victoires = c.fetchone()
    victoires = victoires or 0

    # Meilleure run toutes catégories
    c.execute("""
        SELECT r.intensite, r.temps_display, r.temps_seconds, r.event_type
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ? AND r.resultat = 'Victoire'
        ORDER BY r.intensite_rank DESC, r.temps_seconds ASC
        LIMIT 1
    """, (target.id,))
    best = c.fetchone()

    # Temps moyen
    c.execute("""
        SELECT AVG(r.temps_seconds)
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ? AND r.resultat = 'Victoire'
    """, (target.id,))
    avg_time = c.fetchone()[0]

    conn.close()

    streak = get_streak(target.id)
    title_str = get_title(
        best[2] if best else 0,
        victoires,
        streak
    )

    embed = discord.Embed(title=f"📊 Stats de {target.display_name}", color=discord.Color.blue())
    embed.add_field(name="Titre", value=title_str, inline=False)
    embed.add_field(name="Runs", value=str(total), inline=True)
    embed.add_field(name="Victoires", value=f"{victoires}/{total}", inline=True)
    if total > 0:
        embed.add_field(name="Winrate", value=f"{victoires/total*100:.0f}%", inline=True)
    if best:
        embed.add_field(name="Meilleure run", value=f"{best[0]} en {best[1]} ({best[3]})", inline=False)
    if avg_time:
        embed.add_field(name="Temps moyen", value=format_seconds(int(avg_time)), inline=True)
    if streak > 0:
        embed.add_field(name="Série actuelle", value=f"{'🔥' * min(streak, 5)} {streak} victoire(s)", inline=True)

    await ctx.reply(embed=embed)


@bot.command(name="historique")
async def historique(ctx: commands.Context):
    """!historique @joueur — Toutes les runs d'un joueur."""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    if not ctx.message.mentions:
        await ctx.reply("❌ Mentionne un joueur. Ex: `!historique @joueur`")
        return

    target = ctx.message.mentions[0]
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()

    c.execute("""
        SELECT r.id, r.event_type, r.intensite, r.temps_display, r.resultat, r.timestamp
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ?
        ORDER BY r.id DESC
        LIMIT 20
    """, (target.id,))
    rows = c.fetchall()
    conn.close()

    if not rows:
        await ctx.reply(f"📭 Aucune run pour {target.display_name}.")
        return

    embed = discord.Embed(
        title=f"📜 Historique de {target.display_name}",
        description=f"Dernières {len(rows)} runs",
        color=discord.Color.purple()
    )

    for run_id, etype, intensite, temps, resultat, ts in rows:
        icon = "✅" if resultat == "Victoire" else "❌"
        date_str = ts[:10] if ts else "?"
        embed.add_field(
            name=f"{icon} Run #{run_id} — {etype}",
            value=f"{intensite} — {temps} ({date_str})",
            inline=False
        )

    await ctx.reply(embed=embed)


reset_pending = {}

@bot.command(name="reset")
async def reset(ctx: commands.Context):
    """!reset — Réinitialise toutes les runs (admin, double confirmation)."""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Tu dois avoir le rôle **{ADMIN_ROLE}** ou être administrateur.")
        return

    if reset_pending.get(ctx.author.id):
        # Deuxième !reset = confirmation
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("DELETE FROM run_players")
        c.execute("DELETE FROM runs")
        conn.commit()
        conn.close()
        reset_pending[ctx.author.id] = False
        await ctx.reply("🗑️ **Toutes les runs ont été supprimées.** Base remise à zéro.")
    else:
        reset_pending[ctx.author.id] = True
        await ctx.reply("⚠️ Es-tu sûr ? **Toutes les runs seront supprimées.** Retape `!reset` pour confirmer.")


@bot.command(name="supprun")
async def supprun(ctx: commands.Context):
    """!supprun — Réponds au message d'une run pour la supprimer (admin)."""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    # Vérifier que c'est une réponse à un message
    ref = ctx.message.reference
    if not ref or not ref.message_id:
        await ctx.reply("❌ Réponds au message de la run que tu veux supprimer avec `!supprun`.")
        return

    target_msg_id = ref.message_id

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()

    c.execute("SELECT id, intensite, temps_display, resultat, submitted_by FROM runs WHERE message_id = ?", (target_msg_id,))
    run = c.fetchone()
    if not run:
        conn.close()
        await ctx.reply("❌ Aucune run liée à ce message.")
        return

    run_id = run[0]
    run_intensite = run[1]
    run_temps = run[2]
    run_resultat = run[3]
    submitted_by = run[4]

    # Autoriser si admin OU auteur de la run
    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin and ctx.author.id != submitted_by:
        conn.close()
        await ctx.reply("❌ Tu peux supprimer uniquement tes propres runs (ou être **PyroAdmin**).")
        return

    # Récupérer les joueurs avant suppression (pour reprendre la récompense distribuée)
    c.execute("SELECT discord_id FROM run_players WHERE run_id = ?", (run_id,))
    player_ids = [r[0] for r in c.fetchall()]
    c.execute("DELETE FROM run_players WHERE run_id = ?", (run_id,))
    c.execute("DELETE FROM runs WHERE id = ?", (run_id,))
    conn.commit()
    conn.close()

    # Anti-duplication : reprendre les Flamtons versés pour cette run
    reward = compute_event_reward(run_intensite, run_resultat)
    reclaimed = 0
    if reward > 0:
        for pid in player_ids:
            to_remove = min(reward, get_balance(pid))
            if to_remove > 0:
                add_coins(pid, -to_remove)
                reclaimed += to_remove

    reclaim_txt = f"\n💰 {reclaimed} {FLAMTON} repris aux joueurs." if reclaimed else ""
    await ctx.reply(f"🗑️ Run #{run_id} supprimée ({run_intensite} — {run_temps} — {run_resultat}).{reclaim_txt}")



@bot.command(name="inscrits")
async def inscrits(ctx: commands.Context):
    """!inscrits — Liste des inscrits (réaction 🔥)."""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    inscription_msg = None
    async for message in ctx.channel.history(limit=100):
        for reaction in message.reactions:
            if str(reaction.emoji) == "🔥":
                inscription_msg = message
                break
        if inscription_msg:
            break

    if not inscription_msg:
        await ctx.reply("❌ Aucun message avec une réaction 🔥 trouvé dans le salon.")
        return

    reaction = None
    for r in inscription_msg.reactions:
        if str(r.emoji) == "🔥":
            reaction = r
            break

    users = []
    async for user in reaction.users():
        if not user.bot:
            users.append(user)

    if not users:
        await ctx.reply("📭 Aucun inscrit pour le moment.")
        return

    embed = discord.Embed(
        title="🔥 Inscrits Speed Rush Songe",
        description=f"**{len(users)} participant(s)**\n\n" + "\n".join(f"• {u.mention}" for u in users),
        color=discord.Color.orange()
    )
    await ctx.reply(embed=embed)


# --- Casino commands ---
SLOT_SYMBOLS = ["💎", "⭐", "🔥", "🌱", "💀"]
SLOT_WEIGHTS = [1, 2, 3, 4, 5]  # 💎 rare, 💀 commun
SLOT_PAYOUTS = {"💎": 20, "⭐": 8, "🔥": 4, "🌱": 2, "💀": 0}

ROULETTE_NUMBERS = list(range(0, 37))  # 0-36
ROULETTE_REDS = {1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36}
ROULETTE_BLACKS = {2,4,6,8,10,11,13,15,17,20,22,24,26,28,29,31,33,35}
roulette_history = []


def spin_slots():
    return random.choices(SLOT_SYMBOLS, weights=SLOT_WEIGHTS, k=3)


def calculate_slot_payout(reels, bet):
    if reels[0] == reels[1] == reels[2]:
        multiplier = SLOT_PAYOUTS.get(reels[0], 0)
        if multiplier == 0:
            return 0, "Triple 💀 — pas de gains !"
        return bet * multiplier, f"**TRIPLE {reels[0]}** — x{multiplier} !"
    if reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
        payout = int(bet * 1.5)
        return payout, "Paire — x1.5"
    return 0, "Rien..."


@bot.command(name="solde")
async def solde(ctx: commands.Context):
    """!solde — Voir son solde de Flamtons."""
    balance = get_balance(ctx.author.id)
    daily = get_daily_earned(ctx.author.id)
    session = voice_sessions.get(ctx.author.id)
    if not session:
        status = "🔴 Hors vocal"
    elif session.get("afk"):
        status = "💤 AFK"
    else:
        ch = bot.get_channel(session["channel_id"])
        mult = get_voice_multiplier(ch) if ch else 0
        if mult <= 0:
            status = "🟡 En vocal (pas de gain)"
        elif mult == SOLO_VOICE_MULTIPLIER:
            status = f"🟠 En vocal (solo x{mult})"
        else:
            status = f"🟢 En vocal (actif x{mult})"
    text_daily = _get_text_daily(ctx.author.id)
    solo_daily = _get_solo_daily(ctx.author.id)
    embed = discord.Embed(title=f"💰 Solde de {ctx.author.display_name}", color=discord.Color.gold())
    embed.add_field(name="Flamtons", value=f"**{balance}** {FLAMTON}", inline=True)
    embed.add_field(name="Gagné aujourd'hui", value=f"{daily}/{DAILY_CAP} {FLAMTON}", inline=True)
    embed.add_field(name="Statut vocal", value=status, inline=True)
    embed.add_field(name="Dont écrit", value=f"✍️ {text_daily}/{TEXT_DAILY_CAP} {FLAMTON}", inline=True)
    embed.add_field(name="Dont solo", value=f"🎧 {solo_daily}/{SOLO_VOICE_DAILY_CAP} {FLAMTON}", inline=True)
    await ctx.reply(embed=embed)


@bot.command(name="classement-coins")
async def classement_coins(ctx: commands.Context):
    """!classement-coins — Top 15 des plus riches."""
    if CASINO_CHANNEL_ID and ctx.channel.id != CASINO_CHANNEL_ID:
        if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
            return
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT discord_id, balance FROM wallets WHERE balance > 0 ORDER BY balance DESC LIMIT 15")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await ctx.reply("📭 Personne n'a encore de Flamtons.")
        return
    embed = discord.Embed(title="💰 Classement des fortunes", color=discord.Color.gold())
    for i, (did, bal) in enumerate(rows, 1):
        medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"**{i}.**"
        member = ctx.guild.get_member(did)
        name = member.display_name if member else f"ID:{did}"
        embed.add_field(name=f"{medal} {name}", value=f"**{bal}** {FLAMTON}", inline=False)
    await ctx.reply(embed=embed)


@bot.command(name="slots")
@commands.cooldown(1, 3, commands.BucketType.user)
async def slots(ctx: commands.Context, mise_str: str = "0"):
    """!slots <mise> — Machine à sous. 'all' pour tout miser."""
    if CASINO_CHANNEL_ID and ctx.channel.id != CASINO_CHANNEL_ID:
        return
    balance = get_balance(ctx.author.id)
    if mise_str.lower() in ("all", "max", "allin", "tout"):
        mise = balance
    else:
        try:
            mise = int(mise_str)
        except ValueError:
            await ctx.reply(f"❌ Usage : `!slots <mise>` ou `!slots all`")
            return
    if not mise:
        await ctx.reply(f"❌ Usage : `!slots <mise>` (min {SLOTS_MIN_BET}, max {SLOTS_MAX_BET}) ou `!slots all`")
        return
    is_allin = mise_str.lower() in ("all", "max", "allin", "tout")
    if not is_allin and (mise < SLOTS_MIN_BET or mise > SLOTS_MAX_BET):
        await ctx.reply(f"❌ Mise entre **{SLOTS_MIN_BET}** et **{SLOTS_MAX_BET}** {FLAMTON} (ou `!slots all`)")
        return
    if mise < SLOTS_MIN_BET:
        await ctx.reply(f"❌ Solde insuffisant pour miser (min {SLOTS_MIN_BET} {FLAMTON})")
        return
    if balance < mise:
        await ctx.reply(f"❌ Solde insuffisant. Tu as **{balance}** {FLAMTON}")
        return
    add_coins(ctx.author.id, -mise)

    reels = spin_slots()

    def make_grid(row2):
        rows = []
        for r in range(4):
            if r == 2:
                syms = row2
            else:
                syms = random.choices(SLOT_SYMBOLS, k=3)
            rows.append(f"**|** {syms[0]} **|** {syms[1]} **|** {syms[2]} **|**")
        return "\n".join(rows)

    fake_start = [random.choices(SLOT_SYMBOLS, k=3) for _ in range(3)]
    msg = await ctx.reply(f"🎰 *Les rouleaux tournent...*\n{make_grid(fake_start[0])}")

    # 6 frames : grille 4x3 qui défile en simultané
    for i in range(6):
        fake_mid = random.choices(SLOT_SYMBOLS, k=3)
        await asyncio.sleep(0.4)
        await msg.edit(content=f"🎰 *Les rouleaux tournent...*\n{make_grid(fake_mid)}")

    # Résultat final : la ligne du milieu (row 2) = résultat réel
    final_rows = []
    for r in range(4):
        if r == 2:
            syms = reels
        else:
            syms = random.choices(SLOT_SYMBOLS, k=3)
        final_rows.append(f"**|** {syms[0]} **|** {syms[1]} **|** {syms[2]} **|**")
    await asyncio.sleep(0.5)
    await msg.edit(content=f"🎰 *Arrêté !*\n" + "\n".join(final_rows))

    payout, desc = calculate_slot_payout(reels, mise)
    if payout > 0:
        add_coins(ctx.author.id, payout)

    new_balance = get_balance(ctx.author.id)
    result_grid = "\n".join(final_rows)

    if payout > 0:
        gain = payout - mise
        embed = discord.Embed(title="🎰 Machine à sous", color=discord.Color.green())
        embed.description = f"{result_grid}\n▶️ Ligne gagnante : {reels[0]} {reels[1]} {reels[2]}\n\n✅ {desc}\n💰 **+{gain}** {FLAMTON} (gain net)\n\n💰 Solde : **{new_balance}** {FLAMTON}"
    else:
        embed = discord.Embed(title="🎰 Machine à sous", color=discord.Color.red())
        embed.description = f"{result_grid}\n▶️ Ligne : {reels[0]} {reels[1]} {reels[2]}\n\n❌ {desc}\n💸 **-{mise}** {FLAMTON}\n\n💰 Solde : **{new_balance}** {FLAMTON}"
    await msg.edit(content=None, embed=embed)


@bot.command(name="coinflip")
@commands.cooldown(1, 5, commands.BucketType.user)
async def coinflip(ctx: commands.Context, target: discord.Member = None, *, mise_str: str = "0"):
    """!coinflip @joueur <mise> — Pile ou face PvP. 'all' pour tout miser."""
    if CASINO_CHANNEL_ID and ctx.channel.id != CASINO_CHANNEL_ID:
        return
    if not target:
        await ctx.reply("❌ Usage : `!coinflip @joueur <mise>` ou `!coinflip @joueur all`")
        return
    mise_str = mise_str.strip()
    bal_author = get_balance(ctx.author.id)
    if mise_str.lower() in ("all", "max", "allin", "tout"):
        mise = bal_author
        is_allin = True
    else:
        is_allin = False
        try:
            mise = int(mise_str)
        except ValueError:
            await ctx.reply("❌ Usage : `!coinflip @joueur <mise>` ou `!coinflip @joueur all`")
            return
    if not mise:
        await ctx.reply("❌ Usage : `!coinflip @joueur <mise>` ou `!coinflip @joueur all`")
        return
    if target.id == ctx.author.id:
        await ctx.reply("❌ Tu ne peux pas jouer contre toi-même.")
        return
    if target.bot:
        await ctx.reply("❌ Tu ne peux pas jouer contre un bot.")
        return
    if not is_allin and (mise < 10 or mise > COINFLIP_MAX_BET):
        await ctx.reply(f"❌ Mise entre **10** et **{COINFLIP_MAX_BET}** {FLAMTON} (ou `all`)")
        return
    if mise < 10:
        await ctx.reply(f"❌ Solde insuffisant pour miser (min 10 {FLAMTON})")
        return

    bal_target = get_balance(target.id)
    if bal_author < mise:
        await ctx.reply(f"❌ Solde insuffisant. Tu as **{bal_author}** {FLAMTON}")
        return
    if bal_target < mise:
        await ctx.reply(f"❌ {target.display_name} n'a que **{bal_target}** {FLAMTON}")
        return

    msg = await ctx.reply(f"{FLAMTON} {target.mention}, {ctx.author.display_name} te défie pour **{mise}** {FLAMTON} ! Réagis ✅ pour accepter (30s).")
    await msg.add_reaction("✅")

    def check(reaction, user):
        return user.id == target.id and str(reaction.emoji) == "✅" and reaction.message.id == msg.id

    try:
        await bot.wait_for("reaction_add", timeout=30.0, check=check)
    except Exception:
        await msg.edit(content=f"⏰ {target.display_name} n'a pas accepté le défi.")
        return

    # Vérifier les soldes à nouveau
    if get_balance(ctx.author.id) < mise or get_balance(target.id) < mise:
        await msg.edit(content="❌ Solde insuffisant après acceptation.")
        return

    flip_msg = await ctx.send(f"{FLAMTON} La pièce est lancée...")
    animation = [FLAMTON, "💫", FLAMTON, "✨", FLAMTON, "💫"]
    for frame in animation:
        await asyncio.sleep(0.4)
        await flip_msg.edit(content=f"{frame} La pièce tourne...")

    result = random.choice(["pile", "face"])
    winner = ctx.author if result == "pile" else target
    loser = target if result == "pile" else ctx.author

    add_coins(winner.id, mise)
    add_coins(loser.id, -mise)

    result_emoji = "🟡" if result == "pile" else "⚪"
    embed = discord.Embed(title=f"{FLAMTON} Coinflip — {result.upper()} !", color=discord.Color.gold())
    embed.description = (
        f"{result_emoji} La pièce retombe sur **{result}** !\n\n"
        f"🏆 {winner.mention} gagne **+{mise}** {FLAMTON}\n"
        f"💸 {loser.mention} perd **-{mise}** {FLAMTON}"
    )
    await flip_msg.edit(content=None, embed=embed)


def _roulette_color(num):
    if num in ROULETTE_REDS:
        return "🔴", "Rouge"
    if num in ROULETTE_BLACKS:
        return "⚫", "Noir"
    return "🟢", "Vert"


def _parse_roulette_bet(choix_str, mise, result_num):
    is_red = result_num in ROULETTE_REDS
    is_black = result_num in ROULETTE_BLACKS
    choix_str = choix_str.lower().strip()

    if choix_str.isdigit() and 0 <= int(choix_str) <= 36:
        won = int(choix_str) == result_num
        return f"Numéro {choix_str}", mise * 35 if won else 0, "x35"
    bets = {
        "rouge": ("Rouge", is_red, 2, "x2"),
        "noir": ("Noir", is_black, 2, "x2"),
        "pair": ("Pair", result_num != 0 and result_num % 2 == 0, 2, "x2"),
        "impair": ("Impair", result_num % 2 == 1, 2, "x2"),
        "1-18": ("1-18", 1 <= result_num <= 18, 2, "x2"),
        "19-36": ("19-36", 19 <= result_num <= 36, 2, "x2"),
        "douzaine1": ("Douzaine 1 (1-12)", 1 <= result_num <= 12, 3, "x3"),
        "douzaine2": ("Douzaine 2 (13-24)", 13 <= result_num <= 24, 3, "x3"),
        "douzaine3": ("Douzaine 3 (25-36)", 25 <= result_num <= 36, 3, "x3"),
    }
    if choix_str in bets:
        desc, won, mult, mult_txt = bets[choix_str]
        return desc, mise * mult if won else 0, mult_txt
    return None, 0, ""


def _roulette_history_line():
    if not roulette_history:
        return ""
    items = []
    for num in roulette_history[-10:]:
        emoji, _ = _roulette_color(num)
        items.append(f"{emoji}{num}")
    return "📊 **Historique :** " + " ".join(items)


def _roulette_table(highlight=None):
    rows_data = [
        [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36],
        [2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35],
        [1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 34],
    ]
    zero_mark = "**【0】**" if highlight == 0 else "🟢`0`"
    lines = [zero_mark]
    for row in rows_data:
        cells = []
        for n in row:
            e, _ = _roulette_color(n)
            if n == highlight:
                cells.append(f"**【{n}】**")
            else:
                cells.append(f"{e}`{n:>2}`")
        lines.append(" ".join(cells))
    return "\n".join(lines)


@bot.command(name="roulette")
@commands.cooldown(1, 3, commands.BucketType.user)
async def roulette(ctx: commands.Context, mise_str: str = "", *, choix: str = ""):
    """!roulette <mise> <choix> — Roulette de casino. 'all' pour tout miser."""
    if CASINO_CHANNEL_ID and ctx.channel.id != CASINO_CHANNEL_ID:
        return
    balance = get_balance(ctx.author.id)
    if mise_str.lower() in ("all", "max", "allin", "tout"):
        mise = balance
        is_allin = True
    else:
        is_allin = False
        try:
            mise = int(mise_str) if mise_str else 0
        except ValueError:
            mise = 0
    if not mise or not choix:
        history = _roulette_history_line()
        await ctx.reply(
            f"❌ Usage : `!roulette <mise> <choix>` ou `!roulette all <choix>`\n\n"
            f"**Choix possibles :**\n"
            f"• Un numéro (0-36) → paye **x35**\n"
            f"• `rouge` ou `noir` → paye **x2**\n"
            f"• `pair` ou `impair` → paye **x2**\n"
            f"• `1-18` ou `19-36` → paye **x2**\n"
            f"• `douzaine1`, `douzaine2`, `douzaine3` → paye **x3**\n\n"
            f"**Multi-mise :** `!roulette 50 rouge, pair, 17`\n"
            f"Mise : {ROULETTE_MIN_BET}-{ROULETTE_MAX_BET} {FLAMTON} (ou `all`)\n\n"
            + (history if history else "")
        )
        return
    if not is_allin and (mise < ROULETTE_MIN_BET or mise > ROULETTE_MAX_BET):
        await ctx.reply(f"❌ Mise entre **{ROULETTE_MIN_BET}** et **{ROULETTE_MAX_BET}** {FLAMTON} (ou `all`)")
        return
    if mise < ROULETTE_MIN_BET:
        await ctx.reply(f"❌ Solde insuffisant pour miser (min {ROULETTE_MIN_BET} {FLAMTON})")
        return

    bet_parts = [b.strip() for b in choix.split(",") if b.strip()]
    if not bet_parts:
        await ctx.reply("❌ Choix invalide. Tape `!roulette` pour voir les options.")
        return

    total_mise = mise * len(bet_parts)
    balance = get_balance(ctx.author.id)
    if balance < total_mise:
        await ctx.reply(f"❌ Solde insuffisant. {len(bet_parts)} mise(s) × {mise} = **{total_mise}** {FLAMTON}, tu as **{balance}** {FLAMTON}")
        return

    result_num = random.choice(ROULETTE_NUMBERS)
    bets_resolved = []
    for part in bet_parts:
        desc, payout, mult_txt = _parse_roulette_bet(part, mise, result_num)
        if desc is None:
            await ctx.reply(f"❌ Choix invalide : `{part}`. Tape `!roulette` pour voir les options.")
            return
        bets_resolved.append((desc, payout, mult_txt))

    add_coins(ctx.author.id, -total_mise)
    color_emoji, color_name = _roulette_color(result_num)

    msg = await ctx.reply(f"🎡 **La roulette tourne...**\n\n{_roulette_table()}")

    fake_nums = random.sample([n for n in ROULETTE_NUMBERS if n != result_num], 5)
    delays = [0.5, 0.5, 0.6, 0.7, 0.9]
    for i, fake in enumerate(fake_nums):
        await asyncio.sleep(delays[i])
        await msg.edit(content=f"🎡 La bille rebondit...\n\n{_roulette_table(fake)}")

    await asyncio.sleep(1.0)
    await msg.edit(content=f"🎡 **La bille s'arrête !**\n\n{_roulette_table(result_num)}")
    await asyncio.sleep(1.0)

    roulette_history.append(result_num)
    if len(roulette_history) > 20:
        roulette_history.pop(0)

    total_payout = sum(p for _, p, _ in bets_resolved)
    total_gain = total_payout - total_mise

    if total_payout > 0:
        add_coins(ctx.author.id, total_payout)

    bet_lines = []
    for desc, payout, mult_txt in bets_resolved:
        if payout > 0:
            bet_lines.append(f"✅ {desc} ({mult_txt}) → **+{payout - mise}** {FLAMTON}")
        else:
            bet_lines.append(f"❌ {desc} ({mult_txt}) → **-{mise}** {FLAMTON}")

    if total_gain > 0:
        embed = discord.Embed(title="🎡 Roulette — Gagné !", color=discord.Color.green())
    elif total_gain == 0:
        embed = discord.Embed(title="🎡 Roulette — Neutre", color=discord.Color.gold())
    else:
        embed = discord.Embed(title="🎡 Roulette — Perdu", color=discord.Color.red())

    result_props = []
    if result_num != 0:
        result_props.append(color_name)
        result_props.append("Pair" if result_num % 2 == 0 else "Impair")
        if result_num <= 18:
            result_props.append("1-18")
        else:
            result_props.append("19-36")
        if result_num <= 12:
            result_props.append("Douz.1")
        elif result_num <= 24:
            result_props.append("Douz.2")
        else:
            result_props.append("Douz.3")

    props_txt = " • ".join(result_props) if result_props else "Zéro"

    embed.description = (
        f"{color_emoji} **{result_num}** — {props_txt}\n\n"
        + "\n".join(bet_lines)
        + f"\n\n{'🏆' if total_gain > 0 else '💸'} **Bilan : {'+' if total_gain >= 0 else ''}{total_gain}** {FLAMTON}"
    )

    new_balance = get_balance(ctx.author.id)
    embed.description += f"\n💰 Solde : **{new_balance}** {FLAMTON}"

    history_txt = _roulette_history_line()
    if history_txt:
        embed.description += f"\n\n{history_txt}"

    await msg.edit(content=None, embed=embed)


# --- Shop commands ---
@bot.command(name="shop")
async def shop(ctx: commands.Context):
    """!shop — Affiche la boutique."""
    if SHOP_CHANNEL_ID and ctx.channel.id != SHOP_CHANNEL_ID:
        await ctx.reply(f"❌ Utilise <#{SHOP_CHANNEL_ID}> pour la boutique.", delete_after=5)
        return

    discount = get_user_discount(ctx.author.id)
    disc_pct = f" (tu as **-{int(discount*100)}%** sur le Tier 3)" if discount > 0 else ""

    embed = discord.Embed(title="🛒 Boutique Pyrosonge", color=discord.Color.purple(),
                          description=f"Solde : **{get_balance(ctx.author.id)}** {FLAMTON}{disc_pct}")

    embed.add_field(name="🎲 Tier 1 — Fun Discord", value=(
        f"`!buy 8ball \"question\"` — 50 {FLAMTON}\n"
        f"`!buy devinette` — 75 {FLAMTON}\n"
        f"`!buy rename @joueur \"surnom\"` — 150 {FLAMTON}\n"
        f"`!buy avatar` — 75 {FLAMTON}\n"
        f"`!buy immunity` — 250 {FLAMTON}"
    ), inline=False)

    roles_lines = []
    for key, info in SHOP_ROLES.items():
        roles_lines.append(f"`!buy role {key}` — {info['price']} {FLAMTON} (1 mois, -{int(info['discount']*100)}% Tier 3)")
    roles_lines.append(f"`!buy banner \"texte\"` — 500 {FLAMTON} (7 jours)")
    embed.add_field(name="👑 Tier 2 — Rôles & Cosmétiques", value="\n".join(roles_lines), inline=False)

    t3_lines = []
    for item, base in [("nidas", 5000), ("kamas1m", 6000), ("kamas5m", 25000)]:
        if discount > 0:
            final = int(base * (1 - discount))
            t3_lines.append(f"`!buy {item}` — ~~{base}~~ **{final}** {FLAMTON}")
        else:
            t3_lines.append(f"`!buy {item}` — {base} {FLAMTON}")
    embed.add_field(name="⚔️ Tier 3 — In-Game Dofus", value="\n".join(t3_lines), inline=False)

    embed.add_field(name="🤝 Social", value=(
        f"`!don @joueur <montant>` — Don direct, max {DON_MAX_DAILY}/jour"
    ), inline=False)

    await ctx.reply(embed=embed)


@bot.command(name="buy")
@commands.cooldown(1, 3, commands.BucketType.user)
async def buy(ctx: commands.Context, *, args: str = ""):
    """!buy <item> [params] — Acheter un article."""
    if SHOP_CHANNEL_ID and ctx.channel.id != SHOP_CHANNEL_ID:
        await ctx.reply(f"❌ Utilise <#{SHOP_CHANNEL_ID}> pour la boutique.", delete_after=5)
        return

    if not args:
        await ctx.reply("❌ Usage : `!buy <item>`. Tape `!shop` pour voir le catalogue.")
        return

    parts = args.split(None, 1)
    item = parts[0].lower()
    extra = parts[1] if len(parts) > 1 else ""

    # --- ROLE ---
    if item == "role":
        role_key = extra.lower().strip()
        if role_key not in SHOP_ROLES:
            await ctx.reply(f"❌ Rôles disponibles : {', '.join(SHOP_ROLES.keys())}")
            return
        info = SHOP_ROLES[role_key]
        price = info["price"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Solde insuffisant. Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return

        role_display = info.get("role_name", role_key.capitalize())
        role = discord.utils.get(ctx.guild.roles, name=role_display)
        if not role:
            await ctx.reply(f"❌ Le rôle **{role_display}** n'existe pas sur ce serveur. Un admin doit le créer.")
            return

        add_coins(ctx.author.id, -price)
        expires = (datetime.now(TIMEZONE) + timedelta(days=info["days"])).isoformat()
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("INSERT INTO active_roles (discord_id, role_key, expires_at) VALUES (?, ?, ?) ON CONFLICT(discord_id, role_key) DO UPDATE SET expires_at = ?",
                  (ctx.author.id, role_key, expires, expires))
        conn.commit()
        conn.close()

        try:
            await ctx.author.add_roles(role)
        except Exception as e:
            await ctx.reply(f"⚠️ Achat enregistré mais impossible d'ajouter le rôle Discord : {e}")
            return

        await ctx.reply(f"✅ Rôle **{role_display}** activé pour {info['days']} jours ! (-{int(info['discount']*100)}% sur le Tier 3)\n💰 -{price} {FLAMTON} | Solde : **{get_balance(ctx.author.id)}** {FLAMTON}")
        return

    # --- 8BALL ---
    if item == "8ball":
        question = extra.strip().strip('"')
        if not question:
            await ctx.reply("❌ Usage : `!buy 8ball \"ta question\"`")
            return
        price = SHOP_ITEMS["8ball"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return
        add_coins(ctx.author.id, -price)
        responses = [
            "🔮 C'est certain.", "🔮 Sans aucun doute.", "🔮 Oui, absolument.",
            "🔮 Les astres disent oui.", "🔮 Probablement.", "🔮 Les signes sont bons.",
            "🔮 Demande plus tard...", "🔮 Je ne peux pas répondre maintenant.",
            "🔮 N'y compte pas.", "🔮 Les chances sont faibles.", "🔮 Non.", "🔮 Très douteux.",
            "🔮 Ça sent le cramé.", "🔮 Dofus dit non.", "🔮 Les Songes sont flous...",
            "🔮 Même un Tofu saurait la réponse... et c'est oui.",
            "🔮 Tu veux une réponse ou un câlin ? Dans le doute : oui.",
            "🔮 J'ai consulté un Abraknyde — il a dit non.",
            "🔮 T'es sérieux ? Évidemment que oui.",
            "🔮 Les dieux de Pandala ont voté : non.",
            "🔮 Aussi probable qu'un drop de Dofus au premier run.",
            "🔮 Sacrier à 200% — OUI.",
            "🔮 C'est un non, mais un non avec style.",
            "🔮 Mes cartes disent oui, mon instinct dit fuis.",
            "🔮 Réponse sponsorisée par la Mafia Nidas : absolument.",
            "🔮 Si t'y crois assez fort... non, c'est toujours non.",
            "🔮 Faut être fou pour poser cette question. Et oui.",
            "🔮 Les Flamtons sont formels : OUIIII.",
            "🔮 Mon Eniripsa intérieur dit : prends soin de toi et non.",
            "🔮 100%. Pas 99, pas 101. Pile 100%.",
        ]
        embed = discord.Embed(title="🔮 Boule Magique", color=discord.Color.dark_purple())
        embed.add_field(name="Question", value=question, inline=False)
        embed.add_field(name="Réponse", value=random.choice(responses), inline=False)
        embed.description = f"-{price} {FLAMTON} | Solde : {get_balance(ctx.author.id)} {FLAMTON}"
        await ctx.reply(embed=embed)
        return

    # --- DEVINETTE ---
    if item == "devinette":
        price = SHOP_ITEMS["devinette"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return
        add_coins(ctx.author.id, -price)
        try:
            result = await asyncio.to_thread(
                generate_text_gemini,
                "Génère une devinette courte sur l'univers Dofus (monstres, donjons, classes, sorts, zones, PNJ). "
                "La réponse doit être UN SEUL MOT ou un nom propre simple (ex: Iop, Abraknyde, Bonta, Nidas, Tofu, Pandala). "
                "Pas de phrase longue en réponse. "
                "Format STRICT :\nLigne 1 : la devinette\nLigne 2 : Réponse: <un mot>\n"
                "La devinette doit être fun, claire, et la réponse évidente pour un joueur Dofus. En français."
            )
            lines = result.strip().split("\n")
            riddle = lines[0].strip()
            answer = ""
            for l in lines[1:]:
                if l.lower().startswith("réponse") or l.lower().startswith("reponse"):
                    answer = l.split(":", 1)[-1].strip()
                    break
        except Exception:
            riddle = "Quel monstre de Dofus ressemble à un arbre et fait pleurer les énis ? (Abraknyde)"
            answer = "Abraknyde"

        embed = discord.Embed(title="❓ Devinette Dofus", description=riddle, color=discord.Color.orange())
        embed.description += f"\n\nPremier à répondre gagne 50 {FLAMTON} ! (-{price} {FLAMTON} pour {ctx.author.display_name})"
        quiz_msg = await ctx.reply(embed=embed)

        def check_answer(m):
            return m.channel.id == ctx.channel.id and not m.author.bot and answer.lower() in m.content.lower()

        if answer:
            try:
                winner_msg = await bot.wait_for("message", timeout=60.0, check=check_answer)
                add_coins(winner_msg.author.id, 50)
                await ctx.channel.send(f"✅ Bravo {winner_msg.author.mention} ! La réponse était **{answer}** — +50 {FLAMTON} !")
            except Exception:
                await ctx.channel.send(f"⏰ Temps écoulé ! La réponse était : **{answer}**")
        return

    # --- RENAME ---
    if item == "rename":
        price = SHOP_ITEMS["rename"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return

        if not ctx.message.mentions:
            await ctx.reply("❌ Usage : `!buy rename @joueur \"surnom\"`")
            return
        target = ctx.message.mentions[0]
        # Extraire le surnom (après la mention)
        surnom_match = re.search(r'[""«]([^""»]+)[""»]', extra)
        if not surnom_match:
            surnom_parts = extra.split(None, 1)
            surnom = surnom_parts[1].strip() if len(surnom_parts) > 1 else ""
            surnom = re.sub(r'<@!?\d+>', '', surnom).strip().strip('"""«»')
        else:
            surnom = surnom_match.group(1)

        if not surnom or len(surnom) > 32:
            await ctx.reply("❌ Surnom requis (max 32 caractères).")
            return

        if has_active_item(target.id, "immunity"):
            await ctx.reply(f"🛡️ {target.display_name} a une **immunité** active ! Impossible de le renommer.")
            return

        # Anti-vulgarité automatique
        try:
            check = await asyncio.to_thread(
                generate_text_gemini,
                f"Le surnom suivant est-il vulgaire, offensant, discriminatoire ou inapproprié ? "
                f"Surnom : \"{surnom}\". Réponds uniquement par OUI ou NON."
            )
            if "oui" in check.lower():
                await ctx.reply("❌ Ce surnom a été refusé par la modération automatique.")
                return
        except Exception:
            pass

        add_coins(ctx.author.id, -price)
        old_nick = target.display_name
        renamed = False
        try:
            await target.edit(nick=surnom)
            renamed = True
            add_active_item(target.id, "rename", old_nick, 24)
            await ctx.reply(f"✏️ **{old_nick}** a été renommé en **{surnom}** pour 24h !\n💰 -{price} {FLAMTON} | Solde : {get_balance(ctx.author.id)} {FLAMTON}")
        except Exception:
            fun_ch = ctx.guild.get_channel(FUN_CHANNEL_ID) if FUN_CHANNEL_ID else ctx.channel
            embed = discord.Embed(
                title="✏️ Rename virtuel",
                description=f"**{old_nick}** est désormais connu sous le nom de **{surnom}** pendant 1h !",
                color=discord.Color.orange()
            )
            embed.set_footer(text=f"Rename acheté par {ctx.author.display_name}")
            await (fun_ch or ctx.channel).send(f"@everyone", embed=embed)
            await ctx.reply(f"✏️ Rename virtuel posté !\n💰 -{price} {FLAMTON} | Solde : {get_balance(ctx.author.id)} {FLAMTON}")
        # Le pseudo d'origine est rétabli par la boucle check_expired_items (survit aux redémarrages)
        return

    # --- AVATAR (Joueur du jour) ---
    if item == "avatar":
        price = SHOP_ITEMS["avatar"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return
        add_coins(ctx.author.id, -price)
        embed = discord.Embed(
            title="⭐ Joueur du Jour",
            description=f"Aujourd'hui on met à l'honneur **{ctx.author.display_name}** !",
            color=discord.Color.gold()
        )
        embed.set_thumbnail(url=ctx.author.display_avatar.url)
        embed.set_footer(text="Épinglé pour 24h")
        pin_msg = await ctx.reply(embed=embed)
        try:
            await pin_msg.pin()
            # Désépinglage géré par check_expired_items (survit aux redémarrages)
            add_active_item(ctx.author.id, "avatar_pin", f"{pin_msg.channel.id}:{pin_msg.id}", 24)
        except Exception:
            pass
        return

    # --- IMMUNITY ---
    if item == "immunity":
        price = SHOP_ITEMS["immunity"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return
        if has_active_item(ctx.author.id, "immunity"):
            await ctx.reply("❌ Tu as déjà une immunité active !")
            return
        add_coins(ctx.author.id, -price)
        add_active_item(ctx.author.id, "immunity", None, 24)
        await ctx.reply(f"🛡️ **Immunité activée** pour 24h ! Personne ne peut te renommer.\n💰 -{price} {FLAMTON} | Solde : {get_balance(ctx.author.id)} {FLAMTON}")
        return

    # --- BANNER ---
    if item == "banner":
        texte = extra.strip().strip('"')
        if not texte:
            await ctx.reply("❌ Usage : `!buy banner \"ton texte\"`")
            return
        price = SHOP_ITEMS["banner"]
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return
        add_coins(ctx.author.id, -price)
        embed = discord.Embed(
            title="📢 Annonce de " + ctx.author.display_name,
            description=texte,
            color=discord.Color.blue()
        )
        embed.description += f"\n\n📌 Bannière (7 jours) | -{price} {FLAMTON}"
        banner_msg = await ctx.reply(embed=embed)
        try:
            await banner_msg.pin()
            # Désépinglage géré par check_expired_items (survit aux redémarrages)
            add_active_item(ctx.author.id, "banner_pin", f"{banner_msg.channel.id}:{banner_msg.id}", 7 * 24)
        except Exception:
            pass
        return

    # --- NIDAS ---
    if item == "nidas":
        base_price = SHOP_ITEMS["nidas"]
        price, discount = apply_discount(base_price, ctx.author.id)
        bal = get_balance(ctx.author.id)
        if bal < price:
            disc_txt = f" (réduc -{int(discount*100)}%)" if discount > 0 else ""
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}{disc_txt}, tu as **{bal}** {FLAMTON}")
            return
        add_coins(ctx.author.id, -price)

        # Créer un ticket (salon privé)
        overwrites = {
            ctx.guild.default_role: discord.PermissionOverwrite(read_messages=False),
            ctx.author: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            ctx.guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        }
        for role in ctx.guild.roles:
            if role.name == ADMIN_ROLE or role.name == "Mafia Nidas":
                overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

        category = ctx.guild.get_channel(ENTRAIDE_CATEGORY_ID) if ENTRAIDE_CATEGORY_ID else None

        try:
            ticket = await ctx.guild.create_text_channel(
                f"pl-nidas-{ctx.author.display_name}".lower().replace(" ", "-"),
                category=category,
                overwrites=overwrites,
                reason="Achat PL Nidas boutique"
            )
            embed = discord.Embed(title="⚔️ Demande de PL Nidas", color=discord.Color.red())
            embed.description = (
                f"**Joueur :** {ctx.author.mention}\n"
                f"**Pack :** PL complet (10 combats)\n"
                f"**Prix payé :** {price} {FLAMTON}"
                + (f" (réduc -{int(discount*100)}%)" if discount > 0 else "") +
                f"\n\n📋 Merci de préciser tes disponibilités ici.\nUn porteur te contactera."
            )
            await ticket.send(embed=embed)

            # Notifier les admins
            if ADMIN_NOTIFY_CHANNEL_ID:
                notif = bot.get_channel(ADMIN_NOTIFY_CHANNEL_ID)
                if notif:
                    await notif.send(f"🎫 **Nouveau ticket PL Nidas** de {ctx.author.mention} — {ticket.mention}")

            await ctx.reply(f"✅ Ticket créé : {ticket.mention}\n💰 -{price} {FLAMTON} | Solde : {get_balance(ctx.author.id)} {FLAMTON}")
        except Exception as e:
            add_coins(ctx.author.id, price)
            await ctx.reply(f"❌ Erreur création ticket : {e}")
        return

    # --- KAMAS ---
    if item in ("kamas1m", "kamas5m"):
        label = "1M kamas" if item == "kamas1m" else "5M kamas"
        base_price = SHOP_ITEMS[item]
        price, discount = apply_discount(base_price, ctx.author.id)
        bal = get_balance(ctx.author.id)
        if bal < price:
            await ctx.reply(f"❌ Il te faut **{price}** {FLAMTON}, tu as **{bal}** {FLAMTON}")
            return
        add_coins(ctx.author.id, -price)

        embed = discord.Embed(title=f"💰 Achat {label}", color=discord.Color.gold())
        embed.description = (
            f"**Joueur :** {ctx.author.mention}\n"
            f"**Récompense :** {label}\n"
            f"**Prix payé :** {price} {FLAMTON}"
            + (f" (réduc -{int(discount*100)}%)" if discount > 0 else "")
        )

        if ADMIN_NOTIFY_CHANNEL_ID:
            notif = bot.get_channel(ADMIN_NOTIFY_CHANNEL_ID)
            if notif:
                await notif.send(embed=embed)
                await notif.send(f"⚠️ {label} à donner à {ctx.author.mention} en jeu !")

        await ctx.reply(f"✅ Achat de **{label}** enregistré ! Un admin te contactera pour le transfert in-game.\n💰 -{price} {FLAMTON} | Solde : {get_balance(ctx.author.id)} {FLAMTON}")
        return

    await ctx.reply(f"❌ Article inconnu : `{item}`. Tape `!shop` pour voir le catalogue.")


# --- Don & Entraide ---
@bot.command(name="don")
@commands.cooldown(1, 3, commands.BucketType.user)
async def don(ctx: commands.Context, target: discord.Member = None, montant: int = 0):
    """!don @joueur <montant> — Donner des Flamtons."""
    if SHOP_CHANNEL_ID and ctx.channel.id != SHOP_CHANNEL_ID:
        await ctx.reply(f"❌ Utilise <#{SHOP_CHANNEL_ID}> pour les dons.", delete_after=5)
        return
    if not target or not montant:
        await ctx.reply(f"❌ Usage : `!don @joueur <montant>` (min {DON_MIN}, max {DON_MAX_DAILY}/jour)")
        return
    if target.id == ctx.author.id:
        await ctx.reply("❌ Tu ne peux pas te donner des Flamtons à toi-même.")
        return
    if target.bot:
        await ctx.reply("❌ Tu ne peux pas donner à un bot.")
        return
    if montant < DON_MIN:
        await ctx.reply(f"❌ Don minimum : **{DON_MIN}** {FLAMTON}")
        return
    daily = get_daily_donated(ctx.author.id)
    if daily + montant > DON_MAX_DAILY:
        reste = DON_MAX_DAILY - daily
        await ctx.reply(f"❌ Limite de don journalière : **{DON_MAX_DAILY}** {FLAMTON}. Il te reste **{reste}** {FLAMTON} de don aujourd'hui.")
        return
    bal = get_balance(ctx.author.id)
    if bal < montant:
        await ctx.reply(f"❌ Solde insuffisant. Tu as **{bal}** {FLAMTON}")
        return

    add_coins(ctx.author.id, -montant)
    add_coins(target.id, montant)
    add_daily_donated(ctx.author.id, montant)

    embed = discord.Embed(title="🎁 Don", color=discord.Color.green())
    embed.description = (
        f"{ctx.author.mention} → {target.mention}\n"
        f"**{montant}** {FLAMTON}"
    )
    await ctx.reply(embed=embed)


@bot.command(name="entraide")
async def entraide(ctx: commands.Context, *, description: str = ""):
    """!entraide <description> — Crée un ticket d'entraide privé."""
    if ENTRAIDE_CHANNEL_ID and ctx.channel.id != ENTRAIDE_CHANNEL_ID:
        await ctx.reply(f"❌ Utilise <#{ENTRAIDE_CHANNEL_ID}> pour l'entraide.", delete_after=5)
        return
    if not description:
        await ctx.reply("❌ Usage : `!entraide <ta demande>`\nEx: `!entraide Besoin d'aide pour le donjon Nidas, je suis lvl 180 enu`")
        return

    # Anti-flood : 1 seul ticket d'entraide ouvert par personne
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key LIKE 'entraide_ticket_%'")
    open_tickets = c.fetchall()
    conn.close()
    for (value,) in open_tickets:
        try:
            tid, cid = value.split("|")
            if int(cid) == ctx.author.id and ctx.guild.get_channel(int(tid)):
                await ctx.reply("❌ Tu as déjà un ticket d'entraide ouvert. Ferme-le avec `!fermer` avant d'en créer un nouveau.", delete_after=8)
                return
        except (ValueError, AttributeError):
            continue

    # Permissions : créateur + admins + bot seulement (pas la guilde entière)
    overwrites = {
        ctx.guild.default_role: discord.PermissionOverwrite(read_messages=False),
        ctx.author: discord.PermissionOverwrite(read_messages=True, send_messages=True),
        ctx.guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True),
    }
    for role in ctx.guild.roles:
        if role.name == ADMIN_ROLE:
            overwrites[role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

    # Créer dans la catégorie dédiée si configurée
    category = ctx.guild.get_channel(ENTRAIDE_CATEGORY_ID) if ENTRAIDE_CATEGORY_ID else None

    try:
        ticket = await ctx.guild.create_text_channel(
            f"entraide-{ctx.author.display_name}".lower().replace(" ", "-")[:50],
            category=category,
            overwrites=overwrites,
            reason="Demande d'entraide"
        )

        # Message dans le ticket
        ticket_embed = discord.Embed(title="🤝 Demande d'entraide", color=discord.Color.teal())
        ticket_embed.description = (
            f"**Joueur :** {ctx.author.mention}\n"
            f"**Demande :** {description}\n\n"
            f"⏳ En attente d'un helper... Quelqu'un doit réagir ✅ sur l'annonce dans <#{ENTRAIDE_CHANNEL_ID}> pour te rejoindre.\n"
            f"Le créateur, le helper ou un admin peut fermer avec `!fermer`.\n\n"
            f"⚠️ **L'entraide existe pour jouer ensemble, pas pour profiter des autres.** "
            f"Tout abus sera sanctionné par les admins.\n\n"
            f"🚫 **Toute tentative de génération abusive de {FLAMTON} est interdite** : "
            f"AFK farming, exploitation du système vocal, faux tickets, multicompte, "
            f"ou tout autre moyen détourné. Les admins surveillent et sanctionnent."
        )
        await ticket.send(embed=ticket_embed)

        # Annonce dans #entraide pour que quelqu'un prenne en charge
        annonce_embed = discord.Embed(title="🆘 Nouvelle demande d'entraide", color=discord.Color.teal())
        annonce_embed.description = (
            f"**Joueur :** {ctx.author.mention}\n"
            f"**Demande :** {description}\n\n"
            f"👉 **Réagis avec ✅ pour prendre en charge cette demande.**"
        )
        annonce_embed.set_footer(text=f"Ticket : {ticket.name}")
        annonce_msg = await ctx.reply(embed=annonce_embed)
        await annonce_msg.add_reaction("✅")

        # Stocker le lien annonce → ticket dans bot_meta
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("INSERT INTO bot_meta (key, value) VALUES (?, ?)",
                  (f"entraide_ticket_{annonce_msg.id}", f"{ticket.id}|{ctx.author.id}"))
        conn.commit()
        conn.close()

    except Exception as e:
        await ctx.reply(f"❌ Erreur création ticket : {e}")


@bot.command(name="prendre")
async def prendre(ctx: commands.Context):
    """!prendre — Réponds à une annonce d'entraide pour prendre en charge la demande."""
    if ENTRAIDE_CHANNEL_ID and ctx.channel.id != ENTRAIDE_CHANNEL_ID:
        return

    ref = ctx.message.reference
    if not ref or not ref.message_id:
        await ctx.reply("❌ Réponds au message d'annonce d'entraide avec `!prendre`.", delete_after=5)
        return

    # Récupérer le ticket lié
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key = ?", (f"entraide_ticket_{ref.message_id}",))
    row = c.fetchone()
    conn.close()

    if not row:
        await ctx.reply("❌ Ce message n'est pas une annonce d'entraide.", delete_after=5)
        return

    parts = row[0].split("|")
    ticket_id = int(parts[0])
    creator_id = int(parts[1])

    if ctx.author.id == creator_id:
        await ctx.reply("❌ Tu ne peux pas prendre en charge ta propre demande.", delete_after=5)
        return

    ticket = ctx.guild.get_channel(ticket_id)
    if not ticket:
        await ctx.reply("❌ Le ticket a été supprimé.", delete_after=5)
        return

    # Vérifier si déjà pris en charge
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key = ?", (f"entraide_helper_{ticket_id}",))
    existing = c.fetchone()
    conn.close()
    if existing:
        await ctx.reply("❌ Cette demande est déjà prise en charge.", delete_after=5)
        return

    # Confirmation (2 min)
    creator = ctx.guild.get_member(creator_id)
    creator_name = creator.display_name if creator else "le joueur"
    confirm_msg = await ctx.reply(
        f"✋ {ctx.author.mention}, tu confirmes prendre en charge la demande de **{creator_name}** ?\n"
        f"Réagis ✅ pour confirmer (2 min)."
    )
    await confirm_msg.add_reaction("✅")

    def check(reaction, user):
        return user.id == ctx.author.id and str(reaction.emoji) == "✅" and reaction.message.id == confirm_msg.id

    try:
        await bot.wait_for("reaction_add", timeout=120.0, check=check)
    except Exception:
        await confirm_msg.edit(content=f"⏰ {ctx.author.display_name} n'a pas confirmé à temps.")
        return

    # Ajouter le helper au ticket
    try:
        await ticket.set_permissions(ctx.author, read_messages=True, send_messages=True)
    except Exception as e:
        await confirm_msg.edit(content=f"❌ Erreur d'ajout au ticket : {e}")
        return

    # Enregistrer le helper
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO bot_meta (key, value) VALUES (?, ?)",
              (f"entraide_helper_{ticket_id}", str(ctx.author.id)))
    conn.commit()
    conn.close()

    # Message dans le ticket
    await ticket.send(
        f"✅ **{ctx.author.mention} prend en charge cette demande !**\n"
        f"Vous pouvez discuter ici. Tapez `!fermer` quand c'est terminé."
    )

    # Mettre à jour l'annonce
    try:
        annonce_msg = await ctx.channel.fetch_message(ref.message_id)
        updated_embed = annonce_msg.embeds[0].copy()
        updated_embed.description = (
            f"**Joueur :** <@{creator_id}>\n"
            f"**Demande :** {updated_embed.description.split('Demande :** ')[1].split(chr(10))[0]}\n\n"
            f"✅ **Pris en charge par {ctx.author.mention}**"
        )
        updated_embed.color = discord.Color.green()
        await annonce_msg.edit(embed=updated_embed)
    except Exception:
        pass

    await confirm_msg.edit(content=f"✅ Tu as rejoint le ticket {ticket.mention} !")


@bot.event
async def on_raw_reaction_add(payload):
    if payload.user_id == bot.user.id:
        return
    if str(payload.emoji) != "✅":
        return
    if ENTRAIDE_CHANNEL_ID and payload.channel_id != ENTRAIDE_CHANNEL_ID:
        return

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key = ?", (f"entraide_ticket_{payload.message_id}",))
    row = c.fetchone()
    conn.close()
    if not row:
        return

    parts = row[0].split("|")
    ticket_id = int(parts[0])
    creator_id = int(parts[1])

    if payload.user_id == creator_id:
        return

    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    member = guild.get_member(payload.user_id)
    if not member or member.bot:
        return

    ticket = guild.get_channel(ticket_id)
    if not ticket:
        return

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key = ?", (f"entraide_helper_{ticket_id}",))
    existing = c.fetchone()
    if existing:
        conn.close()
        return

    try:
        await ticket.set_permissions(member, read_messages=True, send_messages=True)
    except Exception:
        conn.close()
        return

    c.execute("INSERT OR REPLACE INTO bot_meta (key, value) VALUES (?, ?)",
              (f"entraide_helper_{ticket_id}", str(member.id)))
    conn.commit()
    conn.close()

    await ticket.send(
        f"✅ **{member.mention} prend en charge cette demande !**\n"
        f"Vous pouvez discuter ici. Tapez `!fermer` quand c'est terminé."
    )

    channel = guild.get_channel(payload.channel_id)
    if channel:
        try:
            annonce_msg = await channel.fetch_message(payload.message_id)
            if annonce_msg.embeds:
                updated_embed = annonce_msg.embeds[0].copy()
                desc = updated_embed.description or ""
                demande_part = desc.split("**Demande :** ")[1].split("\n")[0] if "**Demande :** " in desc else "..."
                updated_embed.description = (
                    f"**Joueur :** <@{creator_id}>\n"
                    f"**Demande :** {demande_part}\n\n"
                    f"✅ **Pris en charge par {member.mention}**"
                )
                updated_embed.color = discord.Color.green()
                await annonce_msg.edit(embed=updated_embed)
        except Exception:
            pass


@bot.command(name="fermer")
async def fermer(ctx: commands.Context):
    """!fermer — Ferme un ticket (entraide/nidas). Créateur, helper ou admin."""
    if not ctx.channel.name.startswith(("entraide-", "pl-nidas-")):
        await ctx.reply("❌ Cette commande ne fonctionne que dans un ticket.")
        return

    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator

    # Trouver le créateur (premier mentionné dans le premier embed)
    creator_id = None
    async for msg in ctx.channel.history(limit=1, oldest_first=True):
        if msg.embeds:
            desc = msg.embeds[0].description or ""
            mention_match = re.search(r'<@!?(\d+)>', desc)
            if mention_match:
                creator_id = int(mention_match.group(1))

    # Trouver le helper
    helper_id = None
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT value FROM bot_meta WHERE key = ?", (f"entraide_helper_{ctx.channel.id}",))
    row = c.fetchone()
    conn.close()
    if row:
        helper_id = int(row[0])

    is_creator = ctx.author.id == creator_id
    is_helper = ctx.author.id == helper_id

    if not is_admin and not is_creator and not is_helper:
        await ctx.reply(f"❌ Seul le créateur, le helper ou un admin ({ADMIN_ROLE}) peut fermer ce ticket.")
        return

    # Confirmation de fermeture
    confirm_msg = await ctx.reply(
        f"🔒 {ctx.author.mention}, tu confirmes la fermeture de ce ticket ?\n"
        f"Réagis ✅ pour confirmer (2 min)."
    )
    await confirm_msg.add_reaction("✅")

    def check(reaction, user):
        return user.id == ctx.author.id and str(reaction.emoji) == "✅" and reaction.message.id == confirm_msg.id

    try:
        await bot.wait_for("reaction_add", timeout=120.0, check=check)
    except Exception:
        await confirm_msg.edit(content="⏰ Fermeture annulée (pas de confirmation).")
        return

    await ctx.reply("🔒 **Ticket fermé.** Suppression dans 10 secondes...")

    # Nettoyage bot_meta
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("DELETE FROM bot_meta WHERE key LIKE ?", (f"entraide_%_{ctx.channel.id}",))
    c.execute("DELETE FROM bot_meta WHERE key LIKE ? AND value LIKE ?",
              (f"entraide_ticket_%", f"{ctx.channel.id}|%"))
    conn.commit()
    conn.close()

    await asyncio.sleep(10)
    try:
        await ctx.channel.delete(reason="Ticket fermé")
    except Exception as e:
        await ctx.reply(f"❌ Erreur suppression : {e}")


@bot.command(name="roast")
async def roast_cmd(ctx: commands.Context, target: discord.Member = None):
    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        return
    if not target:
        role = ctx.guild.get_role(GUILD_MEMBER_ROLE_ID) if GUILD_MEMBER_ROLE_ID else None
        members = [m for m in (role.members if role else ctx.guild.members) if not m.bot]
        if not members:
            await ctx.reply("❌ Aucun membre trouvé.")
            return
        target = random.choice(members)
    try:
        text = await asyncio.to_thread(
            generate_text_gemini,
            f"Tu es un bot Discord avec un humour trash, sarcastique et sans filtre. Génère une vanne bien piquante "
            f"sur \"{target.display_name}\". Sois cinglant, moqueur, provocateur — le genre de vanne qu'on balance "
            f"entre potes sans pitié. Tu peux taper sur : son pseudo, son physique imaginaire, sa vie sentimentale, "
            f"ses habitudes douteuses, sa personnalité, son hygiène, ses choix de vie, l'absurde, la culture internet, "
            f"les clichés sociaux, tout ce qui fait rire dans un groupe de potes. "
            f"INTERDIT : la famille (parents, frères/sœurs, enfants), le racisme, l'homophobie, le handicap, la religion. "
            f"Maximum 2-3 phrases. En français. Sois créatif, varié et sans pitié."
        )
        embed = discord.Embed(title=f"🔥 Roast — {target.display_name}", description=text, color=discord.Color.orange())
        await ctx.reply(target.mention, embed=embed)
    except Exception as e:
        await ctx.reply(f"❌ Erreur : {e}")


# --- Roast & Compliment automatiques (1x/jour chacun) ---
@tasks.loop(hours=24)
async def daily_roast():
    """Poste un roast automatique sur un membre aléatoire chaque jour."""
    if not FUN_CHANNEL_ID or not GUILD_MEMBER_ROLE_ID:
        return
    for guild in bot.guilds:
        channel = guild.get_channel(FUN_CHANNEL_ID)
        role = guild.get_role(GUILD_MEMBER_ROLE_ID)
        if not channel or not role:
            continue
        members = [m for m in role.members if not m.bot]
        if not members:
            continue
        target = random.choice(members)
        try:
            text = await asyncio.to_thread(
                generate_text_gemini,
                f"Tu es un bot Discord avec un humour trash, sarcastique et sans filtre. Génère une vanne bien piquante "
                f"sur \"{target.display_name}\". Sois cinglant, moqueur, provocateur — le genre de vanne qu'on balance "
                f"entre potes sans pitié. Tu peux taper sur : son pseudo, son physique imaginaire, sa vie sentimentale, "
                f"ses habitudes douteuses, sa personnalité, son hygiène, ses choix de vie, l'absurde, la culture internet, "
                f"les clichés sociaux, tout ce qui fait rire dans un groupe de potes. "
                f"INTERDIT : la famille (parents, frères/sœurs, enfants), le racisme, l'homophobie, le handicap, la religion. "
                f"Maximum 2-3 phrases. En français. Sois créatif, varié et sans pitié."
            )
            embed = discord.Embed(title=f"🔥 Roast du jour — {target.display_name}", description=text, color=discord.Color.orange())
            embed.set_footer(text="Roast automatique par Pyrosonge")
            await channel.send(target.mention, embed=embed)
        except Exception as e:
            print(f"[ROAST] Erreur Gemini : {e}")
            await admin_log(f"⚠️ [ROAST] Erreur Gemini : {e}")

@daily_roast.before_loop
async def before_daily_roast():
    await bot.wait_until_ready()
    now = datetime.now(TIMEZONE)
    target_time = now.replace(hour=12, minute=0, second=0, microsecond=0)
    if now >= target_time:
        target_time += timedelta(days=1)
    wait_seconds = (target_time - now).total_seconds()
    print(f"[ROAST] Premier roast dans {wait_seconds/3600:.1f}h (à 12h)")
    await asyncio.sleep(wait_seconds)


@tasks.loop(hours=24)
async def daily_compliment():
    """Poste un compliment automatique sur un membre aléatoire chaque jour."""
    if not FUN_CHANNEL_ID or not GUILD_MEMBER_ROLE_ID:
        return
    for guild in bot.guilds:
        channel = guild.get_channel(FUN_CHANNEL_ID)
        role = guild.get_role(GUILD_MEMBER_ROLE_ID)
        if not channel or not role:
            continue
        members = [m for m in role.members if not m.bot]
        if not members:
            continue
        target = random.choice(members)
        try:
            text = await asyncio.to_thread(
                generate_text_gemini,
                f"Tu es un bot Discord bienveillant et touchant. Génère un compliment sincère et original "
                f"sur \"{target.display_name}\". Tu peux parler de : sa personnalité imaginaire, son charisme, "
                f"son style, sa présence, son humour, sa gentillesse, son énergie, sa créativité, sa valeur humaine, "
                f"ce qui le/la rend unique dans un groupe, des qualités qu'on remarque pas assez chez les gens. "
                f"Pas besoin de parler de jeux vidéo. Sois sincère, chaleureux et créatif. "
                f"Maximum 2-3 phrases. En français."
            )
            embed = discord.Embed(title=f"💖 Compliment du jour — {target.display_name}", description=text, color=discord.Color.magenta())
            embed.set_footer(text="Compliment automatique par Pyrosonge")
            await channel.send(target.mention, embed=embed)
        except Exception as e:
            print(f"[COMPLIMENT] Erreur Gemini : {e}")
            await admin_log(f"⚠️ [COMPLIMENT] Erreur Gemini : {e}")

@daily_compliment.before_loop
async def before_daily_compliment():
    await bot.wait_until_ready()
    now = datetime.now(TIMEZONE)
    target_time = now.replace(hour=18, minute=0, second=0, microsecond=0)
    if now >= target_time:
        target_time += timedelta(days=1)
    wait_seconds = (target_time - now).total_seconds()
    print(f"[COMPLIMENT] Premier compliment dans {wait_seconds/3600:.1f}h (à 18h)")
    await asyncio.sleep(wait_seconds)


@tasks.loop(hours=24)
async def check_event_end_bonus():
    """Vérifie si un event vient de se terminer et distribue le bonus de fin à tous les participants."""
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    yesterday = (datetime.now(TIMEZONE) - timedelta(days=1)).strftime("%Y-%m-%d")

    for event_key, event in EVENTS.items():
        end_date = event.get("end", "2099-01-01")
        if end_date not in (today, yesterday):
            continue

        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        meta_key = f"event_bonus_distributed_{event_key}_{end_date}"
        c.execute("SELECT value FROM bot_meta WHERE key = ?", (meta_key,))
        if c.fetchone():
            conn.close()
            continue

        c.execute("""
            SELECT DISTINCT rp.discord_id
            FROM run_players rp
            JOIN runs r ON rp.run_id = r.id
            WHERE r.event_type = ?
        """, (event_key,))
        participant_ids = [row[0] for row in c.fetchall()]

        if not participant_ids:
            c.execute("INSERT INTO bot_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
                      (meta_key, "done", "done"))
            conn.commit()
            conn.close()
            continue

        for pid in participant_ids:
            add_coins(pid, EVENT_END_BONUS)

        c.execute("INSERT INTO bot_meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
                  (meta_key, "done", "done"))
        conn.commit()
        conn.close()

        if SHOP_CHANNEL_ID:
            guild = bot.guilds[0] if bot.guilds else None
            if guild:
                shop = guild.get_channel(SHOP_CHANNEL_ID)
                if shop:
                    mentions = []
                    for pid in participant_ids:
                        m = guild.get_member(pid)
                        mentions.append(m.mention if m else f"ID:{pid}")
                    embed = discord.Embed(
                        title=f"🏆 Fin d'event — {event['name']}",
                        description=(
                            f"**+{EVENT_END_BONUS} {FLAMTON}** bonus distribués à **{len(participant_ids)}** participant{'s' if len(participant_ids) > 1 else ''} !\n\n"
                            f"👥 {', '.join(mentions)}"
                        ),
                        color=discord.Color.gold()
                    )
                    embed.set_footer(text="Pyrosonge — Bonus de fin d'event automatique")
                    await shop.send(embed=embed)

        print(f"[EVENT-BONUS] {event['name']} — {len(participant_ids)} participant(s) ont reçu +{EVENT_END_BONUS} Flamtons.")


@check_event_end_bonus.before_loop
async def before_check_event_end_bonus():
    await bot.wait_until_ready()
    now = datetime.now(TIMEZONE)
    target_time = now.replace(hour=0, minute=5, second=0, microsecond=0)
    if now >= target_time:
        target_time += timedelta(days=1)
    wait_seconds = (target_time - now).total_seconds()
    print(f"[EVENT-BONUS] Vérification fin d'event dans {wait_seconds/3600:.1f}h (à 00h05)")
    await asyncio.sleep(wait_seconds)


@bot.command(name="streak")
async def streak_cmd(ctx: commands.Context, target: discord.Member = None):
    """!streak [@joueur] — Voir la streak vocale."""
    member = target or ctx.author
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("SELECT current_streak, cycle_start, tiers_claimed FROM vocal_streaks WHERE discord_id = ?", (member.id,))
    row = c.fetchone()
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
    c.execute("SELECT minutes FROM vocal_daily_minutes WHERE discord_id = ? AND date = ?", (member.id, today))
    today_row = c.fetchone()
    conn.close()

    streak = row[0] if row else 0
    tiers_claimed = set(row[2].split(",")) if row and row[2] else set()
    today_minutes = today_row[0] if today_row else 0

    tier_lines = []
    for days, bonus in sorted(STREAK_TIERS.items()):
        if str(days) in tiers_claimed:
            tier_lines.append(f"~~{days}j → +{bonus} {FLAMTON}~~ ✅")
        elif streak >= days:
            tier_lines.append(f"**{days}j → +{bonus} {FLAMTON}** (prochain check à 3h)")
        else:
            tier_lines.append(f"{days}j → +{bonus} {FLAMTON}")

    embed = discord.Embed(
        title=f"🔥 Streak vocale — {member.display_name}",
        description=(
            f"**Streak actuelle** : {streak} jour{'s' if streak > 1 else ''}\n"
            f"**Aujourd'hui** : {int(today_minutes)} min / {STREAK_MIN_MINUTES} min requises\n\n"
            f"**Paliers :**\n" + "\n".join(tier_lines)
        ),
        color=discord.Color.orange()
    )
    embed.set_footer(text=f"Cycle de {STREAK_CYCLE_DAYS} jours — se renouvelle automatiquement")
    await ctx.reply(embed=embed)


@bot.command(name="profil")
async def profil(ctx: commands.Context, target: discord.Member = None):
    """!profil [@joueur] — Profil complet : solde, stats runs, titre, bonus actifs."""
    allowed = set(ALLOWED_CHANNEL_IDS)
    for cid in (CASINO_CHANNEL_ID, SHOP_CHANNEL_ID):
        if cid:
            allowed.add(cid)
    if ctx.channel.id not in allowed:
        return
    target = target or ctx.author

    balance = get_balance(target.id)
    daily = get_daily_earned(target.id)
    now = datetime.now(TIMEZONE).isoformat()

    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    c.execute("""
        SELECT COUNT(*), SUM(CASE WHEN r.resultat='Victoire' THEN 1 ELSE 0 END)
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ?
    """, (target.id,))
    total, victoires = c.fetchone()
    total = total or 0
    victoires = victoires or 0
    c.execute("""
        SELECT r.intensite, r.temps_display, r.temps_seconds, r.event_type
        FROM runs r JOIN run_players rp ON r.id = rp.run_id
        WHERE rp.discord_id = ? AND r.resultat = 'Victoire'
        ORDER BY r.intensite_rank DESC, r.temps_seconds ASC LIMIT 1
    """, (target.id,))
    best = c.fetchone()
    c.execute("SELECT role_key FROM active_roles WHERE discord_id = ? AND expires_at > ?", (target.id, now))
    roles_act = c.fetchall()
    c.execute("SELECT item_type FROM active_items WHERE discord_id = ? AND expires_at > ?", (target.id, now))
    items_act = c.fetchall()
    conn.close()

    streak = get_streak(target.id)
    title_str = get_title(best[2] if best else 0, victoires, streak)

    # Statut vocal
    session = voice_sessions.get(target.id)
    if not session:
        vocal_status = "🔴 Hors vocal"
    elif session.get("afk"):
        vocal_status = "💤 AFK"
    else:
        ch = bot.get_channel(session["channel_id"])
        mult = get_voice_multiplier(ch) if ch else 0
        if mult == SOLO_VOICE_MULTIPLIER:
            vocal_status = f"🟠 Solo x{mult}"
        elif mult > 0:
            vocal_status = f"🟢 Actif x{mult}"
        else:
            vocal_status = "🟡 Pas de gain"

    text_daily = _get_text_daily(target.id)
    solo_daily = _get_solo_daily(target.id)
    embed = discord.Embed(title=f"👤 Profil de {target.display_name}", color=discord.Color.dark_gold())
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="Titre", value=title_str, inline=False)
    embed.add_field(name="💰 Flamtons", value=f"**{balance}** {FLAMTON}", inline=True)
    embed.add_field(name="Gagné aujourd'hui", value=f"{daily}/{DAILY_CAP} {FLAMTON}", inline=True)
    embed.add_field(name="Dont écrit", value=f"✍️ {text_daily}/{TEXT_DAILY_CAP} {FLAMTON}", inline=True)
    embed.add_field(name="Dont solo", value=f"🎧 {solo_daily}/{SOLO_VOICE_DAILY_CAP} {FLAMTON}", inline=True)
    embed.add_field(name="🎙️ Vocal", value=vocal_status, inline=True)
    winrate = f" ({victoires/total*100:.0f}%)" if total else ""
    embed.add_field(name="🎮 Runs", value=f"{victoires}/{total} victoires{winrate}", inline=True)
    if best:
        embed.add_field(name="🏆 Meilleure run", value=f"{best[0]} — {best[1]} ({best[3]})", inline=True)
    if streak > 0:
        embed.add_field(name="🔥 Série", value=f"{streak} victoire(s)", inline=True)

    # Bonus actifs
    bonus_lines = []
    for (role_key,) in roles_act:
        bonus_lines.append(f"👑 {SHOP_ROLES.get(role_key, {}).get('role_name', role_key)}")
    item_labels = {
        "immunity": "🛡️ Immunité",
        "rename": "✏️ Renommé",
        "avatar_pin": "⭐ Avatar épinglé",
        "banner_pin": "📢 Bannière",
    }
    for (item_type,) in items_act:
        bonus_lines.append(item_labels.get(item_type, item_type))
    discount = get_user_discount(target.id)
    if discount > 0:
        bonus_lines.append(f"🏷️ -{int(discount*100)}% boutique Tier 3")
    if bonus_lines:
        embed.add_field(name="✨ Bonus actifs", value="\n".join(bonus_lines), inline=False)

    await ctx.reply(embed=embed)


@bot.command(name="aide")
async def aide(ctx: commands.Context):
    """!aide — Liste des commandes."""
    allowed = set(ALLOWED_CHANNEL_IDS)
    for cid in (CASINO_CHANNEL_ID, SHOP_CHANNEL_ID, FUN_CHANNEL_ID, ENTRAIDE_CHANNEL_ID):
        if cid: allowed.add(cid)
    if ctx.channel.id not in allowed:
        return

    embed = discord.Embed(
        title="🤖 Pyrosonge — Commandes",
        color=discord.Color.dark_gold()
    )
    embed.add_field(name="📸 Enregistrer une run", value="`!songe @joueurs` + screenshot\n`!bolgrot @joueurs` + screenshot", inline=False)
    embed.add_field(name="🏆 Classements", value="`!classement` — classement Songe\n`!classement bolgrot` — classement Bolgrot", inline=False)
    embed.add_field(name="📊 Stats", value="`!profil [@joueur]` — profil complet (solde + stats + bonus)\n`!stats @joueur` — stats d'un joueur\n`!historique @joueur` — historique des runs", inline=False)
    embed.add_field(name="📅 Événements", value=(
        "`!event` — événements en cours et à venir\n"
        "`!event stats` — classement participations\n"
        "`!event @joueurs` + screen — enregistrer une participation (admin)\n"
        '`!event create "Nom" YYYY-MM-DD [reward]` — créer (admin)'
    ), inline=False)
    embed.add_field(name="💰 Flamtons", value=(
        f"🎙️ **Vocal** — 1 {FLAMTON}/2 min (x1.5 à 3-4, x2 à 5+)\n"
        f"🎧 **Solo vocal** — 0.75 {FLAMTON}/2 min (cap {SOLO_VOICE_DAILY_CAP}/jour, ~2h)\n"
        f"✍️ **Écrit** — 2 {FLAMTON}/msg (1 msg/3 min, cap {TEXT_DAILY_CAP}/jour)\n"
        f"🔥 **Streak** — bonus aux paliers 3/7/14/30j (hors cap)\n"
        f"🧢 Plafond global : {DAILY_CAP}/jour"
    ), inline=False)
    embed.add_field(name="🎰 Casino & Boutique", value=(
        "`!solde` — voir ton solde\n"
        "`!classement-coins` — top 15 des fortunes\n"
        f"`!slots <mise>` — machine à sous ({SLOTS_MIN_BET}-{SLOTS_MAX_BET} {FLAMTON})\n"
        f"`!coinflip @joueur <mise>` — pile ou face PvP (10-{COINFLIP_MAX_BET} {FLAMTON})\n"
        f"`!roulette <mise> <choix>` — roulette ({ROULETTE_MIN_BET}-{ROULETTE_MAX_BET} {FLAMTON})\n"
        "💥 Remplace la mise par `all` pour **tout miser** !\n"
        "`!shop` — voir la boutique\n"
        "`!buy <item>` — acheter un article\n"
        f"`!don @joueur <montant>` — don direct (max {DON_MAX_DAILY}/jour)"
    ), inline=False)
    embed.add_field(name="🤝 Entraide", value=(
        "`!entraide <demande>` — crée un ticket privé\n"
        "✅ Réagis sur une annonce ou `!prendre` pour aider\n"
        "`!fermer` — ferme un ticket (créateur, helper ou admin)"
    ), inline=False)
    embed.add_field(name="⚔️ Raids", value=(
        f"Crée un post dans le forum raids → le bot gère l'inscription\n"
        f"Réagis ⚔️ pour participer → +{RAID_REWARD} {FLAMTON} auto à la fermeture\n"
        f"`!raid @joueurs` — récompense manuelle (admin)"
    ), inline=False)
    embed.add_field(name="🎉 Fun", value=(
        "🔥 **Roast auto** — tous les jours à 12h\n"
        "💖 **Compliment auto** — tous les jours à 18h"
    ), inline=False)
    embed.add_field(name="🔧 Admin", value=(
        f"`!raid @joueurs` — récompense raid (+{RAID_REWARD} {FLAMTON})\n"
        f"`!coins add/remove @joueur <montant>` — créditer/retirer\n"
        f"`!coins reset @joueur(s)` — remettre à 0\n"
        f"`!coins resetall` — reset tout le monde\n"
        f"`!coins stats` — statistiques économiques\n"
        f"`!supprun` (en réponse) — supprimer une run\n"
        f"`!reset` — réinitialiser toutes les runs\n"
        f"`!backup` / `!restore` — sauvegarder/restaurer\n"
        f"`!purge <id_debut> <id_fin>` — supprimer des messages\n"
        f"(rôle {ADMIN_ROLE} requis)"
    ), inline=False)

    await ctx.reply(embed=embed)


@bot.command(name="event")
async def event_cmd(ctx: commands.Context, *, args: str = ""):
    """!event — Gestion des événements de guilde."""
    # Parse sub-command
    parts = args.strip().split(None, 1) if args.strip() else [""]
    sub = parts[0].lower()
    rest = parts[1] if len(parts) > 1 else ""

    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator

    # --- !event create Nom de l'event YYYY-MM-DD [reward] [description...] ---
    if sub == "create":
        if not is_admin:
            await ctx.reply(f"❌ Réservé aux **{ADMIN_ROLE}** / administrateurs.")
            return
        import re as _re
        date_match = _re.search(r'(\d{4}-\d{2}-\d{2})', rest)
        if not date_match:
            await ctx.reply('❌ Usage : `!event create Nom YYYY-MM-DD [reward] [description]`')
            return
        date_str = date_match.group(1)
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            await ctx.reply("❌ Format de date invalide. Utilise `YYYY-MM-DD`.")
            return
        name = rest[:date_match.start()].strip()
        after_date = rest[date_match.end():].strip()
        if not name:
            await ctx.reply('❌ Usage : `!event create Nom YYYY-MM-DD [reward] [description]`')
            return
        reward = EVENT_DEFAULT_REWARD
        description = ""
        after_tokens = after_date.split() if after_date else []
        if after_tokens and after_tokens[0].isdigit():
            reward = int(after_tokens[0])
            description = " ".join(after_tokens[1:]) if len(after_tokens) > 1 else ""
        else:
            description = after_date

        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute(
            "INSERT INTO guild_events (name, date_start, date_end, description, reward, status, created_by) "
            "VALUES (?, ?, ?, ?, ?, 'upcoming', ?)",
            (name, date_str, date_str, description, reward, ctx.author.id))
        event_id = c.lastrowid
        conn.commit()
        conn.close()

        embed = discord.Embed(
            title=f"📅 Nouvel événement — {name}",
            description=(
                f"📆 **Date** : {date_str}\n"
                f"🎁 **Récompense** : {reward} {FLAMTON} par participation\n"
                + (f"📝 {description}\n" if description else "")
                + f"\n*ID: #{event_id}*"
            ),
            color=discord.Color.green()
        )
        embed.set_footer(text=f"Créé par {ctx.author.display_name}")
        await ctx.reply(embed=embed)

        if DIVERS_CHANNEL_ID and ctx.channel.id != DIVERS_CHANNEL_ID:
            ch = ctx.guild.get_channel(DIVERS_CHANNEL_ID)
            if ch:
                try:
                    await ch.send(embed=embed)
                except discord.Forbidden:
                    pass
        return

    # --- !event close "nom" ou #id ---
    if sub == "close":
        if not is_admin:
            await ctx.reply(f"❌ Réservé aux **{ADMIN_ROLE}** / administrateurs.")
            return
        if not rest:
            await ctx.reply('❌ Usage : `!event close "Nom"` ou `!event close #id`')
            return
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        if rest.startswith("#") and rest[1:].isdigit():
            c.execute("UPDATE guild_events SET status = 'closed' WHERE id = ? AND status != 'closed'", (int(rest[1:]),))
        else:
            c.execute("UPDATE guild_events SET status = 'closed' WHERE name = ? AND status != 'closed'", (rest.strip('"'),))
        if c.rowcount:
            conn.commit()
            await ctx.reply(f"✅ Événement **{rest}** clôturé.")
        else:
            await ctx.reply("❌ Événement introuvable ou déjà clôturé.")
        conn.close()
        return

    # --- !event stats [nom] ---
    if sub == "stats":
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        if rest:
            event_name = rest.strip('"')
            c.execute("SELECT id, name, reward FROM guild_events WHERE name = ?", (event_name,))
            ev = c.fetchone()
            if not ev:
                await ctx.reply(f"❌ Événement **{event_name}** introuvable.")
                conn.close()
                return
            c.execute(
                "SELECT discord_id, COUNT(*) as nb FROM event_participations WHERE event_id = ? "
                "GROUP BY discord_id ORDER BY nb DESC LIMIT 15", (ev[0],))
            rows = c.fetchall()
            conn.close()
            if not rows:
                await ctx.reply(f"Aucune participation enregistrée pour **{ev[1]}**.")
                return
            lines = []
            for i, (uid, count) in enumerate(rows, 1):
                member = ctx.guild.get_member(uid)
                name = member.display_name if member else f"<@{uid}>"
                lines.append(f"**{i}.** {name} — {count} participation{'s' if count > 1 else ''}")
            embed = discord.Embed(
                title=f"📊 Stats — {ev[1]}",
                description="\n".join(lines),
                color=discord.Color.blue()
            )
            await ctx.reply(embed=embed)
        else:
            c.execute(
                "SELECT ep.discord_id, COUNT(*) as nb FROM event_participations ep "
                "JOIN guild_events ge ON ge.id = ep.event_id "
                "GROUP BY ep.discord_id ORDER BY nb DESC LIMIT 15")
            rows = c.fetchall()
            conn.close()
            if not rows:
                await ctx.reply("Aucune participation enregistrée.")
                return
            lines = []
            for i, (uid, count) in enumerate(rows, 1):
                member = ctx.guild.get_member(uid)
                name = member.display_name if member else f"<@{uid}>"
                lines.append(f"**{i}.** {name} — {count} participation{'s' if count > 1 else ''}")
            embed = discord.Embed(
                title="📊 Classement événements (toutes confondues)",
                description="\n".join(lines),
                color=discord.Color.blue()
            )
            await ctx.reply(embed=embed)
        return

    # --- !event @joueurs (+ screenshot) — log participation ---
    mentioned = [m for m in ctx.message.mentions if not m.bot]
    if mentioned:
        if not is_admin:
            await ctx.reply(f"❌ Réservé aux **{ADMIN_ROLE}** / administrateurs.")
            return

        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
        c.execute(
            "SELECT id, name, reward FROM guild_events WHERE status != 'closed' "
            "AND date_start <= ? ORDER BY date_start DESC", (today,))
        active_events = c.fetchall()

        if not active_events:
            await ctx.reply("❌ Aucun événement actif. Crée-en un avec `!event create`.")
            conn.close()
            return

        event = active_events[0]
        if len(active_events) > 1:
            names = ", ".join(f"**{e[1]}** (#{e[0]})" for e in active_events)
            await ctx.reply(
                f"⚠️ Plusieurs événements actifs : {names}\n"
                f"Participation enregistrée sur le plus récent : **{event[1]}**")

        image_url = None
        ai_description = None
        if ctx.message.attachments:
            attachment = ctx.message.attachments[0]
            if attachment.content_type and attachment.content_type.startswith("image/"):
                image_url = attachment.url
                msg = await ctx.reply("🔍 Analyse du screenshot en cours...")
                try:
                    image_bytes = await attachment.read()
                    ai_description = await asyncio.to_thread(
                        _analyze_event_screenshot, image_bytes, attachment.content_type, event[1])
                except Exception as e:
                    print(f"[EVENT] Erreur analyse screenshot : {e}")
                    ai_description = None

        now_str = datetime.now(TIMEZONE).isoformat()
        for member in mentioned:
            c.execute(
                "INSERT INTO event_participations (event_id, discord_id, timestamp, image_url) "
                "VALUES (?, ?, ?, ?)",
                (event[0], member.id, now_str, image_url))
            add_coins(member.id, event[2])

        conn.commit()
        conn.close()

        names_str = ", ".join(m.mention for m in mentioned)
        desc = f"**+{event[2]} {FLAMTON}** pour {len(mentioned)} participant{'s' if len(mentioned) > 1 else ''} !\n\n👥 {names_str}"
        if ai_description:
            desc += f"\n\n📸 *{ai_description}*"
        embed = discord.Embed(
            title=f"🎉 Participation — {event[1]}",
            description=desc,
            color=discord.Color.green()
        )
        if image_url:
            embed.set_image(url=image_url)
        embed.set_footer(text=f"Par {ctx.author.display_name} — Event #{event[0]}")
        if 'msg' in locals():
            await msg.edit(content=None, embed=embed)
        else:
            await ctx.reply(embed=embed)
        return

    # --- !event (sans argument) — liste ---
    conn = sqlite3.connect("save.db", timeout=10)
    c = conn.cursor()
    today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")

    c.execute("SELECT id, name, date_start, reward, description, status FROM guild_events WHERE status = 'upcoming' AND date_start > ? ORDER BY date_start ASC", (today,))
    upcoming = c.fetchall()

    c.execute("SELECT id, name, date_start, reward, description, status FROM guild_events WHERE status != 'closed' AND date_start <= ? ORDER BY date_start DESC", (today,))
    active = c.fetchall()

    week_ago = (datetime.now(TIMEZONE) - timedelta(days=7)).strftime("%Y-%m-%d")
    c.execute("SELECT id, name, date_start, reward FROM guild_events WHERE status = 'closed' AND date_start >= ? ORDER BY date_start DESC LIMIT 5", (week_ago,))
    recent_closed = c.fetchall()

    conn.close()

    # Speed Rush events (songe/bolgrot)
    now_paris = datetime.now(TIMEZONE)
    speed_rush_lines = []
    for etype, edata in EVENTS.items():
        start = datetime.strptime(edata["start"], "%Y-%m-%d")
        end = datetime.strptime(edata["end"], "%Y-%m-%d")
        if now_paris.date() < start.date():
            delta = (start.date() - now_paris.date()).days
            speed_rush_lines.append(f"📆 **{edata['name']}** — dans {delta}j ({start.strftime('%d/%m')}) — `!{etype}`")
        elif now_paris.date() <= end.date():
            sr_conn = sqlite3.connect("save.db", timeout=10)
            sr_c = sr_conn.cursor()
            sr_c.execute("SELECT COUNT(*) FROM runs WHERE event_type = ?", (etype,))
            nb_runs = sr_c.fetchone()[0]
            sr_conn.close()
            speed_rush_lines.append(f"🟢 **{edata['name']}** — {nb_runs} runs — `!{etype}`")

    if not upcoming and not active and not recent_closed and not speed_rush_lines:
        await ctx.reply("📅 Aucun événement prévu. Un admin peut en créer avec `!event create`.")
        return

    embed = discord.Embed(title="📅 Événements Pyrosonge", color=discord.Color.purple())

    if speed_rush_lines:
        embed.add_field(name="⚔️ Speed Rush", value="\n".join(speed_rush_lines), inline=False)

    if active:
        lines = []
        for ev in active:
            c2 = sqlite3.connect("save.db", timeout=10).cursor()
            c2.execute("SELECT COUNT(DISTINCT discord_id) FROM event_participations WHERE event_id = ?", (ev[0],))
            nb = c2.fetchone()[0]
            lines.append(f"🟢 **{ev[1]}** — {ev[3]} {FLAMTON}/participation — {nb} participant{'s' if nb > 1 else ''}")
        embed.add_field(name="🟢 En cours", value="\n".join(lines), inline=False)

    if upcoming:
        lines = []
        for ev in upcoming:
            d = datetime.strptime(ev[2], "%Y-%m-%d")
            delta = (d - datetime.strptime(today, "%Y-%m-%d")).days
            lines.append(f"📆 **{ev[1]}** — dans {delta}j ({d.strftime('%d/%m')}) — {ev[3]} {FLAMTON}")
        embed.add_field(name="📆 À venir", value="\n".join(lines), inline=False)

    if recent_closed:
        lines = []
        for ev in recent_closed:
            lines.append(f"✅ **{ev[1]}** — terminé le {ev[2]}")
        embed.add_field(name="📜 Terminés récemment", value="\n".join(lines), inline=False)

    embed.set_footer(text="!event stats — classement | !event create — créer (admin)")
    await ctx.reply(embed=embed)


@bot.command(name="changelog")
async def changelog_cmd(ctx: commands.Context, *, text: str = ""):
    """!changelog <texte> — Poste une entrée changelog (admin)."""
    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Réservé aux **{ADMIN_ROLE}** / administrateurs.")
        return
    if not text:
        await ctx.reply("❌ Usage : `!changelog <texte de la mise à jour>`")
        return
    if not CHANGELOG_CHANNEL_ID:
        await ctx.reply("❌ `CHANGELOG_CHANNEL_ID` non configuré.")
        return
    ch = ctx.guild.get_channel(CHANGELOG_CHANNEL_ID)
    if not ch:
        await ctx.reply("❌ Salon changelog introuvable.")
        return
    today = datetime.now(TIMEZONE).strftime("%d/%m/%Y")
    lines = text.split(";")
    body = "\n".join(f"> {line.strip()}" for line in lines if line.strip())
    embed = discord.Embed(
        title=f"📋 Mise à jour — {today}",
        description=body,
        color=discord.Color.blue()
    )
    embed.set_footer(text=f"Par {ctx.author.display_name}")
    await ch.send(embed=embed)
    await ctx.reply(f"✅ Changelog posté dans <#{CHANGELOG_CHANNEL_ID}>")
    try:
        await ctx.message.delete()
    except (discord.NotFound, discord.Forbidden):
        pass


@bot.command(name="coins")
async def coins_admin(ctx: commands.Context, action: str = "", *, args: str = ""):
    """!coins add/remove @joueur(s) <montant> — Créditer ou retirer des Flamtons (admin)."""
    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Réservé aux **{ADMIN_ROLE}** / administrateurs.")
        return
    if action == "stats":
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("SELECT COUNT(*), COALESCE(SUM(balance), 0), COALESCE(MAX(balance), 0), COALESCE(AVG(balance), 0) FROM wallets WHERE balance > 0")
        nb, total, maxbal, avg = c.fetchone()
        today = datetime.now(TIMEZONE).strftime("%Y-%m-%d")
        c.execute("SELECT COALESCE(SUM(earned), 0) FROM coin_daily WHERE date = ?", (today,))
        earned_today = c.fetchone()[0]
        c.execute("SELECT discord_id, balance FROM wallets ORDER BY balance DESC LIMIT 1")
        top = c.fetchone()
        conn.close()
        embed = discord.Embed(title="📊 Statistiques économiques", color=discord.Color.gold())
        embed.add_field(name="Masse monétaire totale", value=f"**{total}** {FLAMTON}", inline=False)
        embed.add_field(name="Détenteurs (solde > 0)", value=f"{nb}", inline=True)
        embed.add_field(name="Solde moyen", value=f"{int(avg)} {FLAMTON}", inline=True)
        embed.add_field(name="Solde max", value=f"{maxbal} {FLAMTON}", inline=True)
        embed.add_field(name="Généré aujourd'hui", value=f"{earned_today} {FLAMTON}", inline=True)
        if top and top[1] > 0:
            member = ctx.guild.get_member(top[0]) if ctx.guild else None
            tname = member.display_name if member else f"ID:{top[0]}"
            embed.add_field(name="Plus riche", value=f"{tname} — {top[1]} {FLAMTON}", inline=True)
        await ctx.reply(embed=embed)
        return
    mentioned = [m for m in ctx.message.mentions if not m.bot]
    parts = args.split()
    montant = 0
    for p in reversed(parts):
        try:
            montant = int(p)
            break
        except ValueError:
            continue
    if action == "reset" and mentioned:
        lines = []
        for target in mentioned:
            bal = get_balance(target.id)
            add_coins(target.id, -bal)
            lines.append(f"🔄 {target.mention} remis à **0** {FLAMTON} (ancien solde : {bal})")
        await ctx.reply("\n".join(lines))
        return
    if action == "resetall":
        # Confirmation par réaction pour éviter les accidents
        confirm_msg = await ctx.reply(f"⚠️ **Tu es sur le point de remettre TOUS les soldes à 0.**\nReagis ✅ dans les 15s pour confirmer.")
        await confirm_msg.add_reaction("✅")

        def check_react(reaction, user):
            return (
                user == ctx.author
                and str(reaction.emoji) == "✅"
                and reaction.message.id == confirm_msg.id
            )
        try:
            await bot.wait_for("reaction_add", timeout=15.0, check=check_react)
        except asyncio.TimeoutError:
            await confirm_msg.edit(content="⏳ Annulé — pas de confirmation.")
            return

        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("SELECT COUNT(*), COALESCE(SUM(balance), 0) FROM wallets WHERE balance > 0")
        nb, total = c.fetchone()
        c.execute("UPDATE wallets SET balance = 0")
        c.execute("DELETE FROM coin_daily")
        c.execute("DELETE FROM coin_text_daily")
        c.execute("DELETE FROM solo_voice_daily")
        c.execute("DELETE FROM raid_daily")
        conn.commit()
        conn.close()
        text_coin_sessions.clear()
        await ctx.reply(f"🔄 **Reset global effectué.**\n{nb} joueurs remis à 0 — {total} {FLAMTON} effacés.")
        return
    if action not in ("add", "remove") or not mentioned or montant <= 0:
        await ctx.reply("❌ Usage :\n`!coins add @joueur(s) <montant>`\n`!coins remove @joueur(s) <montant>`\n`!coins reset @joueur(s)`\n`!coins resetall` — reset tout le monde\n`!coins stats`")
        return
    lines = []
    for target in mentioned:
        if action == "add":
            new_bal = add_coins(target.id, montant)
            lines.append(f"✅ **+{montant}** {FLAMTON} → {target.mention} (solde : **{new_bal}**)")
        else:
            bal = get_balance(target.id)
            to_remove = min(montant, bal)
            new_bal = add_coins(target.id, -to_remove)
            lines.append(f"✅ **-{to_remove}** {FLAMTON} → {target.mention} (solde : **{new_bal}**)")
    await ctx.reply("\n".join(lines))


@bot.command(name="backup")
async def backup(ctx: commands.Context):
    """!backup — Sauvegarde la DB en fichier sur Discord (admin)."""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Tu dois avoir le rôle **{ADMIN_ROLE}** ou être administrateur.")
        return

    try:
        await ctx.reply(
            "💾 **Backup de la base de données**\nGarde ce fichier précieusement ! Utilise `!restore` en répondant à ce message pour restaurer.",
            file=discord.File("save.db", filename="save_backup.db")
        )
    except Exception as e:
        await ctx.reply(f"❌ Erreur backup: {e}")


@bot.command(name="restore")
async def restore(ctx: commands.Context):
    """!restore — Restaure la DB depuis un backup (admin). Réponds au message du backup."""
    if ctx.channel.id not in ALLOWED_CHANNEL_IDS:
        return

    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Tu dois avoir le rôle **{ADMIN_ROLE}** ou être administrateur.")
        return

    # Chercher le fichier : soit en pièce jointe directe, soit dans le message répondu
    attachment = None
    if ctx.message.attachments:
        attachment = ctx.message.attachments[0]
    elif ctx.message.reference and ctx.message.reference.message_id:
        try:
            ref_msg = await ctx.channel.fetch_message(ctx.message.reference.message_id)
            if ref_msg.attachments:
                attachment = ref_msg.attachments[0]
        except:
            pass

    if not attachment or not attachment.filename.endswith(".db"):
        await ctx.reply("❌ Réponds au message du backup (celui avec le fichier `.db`) avec `!restore`, ou attache directement le fichier.")
        return

    try:
        db_bytes = await attachment.read()
        with open("save.db", "wb") as f:
            f.write(db_bytes)
        # Réinitialiser la DB pour appliquer les migrations
        init_db()
        conn = sqlite3.connect("save.db", timeout=10)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM runs")
        nb_runs = c.fetchone()[0]
        c.execute("SELECT COUNT(DISTINCT rp.discord_id) FROM run_players rp")
        nb_players = c.fetchone()[0]
        conn.close()
        await ctx.reply(f"✅ **Base restaurée !** {nb_runs} runs, {nb_players} joueurs récupérés.")
    except Exception as e:
        await ctx.reply(f"❌ Erreur restore: {e}")


@bot.command(name="purge")
async def purge(ctx: commands.Context, id_debut: int = 0, id_fin: int = 0):
    """!purge <id_debut> <id_fin> — Supprime les messages entre deux IDs (admin)."""
    is_admin = any(role.name == ADMIN_ROLE for role in ctx.author.roles) or ctx.author.guild_permissions.administrator
    if not is_admin:
        await ctx.reply(f"❌ Tu dois avoir le rôle **{ADMIN_ROLE}** ou être administrateur.")
        return

    if not id_debut or not id_fin:
        await ctx.reply("❌ Usage : `!purge <id_message_debut> <id_message_fin>`\n"
                         "💡 Active le mode développeur Discord pour copier les IDs (clic droit → Copier l'identifiant).")
        return

    if id_debut > id_fin:
        id_debut, id_fin = id_fin, id_debut

    try:
        after = discord.Object(id=id_debut - 1)
        before = discord.Object(id=id_fin + 1)
        messages = [m async for m in ctx.channel.history(after=after, before=before, limit=500)]

        if not messages:
            await ctx.reply("❌ Aucun message trouvé entre ces deux IDs.")
            return

        msg = await ctx.reply(f"🗑️ Suppression de {len(messages)} message(s) en cours...")

        now = datetime.now(pytz.utc)
        recent = [m for m in messages if (now - m.created_at).days < 14]
        old = [m for m in messages if (now - m.created_at).days >= 14]

        deleted = 0
        errors = 0

        # Bulk delete pour les messages < 14 jours (par lots de 100)
        for i in range(0, len(recent), 100):
            batch = recent[i:i+100]
            try:
                await ctx.channel.delete_messages(batch)
                deleted += len(batch)
            except Exception:
                for m in batch:
                    try:
                        await m.delete()
                        deleted += 1
                    except Exception:
                        errors += 1

        # Un par un pour les messages > 14 jours
        for i, message in enumerate(old):
            try:
                await message.delete()
                deleted += 1
            except Exception:
                errors += 1
            if (i + 1) % 10 == 0:
                await msg.edit(content=f"🗑️ Suppression en cours... {deleted}/{len(messages)}")

        summary = f"✅ **Purge terminée** — {deleted}/{len(messages)} message(s) supprimé(s)."
        if errors:
            summary += f"\n⚠️ {errors} message(s) n'ont pas pu être supprimés (permissions manquantes ?)."
        if old:
            summary += f"\n📌 {len(old)} message(s) avaient +14 jours (suppression lente)."
        await msg.edit(content=summary)
    except discord.Forbidden:
        await ctx.reply("❌ Le bot n'a pas la permission **Gérer les messages** dans ce salon.")
    except Exception as e:
        await ctx.reply(f"❌ Erreur purge: {e}")


bot.run(DISCORD_TOKEN)
