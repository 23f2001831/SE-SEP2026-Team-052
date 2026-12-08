"""The Vibe Studio API: every route lives under /api/v1."""

import importlib
import logging
import pkgutil
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect

import app.api.v1 as api_v1
from app.core import openapi
from app.core.config import settings
from app.db import engine, get_db

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(api: FastAPI):
    # Tests swap in their own database, so only the real one is checked.
    if settings.is_production:
        for warning in settings.warnings():
            log.warning("Production setting: %s", warning)
    if get_db not in api.dependency_overrides and "users" not in inspect(engine).get_table_names():
        log.error("The database has no tables yet. Run `alembic upgrade head` (and `python -m app.seed` "
                  "for demo data) in the backend folder, then restart.")
    yield


app = FastAPI(
    lifespan=lifespan,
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",  # never guess a response's type (uploaded images, JSON)
    "X-Frame-Options": "DENY",  # the API is never shown inside a frame
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    return response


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
