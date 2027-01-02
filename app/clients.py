"""API client keys: the server decides who the caller is, based only on the secret key."""
import secrets

from fastapi import Header, HTTPException

from app import config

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


def require_client(x_api_key: str | None = Header(None)) -> str:
    """FastAPI dependency: return the client's name, or refuse the request."""
    clients = parse(config.CLIENT_API_KEYS)
    if not clients:
        raise HTTPException(503, "No API clients are configured. Set CLIENT_API_KEYS.")
    supplied = (x_api_key or "").encode()
    for name, key in clients.items():
        if secrets.compare_digest(supplied, key.encode()):
            return name
    raise HTTPException(401, "Missing or invalid API key")
