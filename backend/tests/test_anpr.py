"""
Tests for the plate-candidate localization step of ANPR (pure OpenCV logic;
does not require downloading EasyOCR's model weights, so this runs fast and
offline — matches WB-01's "OCR failure fallback" intent at the localization
stage).
"""
import sys
from pathlib import Path

import numpy as np
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cv_pipeline.anpr import PlateReader


def _make_vehicle_crop_with_plate():
    crop = np.full((200, 300, 3), 180, dtype=np.uint8)
    # Draw a plate-like rectangle (aspect ratio ~3.3:1) with a dark border.
    cv2.rectangle(crop, (80, 120), (220, 160), (255, 255, 255), -1)
    cv2.rectangle(crop, (80, 120), (220, 160), (0, 0, 0), 2)
    cv2.putText(crop, "DL07AB1234", (85, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    return crop


def test_locate_plate_candidates_finds_plate_like_region():
    crop = _make_vehicle_crop_with_plate()
    candidates = PlateReader.locate_plate_candidates(crop)
    assert len(candidates) >= 1
    x1, y1, x2, y2 = candidates[0]
    aspect_ratio = (x2 - x1) / (y2 - y1)
    assert 2.0 <= aspect_ratio <= 5.5


def test_read_plate_handles_empty_crop_gracefully():
    """WB-01-style fallback: an empty crop must not raise, just report no text."""
    reader = PlateReader()
    empty = np.zeros((0, 0, 3), dtype=np.uint8)
    result = reader.read_plate(empty)
    assert result.plate_text is None
    assert result.confidence == 0.0
