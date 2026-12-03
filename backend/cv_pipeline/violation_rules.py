"""
Violation rule engine: red-light stop-line crossing and no-helmet riding
(Chapter 2.3 FR-4, and UC-01 in the project report).

Signal-state detection
-----------------------
Rather than requiring a custom-trained traffic-light classifier (out of
scope for the academic prototype — see synopsis section 1.2 "Out-of-scope"),
the signal state is read from a configured Region-of-Interest (ROI) using an
HSV color heuristic: if the dominant hue in the ROI is red, the signal is
treated as RED; if it is green, GREEN; otherwise UNKNOWN (fail-safe: no
violation is raised on UNKNOWN). This is a standard, lightweight technique
for fixed-camera traffic scenes and keeps the whole pipeline dependency-free
beyond OpenCV. Swap `read_signal_state` for a trained classifier if a
labelled signal dataset becomes available.

Helmet presence
-----------------
Primary signal: custom-trained YOLOv8s detector (`data/models/helmet_detector.pt`,
trained on the CC BY 4.0 Roboflow "Helmet and no helmet rider detection" dataset,
classes `0: With Helmet`, `1: Without Helmet`, `2: licence`; mAP50=0.785 on the
held-out test split). `HelmetClassifier` evaluates a padded rider+head crop around
each detected motorcycle and picks the highest-confidence detection among classes
0 and 1 (ignoring class 2).

Fallback safety net: if neither class 0 nor 1 is detected above the confidence
threshold (or if model weights are unavailable), `has_helmet()` falls back to the
lightweight OpenCV HSV color-patch + Canny edge-density heuristic (`_heuristic_has_helmet`).
"""
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import cv2

from app.config import (
    STOP_LINE_FRACTION,
    SIGNAL_ROI_FRACTION,
    MIN_FRAMES_TO_CONFIRM_RED_LIGHT_CROSSING,
    HELMET_MODEL_WEIGHTS,
    HELMET_CONF_THRESHOLD,
)
from cv_pipeline.tracker import TrackedObject

logger = logging.getLogger(__name__)


@dataclass
class ViolationEvent:
    track_id: int
    class_name: str
    bbox: List[float]
    confidence: float
    violation_type: str  # "red_light" | "no_helmet"


def read_signal_state(frame: np.ndarray) -> str:
    """Classify the traffic light in the configured ROI as red/green/unknown."""
    h, w = frame.shape[:2]
    x1f, y1f, x2f, y2f = SIGNAL_ROI_FRACTION
    x1, y1, x2, y2 = int(x1f * w), int(y1f * h), int(x2f * w), int(y2f * h)
    roi = frame[max(0, y1):max(1, y2), max(0, x1):max(1, x2)]
    if roi.size == 0:
        return "unknown"

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    red_mask = cv2.inRange(hsv, (0, 100, 100), (10, 255, 255)) | cv2.inRange(hsv, (160, 100, 100), (179, 255, 255))
    green_mask = cv2.inRange(hsv, (40, 60, 60), (90, 255, 255))

    red_ratio = float(np.count_nonzero(red_mask)) / red_mask.size
    green_ratio = float(np.count_nonzero(green_mask)) / green_mask.size

    if red_ratio > 0.03 and red_ratio > green_ratio:
        return "red"
    if green_ratio > 0.03 and green_ratio > red_ratio:
        return "green"
    return "unknown"


