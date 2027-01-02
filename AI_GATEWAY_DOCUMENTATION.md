# AI Gateway: Technical Documentation

Describes the code after the focused improvement phase (client API keys, cache, validation, response checking, reliability).

**Status labels:** ✅ Implemented and tested with fakes · ◐ Partial or prototype · ❌ Not implemented

This is a learning prototype. It is not production-ready. The developer ran the previous revision (after the first audit) on Windows and made one fresh live model call (3313 ms, 561 tokens), then a cached repeat. This revision was run live on Windows. Backup fallback was verified once by forcing a failure with a non-existent main model name. A public host is unverified.

## 1. Project overview

**Purpose.** A small HTTP service between a client and a large language model (LLM). Handling failures, repeated questions, request limits and logging in one place means each client application does not have to.

**Intended users.** Developers adding LLM features to an application. It has no real users yet; all traffic so far is the author's own testing.

| Capability | Status | Where |
|---|---|---|
| Forward a question to an LLM | ✅ | `app/llm.py` |
| Retry, backup model, overall deadline | ✅ | `llm.ask_model` |
| Response validation | ✅ | `llm._parse` |
| Switching between providers | ❌ | Both models use one base URL and key |
| Client API keys | ✅ Static list, no self-service | `app/clients.py` |
| Rate limiting, per client and global | ◐ One process, in memory | `app/limiter.py` |
| Response caching, isolated per client | ✅ Exact match | `app/cache.py` |
| Sharing identical in-flight requests | ✅ One process | `app/service.py` |
| Failed API key limit | ◐ One process | `clients.guard_chat`, `limiter.auth_failure` |
| Token and provider-call logging | ✅ | `app/database.py` |
| Cost calculation | ❌ | |
| Dashboard password | ◐ One shared password | `app/auth.py` |
| User accounts and roles | ❌ | |
| Personal data masking | ❌ | |
| Quality check | ◐ Manual, 10 keyword cases | `evals/run.py` |
| Streaming, conversation history | ❌ | |

## 2. Technology stack

| Technology | Use | Why | Trade-off |
|---|---|---|---|
| Python | All server code | Common in AI work | One process uses one core for Python code |
| FastAPI, Pydantic | API and validation | Async support, automatic `/docs` | Blocking calls inside `async def` stall the server |
| Uvicorn | ASGI server | Standard for FastAPI | Run here as a single process |
| httpx | Calls to the model | Async client, one shared instance | Must be closed at shutdown |
| SQLite (WAL mode) | Request log and cache | No setup on Windows | One writer at a time, local file only |
| In-memory `deque` | Rate limit | Simple | Lost on restart, not shared between instances |
| python-dotenv | Configuration | Keeps secrets out of code | Plain text file on disk |
| HTML, CSS, JavaScript | Dashboard | No build step | Manual DOM code |
| pytest | Tests | Simple fixtures | Listed with runtime dependencies |
| Gemini, OpenAI-compatible endpoint | Models | Request format is portable | Only tested with Gemini |

**Infrastructure.** Runs locally. Render deployment is described in section 11 but has **not been verified**. Redis, PostgreSQL and Docker were discussed during planning and are **not used**. `requirements.txt` does not pin versions.

## 3. Architecture

```mermaid
flowchart LR
    B[API client] -- X-API-Key --> K[clients.require_client]
    W[Dashboard] -- password --> A[auth.require_password]
    W -- X-API-Key --> K
    K --> V[validation and limiter.check]
    V --> S[service.answer]
    S --> C[cache]
    S --> P[llm.ask_model]
    V --> D[database]
    A --> D
    C --> Q[(SQLite)]
    D --> Q
    P --> G[Model API]
    E[evals/run.py] --> P
```

```mermaid
sequenceDiagram
    participant U as Client
    participant G as Gateway
    participant DB as SQLite
    participant M as Model API
    U->>G: POST /chat with X-API-Key
    G->>G: identify client, validate, rate limit
    alt identical request already running
        G->>G: wait for its result
    else
        G->>DB: cache lookup
        opt cache miss
            G->>M: main model
            opt failed or invalid answer
                G->>M: backup model
            end
            G->>DB: save valid answer
        end
    end
    G->>DB: log this request
    G-->>U: reply, or 502
```

**External dependency:** the model provider. **Failure points:** provider outage or quota, one provider key for both models, the single process, the local database file. A database error during `/chat` is logged to the console and the answer is still returned.

## 4. Feature implementation

