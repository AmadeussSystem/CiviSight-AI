"""
Stream ingestion control:
  POST /api/streams/start   — Start ingestion on an authorized CCTV stream or video file.
  GET  /api/streams/status  — Retrieve active camera status and current processing FPS.

The actual frame-by-frame work happens in cv_pipeline.pipeline.run_pipeline,
launched here as a background task so the HTTP request returns immediately
(matches the "Operator starts stream -> dashboard shows live status" flow in
the operator dashboard UX described in Chapter 4.3 of the project report).
"""
from datetime import datetime, timezone
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Camera
from app.schemas import StreamStartRequest, StreamStatus
from app.auth import require_role
from cv_pipeline.pipeline import ViolationPipeline

router = APIRouter(prefix="/api/streams", tags=["streams"])

# In-memory registry of running pipelines, keyed by camera_id.
# A prototype-scale choice: fine for a single-process academic demo;
# swap for Redis/DB-backed state for multi-worker deployments.
_ACTIVE_PIPELINES: Dict[str, ViolationPipeline] = {}


@router.post("/start", status_code=202)
def start_stream(
    payload: StreamStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _user=Depends(require_role("operator", "admin")),
):
    camera = db.query(Camera).filter(Camera.camera_id == payload.camera_id).first()
    if camera is None:
        camera = Camera(
            camera_id=payload.camera_id,
            location_zone=payload.location_zone,
            stream_source=payload.stream_source,
            resolution=payload.resolution,
        )
        db.add(camera)
        db.commit()
    else:
        camera.stream_source = payload.stream_source

    if payload.camera_id in _ACTIVE_PIPELINES and _ACTIVE_PIPELINES[payload.camera_id].is_running:
        raise HTTPException(status_code=409, detail="Stream already running for this camera")

    pipeline = ViolationPipeline(camera_id=payload.camera_id, video_source=payload.stream_source)
    _ACTIVE_PIPELINES[payload.camera_id] = pipeline
    background_tasks.add_task(pipeline.run)

    return {"camera_id": payload.camera_id, "status": "starting"}


@router.get("/status", response_model=list[StreamStatus])
def stream_status():
    results = []
    for camera_id, pipeline in _ACTIVE_PIPELINES.items():
        results.append(
            StreamStatus(
                camera_id=camera_id,
                is_processing=pipeline.is_running,
                current_fps=pipeline.current_fps,
                frames_processed=pipeline.frames_processed,
                last_event_at=pipeline.last_event_at,
            )
        )
    return results
