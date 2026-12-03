"""
Unit tests for the IOU tracker (no OpenCV/YOLO dependency needed).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cv_pipeline.tracker import IouTracker, iou
from cv_pipeline.detector import Detection


def test_iou_identical_boxes_is_one():
    box = [10, 10, 50, 50]
    assert iou(box, box) == 1.0


def test_iou_disjoint_boxes_is_zero():
    assert iou([0, 0, 10, 10], [100, 100, 110, 110]) == 0.0


def test_tracker_assigns_stable_id_across_frames():
    tracker = IouTracker()

    frame1 = [Detection(class_name="car", confidence=0.9, bbox=[100, 100, 200, 200])]
    tracked1 = tracker.update(frame1)
    assert len(tracked1) == 1
    track_id = tracked1[0].track_id

    # Slightly shifted box in the next frame -> same object, same track id.
    frame2 = [Detection(class_name="car", confidence=0.9, bbox=[105, 102, 205, 202])]
    tracked2 = tracker.update(frame2)
    assert len(tracked2) == 1
    assert tracked2[0].track_id == track_id


def test_tracker_creates_new_id_for_unrelated_object():
    tracker = IouTracker()
    tracker.update([Detection(class_name="car", confidence=0.9, bbox=[0, 0, 50, 50])])
    tracked = tracker.update([Detection(class_name="car", confidence=0.9, bbox=[500, 500, 550, 550])])
    # Far away + no overlap with the first track -> a brand new id.
    assert tracked[0].track_id == 2
