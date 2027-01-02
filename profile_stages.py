"""Time each stage of a request, one request at a time, with the mock model.

    python profile_stages.py
"""
import asyncio, os, statistics, sys, tempfile, time
from collections import defaultdict
sys.path.insert(0, os.getcwd())
import httpx
from app import cache, clients, config, database, limiter, llm
from app.main import app
config.LLM_API_KEY = ""; config.APP_PASSWORD = ""; config.DB_PATH = os.path.join(tempfile.mkdtemp(), "profile.db")
config.CLIENT_API_KEYS = "p:profile-key-0000000000"
config.RATE_LIMIT_PER_MINUTE = config.GLOBAL_RATE_LIMIT_PER_MINUTE = 10**6
T = defaultdict(list)
def timed(module, name, label):
    real = getattr(module, name)
    if asyncio.iscoroutinefunction(real):
        async def wrap(*a, **k):
            s = time.perf_counter()
            try: return await real(*a, **k)
            finally: T[label].append((time.perf_counter() - s) * 1000)
    else:
        def wrap(*a, **k):
            s = time.perf_counter()
            try: return real(*a, **k)
            finally: T[label].append((time.perf_counter() - s) * 1000)
    setattr(module, name, wrap)
timed(clients, "parse", "key parsing"); timed(limiter, "check", "rate limit"); timed(cache, "make_key", "cache key")
timed(cache, "get", "cache lookup (inside thread)"); timed(database, "log_request", "log write (inside thread)")
timed(llm, "ask_model", "mock model"); timed(asyncio, "to_thread", "to_thread total (2 per request)")
async def main():
    database.init_db(); cache.init_cache()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        for i in range(1000):
            s = time.perf_counter()
            r = await c.post("/chat", json={"message": f"q{i}"}, headers={"x-api-key": "profile-key-0000000000"})
            assert r.status_code == 200
            T["whole request"].append((time.perf_counter() - s) * 1000)
    for k, v in T.items():
        print(f"{k:32} median {statistics.median(v):.3f} ms  per request total {sum(v)/1000:.3f} ms")
asyncio.run(main())
