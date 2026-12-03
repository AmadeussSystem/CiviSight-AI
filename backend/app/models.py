"""
ORM models matching the database design in the CiviSight AI project report
(Chapter 3.4 - Tables 3.1 to 3.4):
  Users | Camera Metadata | Detection & Violation Records | Plate & Evidence Records
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Float, Integer, DateTime, JSON, ForeignKey
from sqlalchemy.orm import relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    user_id = Column(String(36), primary_key=True, default=_uuid)
    name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="operator")  # operator | reviewer | admin


class Camera(Base):
    __tablename__ = "cameras"

    camera_id = Column(String(32), primary_key=True)          # e.g. "CAM-01"
    location_zone = Column(String(150), nullable=True)
    stream_source = Column(String(255), nullable=False)        # RTSP URL or local video path
    resolution = Column(String(32), nullable=True)              # e.g. "1920x1080"
    created_at = Column(DateTime, default=_now)

    violations = relationship("ViolationRecord", back_populates="camera")


class ViolationRecord(Base):
    __tablename__ = "violation_records"

    event_id = Column(String(36), primary_key=True, default=_uuid)
    camera_id = Column(String(32), ForeignKey("cameras.camera_id"), nullable=False)

    vehicle_track_id = Column(Integer, nullable=False)
    object_class = Column(String(50), nullable=False)          # car | motorcycle | ...
    bbox_coords = Column(JSON, nullable=False)                  # [x1, y1, x2, y2]
    detection_conf = Column(Float, nullable=False)

    violation_type = Column(String(20), nullable=False)        # red_light | no_helmet
    event_timestamp = Column(DateTime, default=_now)

    camera = relationship("Camera", back_populates="violations")
    evidence = relationship("PlateEvidence", back_populates="violation", uselist=False)


class PlateEvidence(Base):
    __tablename__ = "plate_evidence"

    evidence_id = Column(String(36), primary_key=True, default=_uuid)
    event_id = Column(String(36), ForeignKey("violation_records.event_id"), nullable=False)

    plate_text = Column(String(20), nullable=True)
    ocr_confidence = Column(Float, nullable=True)
    media_path = Column(String(255), nullable=False)            # path to snapshot/clip
    review_status = Column(String(20), nullable=False, default="new")  # new|under_review|verified|rejected
    challan_ref = Column(String(64), nullable=True)

    violation = relationship("ViolationRecord", back_populates="evidence")
