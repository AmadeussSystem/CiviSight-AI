# CiviSight AI — Architecture

Four-layer architecture, matching Chapter 3.1 of the project report.

```
┌────────────────────────────────────────────────────────────────────┐
│  INPUT LAYER                                                         │
│  Authorized CCTV / network camera stream, or a recorded video file   │
└───────────────────────────────┬──────────────────────────────────────┘
                                  │
┌───────────────────────────────▼──────────────────────────────────────┐
│  PROCESSING LAYER            (cv_pipeline/detector.py)                │
│  OpenCV frame extraction  →  YOLOv8 inference (vehicles, riders,      │
│  helmets-proxy, signals)                                             │
└───────────────────────────────┬──────────────────────────────────────┘
                                  │
┌───────────────────────────────▼──────────────────────────────────────┐
│  INTELLIGENCE (LOGIC) LAYER                                           │
│  cv_pipeline/tracker.py     — multi-frame IOU tracking                │
│  cv_pipeline/violation_rules.py — red-light & no-helmet rule engine   │
│  cv_pipeline/anpr.py        — plate localization + EasyOCR            │
└───────────────────────────────┬──────────────────────────────────────┘
                                  │
┌───────────────────────────────▼──────────────────────────────────────┐
│  OUTPUT LAYER                                                         │
│  SQL database (Users, Cameras, ViolationRecords, PlateEvidence)        │
│  FastAPI REST API  →  React Operator Dashboard                        │
│  Timestamped evidence storage + Challan-ready JSON payloads            │
└────────────────────────────────────────────────────────────────────┘
```

## Sequence (detection → challan)

```
Video Frame → OpenCV Extractor → YOLOv8 Detector → IOU Tracker
  → Rule Engine (confirmed) → ANPR/OCR → Evidence Store (DB + file)
  → FastAPI Alert (/api/alerts/recent) → React Operator Dashboard
  → Authorized Review (PATCH /violations/{id}/review)
  → Challan-ready record (POST /challans/prepare/{id})
```

## Why some steps use heuristics instead of custom-trained models

This is an academic prototype built on pretrained, open-source models
(YOLOv8n on COCO) with no labelled helmet or traffic-signal dataset
available. Two deliberate, documented simplifications keep the pipeline
fully functional end-to-end without fabricating capabilities the project
doesn't have:

| Step | Technique used | Why | Documented upgrade path |
|---|---|---|---|
| Traffic-signal state | HSV color heuristic on a configured ROI | No labelled signal dataset | Train a small signal-state classifier |
| Helmet presence | Edge-density heuristic on the rider's head region | No COCO class for "helmet" | Train a helmet/no-helmet classifier head |

Everything else — YOLOv8 vehicle/person detection, IOU-based multi-frame
tracking, OpenCV plate localization, and EasyOCR character recognition —
runs as genuine inference against real video frames.

## Database design

See `backend/app/models.py` for the SQLAlchemy models matching Tables
3.1–3.4 of the project report (`Users`, `Camera Metadata`,
`Detection & Violation Records`, `Plate & Evidence Records`).
