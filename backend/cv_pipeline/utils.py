"""
Shared helpers for the CV pipeline.
"""
import time
from contextlib import contextmanager

import cv2


@contextmanager
def timer():
    """Usage: with timer() as t: ...  then t() returns elapsed seconds."""
    start = time.perf_counter()
    yield lambda: time.perf_counter() - start


def crop_bbox(frame, bbox, pad: float = 0.08):
    """Crop a frame to a bbox with a small padding margin, clamped to bounds."""
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    x1 = max(0, int(x1 - bw * pad))
    y1 = max(0, int(y1 - bh * pad))
    x2 = min(w, int(x2 + bw * pad))
    y2 = min(h, int(y2 + bh * pad))
    return frame[y1:y2, x1:x2]


def ensure_min_size(image, min_dim: int = 480):
    """Upscale a small crop so it isn't pixelated when displayed larger,
    using high-quality interpolation. No-op if already >= min_dim on its
    shorter side."""
    h, w = image.shape[:2]
    short_side = min(h, w)
    if short_side >= min_dim or short_side == 0:
        return image
    scale = min_dim / short_side
    new_w, new_h = int(round(w * scale)), int(round(h * scale))
    return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
