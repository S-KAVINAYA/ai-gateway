# AI Gateway

A service between an app and an AI model that handles failures, repeated questions, limits and quality checks.

![Dashboard](docs/dashboard.png)

## Features
- Retries temporary errors, then tries a backup model
- Per-user request limit and a one-hour answer cache
- Logs latency, tokens and failures, shown on a dashboard
- Quality check that reports failure when a prompt change lowers the score
- Password protection

## How a request flows
    password check -> rate limit -> cache -> model (retry, backup) -> log -> reply

## Observed in local testing
- Cached repeat questions: under 0.1 s, without calling the model
- A "one word only" prompt lowered the quality score from 10/10 to 6/10 and was flagged

These are small tests, not production measurements.

## Run on Windows
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    python -m uvicorn app.main:app --reload

Open http://127.0.0.1:8000/

## Test
    python -m pytest
    python -m evals.run --save-baseline
    python -m evals.run

## Known limits
- User IDs are not verified, and one password is shared
- Rate limit counts are in memory: one server only, reset on restart
- SQLite calls block the server under heavy load
- The quality check uses 10 questions and keyword matching
