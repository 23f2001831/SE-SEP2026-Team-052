"""The Vibe Studio API: every route lives under /api/v1."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

from app.api.v1 import admin, auth, calendar, campaigns, insights, review, team
from app.core.config import settings
from app.db import engine, get_db

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(api: FastAPI):
    # Tests swap in their own database, so only the real one is checked.
    if get_db not in api.dependency_overrides and "users" not in inspect(engine).get_table_names():
        log.error("The database has no tables yet. Run `alembic upgrade head` (and `python -m app.seed` "
                  "for demo data) in the backend folder, then restart.")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Vibe Studio API",
    version="0.3.0",
    description="AI-assisted multi-channel content with human review. Sign in with /api/v1/auth/login and send "
                "the access token as `Authorization: Bearer <token>`.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (auth, campaigns, review, calendar, insights, team, admin):
    app.include_router(module.router)


@app.get("/health", tags=["health"], summary="Liveness check")
def health():
    return {"status": "ok"}
