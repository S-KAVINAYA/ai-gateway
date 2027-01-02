# AI Gateway

A learning prototype that sits between a client and an LLM (Gemini through its OpenAI-compatible endpoint).

![Dashboard](docs/dashboard.png)

## What it does
- Retries temporary errors, then tries a backup model
- Caches exact repeat questions for one hour
- Limits requests per `x-user-id` (a label, not a verified identity)
- Logs latency, tokens and failures, shown on a dashboard
- Optional shared password
- Manual quality check against a saved baseline

Not implemented: cost calculation, personal data masking, user accounts, multiple providers.

## Request flow
```mermaid
flowchart LR
    A[Password] --> B[Rate limit] --> C{Cached?}
    C -- yes --> E[Log and reply]
    C -- no --> D[Model with retry and backup] --> E
```

## Run (Windows)
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    python -m uvicorn app.main:app --reload

Open http://127.0.0.1:8000/. Without an API key it returns mock replies.

## Test and evaluate
    python -m pytest
    python -m evals.run --save-baseline
    python -m evals.run

## Measured
- 9 tests pass, 84% line coverage (Linux, Python 3.13)
- Mock load test on a Windows laptop: 500 requests, concurrency 20, 0 errors, 56 req/s, p95 386 ms
- A "one word only" prompt lowered the quality score from 10/10 to 6/10

Single runs of a small project, not production benchmarks.

## Known limits
- Cache ignores differences in indentation and line breaks
- Rate limit can be bypassed and resets on restart
- SQLite calls block the server
- Public deployment not yet verified

Full details: [AI_GATEWAY_DOCUMENTATION.md](AI_GATEWAY_DOCUMENTATION.md)
