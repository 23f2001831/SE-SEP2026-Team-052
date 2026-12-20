"""The Vibe Studio API: every route lives under /api/v1."""

import asyncio
import importlib
import logging
import pkgutil
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

import app.api.v1 as api_v1
from app.core import openapi
from app.core.config import settings
from app.core.crashes import ReadableErrors
from app.core.hardening import BodySizeLimit, SecurityHeaders
from app.db import SessionLocal, engine, get_db
from app.services.publishing import run_scheduler

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(api: FastAPI):
    if settings.is_production:
        for warning in settings.warnings():
            log.warning("Production setting: %s", warning)
    # Tests swap in their own database, so only the real one is checked and published from.
    real_db = get_db not in api.dependency_overrides
    if real_db and "users" not in inspect(engine).get_table_names():
        log.error("The database has no tables yet. Run `alembic upgrade head` (and `python -m app.seed` "
                  "for demo data) in the backend folder, then restart.")
        real_db = False
    scheduler = None
    if real_db and settings.publish_interval_seconds > 0:
        scheduler = asyncio.create_task(run_scheduler(SessionLocal, settings.publish_interval_seconds))
    yield
    if scheduler is not None:
        scheduler.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler


app = FastAPI(
    lifespan=lifespan,
    # Off in production unless DOCS_ENABLED=true; scripts/export_openapi.py still builds the document.
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
    title="Vibe Studio API",
    version="0.4.0",
    description=(
        "AI-assisted multi-channel content with human review.\n\n"
        "**Trying it out**\n\n"
        "1. Seed the demo data first (`python -m app.seed`; see the README). Every demo password is `123456`.\n"
        "2. `POST /api/v1/auth/login` with, for example, `{\"email\": \"creator@demo.dev\", \"password\": "
        "\"123456\"}`.\n"
        "3. Copy `access_token` from the response, press **Authorize** and paste it (the token alone; the "
        "`Bearer ` prefix is added for you).\n"
        "4. Tokens last 30 minutes. After that, 401 says the session expired: sign in again, or swap the "
        "`refresh_token` at `/api/v1/auth/refresh`.\n\n"
        "Roles matter: a Manager briefs each campaign and assigns it to a Creator, the Creator drafts its posts and "
        "sends them for review, an Approver reviews them, and a Manager gives the final sign-off before anything "
        "is scheduled. Managers also run the workspace; the Platform Admin sees only the platform console. A 403 "
        "says which role an action needs; a 404 can also mean the item is in another workspace."
    ),
)

# The last middleware added runs first: CORS wraps everything, so even a 413 from the size limit
# or a crash turned into a 500 reaches the browser with CORS headers it can read.
app.add_middleware(ReadableErrors)
app.add_middleware(BodySizeLimit)
app.add_middleware(SecurityHeaders)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],  # PUT: saving an integration
    allow_headers=["Authorization", "Content-Type", "X-Workspace-Id"],
    expose_headers=["Retry-After", "X-Next-Cursor"],
)

# Every module in app/api/v1 that defines `router` is served, in alphabetical
# order. Adding an endpoint module needs no change here, so parallel PRs
# don't collide on this file.
for info in sorted(pkgutil.iter_modules(api_v1.__path__), key=lambda m: m.name):
    module = importlib.import_module(f"{api_v1.__name__}.{info.name}")
    if hasattr(module, "router"):
        app.include_router(module.router)


@app.get("/health", tags=["health"], summary="Liveness check", openapi_extra={"x-user-stories": []})
def health():
    return {"status": "ok"}


openapi.install(app)
