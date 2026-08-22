from fastapi import FastAPI
from src.routes.triage import router as triage_router

app = FastAPI(
    title="LLM Support Triage API — FlyRank AI Track (Week 7)",
    description="A robust, production-grade LLM endpoint that validates input, queries an OpenAI-compatible model, enforces strict Pydantic schemas, logs costs, and handles retries gracefully.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(triage_router)


@app.get("/", tags=["General"])
def read_root():
    return {
        "name": "LLM Support Triage API",
        "version": "1.0",
        "status": "online",
        "endpoints": ["/triage", "/health", "/docs"],
    }


@app.get("/health", tags=["General"])
def read_health():
    return {"status": "ok"}
