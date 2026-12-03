"""
CiviSight AI — FastAPI application entry point.

Run locally:
    uvicorn app.main:app --reload --port 8000

Interactive API docs are then available at http://localhost:8000/docs
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import auth, streams, violations, alerts, challans

app = FastAPI(
    title="CiviSight AI",
    description="AI-driven traffic violation detection, ANPR, and evidence/challan workflow API.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # academic prototype — tighten before any real deployment
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(streams.router)
app.include_router(violations.router)
app.include_router(alerts.router)
app.include_router(challans.router)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok", "service": "CiviSight AI backend"}


@app.get("/api/evidence-preview", tags=["violations"])
def evidence_preview(path: str):
    """Serves a captured evidence image so the dashboard can render it.
    `path` must be a file actually written by the pipeline (data/evidence/...);
    anything else is rejected to avoid exposing arbitrary files."""
    from app.config import EVIDENCE_DIR

    resolved = Path(path).resolve()
    if EVIDENCE_DIR.resolve() not in resolved.parents or not resolved.exists():
        raise HTTPException(status_code=404, detail="Evidence file not found")
    return FileResponse(str(resolved))
