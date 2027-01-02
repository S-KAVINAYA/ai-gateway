# AI Gateway: Technical Documentation

Source audited: `github.com/S-KAVINAYA/ai-gateway`, commit `020c8d7` ("Stage 6: password, load test, README").

**Status labels:** ✅ Implemented · ◐ Partial or prototype · ❌ Not implemented

This is a learning prototype. It is not production-ready.

## 1. Project overview

**Purpose.** A small HTTP service between a client and a large language model (LLM). Handling failures, repeated questions, request limits and logging in one place means each client application does not have to.

**Intended users.** Developers adding LLM features to an application. It has no real users yet; all traffic so far is the author's own testing.

| Capability | Status | Where |
|---|---|---|
| Forward a question to an LLM | ✅ | `app/llm.py` |
| Retry and backup model | ✅ (backup never observed against the live API) | `llm.ask_model` |
| Switching between providers | ❌ Both models use one base URL and key | |
| Rate limiting | ◐ In memory, unverified user ID | `app/limiter.py` |
| Response caching | ◐ Exact match | `app/cache.py` |
| Token logging | ✅ | `app/database.py` |
| Cost calculation | ❌ | |
| Password protection | ◐ One shared password | `app/auth.py` |
| Per-user accounts and authorization | ❌ | |
| Personal data masking | ❌ | |
| Quality check | ◐ Manual, 10 keyword cases | `evals/run.py` |
| Dashboard | ✅ | `app/static/index.html` |
| Streaming, conversation history | ❌ | |

## 2. Technology stack

| Technology | Use | Why | Trade-off |
|---|---|---|---|
| Python | All server code | Common in AI work | One process uses one core for Python code |
| FastAPI, Pydantic | API and validation | Async support, automatic `/docs` | Blocking calls inside `async def` stall the server |
| Uvicorn | ASGI server | Standard for FastAPI | Run here as a single process |
| httpx | Calls to the model | Async client | A new client per call, so no connection reuse |
| SQLite | Request log and cache | No setup on Windows | One writer at a time, local file only |
| In-memory `deque` | Rate limit | Simple | Lost on restart, not shared between instances |
| python-dotenv | Configuration | Keeps secrets out of code | Plain text file on disk |
| HTML, CSS, JavaScript | Dashboard | No build step | Manual DOM code |
| pytest | Tests | Simple fixtures | Listed with runtime dependencies |
| Gemini, OpenAI-compatible endpoint | Models | Request format is portable | Only tested with Gemini |

**Infrastructure.** Runs locally. Render deployment is described in section 11 but has **not been verified**. Redis, PostgreSQL and Docker were discussed during planning and are **not used**. `requirements.txt` does not pin versions.

## 3. Architecture

```mermaid
flowchart LR
    B[Browser or API client] --> A[auth.require_password]
    A --> M[main.py routes]
    M --> L[limiter.check]
    M --> C[cache.get and put]
    M --> P[llm.ask_model]
    M --> D[database.py]
    C --> S[(SQLite file)]
    D --> S
    P --> G[Gemini API]
    E[evals/run.py] --> P
```

| Component | Responsibility |
|---|---|
| `auth.require_password` | HTTP middleware. Checks Basic authentication on every path except `/hello` |
| `main.chat` | Runs the request flow |
| `limiter.check` | Sliding 60-second window per `x-user-id` |
| `cache.get`, `cache.put` | Hash lookup with expiry |
| `llm.ask_model`, `llm._call` | Retry, fallback, provider request |
| `database.*` | Log rows and summary queries |
| `config` | Reads settings once, at import |

All communication is in-process function calls, except HTTPS to the model provider.

```mermaid
sequenceDiagram
    participant U as Client
    participant G as Gateway
    participant DB as SQLite
    participant M as Model API
    U->>G: POST /chat
    G->>G: password check, validation, rate limit
    G->>DB: cache lookup
    alt cache hit
        G->>DB: log cached=1
        G-->>U: saved reply
    else cache miss
        G->>M: main model, retry if temporary
        opt main model failed
            G->>M: backup model, retry if temporary
        end
        alt success
            G->>DB: store cache and log
            G-->>U: reply
        else all attempts failed
            G->>DB: log success=0
            G-->>U: 502
        end
    end
```

**External dependency:** the model provider.

**Failure points:** provider outage or quota; one API key and base URL shared by both models; the SQLite file (an error there turns a request into a 500, even after a successful model call); the single server process.

