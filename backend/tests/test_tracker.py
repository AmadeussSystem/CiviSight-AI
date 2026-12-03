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


def test_tracker_keeps_id_across_short_gap():
    tracker = IouTracker(max_frames_missing=5)
    t1 = tracker.update([Detection(class_name="motorcycle", confidence=0.9, bbox=[100, 100, 160, 220])])
    orig_id = t1[0].track_id

    for _ in range(3):
        assert tracker.update([]) == []

    t_back = tracker.update([Detection(class_name="motorcycle", confidence=0.88, bbox=[108, 104, 168, 224])])
    assert len(t_back) == 1
    assert t_back[0].track_id == orig_id


def test_tracker_revives_lost_track_within_recently_lost_ttl():
    """Regression test: a track missing > max_frames_missing (8 frames) reappearing
    nearby within recently_lost_ttl should revive its original track_id rather than
    minting a new ID and causing a duplicate violation."""
    tracker = IouTracker(max_frames_missing=5, recently_lost_ttl=30)
    t1 = tracker.update([Detection(class_name="motorcycle", confidence=0.9, bbox=[100, 100, 160, 220])])
    orig_id = t1[0].track_id

    # Missing for 8 frames (> max_frames_missing=5 -> moved to recently_lost)
    for _ in range(8):
        assert tracker.update([]) == []
    assert orig_id not in tracker._tracks
    assert orig_id in tracker._recently_lost

    # Reappears shifted nearby (IOU = 0 with original box, but within ~1x diagonal)
    t_revived = tracker.update([Detection(class_name="motorcycle", confidence=0.85, bbox=[170, 120, 230, 240])])
    assert len(t_revived) == 1
    assert t_revived[0].track_id == orig_id
    assert orig_id not in tracker._recently_lost


def test_tracker_does_not_revive_after_ttl_expires():
    tracker = IouTracker(max_frames_missing=5, recently_lost_ttl=10)
    t1 = tracker.update([Detection(class_name="motorcycle", confidence=0.9, bbox=[100, 100, 160, 220])])
    orig_id = t1[0].track_id

    # 6 frames to drop to recently_lost, then 11 more frames to exceed TTL=10
    for _ in range(17):
        tracker.update([])

    t_new = tracker.update([Detection(class_name="motorcycle", confidence=0.9, bbox=[110, 105, 170, 225])])
    assert len(t_new) == 1
    assert t_new[0].track_id != orig_id
