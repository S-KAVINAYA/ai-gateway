"""Stores one row for every request, so we can measure speed, usage and failures."""
import sqlite3
from contextlib import closing

from app import config


def _connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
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


def log_request(model, latency_ms, total_tokens, success, error=None):
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO requests (model, latency_ms, total_tokens, success, error) VALUES (?, ?, ?, ?, ?)",
            (model, latency_ms, total_tokens, int(success), error),
        )


def get_stats():
    with closing(_connect()) as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS total,
                      COALESCE(SUM(success = 0), 0) AS failed,
                      COALESCE(AVG(latency_ms), 0) AS avg_latency_ms,
                      COALESCE(SUM(total_tokens), 0) AS total_tokens
               FROM requests"""
        ).fetchone()
    return dict(row)
