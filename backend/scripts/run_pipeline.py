"""
CLI entry point to run the detection pipeline against a local video file or
an RTSP/HTTP camera stream, without going through the API — useful for
quickly validating detection/ANPR quality on a sample clip before a demo.

Usage:
    python scripts/run_pipeline.py --camera-id CAM-01 --source data/sample_videos/demo_traffic.mp4
    python scripts/run_pipeline.py --camera-id CAM-01 --source rtsp://... --max-frames 500
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import init_db
from cv_pipeline.pipeline import ViolationPipeline


def main():
    parser = argparse.ArgumentParser(description="Run the CiviSight AI violation-detection pipeline.")
    parser.add_argument("--camera-id", required=True, help="Camera identifier, e.g. CAM-01")
    parser.add_argument("--source", required=True, help="Path to video file or RTSP/HTTP stream URL")
    parser.add_argument("--max-frames", type=int, default=None, help="Stop after N frames (omit to run to EOF)")
    args = parser.parse_args()

    init_db()
    pipeline = ViolationPipeline(camera_id=args.camera_id, video_source=args.source)

    print(f"Running pipeline on '{args.source}' as camera '{args.camera_id}'...")
    pipeline.run(max_frames=args.max_frames)
    print(f"Done. Frames processed: {pipeline.frames_processed}. "
          f"Last FPS window: {pipeline.current_fps}. "
          f"Last event at: {pipeline.last_event_at}.")


if __name__ == "__main__":
    main()