## 4. Feature implementation

### Model integration
`llm._call` sends `POST {LLM_BASE_URL}/chat/completions` with a Bearer key, a system message (`SYSTEM_PROMPT`), the user message and, if set, `reasoning_effort`. It reads `choices[0].message.content` and `usage.total_tokens`. With no API key, or `MOCK_MODE=1`, `ask_model` returns a mock reply.

### Retry and fallback
Models are tried in order: `LLM_MODEL`, then `LLM_BACKUP_MODEL`. Each gets `1 + LLM_RETRIES` attempts.

| Result | Action |
|---|---|
| 429, 500, 502, 503, 504 | Retry, then next model |
| Timeout or network error (`httpx.TransportError`) | Retry, then next model |
| 400, 401, 403 | Stop immediately |
| Other HTTP errors, such as 404 | Next model, no retry |
| Unexpected response shape | **Not handled**: no retry or fallback, returns 502 |

The wait before retry *n* (from 0) is `2**n` seconds. With one retry that is 1 second, so "exponential backoff" only becomes visible with more retries. There is no random jitter, and `Retry-After` from the provider is ignored.

**Worst case with defaults:** 4 attempts × 60 s + 2 s of waiting = about 242 s. The httpx timeout applies to each network operation rather than the whole call, so it can be longer. There is no overall deadline or circuit breaker.

### Request and response processing
`ChatRequest.message` must be 1 to 4000 characters. Whitespace-only text is accepted (confirmed). A provider reply with `null` content returns 200 with `"reply": null` and is logged as success (confirmed).

### Rate limiting
`limiter._history` maps a user ID to a `deque` of timestamps. Entries older than 60 s are removed; if `RATE_LIMIT_PER_MINUTE` remain, the request gets 429 with `Retry-After`. Cache hits and failed requests count too.

The ID comes from the client, so changing it bypasses the limit (confirmed). Old IDs are never removed, so memory can grow without bound.

### Token tracking
Provider `total_tokens` is stored for each successful call. Tokens spent by failed or timed-out attempts are unknown and not counted. `tokens_saved` is the token count of the original answer, added on each cache hit, so it is an estimate. No prices are stored and **no cost is calculated**.

### Caching
Key: SHA-256 of `LLM_MODEL | SYSTEM_PROMPT | message`, with runs of whitespace collapsed. Lifetime: `CACHE_TTL_SECONDS` (3600). Mock and empty replies are not stored.

Known problems:
- **Collapsing whitespace is unsafe for code.** Two Python snippets that differ only in indentation share a key (confirmed).
- The cache is shared by all users.
- A backup model's answer is stored under the main model's key.
- `reasoning_effort` and base URL are not part of the key.
- Expired rows are never deleted.

### User identification and access control
`x-user-id` (default `guest`, maximum 50 characters) is a label, not an identity. `auth._password_matches` decodes the Basic header, ignores the username and compares the password with `secrets.compare_digest`. With no password set, the app is open locally and returns 503 when the `RENDER` environment variable exists (except `/hello`). There are no roles.

### Personal information protection
❌ **Not implemented.** Messages go to the provider unchanged. Replies are stored unencrypted in the `cache` table. Questions are stored only as part of a hash, but replies can repeat personal details.

### Quality evaluation
`evals/run.py` asks each question in `cases.json` with the backup disabled. `is_correct` requires one word from every group to appear as a substring. The score is compared with `baseline.json`. Exit codes: 0 passed, 1 score dropped, 2 incomplete or not configured.

Limits: keyword matching can pass wrong answers; 10 easy cases; one run each although output varies; the baseline's model name is saved but not compared; the command is not connected to CI or deployment, so it blocks nothing automatically.

### Logging and monitoring
One database row per successful, cached or failed request. Rate-limited, unauthorized and invalid requests are not logged. A failed row names the main model even if the backup was tried; the `error` column lists the attempts. The error is not printed to the console. There are no alerts, metrics export or request IDs.

## 5. API

Authentication: HTTP Basic (any username) on all paths below except `/hello`, when `APP_PASSWORD` is set.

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
curl -u user:YOUR_PASSWORD http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" -H "x-user-id: demo" \
  -d '{"message": "What is a queue?"}'
