"""
Generate a short synthetic smoke-test clip for pipeline wiring tests
(NOT a substitute for a real traffic video — see download_sample_video.py
for that). Useful for CI and for verifying the DB/API/evidence-capture
plumbing end-to-end without needing any external footage or network access.

Usage:
    python scripts/generate_synthetic_clip.py
"""
import sys
from pathlib import Path

import cv2
import numpy as np

DEST = Path(__file__).resolve().parent.parent / "data" / "sample_videos" / "synthetic_smoke_test.mp4"


def main():
    width, height, fps, seconds = 640, 480, 20, 6
    total_frames = fps * seconds
    writer = cv2.VideoWriter(str(DEST), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))

    stop_line_y = int(height * 0.55)

    for i in range(total_frames):
        frame = np.full((height, width, 3), (40, 40, 40), dtype=np.uint8)  # road
        cv2.line(frame, (0, stop_line_y), (width, stop_line_y), (255, 255, 255), 3)

        # Traffic signal swatch: red for first half, green for second half.
        signal_color = (0, 0, 255) if i < total_frames // 2 else (0, 200, 0)
        cv2.circle(frame, (40, 40), 20, signal_color, -1)

        # A "vehicle" rectangle moving downward, crossing the line while red.
        y = int(10 + (height - 40) * (i / total_frames))
        cv2.rectangle(frame, (260, y), (380, y + 60), (120, 120, 200), -1)
        cv2.putText(frame, "DL07AB1234", (265, y + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)

        writer.write(frame)

    writer.release()
    print(f"Wrote synthetic smoke-test clip to {DEST}")


if __name__ == "__main__":
    sys.exit(main())
