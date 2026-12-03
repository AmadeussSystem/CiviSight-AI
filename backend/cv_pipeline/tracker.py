"""
Lightweight multi-frame vehicle tracker with short-horizon re-identification.

Assigns a stable `track_id` to each detection across adjacent frames using
IOU (Intersection-over-Union) matching, plus a short-lived `recently_lost`
re-identification buffer so vehicles that briefly disappear (occlusion,
detection confidence dip, or fast motion) recover their original `track_id`
instead of triggering duplicate violation events. This satisfies the report's
"Multi-Frame Vehicle Tracking" functional requirement (FR-3) and the
WB-02 duplicate-event-suppression test case.
"""
import math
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


@dataclass
class _LostTrack:
    track_id: int
    class_name: str
    bbox: List[float]
    lost_at_frame: int
    y_center_history: List[float] = field(default_factory=list)


class IouTracker:
    def __init__(
        self,
        iou_threshold: float = 0.3,
        max_frames_missing: int = 5,
        recently_lost_ttl: int = 30,
    ):
        self.iou_threshold = iou_threshold
        self.max_frames_missing = max_frames_missing
        self.recently_lost_ttl = recently_lost_ttl
        self._tracks: Dict[int, TrackedObject] = {}
        self._recently_lost: Dict[int, _LostTrack] = {}
        self._frame_index = 0
        self._next_id = 1

    @staticmethod
    def _center_and_diag(bbox: List[float]) -> tuple[float, float, float]:
        cx = (bbox[0] + bbox[2]) / 2.0
        cy = (bbox[1] + bbox[3]) / 2.0
        diag = max(1.0, math.hypot(bbox[2] - bbox[0], bbox[3] - bbox[1]))
        return cx, cy, diag

    def _find_reid_match(self, det: Detection) -> Optional[_LostTrack]:
        dcx, dcy, _ = self._center_and_diag(det.bbox)
        best_lost: Optional[_LostTrack] = None
        best_score = -1.0  # higher is better (IOU, or 1 / (1 + norm_dist))

        for lost in self._recently_lost.values():
            if lost.class_name != det.class_name:
                continue

            overlap = iou(lost.bbox, det.bbox)
            if overlap >= 0.1:
                score = 1.0 + overlap
                if score > best_score:
                    best_score = score
                    best_lost = lost
                continue

            lcx, lcy, diag = self._center_and_diag(lost.bbox)
            dist = math.hypot(dcx - lcx, dcy - lcy)
            frames_since_lost = max(0, self._frame_index - lost.lost_at_frame)
            max_dist = min(3.0 * diag, 1.5 * diag * (1.0 + 0.1 * frames_since_lost))
            if dist <= max_dist:
                score = 1.0 / (1.0 + (dist / diag))
                if score > best_score:
                    best_score = score
                    best_lost = lost

        return best_lost

    def update(self, detections: List[Detection]) -> List[TrackedObject]:
        self._frame_index += 1

        # Expire old entries from recently_lost outside the TTL window
        for lost_id in list(self._recently_lost.keys()):
            if (self._frame_index - self._recently_lost[lost_id].lost_at_frame) > self.recently_lost_ttl:
                del self._recently_lost[lost_id]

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

        # Move stale tracks into the short-lived recently_lost re-ID buffer
        for track_id in list(self._tracks.keys()):
            track = self._tracks[track_id]
            if track.frames_since_seen > self.max_frames_missing:
                self._recently_lost[track_id] = _LostTrack(
                    track_id=track.track_id,
                    class_name=track.class_name,
                    bbox=track.bbox,
                    lost_at_frame=self._frame_index,
                    y_center_history=list(track.y_center_history),
                )
                del self._tracks[track_id]

        # Revive matching recently-lost tracks, or create new tracks
        for det in unmatched_detections:
            y_center = (det.bbox[1] + det.bbox[3]) / 2
            lost_match = self._find_reid_match(det)
            if lost_match is not None:
                del self._recently_lost[lost_match.track_id]
                self._tracks[lost_match.track_id] = TrackedObject(
                    track_id=lost_match.track_id,
                    class_name=det.class_name,
                    bbox=det.bbox,
                    confidence=det.confidence,
                    frames_since_seen=0,
                    y_center_history=lost_match.y_center_history + [y_center],
                )
            else:
                self._tracks[self._next_id] = TrackedObject(
                    track_id=self._next_id,
                    class_name=det.class_name,
                    bbox=det.bbox,
                    confidence=det.confidence,
                    y_center_history=[y_center],
                )
                self._next_id += 1

        return [t for t in self._tracks.values() if t.frames_since_seen == 0]
