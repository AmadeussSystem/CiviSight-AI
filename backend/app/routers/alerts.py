"""
GET /api/alerts/recent — Fetch real-time operator alerts for newly confirmed
violations (Operator role).
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ViolationRecord
from app.schemas import AlertOut
from app.auth import require_role

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("/recent", response_model=list[AlertOut])
def recent_alerts(
    limit: int = 20,
    db: Session = Depends(get_db),
    _user=Depends(require_role("operator", "reviewer", "admin")),
):
    records = (
        db.query(ViolationRecord)
        .options(joinedload(ViolationRecord.evidence))
        .order_by(ViolationRecord.event_timestamp.desc())
        .limit(limit)
        .all()
    )
    return [
        AlertOut(
            event_id=r.event_id,
            camera_id=r.camera_id,
            violation_type=r.violation_type,
            plate_text=r.evidence.plate_text if r.evidence else None,
            detection_conf=r.detection_conf,
            event_timestamp=r.event_timestamp,
        )
        for r in records
    ]
