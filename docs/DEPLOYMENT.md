# CiviSight AI — Docker & VM Deployment Guide

CiviSight AI runs YOLOv8 (`ultralytics`), OpenCV, and EasyOCR for real-time video inference alongside a SQLite/SQLAlchemy database and disk-backed evidence snapshots. Because these workloads require sustained CPU/RAM and persistent local storage, containerized deployment on a VM or container host is recommended over serverless or static-only platforms.

---

## 1. Local Deployment with Docker Compose

### Prerequisites
- Docker Desktop (Windows/macOS) or Docker Engine + Docker Compose plugin (Linux)
- At least **4 GB RAM** (8 GB recommended for CPU inference with PyTorch + EasyOCR) and **~5 GB free disk space** for base images and downloaded model weights.

### Build and Start
From the repository root (`CiviSight-AI/`):

```bash
docker compose up --build
```
*(Or `docker-compose up --build` on older Compose v1 installations.)*

What this starts:
- **`backend`** (`http://localhost:8000`) — FastAPI + Uvicorn serving `/api/*` and `/docs`, automatically running `scripts/init_db.py` on startup to ensure tables and demo accounts exist.
- **`frontend`** (`http://localhost`) — Nginx serving the production Vite React bundle on port `80` and reverse-proxying `/api/*` requests to `http://backend:8000`.

### Persistent Data Volume
All runtime state is stored inside the named Docker volume `civisight_data` mounted at `/app/data`:
- `/app/data/civisight.db` — SQLite database (configured via `DATABASE_URL=sqlite:////app/data/civisight.db`)
- `/app/data/evidence/` — Captured violation frame snapshots
- `/app/data/models/` — Downloaded EasyOCR / YOLO model weights
- `/app/data/sample_videos/` — Local video clips for stream testing

To copy a sample traffic clip into the running container's persistent volume:
```bash
docker cp backend/data/sample_videos/demo_traffic.mp4 civisight-backend:/app/data/sample_videos/demo_traffic.mp4
```

### Environment Variables
You can override defaults in `.env` at the repository root or inline:
- `DATABASE_URL` — Defaults to `sqlite:////app/data/civisight.db` in Compose.
- `FRONTEND_ORIGIN` — Comma-separated CORS origins (defaults to `*`).
- `CIVISIGHT_SECRET_KEY` — Change from `dev-only-secret-change-me` before exposing publicly.

### Stop Containers
```bash
# Stop containers while keeping database & evidence volume intact
docker compose down

# Stop containers AND delete the persistent volume (clean reset)
docker compose down -v
```

---

## 2. Deploying the Compose Stack to a VM / Container Host

Because YOLOv8 + EasyOCR cannot run reliably inside ephemeral serverless functions (cold-start limits, package size limits, and no persistent `/app/data` disk), deploy this Compose stack on any persistent CPU + disk host:

1. **Cheap Linux VPS (Recommended for full-stack Docker Compose):**
   - Provision an Ubuntu 22.04/24.04 VM (e.g. DigitalOcean Droplet, Hetzner Cloud, AWS EC2, or Azure VM with at least 2 vCPU / 4 GB RAM).
   - Install Docker and Docker Compose, clone the repository, set `CIVISIGHT_SECRET_KEY` in `.env`, and run:
     ```bash
     docker compose up -d --build
     ```
   - Put Caddy, Nginx, or Cloudflare Tunnel in front if you need HTTPS on a custom domain.

2. **PaaS Container Hosting (Render / Railway Docker Deploy):**
   - Both **Render** (Web Service -> Docker runtime) and **Railway** (Deploy from Dockerfile) can run `backend/Dockerfile` directly with a **persistent disk** attached at `/app/data` and `DATABASE_URL=sqlite:////app/data/civisight.db`.
   - Note that `backend/Dockerfile` honors the `PORT` environment variable (defaulting to `7860`, or whatever port the PaaS injects).
   - For free-tier live presentation hosting without a credit card, see [`docs/DEPLOYMENT_FREE_HOSTING.md`](DEPLOYMENT_FREE_HOSTING.md).
