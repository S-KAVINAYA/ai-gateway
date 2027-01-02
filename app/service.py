"""Gets an answer: from the cache, from an identical request already running, or from the model."""
import asyncio
import logging

from app import cache, database, llm

log = logging.getLogger("gateway")
_inflight = {}  # cache key -> task that is producing the answer


async def safely(function, *args, **kwargs):
    """Run blocking database work in a thread. A database problem must not lose a good answer."""
    try:
        return await asyncio.to_thread(function, *args, **kwargs)
    except Exception:
        log.exception("Database operation %s failed", function.__name__)
        return None


async def _produce(key: str, message: str):
    hit = await safely(cache.get, key)
    if hit:
        reply, model, tokens = hit
        return {"reply": reply, "model": model, "tokens": tokens, "attempts": 0, "cached": True}
    calls = []
    try:
        reply, tokens, model, attempts = await llm.ask_model(message, record=calls)
    finally:  # failed requests must be counted too
        if calls:
            await safely(database.log_attempts, calls)
    if model != "mock":
        await safely(cache.put, key, reply, model, tokens)
    return {"reply": reply, "model": model, "tokens": tokens, "attempts": attempts, "cached": False}


def _finished(key, task):
    _inflight.pop(key, None)
    if not task.cancelled():
        task.exception()  # mark as seen, even if every caller disconnected


async def answer(client: str, message: str):
    """Return (result, shared). shared=True means we waited for another identical request."""
    key = cache.make_key(client, message)
    task = _inflight.get(key)
    shared = task is not None
    if task is None:
        # No await between the lookup and this line, so only one task is created per key.
        task = _inflight[key] = asyncio.create_task(_produce(key, message))
        task.add_done_callback(lambda done: _finished(key, done))
    # shield: if one caller disconnects, the others still get the answer
    return await asyncio.shield(task), shared
