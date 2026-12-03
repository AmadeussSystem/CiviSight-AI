---
title: CiviSight AI Backend
emoji: 🚦
colorFrom: blue
colorTo: red
sdk: docker
app_port: 7860
pinned: false
---

# CiviSight AI — Backend Service

FastAPI + YOLOv8 (`ultralytics`) + OpenCV + EasyOCR backend for traffic violation detection, ANPR, and evidence/challan review workflows.

## Runtime & Endpoints

- Health check: `GET /api/health`
- Interactive Swagger docs: `GET /docs`
- Default listening port: `7860` (configurable via `PORT` environment variable)
- Demo credentials seeded automatically on startup:
  - `operator@civisight.ai` / `operator123`
  - `reviewer@civisight.ai` / `reviewer123`
  - `admin@civisight.ai` / `admin123`

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `7860` | Listening port for Uvicorn (`7860` on HF Spaces, `8000` in local Compose) |
| `FRONTEND_ORIGIN` | `*` | Allowed CORS origin(s), e.g. `https://your-app.vercel.app` (comma-separated for multiple) |
| `DATABASE_URL` | `sqlite:////app/civisight.db` | SQLAlchemy connection string (e.g. `sqlite:////app/data/civisight.db`) |
| `CIVISIGHT_SECRET_KEY` | `dev-only-secret-change-me` | Secret key used to sign JWT tokens |
