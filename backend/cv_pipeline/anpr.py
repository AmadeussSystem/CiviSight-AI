"""
Automatic Number Plate Recognition (ANPR).

Plate localization uses a classic OpenCV contour/aspect-ratio heuristic
(edge detection -> morphological closing -> contour filtering by plate-like
aspect ratio), then EasyOCR performs the character recognition with a
confidence score — matching FR-5 and the "ANPR & Evidence" test area (ANPR
exact-match target >= 80% on clearly readable plates, per the report's
Objectives & Target Metrics table).

EasyOCR's reader is loaded once and reused (it is expensive to initialize).
"""
import re
from dataclasses import dataclass
from typing import List, Optional

import cv2
import numpy as np

from app.config import OCR_LANGUAGES, OCR_MIN_CONFIDENCE

_PLATE_TEXT_CLEAN_RE = re.compile(r"[^A-Z0-9]")


@dataclass
class PlateResult:
    plate_text: Optional[str]
    confidence: float
    plate_bbox: Optional[List[int]]  # [x1, y1, x2, y2] relative to the input crop


class PlateReader:
    def __init__(self):
        self._reader = None  # lazy-init — EasyOCR downloads model weights on first use

    @property
    def reader(self):
        if self._reader is None:
            import easyocr

            self._reader = easyocr.Reader(OCR_LANGUAGES, gpu=False)
        return self._reader

    @staticmethod
    def locate_plate_candidates(vehicle_crop: np.ndarray) -> List[List[int]]:
        """Return candidate plate bounding boxes within a vehicle crop."""
        gray = cv2.cvtColor(vehicle_crop, cv2.COLOR_BGR2GRAY)
        blurred = cv2.bilateralFilter(gray, 11, 17, 17)
        edges = cv2.Canny(blurred, 30, 200)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        candidates = []
        h, w = gray.shape[:2]
        for c in contours:
            x, y, cw, ch = cv2.boundingRect(c)
            if ch == 0:
                continue
            aspect_ratio = cw / ch
            area_ratio = (cw * ch) / (w * h)
            # Standard number plates are wide rectangles, roughly 2:1 to 5:1.
            if 2.0 <= aspect_ratio <= 5.5 and 0.01 <= area_ratio <= 0.4:
                candidates.append([x, y, x + cw, y + ch])
        return candidates

    def read_plate(self, vehicle_crop: np.ndarray) -> PlateResult:
        if vehicle_crop.size == 0:
            return PlateResult(plate_text=None, confidence=0.0, plate_bbox=None)

        candidates = self.locate_plate_candidates(vehicle_crop)
        best_result = PlateResult(plate_text=None, confidence=0.0, plate_bbox=None)

        search_regions = candidates if candidates else [[0, 0, vehicle_crop.shape[1], vehicle_crop.shape[0]]]

        for box in search_regions:
            x1, y1, x2, y2 = box
            crop = vehicle_crop[y1:y2, x1:x2]
            if crop.size == 0:
                continue
            ocr_results = self.reader.readtext(crop)
            for _, text, conf in ocr_results:
                cleaned = _PLATE_TEXT_CLEAN_RE.sub("", text.upper())
                if len(cleaned) >= 4 and conf > best_result.confidence:
                    best_result = PlateResult(plate_text=cleaned, confidence=float(conf), plate_bbox=box)

        if best_result.confidence < OCR_MIN_CONFIDENCE:
            # Keep the low-confidence read but the caller (pipeline) is
            # responsible for flagging it for manual review (WB-01 / UC-02).
            pass

        return best_result
