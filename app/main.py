"""The web server: the URLs your gateway offers."""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import config, database, llm


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    yield


app = FastAPI(title="AI Gateway", lifespan=lifespan)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


@app.get("/hello")
def hello():
    return {"message": "Gateway is running"}


@app.post("/chat")
async def chat(request: ChatRequest):
    start = time.perf_counter()
    model = config.LLM_MODEL if config.LLM_API_KEY else "mock"
    try:
        reply, tokens = await llm.ask_model(request.message)
    except Exception as error:
        latency = int((time.perf_counter() - start) * 1000)
        database.log_request(model, latency, 0, False, str(error)[:500])
        raise HTTPException(status_code=502, detail="The AI model request failed")
    latency = int((time.perf_counter() - start) * 1000)
    database.log_request(model, latency, tokens, True)
    return {"reply": reply, "model": model, "latency_ms": latency, "tokens": tokens}


@app.get("/stats")
def stats():
    return database.get_stats()
