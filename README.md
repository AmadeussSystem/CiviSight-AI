# CiviSight AI
### AI-Driven Traffic Violation Detection & Evidence Management System

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](backend/requirements.txt)
[![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688)](backend)
[![React](https://img.shields.io/badge/frontend-React-61DAFB)](frontend)
[![YOLOv8](https://img.shields.io/badge/detection-YOLOv8-00FFFF)](https://github.com/ultralytics/ultralytics)

CiviSight AI combines real-time computer vision, automatic number plate
recognition (ANPR), and structured evidence packaging into one pipeline for
urban traffic enforcement. It detects **red-light crossings** and
**riding without a helmet**, reads number plates, captures timestamped
evidence, raises operator alerts, and prepares challan-ready records for
human review — a human always makes the final call; CiviSight AI never
auto-issues a challan or collects payment.

Built as a B.Tech final-year project (CSE — AI/ML & IoT) at GLA University,
Mathura, by **Ayush Kumar Saroj**, **Rachit Agarwal**, and
**Raghavendra Pandey**, under the guidance of Mr. Preshit Mangesh Desai.

---

## How it works

```
Camera Feed → Frame Processing → Vehicle/Object Detection (YOLOv8)
  → Multi-Frame Tracking → Violation Classification (red-light / no-helmet)
  → Number Plate Recognition (OpenCV + EasyOCR) → Evidence Package
  → Operator Alert → Challan-Ready Record → Authorized Review
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full system
design and [`docs/API.md`](docs/API.md) for the REST API reference.

## Tech stack

| Layer | Technology |
|---|---|
| Computer vision & AI | Python, OpenCV, YOLOv8 (Ultralytics) |
| ANPR / OCR | OpenCV plate localization + EasyOCR |
| Backend API | FastAPI, SQLAlchemy, JWT auth |
| Frontend | React + Vite |
| Database | SQLite by default (swap `DATABASE_URL` for Postgres/MySQL) |
| Testing | PyTest |

## Project targets

| Objective | Target |
|---|---|
| Violation detection precision | ≥ 85% on a curated test set |
| ANPR exact-match rate | ≥ 80% on clearly readable plates |
| Alert generation latency | ≤ 2 seconds after event confirmation |
| Stream processing throughput | ≥ 10 FPS |

---

## Getting started

### 1. Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/init_db.py          # creates the DB + demo operator/reviewer/admin accounts
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:5173 — sign in with one of the demo accounts
printed by `init_db.py` (e.g. `operator@civisight.ai` / `operator123`).

### 3. Get a sample video and run the pipeline

No video is committed to this repo (binary assets don't belong in git, and
licensing varies by source). Pick one:

```bash
# Option A — download a real traffic clip (requires yt-dlp: pip install yt-dlp)
python backend/scripts/download_sample_video.py

# Option B — generate a synthetic smoke-test clip (no internet needed,
# verifies the DB/API/evidence-capture wiring, not detection accuracy)
python backend/scripts/generate_synthetic_clip.py

# Option C — use your own footage (with appropriate permission), then:
python backend/scripts/run_pipeline.py --camera-id CAM-01 --source path/to/your_clip.mp4
```

Or start a stream straight from the dashboard once both servers are
running — the **Start Stream** box on the operator view calls
`POST /api/streams/start` for you.

### 4. Run the test suite

```bash
cd backend
pytest
```

Covers the black-box/white-box cases from the project report (Chapter 5):
red-light crossing, compliant-flow (no false positives), tracker
duplicate-event suppression, ANPR plate localization and OCR-failure
fallback, and RBAC enforcement on protected endpoints.


---

## Repository layout

```
CiviSight-AI/
├── backend/
│   ├── app/              # FastAPI app: routers, models, schemas, auth, config
│   ├── cv_pipeline/      # YOLOv8 detector, tracker, rule engine, ANPR, orchestrator
│   ├── scripts/          # init_db, run_pipeline, sample-video helpers
│   ├── tests/            # PyTest suite
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── App.jsx
│       └── components/   # Login, KpiSummary, ViolationQueue, EvidenceReviewPanel, StreamStarter
├── docs/
│   ├── ARCHITECTURE.md
│   └── API.md
└── README.md
```

## Scope & governance

- **In scope (v1.0):** camera-based ingestion, YOLOv8 detection, multi-frame
  tracking, red-light & no-helmet classification, ANPR, evidence capture,
  operator alerts, challan-ready record preparation, role-based dashboard.
- **Out of scope:** autonomous legal approval, automated payment collection,
  facial recognition, mobile app, full city-wide deployment, production
  government challan integration.
- **Security:** RBAC on every state-changing endpoint, event-based evidence
  retention (not continuous frame archiving), STRIDE-modeled threats for
  camera streams and plate/evidence records (see the project report, Ch. 5.2).

## Future work

- Expand rule coverage (wrong-way driving, triple riding, lane discipline).
- Replace the signal-color and helmet heuristics with trained classifiers.
- Super-resolution preprocessing for low-light/night ANPR.
- Sandboxed integration with an official municipal e-Challan API.

## License

MIT — see [LICENSE](LICENSE).
