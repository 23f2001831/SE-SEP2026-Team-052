import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .api.v1.router import router as v1_router
from .core.config import settings
from .core.limiter import limiter
from .db import engine
from .models import Base
from .scheduler import shutdown_scheduler, start_scheduler


log = logging.getLogger("studio")


@asynccontextmanager
async def lifespan(app: FastAPI):
    problems = settings.unsafe_settings()
    if problems and settings.APP_ENV == "production":
        raise RuntimeError("Refusing to start: " + "; ".join(problems))
    for p in problems:
        log.warning("insecure setting: %s", p)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    start_scheduler()
    yield
    shutdown_scheduler()


app = FastAPI(title="AI Multi-Channel Content Studio", lifespan=lifespan)
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list(),
    # Auth uses bearer tokens, not cookies; credentials only with explicit origins.
    allow_credentials=settings.cors_list() != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(v1_router)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})


@app.get("/", tags=["meta"])
async def root():
    return {"message": "AI Multi-Channel Content Studio API", "docs": "/docs"}


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok"}
