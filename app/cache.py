"""Saves answers, so a repeated question does not call the AI model again."""
import hashlib
import sqlite3
import time
from contextlib import closing

from app import config, llm


def _connect():
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, reply TEXT, model TEXT, tokens INTEGER, saved_at REAL)")
    return conn


def _key(message: str) -> str:
    # Only extra spaces are ignored. Capital letters can change the meaning.
    text = "|".join([config.LLM_MODEL, llm.SYSTEM_PROMPT, " ".join(message.split())])
    return hashlib.sha256(text.encode()).hexdigest()


def get(message: str):
    """Return (reply, model, tokens) or None."""
    with closing(_connect()) as conn:
        return conn.execute(
            "SELECT reply, model, tokens FROM cache WHERE key = ? AND saved_at > ?",
            (_key(message), time.time() - config.CACHE_TTL_SECONDS),
        ).fetchone()


def put(message: str, reply: str, model: str, tokens: int):
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?, ?)", (_key(message), reply, model, tokens, time.time()))
