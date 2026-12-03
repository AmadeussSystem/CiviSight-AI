"""
Train a custom YOLOv8s detector on the staged Roboflow helmet/no-helmet dataset
(With Helmet, Without Helmet, licence).

Run from backend/:
    python scripts/train_helmet_model.py
"""
from pathlib import Path
from ultralytics import YOLO

BACKEND_DIR = Path(__file__).resolve().parent.parent


def main():
    data_yaml = (BACKEND_DIR / "data" / "training" / "helmet_dataset" / "data.yaml").resolve()
    runs_project = (BACKEND_DIR / "data" / "training" / "runs").resolve()

    model = YOLO("yolov8s.pt")  # official Ultralytics base weights, auto-downloaded if not cached
    model.train(
        data=str(data_yaml),
        epochs=80,
        patience=15,
        batch=16,
        imgsz=640,
        device=0,  # NVIDIA RTX 5060 Ti (CUDA)
        workers=0,  # Avoid Windows WinError 1455 pagefile exhaustion from 8 spawned CUDA processes
        # Tuned augmentations for darker deployment footage (~18% lower V) and helmet color variance
        hsv_v=0.55,
        hsv_s=0.8,
        scale=0.6,
        project=str(runs_project),
        name="helmet_detector_v2",
        exist_ok=True,
    )


if __name__ == "__main__":
    main()
