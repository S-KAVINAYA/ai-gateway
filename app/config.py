"""Settings are read from the .env file, so secrets stay out of the code."""
import os

from dotenv import load_dotenv

load_dotenv()

LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
LLM_BACKUP_MODEL = os.getenv("LLM_BACKUP_MODEL", "gemini-3.5-flash-lite")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))
LLM_RETRIES = int(os.getenv("LLM_RETRIES", "1"))
# "low" means less thinking, which usually gives faster replies. Empty = model default.
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "low")
DB_PATH = os.getenv("DB_PATH", "gateway.db")
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "5"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
