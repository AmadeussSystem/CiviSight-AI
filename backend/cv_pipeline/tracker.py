"""
Lightweight multi-frame vehicle tracker.

Assigns a stable `track_id` to each detection across adjacent frames using
IOU (Intersection-over-Union) matching — a standard, dependency-free
technique well suited to a short-horizon traffic-camera demo (no Kalman
filter / re-ID needed for the project's scope). This satisfies the report's
"Multi-Frame Vehicle Tracking" functional requirement (FR-3) and the
WB-02 duplicate-event-suppression test case.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional

from cv_pipeline.detector import Detection


def iou(box_a: List[float], box_b: List[float]) -> float:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    inter_x1, inter_y1 = max(ax1, bx1), max(ay1, by1)
    inter_x2, inter_y2 = min(ax2, bx2), min(ay2, by2)
    inter_w, inter_h = max(0.0, inter_x2 - inter_x1), max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h

    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter_area
    return inter_area / union if union > 0 else 0.0


@dataclass
class TrackedObject:
    track_id: int
    class_name: str
    bbox: List[float]
    confidence: float
    frames_since_seen: int = 0
    # Running history of y-center positions, used by the red-light rule to
    # detect a stop-line crossing direction.
    y_center_history: List[float] = field(default_factory=list)


class IouTracker:
    def __init__(self, iou_threshold: float = 0.3, max_frames_missing: int = 5):
        self.iou_threshold = iou_threshold
        self.max_frames_missing = max_frames_missing
        self._tracks: Dict[int, TrackedObject] = {}
        self._next_id = 1

    def update(self, detections: List[Detection]) -> List[TrackedObject]:
        unmatched_detections = list(detections)
        matched_track_ids = set()

        for track_id, track in list(self._tracks.items()):
            best_match: Optional[Detection] = None
            best_iou = 0.0
            for det in unmatched_detections:
                if det.class_name != track.class_name:
                    continue
                score = iou(track.bbox, det.bbox)
                if score > best_iou:
                    best_iou = score
                    best_match = det

            if best_match is not None and best_iou >= self.iou_threshold:
                track.bbox = best_match.bbox
                track.confidence = best_match.confidence
                track.frames_since_seen = 0
                y_center = (best_match.bbox[1] + best_match.bbox[3]) / 2
                track.y_center_history.append(y_center)
                unmatched_detections.remove(best_match)
                matched_track_ids.add(track_id)
            else:
                track.frames_since_seen += 1

        # Drop stale tracks
        for track_id in list(self._tracks.keys()):
            if self._tracks[track_id].frames_since_seen > self.max_frames_missing:
                del self._tracks[track_id]

        # New tracks for unmatched detections
        for det in unmatched_detections:
            y_center = (det.bbox[1] + det.bbox[3]) / 2
            self._tracks[self._next_id] = TrackedObject(
                track_id=self._next_id,
                class_name=det.class_name,
                bbox=det.bbox,
                confidence=det.confidence,
                y_center_history=[y_center],
            )
            self._next_id += 1

        return [t for t in self._tracks.values() if t.frames_since_seen == 0]
