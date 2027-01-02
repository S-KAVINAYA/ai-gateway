"""API client keys: the server decides who the caller is, based only on the secret key."""
import secrets

from fastapi import Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app import config, limiter

MIN_KEY_LENGTH = 16


def parse(text: str) -> dict:
    """Turn "name:key,name2:key2" into {name: key}. Errors never include a key."""
    clients = {}
    for entry in filter(None, (part.strip() for part in text.split(","))):
        name, _, key = entry.partition(":")
        name, key = name.strip(), key.strip()
        if not name or len(name) > 50 or len(key) < MIN_KEY_LENGTH:
            raise ValueError("CLIENT_API_KEYS entries must be name:key, with keys of 16+ characters")
        if name in clients or key in clients.values():
            raise ValueError("CLIENT_API_KEYS names and keys must be unique")
        clients[name] = key
    return clients


def identify(key: str | None):
    """Return the client's name, or None."""
    supplied = (key or "").encode()
    for name, known in parse(config.CLIENT_API_KEYS).items():
        if secrets.compare_digest(supplied, known.encode()):
            return name
    return None


async def guard_chat(request: Request, call_next):
    """Runs before the request body is read. Only wrong keys are counted, so a
    flood of bad requests can never lock out a client that has a valid key."""
    if request.url.path == "/chat" and parse(config.CLIENT_API_KEYS):
        if identify(request.headers.get("x-api-key")) is None:
            # The connection's address. X-Forwarded-For is deliberately not read here.
            address = request.client.host if request.client else "unknown"
            wait = limiter.auth_failure(address)
            if wait:
                return JSONResponse({"detail": "Too many failed attempts"}, 429, {"Retry-After": str(wait)})
            return JSONResponse({"detail": "Missing or invalid API key"}, 401)
    return await call_next(request)


async def require_client(x_api_key: str | None = Header(None)) -> str:
    """FastAPI dependency: return the client's name, or refuse the request.
    async on purpose: a plain def would be run in a worker thread on every request."""
    if not parse(config.CLIENT_API_KEYS):
        raise HTTPException(503, "No API clients are configured. Set CLIENT_API_KEYS.")
    name = identify(x_api_key)
    if name is None:
        raise HTTPException(401, "Missing or invalid API key")
    return name
