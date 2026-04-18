"""
database.py - SQLite tracking for bot activity.
Tracks: our posted comments, account activity, seen posts (deduplication).
"""

import sqlite3
import os
from datetime import datetime, timedelta
from contextlib import contextmanager


DB_PATH = os.path.join(os.path.dirname(__file__), "bot_data.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Create all tables if they don't exist."""
    with db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS our_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reel_id TEXT NOT NULL,
                account_username TEXT NOT NULL,
                comment_text TEXT NOT NULL,
                comment_type TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                posted_at TIMESTAMP,
                error_message TEXT
            );

            CREATE TABLE IF NOT EXISTS account_activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_username TEXT NOT NULL,
                action_type TEXT NOT NULL,
                reel_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            -- Tracks every post shortcode we've visited so the loop
            -- never processes the same post twice within the retention window.
            CREATE TABLE IF NOT EXISTS seen_posts (
                shortcode TEXT PRIMARY KEY,
                source    TEXT,
                seen_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
    print("[DB] Database initialized.")


# --- Our Comment Tracking ---

def save_our_comment(reel_id, account, text, comment_type, status="posted"):
    with db() as conn:
        conn.execute(
            "INSERT INTO our_comments "
            "(reel_id, account_username, comment_text, comment_type, status, posted_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (reel_id, account, text, comment_type, status, datetime.now().isoformat()),
        )


# --- Account Activity ---

def log_account_action(username, action_type, reel_id=None):
    with db() as conn:
        conn.execute(
            "INSERT INTO account_activity (account_username, action_type, reel_id) "
            "VALUES (?, ?, ?)",
            (username, action_type, reel_id),
        )


def get_account_comments_today(username):
    with db() as conn:
        today = datetime.now().replace(hour=0, minute=0, second=0).isoformat()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM account_activity "
            "WHERE account_username = ? AND action_type IN ('comment', 'reply') "
            "AND timestamp > ?",
            (username, today),
        ).fetchone()
        return row["cnt"] if row else 0


def get_account_last_action_time(username):
    with db() as conn:
        row = conn.execute(
            "SELECT MAX(timestamp) as last_ts FROM account_activity "
            "WHERE account_username = ?",
            (username,),
        ).fetchone()
        if row and row["last_ts"]:
            return datetime.fromisoformat(row["last_ts"])
        return None


def get_total_comments_today():
    with db() as conn:
        today = datetime.now().replace(hour=0, minute=0, second=0).isoformat()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM account_activity "
            "WHERE action_type IN ('comment', 'reply') AND timestamp > ?",
            (today,),
        ).fetchone()
        return row["cnt"] if row else 0


# --- Seen-post deduplication ---

def mark_posts_seen(shortcode_source_pairs):
    """
    Record that we've visited these posts so we skip them next run.
    shortcode_source_pairs = [(shortcode, source_str), ...]
    Uses INSERT OR IGNORE so duplicates are silently skipped.
    """
    if not shortcode_source_pairs:
        return
    with db() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO seen_posts (shortcode, source) VALUES (?, ?)",
            shortcode_source_pairs,
        )


def filter_unseen_posts(posts):
    """
    Given a list of post dicts (each must have a 'shortcode' key), return only
    those we have NOT already seen (seen_posts) or commented on (our_comments).
    Uses a single batch query instead of N individual lookups.
    """
    if not posts:
        return []

    shortcodes = [p["shortcode"] for p in posts]
    placeholders = ",".join("?" * len(shortcodes))

    with db() as conn:
        seen = {
            row[0]
            for row in conn.execute(
                f"SELECT shortcode FROM seen_posts WHERE shortcode IN ({placeholders})",
                shortcodes,
            ).fetchall()
        }
        commented = {
            row[0]
            for row in conn.execute(
                f"SELECT reel_id FROM our_comments WHERE reel_id IN ({placeholders})",
                shortcodes,
            ).fetchall()
        }

    already_done = seen | commented
    return [p for p in posts if p["shortcode"] not in already_done]


def cleanup_old_seen_posts(days=7):
    """
    Delete seen_posts entries older than `days` days.
    Call once per loop run to keep the table lean.
    Returns the number of rows deleted.
    """
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    with db() as conn:
        result = conn.execute(
            "DELETE FROM seen_posts WHERE seen_at < ?", (cutoff,)
        )
        count = result.rowcount
    if count:
        print(f"[DB] Pruned {count} seen_posts older than {days}d")
    return count
