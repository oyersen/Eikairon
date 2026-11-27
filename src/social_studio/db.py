"""SQLite storage for scheduled posts and Instagram settings."""

import sqlite3
from pathlib import Path
from typing import Any

from social_studio.config import DB_PATH

DEFAULT_DB_PATH = DB_PATH


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or DEFAULT_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | None = None) -> None:
    """Create tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                prompt TEXT NOT NULL,
                caption TEXT NOT NULL,
                image_path TEXT NOT NULL,
                platform TEXT NOT NULL DEFAULT 'instagram',
                status TEXT NOT NULL DEFAULT 'queued',
                scheduled_time TEXT,
                ig_media_id TEXT,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cols = {row[1] for row in conn.execute("PRAGMA table_info(posts)").fetchall()}
        if "platform" not in cols:
            conn.execute("ALTER TABLE posts ADD COLUMN platform TEXT NOT NULL DEFAULT 'instagram'")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        defaults = {
            "ig_user_id": "",
            "fb_page_id": "",
            "linkedin_author_urn": "",
            "schedule_times": "09:00,13:00,18:00,21:00",
            "timezone": "Europe/Istanbul",
            "auto_topic": "minimalist workspace aesthetic",
            "auto_enabled": "false",
            "fb_auto_enabled": "false",
            "fb_schedule_times": "10:00,16:00",
            "fb_auto_topic": "",
            "linkedin_auto_enabled": "false",
            "linkedin_schedule_times": "MON,WED,FRI@09:30",
            "linkedin_auto_topic": "",
            "brand_font": "C:/Windows/Fonts/segoeui.ttf",
            "brand_title_color": "#f8fafc",
            "brand_bar_color": "#0f172a",
            "brand_logo_position": "top-right",
            "brand_logo_scale": "0.16",
            "brand_logo_opacity": "0.85",
            "brand_watermark_text": "",
            "active_logo": "eikairon_sample.png",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
        conn.commit()


def create_post(
    topic: str,
    prompt: str,
    caption: str,
    image_path: str,
    status: str = "queued",
    platform: str = "instagram",
    db_path: Path | None = None,
) -> int:
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO posts (topic, prompt, caption, image_path, platform, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (topic, prompt, caption, image_path, platform, status),
        )
        conn.commit()
        return int(cur.lastrowid or 0)


def list_posts(db_path: Path | None = None) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM posts ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def get_post(post_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
        return dict(row) if row else None


def get_next_queued_post(
    db_path: Path | None = None, platform: str | None = None
) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        if platform:
            row = conn.execute(
                "SELECT * FROM posts WHERE status = 'queued' AND platform = ? "
                "ORDER BY id ASC LIMIT 1",
                (platform,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM posts WHERE status = 'queued' ORDER BY id ASC LIMIT 1"
            ).fetchone()
        return dict(row) if row else None


def update_post_status(
    post_id: int,
    status: str,
    ig_media_id: str | None = None,
    error_message: str | None = None,
    db_path: Path | None = None,
) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE posts
            SET status = ?, ig_media_id = COALESCE(?, ig_media_id), error_message = ?
            WHERE id = ?
            """,
            (status, ig_media_id, error_message, post_id),
        )
        conn.commit()


def delete_post(post_id: int, db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        conn.commit()


def get_settings(db_path: Path | None = None) -> dict[str, str]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows if r["key"] != "ig_access_token"}


def update_settings(updates: dict[str, str], db_path: Path | None = None) -> None:
    with get_connection(db_path) as conn:
        for k, v in updates.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        conn.commit()
