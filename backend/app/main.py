from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router
from app.api.v1.insights import router as insights_router

app = FastAPI(title="Vibe Studio API (skeleton)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(insights_router)


@app.get("/health")
def health():
    return {"status": "ok"}
