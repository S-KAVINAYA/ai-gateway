"""Talks to the AI model. Without an API key it returns a fake (mock) reply."""
import httpx

from app import config


async def ask_model(message: str):
    """Return (reply_text, total_tokens)."""
    if not config.LLM_API_KEY:
        return f"[mock reply] You said: {message}", 0

    url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    body = {"model": config.LLM_MODEL, "messages": [{"role": "user", "content": message}]}

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(url, headers=headers, json=body)
    response.raise_for_status()
    data = response.json()
    reply = data["choices"][0]["message"]["content"]
    tokens = data.get("usage", {}).get("total_tokens", 0)
    return reply, tokens
