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
COCO (the dataset backing the pretrained YOLOv8 weights) has no "helmet"
class, so helmet presence is approximated with a lightweight OpenCV heuristic
(HSV color-patch dominance + Canny edge density) on the rider's head region
(top ~22% of a motorcycle bounding box).

IMPORTANT: This is explicitly a heuristic stand-in, NOT a trained ML classifier.
Real-world enforcement deployments (e.g. MoRTH e-challan pipelines and published
IEEE/academic helmet-violation literature) run a dedicated CNN/SVM classifier
trained on a labelled helmet/no-helmet head-crop dataset. Because this academic
prototype does not ship a labelled helmet dataset (and avoids unverified
third-party weights), this heuristic serves as the documented "Future Work"
placeholder: swap `has_helmet()` for a trained classifier's `.predict()` call
without changing any other pipeline code.
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import cv2

from app.config import STOP_LINE_FRACTION, SIGNAL_ROI_FRACTION, MIN_FRAMES_TO_CONFIRM_RED_LIGHT_CROSSING
from cv_pipeline.tracker import TrackedObject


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


def has_helmet(frame: np.ndarray, bbox: List[float]) -> bool:
    """Heuristic placeholder helmet-presence check (HSV color + edge density).

    Not a trained ML classifier — see module docstring for production/academic
    CNN/SVM replacement notes.
    """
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

    # Helmet shell signal 3: matte black/dark helmet with very low micro-edge texture
    # (distinguishes a smooth molded shell from higher-texture dark hair)
    black_helmet_mask = (s_chan < 60) & (v_chan < 80)
    if (float(np.count_nonzero(black_helmet_mask)) / total_pixels) > 0.35 and edge_density < 0.08:
        return True

    # Secondary fallback for ambiguous/low-saturation cases
    return edge_density < 0.12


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
