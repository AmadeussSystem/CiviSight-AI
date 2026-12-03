"""
Pydantic request/response schemas for the CiviSight AI API.
"""
from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, EmailStr, Field


# ---- Auth -------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = Field(default="operator", pattern="^(operator|reviewer|admin)$")


# ---- Cameras / streams ------------------------------------------------------
class StreamStartRequest(BaseModel):
    camera_id: str
    location_zone: Optional[str] = None
    stream_source: str  # path to video file or RTSP URL
    resolution: Optional[str] = None


class StreamStatus(BaseModel):
    camera_id: str
    is_processing: bool
    current_fps: Optional[float] = None
    frames_processed: int = 0
    last_event_at: Optional[datetime] = None


# ---- Violations / evidence ----------------------------------------------------
class EvidenceOut(BaseModel):
    evidence_id: str
    plate_text: Optional[str] = None
    ocr_confidence: Optional[float] = None
    media_path: str
    review_status: str
    challan_ref: Optional[str] = None

    class Config:
        from_attributes = True


class ViolationOut(BaseModel):
    event_id: str
    camera_id: str
    vehicle_track_id: int
    object_class: str
    bbox_coords: List[float]
    detection_conf: float
    violation_type: str
    event_timestamp: datetime
    evidence: Optional[EvidenceOut] = None

    class Config:
        from_attributes = True


class ViolationReviewRequest(BaseModel):
    review_status: str = Field(pattern="^(verified|rejected|under_review)$")
    corrected_plate_text: Optional[str] = None


class ChallanOut(BaseModel):
    event_id: str
    challan_ref: str
    camera_id: str
    violation_type: str
    plate_text: Optional[str]
    event_timestamp: datetime
    status: str


class AlertOut(BaseModel):
    event_id: str
    camera_id: str
    violation_type: str
    plate_text: Optional[str]
    detection_conf: float
    event_timestamp: datetime
