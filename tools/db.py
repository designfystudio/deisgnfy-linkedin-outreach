import sqlite3
import json
from datetime import datetime
from contextlib import contextmanager
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    linkedin_url TEXT UNIQUE NOT NULL,
    -- Parsed from DuckDuckGo search result at find time
    raw_title TEXT,
    raw_snippet TEXT,
    -- Enriched profile fields
    full_name TEXT,
    title TEXT,
    company TEXT,
    company_website TEXT,
    industry TEXT,
    company_size TEXT,
    founded_year INTEGER,
    location TEXT,
    headline TEXT,
    recent_post_snippet TEXT,
    follower_count INTEGER,
    -- Brand analysis (requests + BeautifulSoup + Gemini)
    brand_score INTEGER,
    brand_note TEXT,
    -- Lead scoring
    score INTEGER DEFAULT 0,
    score_breakdown TEXT,
    -- Outreach messages (Gemini-generated)
    connection_message TEXT,
    dm_message TEXT,
    -- Pipeline state
    status TEXT DEFAULT 'new',
    enriched INTEGER DEFAULT 0,
    scored INTEGER DEFAULT 0,
    messaged INTEGER DEFAULT 0,
    created_at TEXT,
    updated_at TEXT
);
"""

@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        try:
            conn.execute("ALTER TABLE leads ADD COLUMN synced INTEGER DEFAULT 0")
            conn.commit()
        except sqlite3.OperationalError:
            pass


def url_exists(linkedin_url: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM leads WHERE linkedin_url = ?", (linkedin_url,)
        ).fetchone()
        return row is not None


def insert_lead(linkedin_url: str, raw_title: str = "", raw_snippet: str = "") -> int:
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO leads (linkedin_url, raw_title, raw_snippet, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (linkedin_url, raw_title, raw_snippet, now, now),
        )
        return cursor.lastrowid


def update_lead(linkedin_url: str, **fields):
    if not fields:
        return
    fields["updated_at"] = datetime.utcnow().isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [linkedin_url]
    with get_conn() as conn:
        conn.execute(
            f"UPDATE leads SET {set_clause} WHERE linkedin_url = ?", values
        )


def get_leads(status=None, enriched=None, scored=None, messaged=None, limit=None):
    query = "SELECT * FROM leads WHERE 1=1"
    params = []
    if status is not None:
        query += " AND status = ?"
        params.append(status)
    if enriched is not None:
        query += " AND enriched = ?"
        params.append(int(enriched))
    if scored is not None:
        query += " AND scored = ?"
        params.append(int(scored))
    if messaged is not None:
        query += " AND messaged = ?"
        params.append(int(messaged))
    query += " ORDER BY score DESC, created_at DESC"
    if limit:
        query += f" LIMIT {int(limit)}"
    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def get_all_leads():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM leads ORDER BY score DESC, created_at DESC").fetchall()
        return [dict(r) for r in rows]


def get_unsynced_leads():
    # Never push disqualified ('skipped') leads to the sheet.
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM leads WHERE synced = 0 AND status != 'skipped' ORDER BY created_at ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def mark_leads_synced(urls: list):
    if not urls:
        return
    placeholders = ",".join("?" * len(urls))
    with get_conn() as conn:
        conn.execute(
            f"UPDATE leads SET synced = 1 WHERE linkedin_url IN ({placeholders})", urls
        )


def delete_leads_by_status(status: str) -> int:
    """Delete every lead in the given status (e.g. 'skipped'). Returns count."""
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM leads WHERE status = ?", (status,))
        return cur.rowcount


def reset_scoring() -> int:
    """Mark all leads as un-scored so the next `score` run re-evaluates them.

    Skipped leads are reopened too, but leads we've actually engaged
    ('messaged', 'replied', 'converted') keep their status and are left alone.
    Returns the number of leads reset."""
    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE leads
               SET scored = 0,
                   status = CASE WHEN status IN ('replied', 'converted', 'messaged')
                                 THEN status ELSE 'new' END
             WHERE status NOT IN ('replied', 'converted')
            """
        )
        return cur.rowcount


def get_stats():
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        enriched = conn.execute("SELECT COUNT(*) FROM leads WHERE enriched = 1").fetchone()[0]
        scored = conn.execute("SELECT COUNT(*) FROM leads WHERE scored = 1").fetchone()[0]
        messaged = conn.execute("SELECT COUNT(*) FROM leads WHERE messaged = 1").fetchone()[0]
        replied = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'replied'").fetchone()[0]
        converted = conn.execute("SELECT COUNT(*) FROM leads WHERE status = 'converted'").fetchone()[0]
        avg_score = conn.execute("SELECT AVG(score) FROM leads WHERE scored = 1").fetchone()[0]
        return {
            "total": total,
            "enriched": enriched,
            "scored": scored,
            "messaged": messaged,
            "replied": replied,
            "converted": converted,
            "avg_score": round(avg_score, 1) if avg_score else 0,
        }
