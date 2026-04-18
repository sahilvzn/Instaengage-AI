"""
database.py - SQLite tracking for all bot activity
Tracks: commented reels, comment history, account usage, reply threads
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
            CREATE TABLE IF NOT EXISTS reels (
                reel_id TEXT PRIMARY KEY,
                reel_url TEXT NOT NULL,
                hashtag TEXT,
                creator_username TEXT,
                caption TEXT,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS comments_found (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reel_id TEXT NOT NULL,
                comment_id TEXT UNIQUE,
                commenter_username TEXT,
                comment_text TEXT,
                relevance_score REAL DEFAULT 0,
                is_relevant BOOLEAN DEFAULT 0,
                analyzed_at TIMESTAMP,
                FOREIGN KEY (reel_id) REFERENCES reels(reel_id)
            );

            CREATE TABLE IF NOT EXISTS our_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reel_id TEXT NOT NULL,
                reply_to_comment_id TEXT,
                account_username TEXT NOT NULL,
                comment_text TEXT NOT NULL,
                comment_type TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                posted_at TIMESTAMP,
                error_message TEXT,
                FOREIGN KEY (reel_id) REFERENCES reels(reel_id)
            );

            CREATE TABLE IF NOT EXISTS account_activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_username TEXT NOT NULL,
                action_type TEXT NOT NULL,
                reel_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS reply_threads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                our_comment_id INTEGER NOT NULL,
                reel_id TEXT NOT NULL,
                reply_username TEXT,
                reply_text TEXT,
                reply_detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                our_reply_id INTEGER,
                status TEXT DEFAULT 'new',
                FOREIGN KEY (our_comment_id) REFERENCES our_comments(id)
            );

            -- Tracks every post shortcode we've scraped/visited so the loop
            -- never processes the same post twice within the retention window.
            CREATE TABLE IF NOT EXISTS seen_posts (
                shortcode TEXT PRIMARY KEY,
                source    TEXT,
                seen_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
    print("[DB] Database initialized.")


# --- Reel Operations ---

def save_reel(reel_id, reel_url, hashtag, creator_username, caption):
    with db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO reels (reel_id, reel_url, hashtag, creator_username, caption) VALUES (?, ?, ?, ?, ?)",
            (reel_id, reel_url, hashtag, creator_username, caption)
        )


def is_reel_processed(reel_id):
    with db() as conn:
        row = conn.execute("SELECT 1 FROM reels WHERE reel_id = ?", (reel_id,)).fetchone()
        return row is not None


# --- Comment Operations ---

def save_found_comment(reel_id, comment_id, commenter, text):
    with db() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO comments_found (reel_id, comment_id, commenter_username, comment_text) VALUES (?, ?, ?, ?)",
            (reel_id, comment_id, commenter, text)
        )


def get_unanalyzed_comments(limit=50):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM comments_found WHERE analyzed_at IS NULL LIMIT ?", (limit,)
        ).fetchall()


def update_comment_relevance(comment_id, score, is_relevant):
    with db() as conn:
        conn.execute(
            "UPDATE comments_found SET relevance_score = ?, is_relevant = ?, analyzed_at = ? WHERE comment_id = ?",
            (score, is_relevant, datetime.now().isoformat(), comment_id)
        )


def get_relevant_unreplied_comments(limit=20):
    with db() as conn:
        return conn.execute("""
            SELECT cf.* FROM comments_found cf
            WHERE cf.is_relevant = 1
            AND cf.comment_id NOT IN (
                SELECT reply_to_comment_id FROM our_comments 
                WHERE reply_to_comment_id IS NOT NULL AND status = 'posted'
            )
            ORDER BY cf.relevance_score DESC
            LIMIT ?
        """, (limit,)).fetchall()


def get_reels_without_our_comment(limit=20):
    """Get relevant reels where we haven't commented directly yet."""
    with db() as conn:
        return conn.execute("""
            SELECT DISTINCT r.* FROM reels r
            INNER JOIN comments_found cf ON r.reel_id = cf.reel_id
            WHERE cf.is_relevant = 1
            AND r.reel_id NOT IN (
                SELECT reel_id FROM our_comments 
                WHERE comment_type = 'reel_comment' AND status = 'posted'
            )
            LIMIT ?
        """, (limit,)).fetchall()


# --- Our Comment Tracking ---

def save_our_comment(reel_id, account, text, comment_type, reply_to=None, status="posted"):
    with db() as conn:
        conn.execute(
            "INSERT INTO our_comments (reel_id, reply_to_comment_id, account_username, comment_text, comment_type, status, posted_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (reel_id, reply_to, account, text, comment_type, status, datetime.now().isoformat())
        )


def get_our_comments_for_reply_check():
    """Get our comments that need reply monitoring."""
    with db() as conn:
        return conn.execute("""
            SELECT * FROM our_comments 
            WHERE status = 'posted' 
            AND posted_at > ?
        """, ((datetime.now() - timedelta(days=7)).isoformat(),)).fetchall()


# --- Account Activity ---

def log_account_action(username, action_type, reel_id=None):
    with db() as conn:
        conn.execute(
            "INSERT INTO account_activity (account_username, action_type, reel_id) VALUES (?, ?, ?)",
            (username, action_type, reel_id)
        )


def get_account_actions_today(username):
    with db() as conn:
        today = datetime.now().replace(hour=0, minute=0, second=0).isoformat()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM account_activity WHERE account_username = ? AND timestamp > ?",
            (username, today)
        ).fetchone()
        return row["cnt"] if row else 0


def get_account_comments_today(username):
    with db() as conn:
        today = datetime.now().replace(hour=0, minute=0, second=0).isoformat()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM account_activity WHERE account_username = ? AND action_type IN ('comment', 'reply') AND timestamp > ?",
            (username, today)
        ).fetchone()
        return row["cnt"] if row else 0


def get_account_last_action_time(username):
    with db() as conn:
        row = conn.execute(
            "SELECT MAX(timestamp) as last_ts FROM account_activity WHERE account_username = ?",
            (username,)
        ).fetchone()
        if row and row["last_ts"]:
            return datetime.fromisoformat(row["last_ts"])
        return None


def get_total_comments_today():
    with db() as conn:
        today = datetime.now().replace(hour=0, minute=0, second=0).isoformat()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM account_activity WHERE action_type IN ('comment', 'reply') AND timestamp > ?",
            (today,)
        ).fetchone()
        return row["cnt"] if row else 0


# --- Reply Thread Operations ---

def save_reply_thread(our_comment_id, reel_id, reply_username, reply_text):
    with db() as conn:
        conn.execute(
            "INSERT INTO reply_threads (our_comment_id, reel_id, reply_username, reply_text) VALUES (?, ?, ?, ?)",
            (our_comment_id, reel_id, reply_username, reply_text)
        )


def get_pending_reply_threads(limit=10):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM reply_threads WHERE status = 'new' LIMIT ?", (limit,)
        ).fetchall()


def mark_reply_handled(thread_id, our_reply_id=None, status="replied"):
    with db() as conn:
        conn.execute(
            "UPDATE reply_threads SET status = ?, our_reply_id = ? WHERE id = ?",
            (status, our_reply_id, thread_id)
        )


# --- Seen-post deduplication ---

def mark_posts_seen(shortcode_source_pairs):
    """
    Record that we've scraped/visited these posts so we skip them next run.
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
    fresh = [p for p in posts if p["shortcode"] not in already_done]
    return fresh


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