```

PowerShell:

```powershell
curl.exe -u user:YOUR_PASSWORD http://127.0.0.1:8000/chat -H "Content-Type: application/json" -d '{\"message\": \"What is a queue?\"}'
```

Response (illustrative values):

```json
{"reply": "...", "model": "gemini-3.5-flash-lite", "latency_ms": 1800,
 "tokens": 60, "attempts": 1, "cached": false}
```

`GET /stats` fields: `total`, `failed`, `cache_hits`, `avg_model_latency_ms`, `avg_cache_latency_ms`, `total_tokens`, `tokens_saved`.

`GET /dashboard`: `{"models": [{"model", "count"}], "recent": [{"created_at", "model", "latency_ms", "total_tokens", "success", "cached"}]}`.

| Code | Meaning |
|---|---|
| 401 | Missing or wrong password |
| 422 | Invalid message or user ID too long |
| 429 | Rate limit; see `Retry-After` |
| 502 | Model call failed |
| 503 | On Render without `APP_PASSWORD` |
| 500 | Unhandled error, for example a database failure |

## 6. Database

Two independent tables in one SQLite file (`DB_PATH`). There are no relationships or foreign keys.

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
    }
    cache {
        TEXT key PK
        TEXT reply
        TEXT model
        INTEGER tokens
        REAL saved_at
    }
```

- `created_at` defaults to `CURRENT_TIMESTAMP` (UTC). `cached` and `tokens_saved` default to 0. There are no other constraints and no extra indexes.
- **Migration:** `database.init_db` runs at startup, reads `PRAGMA table_info` and adds missing columns. There is no schema version or rollback.
- `cache` is created on first use by `cache._connect`.
- Writes: `log_request` inserts; `cache.put` uses `INSERT OR REPLACE`. All values are passed as query parameters.
- Each operation opens and closes its own connection.

## 7. Engineering concepts

| Concept | In this code | Caveat |
|---|---|---|
| Asynchronous I/O | `await client.post`, `asyncio.sleep` | SQLite calls in `chat` are synchronous and block the event loop |
| Concurrency | One event loop; `/stats` and `/dashboard` run in FastAPI's thread pool | No protection against many identical misses all calling the model |
| Caching | `cache.py`, expiry by age | Exact match only |
| Retry | `llm.ask_model` | No jitter or overall deadline |
| Timeout | `httpx.AsyncClient(timeout=...)` | Per operation |
| Fault tolerance | Backup model | Same provider and key |
| Rate limiting | Sliding window log | Single process, bypassable |
| Idempotency | ❌ None | A client retry can call the model again |
| Security | Password, validation, parameter queries, `textContent` in the dashboard | See section 10 |
| Consistency | Each write is one transaction | Cache write and log write are separate, so one can succeed alone |

## 8. Testing

```bash
python -m pytest
```

To measure coverage:

```bash
pip install pytest-cov
python -m pytest --cov=app --cov=evals --cov-report=term-missing
```

**Result while preparing this document** (commit `020c8d7`, Linux, Python 3.13.18): **9 passed**, 1 deprecation warning. Line coverage of `app` and `evals`: **84%**.

| File | Coverage | Main gap |
|---|---|---|
| `app/llm.py` | 56% | Real `_call` and HTTP status handling |
| `evals/run.py` | 78% | Error and baseline edge cases |
| `app/auth.py` | 92% | Malformed headers |
| `app/main.py` | 94% | 502 path |

On the author's Windows laptop (Python 3.14.6), the earlier 6-test version passed. A 9-test run there has not been reported.

| Type | Present |
|---|---|
| Unit | Scoring |
| Integration and API | Chat, fallback, cache, limit, migration, dashboard, password |
| Security | Wrong or missing password, closed public server |
| Untested | 4xx/5xx retry rules, timeout settings, cache expiry, limit window expiry, database failure, malformed provider reply, browser interaction |

Model calls are faked in tests, so they do not prove the live API works.

## 9. Performance

### Load test (gateway only, mock replies)
`loadtest.py`: 500 `POST /chat` requests, 20 at a time, unique messages and user IDs. Each request misses the cache, gets a mock reply and writes one log row.

| Environment | Errors | Throughput | p50 | p95 |
|---|---|---|---|---|
| Author's Windows laptop | 0 | 56 req/s | 342 ms | 386 ms |
| Linux cloud workspace | 0 | 549 req/s | 28 ms | 83 ms |

One run each. Hardware was not recorded. The load generator ran on the same machine. The Linux run was on the same stage 6 code before it was pushed. The cause of the difference has not been investigated. These figures say nothing about model capacity.

