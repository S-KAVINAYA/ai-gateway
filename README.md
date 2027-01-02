# AI Gateway

A learning prototype that sits between a client and an LLM (Gemini through its OpenAI-compatible endpoint).

![Dashboard](docs/dashboard.png)

## What it does
- Retries temporary errors, then tries a backup model
- Validates model answers and enforces an overall deadline
- Identifies API clients by key, with per-client and global rate limits
- Caches exact repeat questions per client for one hour, and merges identical requests in progress
- Logs latency, tokens and failures, shown on a dashboard
- Password for the dashboard pages
- Manual quality check against a saved baseline

Not implemented: cost calculation, personal data masking, user accounts, multiple providers, multiple server instances.

## Request flow
```mermaid
flowchart LR
    A[API key] --> B[Validate and rate limit] --> C{Cached or already running?}
    C -- yes --> E[Log and reply]
    C -- no --> D[Model, then backup] --> E
```

## Run (Windows)
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    python -m uvicorn app.main:app --reload

In `.env`, set `CLIENT_API_KEYS=dashboard:YOUR_KEY`. Make a key with:

    python -c "import secrets; print(secrets.token_urlsafe(32))"

Open http://127.0.0.1:8000/ and enter that key in the question box. Without a provider key (`LLM_API_KEY`) it returns mock replies.

Call the API with the header `X-API-Key: YOUR_KEY`.

## Test and evaluate
    python -m pytest
    python -m evals.run --save-baseline
    python -m evals.run

## Measured
- 80 tests pass, 98% line coverage (Linux, Python 3.13, faked model calls)
- Mock load test, same Linux machine, median of 5 runs: 380 req/s after the fixes, 490 req/s before

Small tests, not production benchmarks.

## Known limits
- One server process; limits reset on restart
- Plain-text keys in environment variables
- No personal data masking
- Not yet verified on a public host

Full details: [AI_GATEWAY_DOCUMENTATION.md](AI_GATEWAY_DOCUMENTATION.md)
