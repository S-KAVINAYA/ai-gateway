"""Talks to the AI model: retries temporary failures, then tries a backup model."""
import asyncio

import httpx

from app import config

SYSTEM_PROMPT = "Answer clearly and briefly, in under 150 words unless asked for more."
TEMPORARY_CODES = {429, 500, 502, 503, 504}  # worth retrying
KEY_OR_REQUEST_CODES = {400, 401, 403}  # retrying or switching model will not help


class LLMError(Exception):
    pass


async def _call(model: str, message: str):
    url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": message},
        ],
    }
    if config.LLM_REASONING_EFFORT:
        body["reasoning_effort"] = config.LLM_REASONING_EFFORT

    async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT) as client:
        response = await client.post(url, headers=headers, json=body)
    response.raise_for_status()
    data = response.json()
    reply = data["choices"][0]["message"]["content"]
    tokens = data.get("usage", {}).get("total_tokens", 0)
    return reply, tokens


async def ask_model(message: str):
    """Return (reply_text, total_tokens, model_used, attempts)."""
    if not config.LLM_API_KEY:
        return f"[mock reply] You said: {message}", 0, "mock", 1

    models = [m for m in (config.LLM_MODEL, config.LLM_BACKUP_MODEL) if m]
    errors = []
    attempts = 0
    for model in models:
        for retry in range(config.LLM_RETRIES + 1):
            attempts += 1
            try:
                reply, tokens = await _call(model, message)
                return reply, tokens, model, attempts
            except httpx.HTTPStatusError as error:
                code = error.response.status_code
                errors.append(f"{model}: HTTP {code}")
                if code in KEY_OR_REQUEST_CODES:
                    raise LLMError("; ".join(errors))
                if code not in TEMPORARY_CODES:
                    break  # for example 404: go straight to the next model
            except httpx.TransportError as error:  # timeouts and network problems
                errors.append(f"{model}: {type(error).__name__}")
            if retry < config.LLM_RETRIES:
                await asyncio.sleep(2**retry)
    raise LLMError("; ".join(errors))
