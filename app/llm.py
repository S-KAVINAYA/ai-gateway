"""Talks to the AI model: retries temporary failures, then tries a backup model."""
import asyncio
import time

import httpx

from app import config

SYSTEM_PROMPT = "Answer clearly and briefly, in under 150 words unless asked for more."
TEMPORARY_CODES = {429, 500, 502, 503, 504}  # worth retrying
KEY_OR_REQUEST_CODES = {400, 401, 403}  # retrying or switching model will not help

_client = None     # one shared client, so connections are reused
_transport = None  # tests replace this to fake the network


class LLMError(Exception):
    pass


class InvalidResponse(Exception):
    """The provider answered 2xx, but there is no usable text in the answer."""


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(transport=_transport)
    return _client


async def close_client():
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _parse(response: httpx.Response):
    try:
        data = response.json()
        reply = data["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise InvalidResponse("malformed response")
    if not isinstance(reply, str) or not reply.strip():
        raise InvalidResponse("empty content")
    usage = data.get("usage")
    tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
    return reply, tokens if isinstance(tokens, int) else 0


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

    response = await _get_client().post(url, headers=headers, json=body, timeout=config.LLM_TIMEOUT)
    response.raise_for_status()
    return _parse(response)


async def ask_model(message: str, record: list | None = None):
    """Return (reply_text, total_tokens, model_used, attempts).
    If record is a list, one (model, milliseconds, outcome) is added for every provider call."""
    if not config.LLM_API_KEY:
        return f"[mock reply] You said: {message}", 0, "mock", 1

    models = [m for m in (config.LLM_MODEL, config.LLM_BACKUP_MODEL) if m]
    deadline = time.monotonic() + config.REQUEST_DEADLINE
    errors = []
    attempts = 0
    for position, model in enumerate(models):
        # Share the remaining time, so a slow main model cannot use all of it.
        share = (deadline - time.monotonic()) / (len(models) - position)
        model_deadline = time.monotonic() + share
        for retry in range(config.LLM_RETRIES + 1):
            left = model_deadline - time.monotonic()
            if left <= 0:
                break
            attempts += 1
            started = time.perf_counter()
            outcome = "cancelled"
            try:
                # wait_for limits the whole call; the httpx timeout only limits each network step
                reply, tokens = await asyncio.wait_for(_call(model, message), min(left, config.LLM_TIMEOUT))
                outcome = "ok"
                return reply, tokens, model, attempts
            except InvalidResponse as error:
                outcome = "invalid response"
                errors.append(f"{model}: {error}")
                break  # go to the backup instead of paying for the same bad answer again
            except httpx.HTTPStatusError as error:
                code = error.response.status_code
                outcome = f"HTTP {code}"
                errors.append(f"{model}: HTTP {code}")
                if code in KEY_OR_REQUEST_CODES:
                    raise LLMError("; ".join(errors))
                if code not in TEMPORARY_CODES:
                    break  # for example 404: go straight to the next model
            except (httpx.RequestError, asyncio.TimeoutError) as error:
                outcome = type(error).__name__
                errors.append(f"{model}: {outcome}")
            except Exception as error:
                outcome = type(error).__name__
                raise
            finally:  # runs for every attempt, whatever happened
                if record is not None:
                    record.append((model, int((time.perf_counter() - started) * 1000), outcome))
            if retry < config.LLM_RETRIES:
                pause = 2**retry
                if model_deadline - time.monotonic() <= pause:
                    break
                await asyncio.sleep(pause)
    raise LLMError("; ".join(errors) or "request deadline reached")