### Client authentication
`CLIENT_API_KEYS` holds `name:key` pairs. `clients.parse` requires unique names and keys of at least 16 characters, and is run at startup so a bad setting stops the server. `require_client` compares the `X-API-Key` header with each key using `secrets.compare_digest` and returns the **name**. No client-supplied ID is read. With no keys configured, `/chat` returns 503. The database stores the name in the `user_id` column, never the key.

Dashboard password and API keys are separate: `/chat` needs a key and ignores the password; the other pages need the password and ignore keys. The dashboard's question box asks for a key and does not store it.

### Rate limiting
Each request must fit both the client's limit (`RATE_LIMIT_PER_MINUTE`, 5) and the global limit (`GLOBAL_RATE_LIMIT_PER_MINUTE`, 30) over a sliding 60 seconds. A refused request counts against neither. Cache hits and failures count. Only authenticated names are stored, and each queue holds at most its limit, so memory is bounded. Bad keys have their own limit, below.

### Failed API keys
`clients.guard_chat` is middleware that runs before the body is read. A valid key passes straight through. A wrong or missing key is recorded by `limiter.auth_failure` and gets 401, or 429 after `AUTH_FAIL_LIMIT_PER_IP` (10) from one address or `AUTH_FAIL_LIMIT_GLOBAL` (100) in total per minute. Only wrong keys are counted, so a flood cannot lock out valid clients or use their quota. The failure list never exceeds the global limit.

The address is the connection address; the gateway does not read `X-Forwarded-For` itself. Uvicorn, by default, does apply that header when the connection comes from `127.0.0.1`, so local callers can vary their address and only the global limit holds. Behind a hosting proxy all callers may share one address. Start with `--no-proxy-headers` if nothing trusted sits in front.

This limits response behaviour; it does not stop network floods (a reverse proxy should) and does not stop a correct guess. Long random keys are the protection against guessing.

### Cache
`cache.make_key` is the SHA-256 of sorted JSON containing: key version, client name, base URL, main model, backup model, system prompt, reasoning effort, timeout, retry count, request deadline, mock flag and the **exact** message. Any change gives a new key. The last three settings decide when the backup takes over. A cached answer would still have been a valid answer, so this is a cautious choice: tuning these settings empties the cache in effect. A backup model's answer is cached, so it can be served for up to the TTL after the main model recovers; it is not served once the model settings change.

Expired rows are ignored on read and deleted at startup and on each write (indexed on `saved_at`).

### Sharing identical requests
`service.answer` keeps one task per cache key in `_inflight`. The lookup and task creation happen with no `await` between them, so only one task is created. Later identical requests from the same client await it. `asyncio.shield` stops one disconnecting caller from cancelling the others. Shared requests are logged with `coalesced=1` and 0 tokens. A shared failure is returned to all and not remembered.

### Input validation
`message` must be 1 to 4000 characters and not only whitespace (422). The text is passed on unchanged; the dashboard no longer trims it.

### Model calls and response checking
`llm._call` uses one shared `httpx.AsyncClient`. `llm._parse` raises `InvalidResponse` unless the body is JSON with a non-blank string at `choices[0].message.content`. A missing or odd `usage` counts as 0 tokens.

| Result | Action |
|---|---|
| 429, 500, 502, 503, 504, network error, timeout | Retry, then backup |
| Invalid response | Backup immediately, no retry |
| 400, 401, 403 | Stop |
| Other HTTP status | Backup, no retry |

**Deadline.** `REQUEST_DEADLINE` (120 s) covers all model attempts. Each model gets an equal share of the time left, so a hanging main model still leaves time for the backup. `asyncio.wait_for` limits each whole attempt to `min(LLM_TIMEOUT, share left)`. With defaults, a main model that hangs for 60 s is **not** retried; fast failures still are. Database waits are outside this deadline.

### Token tracking, cost, privacy
Provider `total_tokens` is logged per model call. Tokens used by failed, timed-out or invalid attempts are not counted. `tokens_saved` is an estimate. **No cost calculation. No personal data masking**; replies are stored unencrypted until deleted after expiry.

### Quality check
Unchanged: `evals/run.py` scores 10 cases by keywords against `baseline.json`; exit 1 on a drop, 2 if incomplete. It is not connected to CI.

### Logging
Two tables. `requests`: one row per successful, cached, shared or failed request, with **end-to-end time** inside `/chat` (cache lookup, waiting, retries, cache write; not the request log write itself). `attempts`: one row per **provider call**, including retries and backup, with its own time and outcome. Mock, cached and shared requests add no attempt. Refused requests (401, 422, 429) are not logged. Database failures are written to the console without message text.