### Live observations (author's own testing)
| Observation | Value | Sample |
|---|---|---|
| `gemini-3.8-flash`, long answer | 85.8 s, 1490 tokens | 1 |
| Same question after shorter prompt and low reasoning | 17.8 s, 195 tokens | 1 |
| `gemini-3.5-flash-lite` | 1.9 s, 65 tokens | 1, different question |
| Cache hits | 26 to 94 ms | A handful |
| Average successful model call at one dashboard snapshot | 20.2 s | Mixed models and settings |
| Quality score, normal prompt | 10/10 | 1 run |
| Quality score, "Reply with one word only." | 6/10, flagged | 1 run |

These are not controlled comparisons.

**Provider failures seen:** 503 and read timeouts on `gemini-3.8-flash` during an evaluation run. The author changed `LLM_MODEL` by hand and the next run completed. This was **not** automatic fallback: the evaluation disables the backup.

**Not measured:** meaningful cache hit ratio (a snapshot showed 5 of 13, all self-testing), cost, recovery time, CPU and memory, behaviour of the deployed service.

## 10. Security

| Area | Current state |
|---|---|
| API key | In `.env` or host environment; `.env` is in `.gitignore` and not in the audited files. Git history was not scanned for secrets |
| Authentication | Shared password, Basic scheme |
| Authorization | None |
| Validation | Message and user ID length |
| Injection | SQL parameters; dashboard uses `textContent` |
| Transport | Local use is plain HTTP, so the password is not encrypted in transit |

**Vulnerabilities and limits**
1. No limit on password guessing (20 wrong attempts all returned 401 with no delay or lockout).
2. Rate limit bypass by changing `x-user-id`, which can exhaust the API quota.
3. Memory growth from many user IDs.
4. No personal data masking, and cached replies are shared.
5. No prompt-injection defence.
6. Provider error details are stored in the database.
7. No security headers or audit log.

## 11. Installation and execution

**Prerequisites:** Python 3 (used with 3.13 and 3.14), Git, and a Gemini API key for real answers.

