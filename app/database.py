"""Stores one row for every request, so we can measure speed, usage and failures."""
import sqlite3
from contextlib import closing

from app import config


def _connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(_connect()) as conn:
        conn.execute("PRAGMA journal_mode=WAL")  # readers no longer block the writer
    with closing(_connect()) as conn, conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS requests (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                   model TEXT,
                   latency_ms INTEGER,
                   total_tokens INTEGER,
                   success INTEGER,
                   error TEXT
               )"""
        )
        # Add the new columns to a database created by an earlier stage.
        existing = [row["name"] for row in conn.execute("PRAGMA table_info(requests)")]
        new_columns = {"user_id": "TEXT", "cached": "INTEGER DEFAULT 0", "tokens_saved": "INTEGER DEFAULT 0", "coalesced": "INTEGER DEFAULT 0"}
        for name, kind in new_columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE requests ADD COLUMN {name} {kind}")
        # One row per call to the model provider. A new table: old data is not touched.
        conn.execute(
            """CREATE TABLE IF NOT EXISTS attempts (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                   model TEXT NOT NULL,
                   latency_ms INTEGER NOT NULL,
                   outcome TEXT NOT NULL
               )"""
        )


def log_request(model, latency_ms, total_tokens, success, error=None, user_id=None, cached=False, tokens_saved=0, coalesced=False):
    with closing(_connect()) as conn, conn:
        conn.execute(
            """INSERT INTO requests (model, latency_ms, total_tokens, success, error, user_id, cached, tokens_saved, coalesced)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (model, latency_ms, total_tokens, int(success), error, user_id, int(cached), tokens_saved, int(coalesced)),
        )


def log_attempts(calls):
    with closing(_connect()) as conn, conn:
        conn.executemany("INSERT INTO attempts (model, latency_ms, outcome) VALUES (?, ?, ?)", calls)


def get_stats():
    with closing(_connect()) as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(success = 0), 0) AS failed,
                      COALESCE(SUM(cached = 1), 0) AS cache_hits,
                      COALESCE(SUM(coalesced = 1), 0) AS shared_calls,
                      COALESCE(AVG(CASE WHEN success = 1 AND COALESCE(cached, 0) = 0 AND model != 'mock' THEN latency_ms END), 0)
                          AS avg_uncached_latency_ms,
                      COALESCE(AVG(CASE WHEN cached = 1 THEN latency_ms END), 0) AS avg_cache_latency_ms,
                      COALESCE(SUM(total_tokens), 0) AS total_tokens,
                      COALESCE(SUM(tokens_saved), 0) AS tokens_saved
               FROM requests"""
        ).fetchone()
        calls = conn.execute(
            """SELECT COUNT(*) AS upstream_attempts,
                      COALESCE(SUM(outcome != 'ok'), 0) AS failed_attempts,
                      COALESCE(AVG(CASE WHEN outcome = 'ok' THEN latency_ms END), 0) AS avg_provider_latency_ms
               FROM attempts"""
        ).fetchone()
    return {**dict(row), **dict(calls)}


def get_dashboard():
    """Requests by final model, provider calls by model and the latest 10 requests. Error text and client names are left out."""
    with closing(_connect()) as conn:
        models = conn.execute(
            "SELECT model, COUNT(*) AS count FROM requests WHERE success = 1 AND cached = 0 AND COALESCE(coalesced, 0) = 0 GROUP BY model ORDER BY count DESC"
        ).fetchall()
        recent = conn.execute(
            "SELECT created_at, model, latency_ms, total_tokens, success, cached, coalesced FROM requests ORDER BY id DESC LIMIT 10"
        ).fetchall()
        upstream = conn.execute(
            """SELECT model, COUNT(*) AS attempts, SUM(outcome != 'ok') AS failed,
                      AVG(CASE WHEN outcome = 'ok' THEN latency_ms END) AS avg_ok_ms
               FROM attempts GROUP BY model ORDER BY attempts DESC"""
        ).fetchall()
    return {"models": [dict(r) for r in models], "upstream": [dict(r) for r in upstream],
            "recent": [dict(r) for r in recent]}
