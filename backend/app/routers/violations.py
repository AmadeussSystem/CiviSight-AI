"""
  GET   /api/violations                       — List flagged violations, filterable by camera/type/status.
  GET   /api/violations/{event_id}             — Full violation details.
  PATCH /api/violations/{event_id}/review      — Verify or reject a flagged violation (Reviewer role, UC-03).
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ViolationRecord, PlateEvidence
from app.schemas import ViolationOut, ViolationReviewRequest
from app.auth import require_role

router = APIRouter(prefix="/api/violations", tags=["violations"])


@router.get("", response_model=list[ViolationOut])
def list_violations(
    camera_id: Optional[str] = None,
    violation_type: Optional[str] = None,
    review_status: Optional[str] = None,
    db: Session = Depends(get_db),
    _user=Depends(require_role("operator", "reviewer", "admin")),
):
    query = db.query(ViolationRecord).options(joinedload(ViolationRecord.evidence))
    if camera_id:
        query = query.filter(ViolationRecord.camera_id == camera_id)
    if violation_type:
        query = query.filter(ViolationRecord.violation_type == violation_type)
    if review_status:
        query = query.join(PlateEvidence).filter(PlateEvidence.review_status == review_status)
    return query.order_by(ViolationRecord.event_timestamp.desc()).all()


@router.get("/{event_id}", response_model=ViolationOut)
def get_violation(
    event_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_role("operator", "reviewer", "admin")),
):
    record = (
        db.query(ViolationRecord)
        .options(joinedload(ViolationRecord.evidence))
        .filter(ViolationRecord.event_id == event_id)
        .first()
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Violation not found")
    return record


@router.patch("/{event_id}/review", response_model=ViolationOut)
def review_violation(
    event_id: str,
    payload: ViolationReviewRequest,
    db: Session = Depends(get_db),
    _user=Depends(require_role("reviewer", "admin")),
):
    record = (
        db.query(ViolationRecord)
        .options(joinedload(ViolationRecord.evidence))
        .filter(ViolationRecord.event_id == event_id)
        .first()
    )
    if record is None or record.evidence is None:
        raise HTTPException(status_code=404, detail="Violation or evidence not found")

    record.evidence.review_status = payload.review_status
    if payload.corrected_plate_text:
        record.evidence.plate_text = payload.corrected_plate_text

    db.commit()
    db.refresh(record)
    return record
