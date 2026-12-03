"""
POST /api/challans/prepare/{event_id} — Generate a structured challan-ready
JSON payload for a verified event (Reviewer role).
GET  /api/challans/{event_id}/pdf     — Render an official-format demo challan PDF.
"""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ViolationRecord
from app.schemas import ChallanOut
from app.auth import require_role
from app.challan_pdf import generate_challan_pdf

router = APIRouter(prefix="/api/challans", tags=["challans"])


def _generate_challan_ref() -> str:
    return f"CHN-{secrets.token_hex(4).upper()}"


@router.post("/prepare/{event_id}", response_model=ChallanOut)
def prepare_challan(
    event_id: str,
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

    if record.evidence.review_status != "verified":
        raise HTTPException(
            status_code=400,
            detail="Only verified events can be converted to a challan-ready record.",
        )

    if not record.evidence.challan_ref:
        record.evidence.challan_ref = _generate_challan_ref()
        db.commit()

    return ChallanOut(
        event_id=record.event_id,
        challan_ref=record.evidence.challan_ref,
        camera_id=record.camera_id,
        violation_type=record.violation_type,
        plate_text=record.evidence.plate_text,
        event_timestamp=record.event_timestamp,
        status="challan_ready",
    )


@router.get("/{event_id}/pdf")
def download_challan_pdf(
    event_id: str,
    db: Session = Depends(get_db),
    _user=Depends(require_role("operator", "reviewer", "admin")),
):
    record = (
        db.query(ViolationRecord)
        .options(joinedload(ViolationRecord.evidence), joinedload(ViolationRecord.camera))
        .filter(ViolationRecord.event_id == event_id)
        .first()
    )
    if record is None or record.evidence is None:
        raise HTTPException(status_code=404, detail="Violation or evidence not found")

    if not record.evidence.challan_ref:
        raise HTTPException(status_code=400, detail="Challan not yet prepared")

    pdf_bytes = generate_challan_pdf(
        violation_record=record,
        evidence=record.evidence,
        camera=record.camera,
        challan_ref=record.evidence.challan_ref,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{record.evidence.challan_ref}.pdf"'
        },
    )
