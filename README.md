# AI Gateway (Stage 5)

Forwards questions to an AI model, retries temporary failures, uses a backup model and logs time, tokens and failures. Limits requests per user and caches repeated questions.

## Folder layout
    ai-gateway/
      app/
        __init__.py   marks app as a Python package (empty)
        main.py       web server and URLs
        llm.py        calls the AI model
        database.py   saves request logs
        config.py     reads settings
      tests/
        test_app.py   automatic test
      .env.example    settings template
      .gitignore      files Git must not upload
      requirements.txt

## Setup on Windows (Command Prompt)
1. Install Python from python.org and tick "Add python.exe to PATH".
2. Extract the zip. Open the folder that directly contains `app`, type `cmd` in the address bar and press Enter.
3. Run one line at a time:

       python -m venv venv
       venv\Scripts\activate
       pip install -r requirements.txt
       copy .env.example .env
       python -m uvicorn app.main:app --reload

4. Open http://127.0.0.1:8000/docs, choose POST /chat, click "Try it out", then "Execute".
5. Open http://127.0.0.1:8000/stats to see the log summary.

## Use a real model (optional)
Create a key in Google AI Studio, put it after `LLM_API_KEY=` in `.env`, then stop the server (Ctrl+C) and start it again.
Never share or upload `.env`. If the model name is rejected, pick a current one from Google's docs.

## Run the test
    python -m pytest

## Quality check (uses your API key)
    python -m evals.run --save-baseline
    python -m evals.run

## Dashboard
Start the server and open http://127.0.0.1:8000/
