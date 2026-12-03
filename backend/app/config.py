"""
Centralized configuration for CiviSight AI backend.
Values are read from environment variables (via .env) with sensible defaults
for local/academic-prototype use.
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/

# --- Database -----------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'civisight.db'}")

# --- Auth -----------------------------------------------------------------
SECRET_KEY = os.getenv("CIVISIGHT_SECRET_KEY", "dev-only-secret-change-me")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))

# --- CORS -----------------------------------------------------------------
# Comma-separated list of allowed origins (e.g. "https://civisight.vercel.app").
# Defaults to ["*"] when unset so local development and Docker Compose work out of the box.
_raw_frontend_origin = os.getenv("FRONTEND_ORIGIN", "").strip()
FRONTEND_ORIGINS = (
    [origin.strip().rstrip("/") for origin in _raw_frontend_origin.split(",") if origin.strip()]
    if _raw_frontend_origin and _raw_frontend_origin != "*"
    else ["*"]
)

# --- CV / Detection ---------------------------------------------------------
YOLO_WEIGHTS = os.getenv("YOLO_WEIGHTS", "yolov8n.pt")  # auto-downloaded by ultralytics on first run
DETECTION_CONF_THRESHOLD = float(os.getenv("DETECTION_CONF_THRESHOLD", "0.35"))
# COCO classes relevant to traffic enforcement
RELEVANT_CLASS_NAMES = {"car", "motorcycle", "bus", "truck", "person"}

# Custom-trained YOLOv8s helmet classifier (classes: 0=With Helmet, 1=Without Helmet, 2=licence)
HELMET_MODEL_WEIGHTS = os.getenv(
    "HELMET_MODEL_WEIGHTS", str(BASE_DIR / "data" / "models" / "helmet_detector.pt")
)
HELMET_CONF_THRESHOLD = float(os.getenv("HELMET_CONF_THRESHOLD", "0.15"))

# --- Violation rules --------------------------------------------------------
# Y-coordinate (fraction of frame height, 0=top) treated as the stop line.
STOP_LINE_FRACTION = float(os.getenv("STOP_LINE_FRACTION", "0.55"))
# Region of interest (fractional box) where the traffic signal is expected to be,
# used by the color-based signal-state heuristic: (x1, y1, x2, y2) as fractions.
SIGNAL_ROI_FRACTION = tuple(
    float(v) for v in os.getenv("SIGNAL_ROI_FRACTION", "0.0,0.0,0.15,0.25").split(",")
)
MIN_FRAMES_TO_CONFIRM_RED_LIGHT_CROSSING = int(os.getenv("MIN_FRAMES_RED_LIGHT", "2"))

# --- ANPR / OCR ------------------------------------------------------------
OCR_LANGUAGES = ["en"]
OCR_MIN_CONFIDENCE = float(os.getenv("OCR_MIN_CONFIDENCE", "0.40"))

# --- Evidence storage --------------------------------------------------------
EVIDENCE_DIR = BASE_DIR / "data" / "evidence"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

# --- Performance targets (from project synopsis / report) ------------------
TARGET_FPS = 10
TARGET_ALERT_LATENCY_SECONDS = 2.0
TARGET_VIOLATION_PRECISION = 0.85
TARGET_ANPR_EXACT_MATCH = 0.80

# --- Legal citations & fines (Motor Vehicles Act, 1988, amended 2019) ------
VIOLATION_LEGAL_INFO = {
    "no_helmet": {
        "section": "194D",
        "act_citation": "Motor Vehicles Act, 1988 (as amended 2019), r/w Section 129",
        "description": (
            "Riding a motor cycle without wearing a protective headgear (helmet) "
            "in contravention of Section 129, M.V. Act 1988."
        ),
        "fine_min": 1000,
        "fine_max": 1000,
    },
    "red_light": {
        "section": "184",
        "act_citation": "Motor Vehicles Act, 1988 (as amended 2019)",
        "description": (
            "Driving a motor vehicle in contravention of traffic signal (red light jumping), "
            "in a manner dangerous to the public, Section 184 M.V. Act 1988."
        ),
        "fine_min": 1000,
        "fine_max": 5000,
    },
}
