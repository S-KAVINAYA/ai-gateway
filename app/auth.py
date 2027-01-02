"""Password protection for the dashboard pages. /chat uses API keys instead (clients.py)."""
import base64
import secrets

from fastapi import Request
from fastapi.responses import PlainTextResponse

from app import config


def _password_matches(header: str) -> bool:
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        _, _, password = base64.b64decode(encoded).decode().partition(":")
    except ValueError:
        return False
    return secrets.compare_digest(password.encode(), config.APP_PASSWORD.encode())


async def require_password(request: Request, call_next):
    if request.url.path in ("/hello", "/chat"):  # open health check; /chat checks API keys
        return await call_next(request)
    if not config.APP_PASSWORD:
        if config.ON_RENDER:  # never run open on a public server
            return PlainTextResponse("Set APP_PASSWORD first.", status_code=503)
        return await call_next(request)
    if _password_matches(request.headers.get("authorization", "")):
        return await call_next(request)
    return PlainTextResponse("Password required", status_code=401, headers={"WWW-Authenticate": "Basic"})