## 5. API

Authentication: `POST /chat` needs `X-API-Key`. `/hello` is open. Every other path needs HTTP Basic (any username) when `APP_PASSWORD` is set.

| Method and path | Purpose |
|---|---|
| `GET /` | Dashboard page |
| `POST /chat` | Ask a question |
| `GET /stats` | Totals and averages |
| `GET /dashboard` | Calls per model and last 10 requests |
| `GET /hello` | Health check (does not check the database or provider) |
| `GET /docs`, `/redoc`, `/openapi.json` | FastAPI's generated documentation |

Example:

```bash
curl http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" -H "X-API-Key: YOUR_CLIENT_KEY" \
  -d '{"message": "What is a queue?"}'
```

PowerShell:

```powershell
curl.exe http://127.0.0.1:8000/chat -H "X-API-Key: YOUR_CLIENT_KEY" -H "Content-Type: application/json" -d '{\"message\": \"What is a queue?\"}'
```

Response (illustrative values):

```json
{"reply": "...", "model": "gemini-3.5-flash-lite", "latency_ms": 1800,
 "tokens": 60, "attempts": 1, "cached": false, "shared": false}
```

`GET /stats` fields: `total`, `failed`, `cache_hits`, `shared_calls`, `avg_uncached_latency_ms`, `avg_cache_latency_ms`, `total_tokens`, `tokens_saved`, `upstream_attempts`, `failed_attempts`, `avg_provider_latency_ms`.

| Metric | Meaning |
|---|---|
| `avg_uncached_latency_ms` | End to end, successful requests not served from cache, mock excluded (includes shared waiters) |
| `avg_cache_latency_ms` | End to end, cache hits |
| `avg_provider_latency_ms` | One successful provider call, measured at the gateway, network included |
| `upstream_attempts`, `failed_attempts` | Provider calls, counted since this upgrade |
| `models` (dashboard) | Successful requests by final model |
| `upstream` (dashboard) | Calls, failures and average successful time by model |

**API change:** `avg_model_latency_ms` was replaced by `avg_uncached_latency_ms`.

`GET /dashboard`: `{"models": [{"model", "count"}], "upstream": [{"model", "attempts", "failed", "avg_ok_ms"}], "recent": [{"created_at", "model", "latency_ms", "total_tokens", "success", "cached", "coalesced"}]}`.

| Code | Meaning |
|---|---|
| 401 | Missing or wrong API key or password |
| 422 | Missing, blank or too long message |
| 429 | Rate limit, or too many wrong keys; see `Retry-After` |
| 502 | Model call failed |
| 503 | No API clients configured, or on Render without `APP_PASSWORD` |
| 500 | Unhandled error |

## 6. Database

Three independent tables in one SQLite file (`DB_PATH`). There are no relationships or foreign keys.

```mermaid
erDiagram
    requests {
        INTEGER id PK
        TEXT created_at
        TEXT model
        INTEGER latency_ms
        INTEGER total_tokens
        INTEGER success
        TEXT error
        TEXT user_id
        INTEGER cached
        INTEGER tokens_saved
        INTEGER coalesced
    }
    attempts {
        INTEGER id PK
        TEXT created_at
        TEXT model
        INTEGER latency_ms
        TEXT outcome
    }
    cache {
        TEXT key PK
        TEXT reply
        TEXT model
        INTEGER tokens
        REAL saved_at
    }
```

- `created_at` defaults to `CURRENT_TIMESTAMP` (UTC). `cached`, `tokens_saved` and `coalesced` default to 0. `cache` has an index on `saved_at`.
- **Migration:** `database.init_db` runs at startup, reads `PRAGMA table_info` and adds missing columns. There is no schema version or rollback.
- `cache` is created at startup by `cache.init_cache`. The database uses WAL mode.
- Writes: `log_request` inserts; `cache.put` uses `INSERT OR REPLACE`. All values are passed as query parameters.
- Each operation opens and closes its own connection; during `/chat` it runs in a worker thread.
- **This upgrade** only adds the `attempts` table; existing rows are not altered. Old request times were already end to end. No provider-call history is invented for the past. To keep a backup, stop the server and copy `gateway.db`.
- Rows written before this change hold client-typed IDs in `user_id`, which were never verified.

## 7. Engineering concepts and trade-offs