class HelmetClassifier:
    """Lazy-loading YOLOv8 helmet/no-helmet classifier on rider/head crops."""

    WITH_HELMET_CLASS_ID = 0
    WITHOUT_HELMET_CLASS_ID = 1

    def __init__(
        self,
        weights_path: str = HELMET_MODEL_WEIGHTS,
        conf_threshold: float = HELMET_CONF_THRESHOLD,
    ):
        self.weights_path = weights_path
        self.conf_threshold = conf_threshold
        self._model = None  # lazy-init — loaded once on first use
        self._missing_weights_logged = False

    @property
    def model(self):
        if self._model is None:
            path = Path(self.weights_path)
            if not path.exists():
                if not self._missing_weights_logged:
                    logger.warning(
                        "Helmet classifier weights not found at %s; falling back to heuristic.",
                        path,
                    )
                    self._missing_weights_logged = True
                return None
            from ultralytics import YOLO

            self._model = YOLO(str(path))
        return self._model

    @staticmethod
    def _letterbox_to_training_scale(
        crop: np.ndarray, canvas_size: int = 640, target_box_dim: int = 220
    ) -> np.ndarray:
        """Resize a rider crop preserving aspect ratio to ~training scale and paste
        onto a 640x640 neutral (114) YOLO letterbox canvas (upper-center y_center~0.25)
        so YOLO does not stretch a close crop to fill 640x640."""
        ch, cw = crop.shape[:2]
        scale = min(target_box_dim / max(1, ch), target_box_dim / max(1, cw), 1.5)
        new_w = max(1, int(round(cw * scale)))
        new_h = max(1, int(round(ch * scale)))
        interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        resized = cv2.resize(crop, (new_w, new_h), interpolation=interp)

        canvas = np.full((canvas_size, canvas_size, 3), 114, dtype=np.uint8)
        x0 = max(0, (canvas_size - new_w) // 2)
        y0 = max(0, (canvas_size - new_h) // 2)
        canvas[y0:y0 + new_h, x0:x0 + new_w] = resized
        return canvas

    def predict(self, rider_crop: np.ndarray) -> Tuple[Optional[bool], float]:
        """Return (has_helmet, confidence), or (None, 0.0) if no class 0/1 detection."""
        if rider_crop is None or rider_crop.size == 0:
            return None, 0.0

        yolo = self.model
        if yolo is None:
            return None, 0.0

        letterboxed = self._letterbox_to_training_scale(rider_crop)
        results = yolo.predict(letterboxed, conf=self.conf_threshold, verbose=False)[0]
        best_cls: Optional[int] = None
        best_conf = 0.0

        for box in results.boxes:
            cls_id = int(box.cls[0])
            if cls_id not in (self.WITH_HELMET_CLASS_ID, self.WITHOUT_HELMET_CLASS_ID):
                continue  # ignore class 2 ('licence')
            conf = float(box.conf[0])
            if conf > best_conf:
                best_conf = conf
                best_cls = cls_id

        if best_cls == self.WITH_HELMET_CLASS_ID:
            return True, best_conf
        if best_cls == self.WITHOUT_HELMET_CLASS_ID:
            return False, best_conf
        return None, 0.0


_HELMET_CLASSIFIER: Optional[HelmetClassifier] = None


def _get_helmet_classifier() -> HelmetClassifier:
    global _HELMET_CLASSIFIER
    if _HELMET_CLASSIFIER is None:
        _HELMET_CLASSIFIER = HelmetClassifier()
    return _HELMET_CLASSIFIER


def _extract_rider_crop(frame: np.ndarray, bbox: List[float]) -> np.ndarray:
    """Expand the motorcycle bbox upward/horizontally to include the rider's head
    and shoulders, matching the training dataset's rider+helmet context."""
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
    rx1 = max(0, int(x1 - 0.25 * bw))
    ry1 = max(0, int(y1 - 0.30 * bh))
    rx2 = min(w, int(x2 + 0.25 * bw))
    ry2 = min(h, int(y2 + 0.15 * bh))
    return frame[ry1:ry2, rx1:rx2]


def _heuristic_has_helmet(frame: np.ndarray, bbox: List[float]) -> bool:
    """Fallback OpenCV HSV + edge-density heuristic when the trained helmet model
    has no confident class 0/1 detection on the crop."""
    x1, y1, x2, y2 = [int(v) for v in bbox]
    head_h = max(1, int((y2 - y1) * 0.22))
    head_roi = frame[max(0, y1):max(0, y1) + head_h, max(0, x1):max(1, x2)]
    if head_roi.size == 0:
        return True  # fail open — don't flag on a degenerate crop

    hsv = cv2.cvtColor(head_roi, cv2.COLOR_BGR2HSV)
    h_chan, s_chan, v_chan = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    gray = cv2.cvtColor(head_roi, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 60, 150)
    edge_density = float(np.count_nonzero(edges)) / edges.size

    total_pixels = float(head_roi.shape[0] * head_roi.shape[1])

    # Typical skin-tone hue band in OpenCV HSV (0-50 deg -> 0-25, 340-360 deg -> 170-179)
    # with low-to-moderate saturation; human skin is rarely >0.45 saturated outdoors.
    skin_hue = (h_chan <= 25) | (h_chan >= 170)
    skin_tone_mask = skin_hue & (s_chan >= 20) & (s_chan <= 115) & (v_chan >= 60)

    # Helmet shell signal 1: high-saturation non-skin patch (e.g. red/blue/orange/green
    # helmets). Use higher saturation gate inside the warm hue band so saturated red/orange
    # helmets count while skin tones do not.
    high_sat_helmet_mask = (
        ((~skin_hue) & (s_chan > 102) & (v_chan > 50))
        | (skin_hue & (s_chan > 115) & (v_chan > 50))
    )
    high_sat_ratio = float(np.count_nonzero(high_sat_helmet_mask & (~skin_tone_mask))) / total_pixels
    if high_sat_ratio > 0.35:
        return True

    # Helmet shell signal 2: low-saturation white/light helmet with smooth surface
    white_helmet_mask = (s_chan < 50) & (v_chan > 180)
    if (float(np.count_nonzero(white_helmet_mask)) / total_pixels) > 0.35 and edge_density < 0.10:
        return True

    # Helmet shell signal 3: matte/glossy black or dark helmet (outdoor specular
    # glare shifts dark shells up to S<95, V<120 and background/visor edges in
    # ~100px head ROIs yield edge_density ~0.18-0.23 vs >0.30 on bare textured hair)
    black_helmet_mask = (s_chan < 95) & (v_chan < 120)
    if (float(np.count_nonzero(black_helmet_mask)) / total_pixels) > 0.35 and edge_density < 0.25:
        return True

    # Secondary fallback for ambiguous/low-saturation cases
    return edge_density < 0.12


def classify_helmet(frame: np.ndarray, bbox: List[float]) -> Tuple[bool, Optional[float], str]:
    """Return (has_helmet, model_confidence_or_None, source ['model' | 'heuristic'])."""
    rider_crop = _extract_rider_crop(frame, bbox)
    pred, conf = _get_helmet_classifier().predict(rider_crop)
    if pred is not None:
        return pred, conf, "model"
    # Fallback safety net when neither With Helmet nor Without Helmet exceeds threshold
    logger.debug("HelmetClassifier returned no class 0/1 detection; using HSV/edge heuristic fallback.")
    return _heuristic_has_helmet(frame, bbox), None, "heuristic"


def has_helmet(frame: np.ndarray, bbox: List[float]) -> bool:
    """Primary YOLOv8 helmet check with HSV/edge heuristic fallback."""
    helmet_present, _, _ = classify_helmet(frame, bbox)
    return helmet_present


class ViolationRuleEngine:
    def __init__(self):
        self._crossed_red: dict[int, int] = {}  # track_id -> consecutive-frame counter

    def evaluate(
        self, frame: np.ndarray, tracked_objects: List[TrackedObject]
    ) -> List[ViolationEvent]:
        events: List[ViolationEvent] = []
        signal_state = read_signal_state(frame)
        h = frame.shape[0]
        stop_line_y = STOP_LINE_FRACTION * h

        for obj in tracked_objects:
            # --- Red-light crossing rule (vehicles & motorcycles) -----------
            if obj.class_name in ("car", "motorcycle", "bus", "truck") and signal_state == "red":
                y_center = (obj.bbox[1] + obj.bbox[3]) / 2
                crossed_now = y_center > stop_line_y
                if crossed_now:
                    self._crossed_red[obj.track_id] = self._crossed_red.get(obj.track_id, 0) + 1
                else:
                    self._crossed_red[obj.track_id] = 0

                if self._crossed_red[obj.track_id] == MIN_FRAMES_TO_CONFIRM_RED_LIGHT_CROSSING:
                    events.append(
                        ViolationEvent(
                            track_id=obj.track_id,
                            class_name=obj.class_name,
                            bbox=obj.bbox,
                            confidence=obj.confidence,
                            violation_type="red_light",
                        )
                    )

            # --- No-helmet rule (motorcycle riders) --------------------------
            if obj.class_name == "motorcycle" and not has_helmet(frame, obj.bbox):
                events.append(
                    ViolationEvent(
                        track_id=obj.track_id,
                        class_name=obj.class_name,
                        bbox=obj.bbox,
                        confidence=obj.confidence,
                        violation_type="no_helmet",
                    )
                )

        return events
