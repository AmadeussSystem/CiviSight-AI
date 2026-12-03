"""
Shared helpers for the CV pipeline.
"""
import time
from contextlib import contextmanager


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