| Improvement | Benefit | Cost |
|---|---|---|
| SQLite calls in `asyncio.to_thread` | A slow disk no longer freezes the event loop | Thread overhead; lower throughput in our load test |
| WAL mode and 10 s busy timeout | Fewer "database is locked" errors | Extra `-wal` and `-shm` files |
| Shared HTTP client | Reuses connections | Lifecycle to manage; gain not measured |
| Expiry cleanup on write | No scheduler needed | Small extra work per write; idle databases keep old rows until restart |
| Limiter keyed by verified client | Bounded memory | Still per process |
| Deadline with per-model share | Bounded wait, backup gets a turn | A slow but working main answer may be cut off |
| In-flight sharing | One model call for identical requests | Per process; work continues if all callers leave |
| Survive database errors | User keeps the answer | Logs can be incomplete |

| Concept | Where | Caveat |
|---|---|---|
| Asynchronous I/O | Model calls, threaded database calls | `/stats` and `/dashboard` use FastAPI's thread pool |
| Concurrency | `service._inflight`, limiter runs without `await` | Single process only |
| Retry and timeout | `llm.ask_model` | No jitter, `Retry-After` from provider ignored |
| Fault tolerance | Backup model | Same provider |
| Idempotency | ❌ No idempotency keys | In-flight sharing only merges requests that overlap |
| Security | Sections 4 and 10 | |
| Consistency | Each write is one transaction | Cache and log writes are separate |

## 8. Testing

```bash
pip install -r requirements.txt
python -m pytest
python -m pytest --cov=app --cov=evals --cov-report=term-missing
```

**Result** (Linux, Python 3.13.18): **91 passed**, 1 deprecation warning. **97% line coverage** (427 statements, 12 missed). Full output: `TEST_RESULTS.md`.

| File | Covers |
|---|---|
| `tests/test_audit2.py` | Fallback settings in cache key, failed-key limit, metrics, migration |
| `tests/test_cache.py` | Whitespace, configuration changes, client isolation, expiry |
| `tests/test_auth_and_limits.py` | Keys, bypass attempts, global limit, key leakage, password |
| `tests/test_validation.py` | Blank, empty, maximum length |
| `tests/test_llm.py` | Real `_call` on a fake network: invalid bodies, status codes, deadline |
| `tests/test_concurrency.py` | Sharing, isolation, shared failure, cancellation |
| `tests/test_app.py`, `tests/test_evals.py` | Logging, migration, database failure, dashboard, quality check |

**Untested or weak critical paths**
- The live provider API, including `reasoning_effort` and connection reuse.
- Windows, and deployment.
- Very heavy concurrent database writes, disk full, corrupted database.
- Shutdown while requests are running.
- Dashboard JavaScript has no automated tests (one manual browser check in mock mode).
- `evals/run.py`: pause between cases, a changed case count, missing baseline.

## 9. Performance

Linux cloud machine with 2 CPUs, mock replies, `loadtest.py`: 500 requests at concurrency 20, unique messages, no errors. Nine runs per version, alternating, in one session. Median (range).

| Version | Requests/s | p50 ms | p95 ms |
|---|---|---|---|
| A: before any fixes | 457 (373 to 490) | 34 (31 to 41) | 102 (93 to 123) |
| B: after audit 1 | 367 (287 to 438) | 40 (37 to 55) | 128 (94 to 163) |
| C: audit 2, key check as plain `def` | 363 (282 to 401) | 44 (38 to 57) | 115 (106 to 161) |
| D: audit 2, final | 381 (345 to 441) | 43 (34 to 45) | 110 (96 to 128) |

D is about 17% below A. D, C and B overlap heavily, so no difference between them is shown. The machine is noisy (an earlier session gave A 500 and B 379 over 7 runs).

### Where the time goes
`python profile_stages.py` (1000 sequential requests, in-process, median ms):

| Stage | ms |
|---|---|
| Whole request | 3.6 to 4.2 |
| Request log write (SQLite) | 1.17 |
| Cache lookup (SQLite) | 0.34 |
| Two `to_thread` calls, including the database work above | 0.9 to 1.0 each |
| Cache key | 0.03 |
| API key check, rate limit, mock model | under 0.01 each |

The remaining time is framework, middleware, task and client overhead that was not separated. The thread hand-off is about 0.4 to 0.5 ms per request.

**Experiment** (7 runs, not shipped): version B with database calls back on the event loop gave 422 req/s (331 to 465) against 379 (358 to 435). This suggests threads explain part of the gap to A, not all of it; the ranges overlap. Offloading is kept, because a slow disk would otherwise stall every request.

