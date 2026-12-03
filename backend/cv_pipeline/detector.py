"""
YOLOv8 object detector wrapper.

Uses Ultralytics' pretrained COCO weights (yolov8n.pt by default — small and
fast, auto-downloaded on first run) to detect the object classes relevant to
traffic enforcement: car, motorcycle, bus, truck, person.

This is REAL inference (not mocked): on a real traffic/road video it will
return genuine bounding boxes + confidences for the classes above. There is
no COCO class for "helmet", so a lightweight heuristic head-region classifier
is used downstream in `violation_rules.py` — see the note there for how to
swap it for a custom-trained helmet/no-helmet model.
"""
from dataclasses import dataclass
from typing import List

import numpy as np

from app.config import YOLO_WEIGHTS, DETECTION_CONF_THRESHOLD, RELEVANT_CLASS_NAMES


@dataclass
class Detection:
    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2] in pixel coordinates


class YoloDetector:
    def __init__(self, weights: str = YOLO_WEIGHTS, conf_threshold: float = DETECTION_CONF_THRESHOLD):
        from ultralytics import YOLO  # imported lazily so unit tests don't need torch installed

        self.model = YOLO(weights)
        self.conf_threshold = conf_threshold
        self.names = self.model.names  # COCO class-id -> name map

    def detect(self, frame: np.ndarray) -> List[Detection]:
        """Run one forward pass and return filtered Detection objects."""
        results = self.model.predict(frame, conf=self.conf_threshold, verbose=False)[0]

        detections: List[Detection] = []
        for box in results.boxes:
            class_id = int(box.cls[0])
            class_name = self.names.get(class_id, str(class_id))
            if class_name not in RELEVANT_CLASS_NAMES:
                continue
            conf = float(box.conf[0])
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            detections.append(Detection(class_name=class_name, confidence=conf, bbox=[x1, y1, x2, y2]))
        return detections
