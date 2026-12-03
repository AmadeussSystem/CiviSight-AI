"""
Tests for the violation rule engine — covers the report's BB-01, BB-02, BB-03
black-box scenarios using synthetic frames (no real video/model needed).
"""
import sys
from pathlib import Path

import numpy as np
import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cv_pipeline import violation_rules
from cv_pipeline.violation_rules import (
    HelmetClassifier,
    ViolationRuleEngine,
    read_signal_state,
    has_helmet,
)
from cv_pipeline.tracker import TrackedObject


def _make_frame_with_signal(color: str, size=(200, 200)):
    frame = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    bgr = (0, 0, 255) if color == "red" else (0, 255, 0)
    cv2.circle(frame, (15, 15), 10, bgr, -1)  # inside default SIGNAL_ROI_FRACTION
    return frame


def test_read_signal_state_detects_red():
    frame = _make_frame_with_signal("red")
    assert read_signal_state(frame) == "red"


def test_read_signal_state_detects_green():
    frame = _make_frame_with_signal("green")
    assert read_signal_state(frame) == "green"


def test_bb01_red_light_crossing_raises_event_after_min_frames():
    """BB-01: a vehicle crossing the stop line while the signal is red is flagged."""
    engine = ViolationRuleEngine()
    frame = _make_frame_with_signal("red", size=(400, 400))

    # Object below the stop line (STOP_LINE_FRACTION=0.55 of height=400 -> y=220)
    obj = TrackedObject(track_id=1, class_name="car", bbox=[100, 250, 200, 300], confidence=0.9)

    events_frame1 = engine.evaluate(frame, [obj])
    assert events_frame1 == []  # needs MIN_FRAMES_TO_CONFIRM_RED_LIGHT_CROSSING consecutive frames

    events_frame2 = engine.evaluate(frame, [obj])
    assert len(events_frame2) == 1
    assert events_frame2[0].violation_type == "red_light"


def test_bb03_compliant_flow_raises_no_violation_on_green():
    """BB-03: vehicles at a green signal (or stopped behind the line) raise nothing."""
    engine = ViolationRuleEngine()
    frame = _make_frame_with_signal("green", size=(400, 400))
    obj = TrackedObject(track_id=2, class_name="car", bbox=[100, 250, 200, 300], confidence=0.9)

    events = engine.evaluate(frame, [obj])
    events2 = engine.evaluate(frame, [obj])
    assert events == [] and events2 == []


def test_has_helmet_detects_saturated_red_helmet(monkeypatch):
    """Verify the fallback HSV heuristic runs and detects a saturated red helmet
    when the primary HelmetClassifier returns no confident detection."""
    class _NoDetClassifier:
        def predict(self, crop):
            return None, 0.0

    monkeypatch.setattr(violation_rules, "_get_helmet_classifier", lambda: _NoDetClassifier())

    frame = np.zeros((300, 200, 3), dtype=np.uint8)
    # Saturated red helmet patch in top 22% head ROI (BGR: 0, 0, 220) with visor/highlight edges
    cv2.rectangle(frame, (50, 20), (150, 80), (0, 0, 220), -1)
    for y in range(25, 75, 6):
        cv2.line(frame, (55, y), (145, y), (20, 20, 255), 2)
    assert has_helmet(frame, [40, 20, 160, 260]) is True


def test_has_helmet_flags_textured_skin_hair_region(monkeypatch):
    """Verify the fallback HSV/edge heuristic flags a textured skin-tone head
    region when the primary HelmetClassifier returns no confident detection."""
    class _NoDetClassifier:
        def predict(self, crop):
            return None, 0.0

    monkeypatch.setattr(violation_rules, "_get_helmet_classifier", lambda: _NoDetClassifier())

    frame = np.zeros((300, 200, 3), dtype=np.uint8)
    # Low-to-moderate saturation skin-tone base (BGR ~ 140, 170, 210) + textured edges
    cv2.rectangle(frame, (40, 20), (160, 85), (140, 170, 210), -1)
    for x in range(45, 155, 5):
        cv2.line(frame, (x, 22), (x, 82), (40, 45, 55), 1)
    assert has_helmet(frame, [40, 20, 160, 260]) is False


def test_has_helmet_uses_primary_classifier_when_confident(monkeypatch):
    class _ModelSaysHelmet:
        def predict(self, crop):
            return True, 0.87

    class _ModelSaysNoHelmet:
        def predict(self, crop):
            return False, 0.82

    frame = np.zeros((300, 200, 3), dtype=np.uint8)
    # Textured crop that fallback heuristic would mark False, overridden by model=True
    cv2.rectangle(frame, (40, 20), (160, 85), (140, 170, 210), -1)
    for x in range(45, 155, 5):
        cv2.line(frame, (x, 22), (x, 82), (40, 45, 55), 1)

    monkeypatch.setattr(violation_rules, "_get_helmet_classifier", lambda: _ModelSaysHelmet())
    assert has_helmet(frame, [40, 20, 160, 260]) is True

    monkeypatch.setattr(violation_rules, "_get_helmet_classifier", lambda: _ModelSaysNoHelmet())
    assert has_helmet(frame, [40, 20, 160, 260]) is False


def test_helmet_classifier_handles_empty_and_ignores_licence_class():
    clf = HelmetClassifier(weights_path="nonexistent_model.pt")
    assert clf.predict(np.zeros((0, 0, 3), dtype=np.uint8)) == (None, 0.0)
    assert clf.predict(np.zeros((64, 64, 3), dtype=np.uint8)) == (None, 0.0)