**Change made:** `require_client` was a plain `def`, which FastAPI runs in a worker thread. It is now `async def`. The measured effect (C to D) is within noise.

The load test uses mock replies, so it does not exercise provider-attempt logging or connection reuse. Profiling is sequential, so it does not show queueing under concurrency. The earlier Windows figure (56 req/s) belongs to version A.

### Earlier live observations (old version)
Cached repeats took 26 to 94 ms. A "Reply with one word only." prompt lowered the quality score from 10/10 to 6/10 (one run). Read timeouts and 503s were seen on `gemini-3.8-flash`.

**Not measured:** live behaviour of the new code, cache hit ratio under real use, cost, recovery time, CPU and memory.

## 10. Security

| Area | Current state |
|---|---|
| Secrets | `.env` or host variables; `.env` is ignored by Git. Git history was not scanned for secrets |
| API clients | One key each, resolved on the server; keys are not logged or returned |
| Dashboard | Shared password |
| Authorization | None: any valid client may ask; any password holder sees all statistics |
| Validation | Message content and length |
| Injection | SQL parameters; dashboard uses `textContent` |

**Remaining limits**
1. Keys and password are plain text in the environment; revoking a key means editing it and restarting.
2. No limit on guessing the dashboard password. Wrong API keys are limited, per process.
3. Local use is plain HTTP. Use HTTPS for anything remote.
4. No personal data masking or prompt-injection defence.
5. Cached replies are unencrypted on disk.
6. No security headers, audit log or request size limit before parsing.

## 11. Installation and execution

**Prerequisites:** Python 3 (used with 3.13 and 3.14), Git, and a Gemini API key for real answers.

```
ai-gateway/
  app/      main.py auth.py clients.py service.py cache.py config.py database.py limiter.py llm.py static/index.html
  evals/    run.py cases.json baseline.json
  tests/    conftest.py and test_*.py
  docs/     dashboard.png
  loadtest.py  profile_stages.py  requirements.txt  .env.example  README.md
```

```powershell
git clone https://github.com/S-KAVINAYA/ai-gateway.git
cd ai-gateway
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload
```

On macOS or Linux use `source venv/bin/activate` and `cp`. The database is created automatically.

Before `/chat` works, make a key and put it in `.env` as `CLIENT_API_KEYS=dashboard:THE_KEY`:

