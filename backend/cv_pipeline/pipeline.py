"""
End-to-end orchestrator: Video Input -> Frame Analysis -> Violation Check ->
ANPR -> Evidence & Alert -> Challan Workflow.

This mirrors the Technical Workflow Diagram (synopsis section 12) and the
Sequence Flow in the project report (3.3): Video Frame -> OpenCV Extractor ->
YOLOv8 Detector -> Vehicle Tracker -> Rule Engine (Confirmed) -> ANPR/OCR ->
Evidence Store -> FastAPI Alert -> Operator Dashboard -> Authorized Review.

Can be run standalone (see scripts/run_pipeline.py) or launched by the
/api/streams/start endpoint as a background task.
"""
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import cv2

from app.config import EVIDENCE_DIR, TARGET_ALERT_LATENCY_SECONDS
from app.database import SessionLocal
from app.models import ViolationRecord, PlateEvidence
from cv_pipeline.detector import YoloDetector
from cv_pipeline.tracker import IouTracker
from cv_pipeline.violation_rules import ViolationRuleEngine
from cv_pipeline.anpr import PlateReader
from cv_pipeline.utils import crop_bbox, ensure_min_size, timer


class ViolationPipeline:
    def __init__(self, camera_id: str, video_source: str):
        self.camera_id = camera_id
        self.video_source = video_source

        self.detector = YoloDetector()
        self.tracker = IouTracker()
        self.rule_engine = ViolationRuleEngine()
        self.plate_reader = PlateReader()

        self.is_running = False
        self.current_fps: Optional[float] = None
        self.frames_processed = 0
        self.last_event_at: Optional[datetime] = None

        # De-duplicate: don't raise the same (track_id, violation_type) twice.
        self._raised_events: set[tuple[int, str]] = set()

    def run(self, max_frames: Optional[int] = None):
        self.is_running = True
        cap = cv2.VideoCapture(self.video_source)
        if not cap.isOpened():
            self.is_running = False
            raise RuntimeError(f"Could not open video source: {self.video_source}")

        db = SessionLocal()
        try:
            frame_count = 0
            window_start = time.perf_counter()

            while True:
                ok, frame = cap.read()
                if not ok:
                    break

                with timer() as elapsed:
                    detections = self.detector.detect(frame)
                    tracked = self.tracker.update(detections)
                    violations = self.rule_engine.evaluate(frame, tracked)

                    for v in violations:
                        key = (v.track_id, v.violation_type)
                        if key in self._raised_events:
                            continue  # WB-02: duplicate-event suppression
                        self._raised_events.add(key)
                        self._handle_violation(db, frame, v)

                self.frames_processed += 1
                frame_count += 1

                # Rolling FPS over ~1s windows
                if time.perf_counter() - window_start >= 1.0:
                    self.current_fps = frame_count / (time.perf_counter() - window_start)
                    frame_count = 0
                    window_start = time.perf_counter()

                if max_frames and self.frames_processed >= max_frames:
                    break
        finally:
            cap.release()
            db.close()
            self.current_fps = None
            self.is_running = False

    def _handle_violation(self, db, frame, violation):
        anpr_crop = crop_bbox(frame, violation.bbox)
        plate_result = self.plate_reader.read_plate(anpr_crop)

        evidence_crop = ensure_min_size(crop_bbox(frame, violation.bbox, pad=0.35), min_dim=480)
        event_timestamp = datetime.now(timezone.utc)
        media_filename = f"{self.camera_id}_{violation.track_id}_{int(event_timestamp.timestamp())}.jpg"
        media_path = Path(EVIDENCE_DIR) / media_filename
        cv2.imwrite(str(media_path), evidence_crop)

        record = ViolationRecord(
            camera_id=self.camera_id,
            vehicle_track_id=violation.track_id,
            object_class=violation.class_name,
            bbox_coords=violation.bbox,
            detection_conf=violation.confidence,
            violation_type=violation.violation_type,
            event_timestamp=event_timestamp,
        )
        db.add(record)
        db.flush()  # assigns record.event_id

        review_status = "new"
        if plate_result.plate_text is None:
            review_status = "under_review"  # UC-02 alternate flow: low/no OCR confidence

        evidence = PlateEvidence(
            event_id=record.event_id,
            plate_text=plate_result.plate_text,
            ocr_confidence=plate_result.confidence,
            media_path=str(media_path),
            review_status=review_status,
        )
        db.add(evidence)
        db.commit()

        self.last_event_at = event_timestamp
        # NFR #2: alert must reach the operator within TARGET_ALERT_LATENCY_SECONDS
        # of event confirmation. In-process DB commit here is effectively
        # instantaneous relative to that budget; the dashboard polls
        # /api/alerts/recent, which reads the just-committed row immediately.
        _ = TARGET_ALERT_LATENCY_SECONDS  # referenced for clarity / future SLA check
