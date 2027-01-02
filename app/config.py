"""Settings are read from the .env file, so secrets stay out of the code."""
import os

from dotenv import load_dotenv

load_dotenv()

LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash")
LLM_BACKUP_MODEL = os.getenv("LLM_BACKUP_MODEL", "gemini-3.5-flash-lite")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))          # one attempt
REQUEST_DEADLINE = float(os.getenv("REQUEST_DEADLINE", "120"))  # all attempts together
LLM_RETRIES = int(os.getenv("LLM_RETRIES", "1"))
# "low" means less thinking, which usually gives faster replies. Empty = model default.
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "low")
DB_PATH = os.getenv("DB_PATH", "gateway.db")
# "name:key,name2:key2" - API clients allowed to call /chat
CLIENT_API_KEYS = os.getenv("CLIENT_API_KEYS", "")
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "5"))
GLOBAL_RATE_LIMIT_PER_MINUTE = int(os.getenv("GLOBAL_RATE_LIMIT_PER_MINUTE", "30"))
# wrong or missing API keys per minute: per network address, and in total
AUTH_FAIL_LIMIT_PER_IP = int(os.getenv("AUTH_FAIL_LIMIT_PER_IP", "10"))
AUTH_FAIL_LIMIT_GLOBAL = int(os.getenv("AUTH_FAIL_LIMIT_GLOBAL", "100"))
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
APP_PASSWORD = os.getenv("APP_PASSWORD", "").strip()   # dashboard pages
ON_RENDER = bool(os.getenv("RENDER"))
# MOCK_MODE=1 gives fake replies even when .env has a key (used for load testing).
if os.getenv("MOCK_MODE") == "1":
    LLM_API_KEY = ""
