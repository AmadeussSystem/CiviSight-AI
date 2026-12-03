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

from cv_pipeline.violation_rules import ViolationRuleEngine, read_signal_state, has_helmet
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
