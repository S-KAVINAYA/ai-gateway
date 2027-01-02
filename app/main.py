"""The web server: the URLs your gateway offers."""
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from app import auth, cache, clients, config, database, limiter, llm, service


@asynccontextmanager
async def lifespan(app: FastAPI):
    clients.parse(config.CLIENT_API_KEYS)  # stop at startup if the setting is wrong
    database.init_db()
    cache.init_cache()
    yield
    await llm.close_client()


app = FastAPI(title="AI Gateway", lifespan=lifespan)
app.middleware("http")(auth.require_password)
app.middleware("http")(clients.guard_chat)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value  # unchanged, so code indentation is kept


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/dashboard")
def dashboard():
    return database.get_dashboard()


@app.get("/hello")
def hello():
    return {"message": "Gateway is running"}


@app.post("/chat")
async def chat(request: ChatRequest, client: str = Depends(clients.require_client)):
    wait = limiter.check(client)
    if wait:
        raise HTTPException(429, f"Too many requests. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})

    start = time.perf_counter()

    def elapsed():
        return int((time.perf_counter() - start) * 1000)

    try:
        result, shared = await service.answer(client, request.message)
    except Exception as error:
        await service.safely(database.log_request, config.LLM_MODEL, elapsed(), 0, False, str(error)[:500], user_id=client)
        raise HTTPException(status_code=502, detail="The AI model request failed")

    latency = elapsed()
    cached = result["cached"]
    shared = shared and not cached
    reused = cached or shared  # no model call was made for this request
    tokens = 0 if reused else result["tokens"]
    await service.safely(
        database.log_request, result["model"], latency, tokens, True, user_id=client,
        cached=cached, coalesced=shared, tokens_saved=result["tokens"] if reused else 0,
    )
    return {"reply": result["reply"], "model": result["model"], "latency_ms": latency, "tokens": tokens,
            "attempts": 0 if reused else result["attempts"], "cached": cached, "shared": shared}


@app.get("/stats")
def stats():
    return database.get_stats()
