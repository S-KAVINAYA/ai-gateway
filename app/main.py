"""The web server: the URLs your gateway offers."""
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import auth, cache, config, database, limiter, llm


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    yield


app = FastAPI(title="AI Gateway", lifespan=lifespan)
app.middleware("http")(auth.require_password)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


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
async def chat(request: ChatRequest, x_user_id: str = Header("guest", max_length=50)):
    # x_user_id is not verified yet. Real login is needed before public use.
    wait = limiter.check(x_user_id)
    if wait:
        raise HTTPException(429, f"Too many requests. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})

    start = time.perf_counter()

    def elapsed():
        return int((time.perf_counter() - start) * 1000)

    hit = cache.get(request.message)
    if hit:
        reply, model, saved = hit
        latency = elapsed()
        database.log_request(model, latency, 0, True, user_id=x_user_id, cached=True, tokens_saved=saved)
        return {"reply": reply, "model": model, "latency_ms": latency, "tokens": 0, "attempts": 0, "cached": True}

    try:
        reply, tokens, model, attempts = await llm.ask_model(request.message)
    except Exception as error:
        database.log_request(config.LLM_MODEL, elapsed(), 0, False, str(error)[:500], user_id=x_user_id)
        raise HTTPException(status_code=502, detail="The AI model request failed")
    latency = elapsed()
    if model != "mock" and reply:
        cache.put(request.message, reply, model, tokens)
    database.log_request(model, latency, tokens, True, user_id=x_user_id)
    return {"reply": reply, "model": model, "latency_ms": latency, "tokens": tokens, "attempts": attempts, "cached": False}


@app.get("/stats")
def stats():
    return database.get_stats()
