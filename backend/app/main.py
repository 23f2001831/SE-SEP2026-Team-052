import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router
from app.api.v1.review import router as review_router
from app.api.v1.calendar import router as calendar_router
from app.api.v1.insights import router as insights_router
from app.api.v1.team import router as team_router
from app.api.v1.admin import router as admin_router

app = FastAPI(title="Vibe Studio API (skeleton)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(review_router)
app.include_router(calendar_router)
app.include_router(insights_router)
app.include_router(team_router)
app.include_router(admin_router)


@app.get("/health")
def health():
    return {"status": "ok"}