```
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Variables:** `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_BACKUP_MODEL`, `LLM_TIMEOUT`, `LLM_RETRIES`, `LLM_REASONING_EFFORT`, `DB_PATH`, `RATE_LIMIT_PER_MINUTE`, `CACHE_TTL_SECONDS`, `APP_PASSWORD`, `CLIENT_API_KEYS`, `GLOBAL_RATE_LIMIT_PER_MINUTE`, `AUTH_FAIL_LIMIT_PER_IP`, `AUTH_FAIL_LIMIT_GLOBAL`, `REQUEST_DEADLINE`, `MOCK_MODE`. `RENDER` is set by the host.

**Quality check** (real API calls):

```
python -m evals.run --save-baseline
python -m evals.run
```

**Load test:** in a second terminal set `MOCK_MODE=1` and `DB_PATH=loadtest.db`, also set `RATE_LIMIT_PER_MINUTE=100000` and `GLOBAL_RATE_LIMIT_PER_MINUTE=100000`, start Uvicorn on port 8001, then run `python loadtest.py` in the first.

**Deployment on Render (not yet verified):** create a Web Service from the repository; build `pip install -r requirements.txt`; start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; set the provider key, models, `APP_PASSWORD` and `CLIENT_API_KEYS`. Render's free plan sleeps when idle and does not keep local files, so logs and cache are lost.

## 12. Limitations and known issues

**Fixed in this phase:** whitespace-insensitive cache keys; incomplete cache configuration; cache shared between callers; forgeable identity and rate limit bypass; blank messages accepted; empty replies logged as success; malformed replies skipping the backup; no overall deadline; blocking database calls during `/chat`; new HTTP client per call; expired rows never deleted; unbounded limiter memory; duplicate calls for simultaneous identical requests.

**Remaining:** one process only; same provider for backup; lower load-test throughput; request log grows forever; unpinned dependencies; no CI or structured logging; no cost tracking, masking, accounts or idempotency keys; deployment unverified.

## 13. Future improvements

**Essential:** verify against the live API and on Windows; pin dependencies; run tests in CI; add log retention.

**Advanced:** Redis for limits and in-flight sharing; PostgreSQL; circuit breaker and jitter; second provider; hashed keys; cost per request; 50+ quality cases.

**Enterprise:** teams, roles and budgets; secret manager; data masking; metrics, tracing and alerts; several instances behind a load balancer.

## 14. Interview preparation

### Decisions to understand
| Decision | Why | What you give up |
|---|---|---|
| API key gives identity | The server cannot trust a typed name | Key management |
| Per-client and global limits | Fairness plus quota protection | Busy clients can fill the global limit |
| Client in cache key | No cross-client leaks | Fewer cache hits |
| Exact message in key | Correctness for code | Fewer cache hits |
| No retry on invalid output | Avoid paying twice | A one-off glitch goes to the backup |
| Deadline shared between models | Backup always gets time | Slow main answers can be cut |
| Threads for SQLite | Event loop stays free | Measured throughput fell |
| Share in-flight requests | Fewer duplicate calls | Only within one process |

### 20 technical questions
1. **Steps in `/chat`?** Key, validation, limit, share or cache, model, log.
2. **Why not trust `x-user-id`?** Anyone can type anything.
3. **What is `Depends` doing?** Runs the key check and passes the client name in.
4. **Why `compare_digest`?** Comparison time does not reveal how much matched.
5. **401 or 429?** Unknown caller, or known caller over the limit.
6. **Why not count refused requests?** They used no model quota.
7. **What is in the cache key?** Client, provider, models, prompt, settings, exact message.
8. **Why JSON before hashing?** Field boundaries stay unambiguous.
9. **How is expiry done?** Filtered on read, deleted on write and startup.
10. **Why `to_thread`?** SQLite calls block.
11. **What is WAL?** Writes go to a separate log, so readers are not blocked.
12. **How are identical requests merged?** One task per key.
13. **Why no lock there?** No `await` between check and create on one event loop.
14. **What does `shield` do?** Protects the shared task from one caller's cancellation.
15. **What makes a response invalid?** No non-blank text at the expected place.
16. **Why not retry 401?** It will fail again.
17. **Timeout or deadline?** One attempt, or all attempts.
18. **How are network tests written?** `httpx.MockTransport`.
19. **Why validate without trimming?** Indentation is part of the question.
20. **Is 97% coverage proof of correctness?** No. It shows lines ran, not that every case is right.

### 10 system design questions
1. **Three instances?** Shared limits and in-flight state in Redis, shared database.
2. **10,000 clients?** Hashed keys in a database, looked up by prefix.
3. **Key rotation without restart?** Keys in a database with expiry.
4. **Second provider?** An adapter per provider, one result type.
5. **Budgets?** Price table and atomic counters.
6. **Streaming?** Server-sent events; cache only completed valid answers.
7. **Semantic cache?** Embeddings and thresholds, with wrong-match risk.
8. **Safe prompt rollout?** Version, evaluate, release gradually.
9. **Large logs?** Partition, aggregate, expire.
10. **Monitoring?** Error rate, p95, fallback rate, tokens, limit refusals.

### 10 hard questions
1. **Why is the new version slower?** Probably thread and task overhead; not profiled yet.
2. **Was the change worth it?** It buys correctness and safety; measure on real traffic.
3. **Both models down?** 502 within about the deadline.
4. **Same prompt, two clients?** Two model calls, by design.
5. **Client leaves mid-request?** The shared task finishes and may still use tokens.
6. **A stolen key?** Usable until removed; limited by rate limits.
7. **Can caches still be stale?** Yes, for facts that change within the TTL, or if the provider changes a model behind the same name.
8. **Database down?** `/chat` can still answer; statistics are lost.
9. **Limiter after restart?** Resets.
10. **Is it production-ready?** No, and say why from section 12.

## 15. Summary

AI Gateway is a FastAPI prototype in front of Gemini models with client API keys, per-client and global rate limits, an exact-match cache isolated per client, response validation with backup-model fallback, a request deadline, sharing of identical in-flight requests, SQLite logging, a dashboard and a keyword quality check. 91 automated tests pass with faked model calls.

**Resume draft** (after you have run it live and can explain it):

> **AI Gateway** | Python, FastAPI, SQLite, httpx
> - Built an LLM gateway with API-key authentication, rate limiting, caching and backup-model fallback.
> - Fixed cache-isolation, rate-limit bypass and response-validation defects, with 91 automated tests (97% line coverage).
