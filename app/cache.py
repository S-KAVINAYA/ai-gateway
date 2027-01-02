"""Saves answers, so a repeated question does not call the AI model again."""
import hashlib
import json
import sqlite3
import time
from contextlib import closing

from app import config, llm


def make_key(client: str, message: str) -> str:
    """Everything that can change the answer, or who may see it, goes into the key.
    JSON keeps the fields separate, so text cannot spill from one field into another."""
    parts = {
        "version": 3,
        "client": client,
        "base_url": config.LLM_BASE_URL.rstrip("/"),
        "model": config.LLM_MODEL,
        "backup_model": config.LLM_BACKUP_MODEL,
        "system_prompt": llm.SYSTEM_PROMPT,
        "reasoning_effort": config.LLM_REASONING_EFFORT,
        "mock": not config.LLM_API_KEY,
        # these decide when the backup takes over
        "timeout": config.LLM_TIMEOUT,
        "retries": config.LLM_RETRIES,
        "deadline": config.REQUEST_DEADLINE,
        "message": message,  # exactly as sent: indentation and line breaks matter
    }
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _connect():
    return sqlite3.connect(config.DB_PATH, timeout=10)


def init_cache():
    with closing(_connect()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, reply TEXT, model TEXT, tokens INTEGER, saved_at REAL)")
        conn.execute("CREATE INDEX IF NOT EXISTS cache_saved_at ON cache (saved_at)")
        _delete_expired(conn)


def _delete_expired(conn):
    conn.execute("DELETE FROM cache WHERE saved_at <= ?", (time.time() - config.CACHE_TTL_SECONDS,))


def get(key: str):
    """Return (reply, model, tokens) or None."""
    with closing(_connect()) as conn:
        return conn.execute(
            "SELECT reply, model, tokens FROM cache WHERE key = ? AND saved_at > ?",
            (key, time.time() - config.CACHE_TTL_SECONDS),
        ).fetchone()


def put(key: str, reply: str, model: str, tokens: int):
    with closing(_connect()) as conn, conn:
        _delete_expired(conn)
        conn.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?, ?)", (key, reply, model, tokens, time.time()))