```
ai-gateway/
  app/      main.py auth.py cache.py config.py database.py limiter.py llm.py static/index.html
  evals/    run.py cases.json baseline.json
  tests/    conftest.py test_app.py test_evals.py
  docs/     dashboard.png
  loadtest.py  requirements.txt  .env.example  README.md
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

**Variables:** `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_BACKUP_MODEL`, `LLM_TIMEOUT`, `LLM_RETRIES`, `LLM_REASONING_EFFORT`, `DB_PATH`, `RATE_LIMIT_PER_MINUTE`, `CACHE_TTL_SECONDS`, `APP_PASSWORD`, `MOCK_MODE`. `RENDER` is set by the host.

**Quality check** (real API calls):

```
python -m evals.run --save-baseline
python -m evals.run
```

**Load test:** in a second terminal set `MOCK_MODE=1` and `DB_PATH=loadtest.db`, start Uvicorn on port 8001, then run `python loadtest.py` in the first.

**Deployment on Render (not yet verified):** create a Web Service from the repository; build `pip install -r requirements.txt`; start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; set the API key, models and `APP_PASSWORD`. Render's free plan sleeps when idle and does not keep local files, so logs and cache are lost.

## 12. Limitations and known issues

**Bugs**
- Cache key ignores indentation and line breaks.
- `null` model content is returned and logged as success.
- Malformed provider responses skip retry and fallback.
- Blank messages are accepted.

**Architecture and scale:** blocking SQLite on the event loop; in-memory limiter; single instance; a new HTTP client per call; no request deadline; log table grows forever.

**Technical debt:** unpinned dependencies; settings and `SYSTEM_PROMPT` are module globals that `evals` changes at run time; no CI; no structured logging.

**Incomplete:** cost tracking, data masking, real users, multiple providers, automatic deployment gate.

## 13. Future improvements

**Essential**
1. Keep whitespace in the cache key.
2. Treat empty or malformed replies as failures that trigger fallback.
3. Reject blank messages.
4. Add an overall request deadline and reuse one `httpx.AsyncClient`.
5. Move database calls off the event loop, then load test again.
6. Limit login attempts and add a global quota.

**Advanced**
- Per-user API keys; Redis for limits and cache; PostgreSQL with migrations.
- Circuit breaker, jitter and `Retry-After` support.
- A second provider; streaming.
- Cost per request from a price table.
- 50+ evaluation cases run in CI.

**Enterprise**
- Teams, roles and budgets; personal data masking; audit logs.
- Metrics, tracing and alerts; several instances behind a load balancer.
- Secret manager and data retention rules.

## 14. Interview preparation

### Design decisions
| Decision | Gain | Cost |
|---|---|---|
| Gateway as a separate service | One place for reliability and logging | Extra hop and failure point |
| SQLite and memory | Easy to run | One instance only |
| Exact-match cache | Predictable | Few hits for reworded questions |
| Retry, then fallback | Survives brief failures | Long worst-case wait |
| Keyword evaluation | Cheap and repeatable scoring | Shallow |

### 20 technical questions
1. **What happens in `/chat`?** Password, validation, limit, cache, model, log, reply.
2. **Why `async def`?** The server can serve others while waiting for the model.
3. **What blocks the event loop?** The SQLite calls.
4. **Which errors are retried?** 429, 500, 502, 503, 504, network errors.
5. **Why not retry 401?** The key will still be wrong.
6. **What does 404 do?** Skips to the backup.
7. **What is the backoff?** `2**retry` seconds; 1 s by default.
8. **How does the limiter work?** Timestamps in a deque, old ones removed.
9. **Why `time.monotonic`?** Clock changes do not affect it.
10. **Why `time.time` in the cache?** Saved times must survive restarts.
11. **What is in the cache key?** Model, prompt, normalised message.
12. **Why hash it?** Fixed-size key; it is not encryption.
13. **Why include the prompt?** Old answers must not survive a prompt change.
14. **What does `compare_digest` prevent?** Timing attacks on the password comparison.
15. **Is Basic auth encrypted?** No. It needs HTTPS.
16. **How is SQL injection prevented?** Query parameters.
17. **How is XSS prevented?** `textContent`.
18. **What does `lifespan` do?** Runs `init_db` at startup.
19. **How do tests avoid the real API?** `monkeypatch` replaces `_call` or `ask_model`.
20. **What are p50 and p95?** Times within which 50% and 95% of requests finished.

### 10 system design questions
1. **Run three instances?** Shared Redis and PostgreSQL.
2. **Handle 1,000 requests/s?** Async database, pooling, more instances, provider quota.
3. **Add a provider?** An adapter per provider with one common result type.
4. **Per-team budgets?** Keys, price table, atomic counters.
5. **Stream replies?** Server-sent events; decide when to cache.
6. **Semantic caching?** Embeddings and a similarity threshold; risk of wrong matches.
7. **Zero-downtime prompt change?** Version prompts, evaluate, roll out gradually.
8. **Store millions of logs?** Partition, aggregate, expire.
9. **Protect private data?** Mask before sending; restrict and encrypt storage.
10. **Monitor health?** Error rate, p95, fallback rate, tokens.

### 10 hard questions
1. **Both models are down?** Up to about four minutes of waiting, then 502.
2. **Why is a backup from the same provider weak?** One outage or key affects both.
3. **A retry after a timeout: any risk?** The first call may still be processed and use quota.
4. **100 identical requests at once?** All can miss and call the model; merge in-flight requests.
5. **Database fails after the model answers?** The user gets 500 and the answer is lost.
6. **Server restarts?** Limits reset; SQLite survives locally but not on Render's free plan.
7. **Can your limiter be bypassed?** Yes, by changing the header.
8. **Can the cache return a wrong answer?** Yes, with indented code.
9. **Does 10/10 prove quality?** No. Ten keyword checks, one run.
10. **Did your fallback ever work in production?** There is no production. It is tested with a simulated timeout only.

## 15. Summary

AI Gateway is a FastAPI prototype that forwards questions to Gemini models with retry and backup-model logic, per-user rate limiting, exact-match caching, SQLite request logging, a dashboard, shared-password protection and a keyword-based quality check. It has 9 passing tests and has not been run as a verified public deployment.

**Resume draft** (use only what you can explain):

> **AI Gateway** | Python, FastAPI, SQLite, httpx
> - Built an LLM gateway with retries, backup-model fallback, response caching and per-user rate limits.
> - Added a 10-case quality check that flagged a bad prompt (score 10/10 to 6/10).
> - Load tested the gateway with mock replies: 500 requests at concurrency 20, 0 errors, 56 requests/s on a laptop.
