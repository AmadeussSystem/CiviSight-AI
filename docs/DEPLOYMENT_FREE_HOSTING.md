# CiviSight AI — Free Live Deployment Guide (Cloudflare Quick Tunnel + Vercel)

This guide explains how to deploy CiviSight AI publicly for a live presentation with zero hosting cost:
- **Backend (FastAPI + YOLOv8 + EasyOCR):** Runs **locally** on your laptop/PC (giving you full ~21 FPS local CPU/GPU speed and persistent SQLite + evidence storage) and is exposed over HTTPS via **Cloudflare Tunnel** (`trycloudflare.com` quick tunnel — free, no account required).
- **Frontend (React + Vite):** Deployed to **Vercel** (free Hobby tier) as a static site pointing at the tunnel URL via `frontend/.env.production` (`VITE_API_BASE_URL`).

*(Note: Hugging Face Spaces Docker SDK now requires a PRO subscription, so running the backend locally behind Cloudflare Quick Tunnel is the recommended zero-cost approach for live demos.)*

---

## Part 1 — Get `cloudflared` (Local to Repo, No System Install Needed)

The binary is ignored by `.gitignore` (`tools/*.exe`) so it is not committed to Git. Download the official Windows amd64 binary into `CiviSight-AI/tools/cloudflared.exe`:

```powershell
New-Item -ItemType Directory -Force -Path "tools" | Out-Null
Invoke-WebRequest `
  -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" `
  -OutFile "tools\cloudflared.exe" `
  -UseBasicParsing
.\tools\cloudflared.exe --version
```

---

## Part 2 — Start the Local Backend + Cloudflare Quick Tunnel

1. **Terminal 1 — Start FastAPI backend (`backend/`):**
   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   $env:FRONTEND_ORIGIN="*"
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   Verify locally: `http://localhost:8000/api/health` returns `{"status":"ok","service":"CiviSight AI backend"}`.

2. **Terminal 2 — Start Cloudflare Quick Tunnel (repo root):**
   ```powershell
   .\tools\cloudflared.exe tunnel --url http://localhost:8000
   ```
   Watch the terminal output for the generated public HTTPS URL, e.g.:
   ```text
   https://<random-words>.trycloudflare.com
   ```
   Verify publicly: open `https://<random-words>.trycloudflare.com/api/health`.

---

## Part 3 — Deploy the Frontend to Vercel

1. **Set the tunnel URL in `frontend/.env.production`** (and optionally `frontend/vercel.json`'s `/api/:path*` rewrite destination):
   ```dotenv
   VITE_API_BASE_URL=https://<random-words>.trycloudflare.com
   ```
2. **Push to GitHub** from the `CiviSight-AI/` root:
   ```bash
   git remote add origin https://github.com/YOUR_GITHUB_USERNAME/CiviSight-AI.git
   git push -u origin main
   ```
3. **Import on Vercel ([https://vercel.com](https://vercel.com)):**
   - Sign in with GitHub -> **Add New... -> Project** -> select your repo.
   - Set **Root Directory** to `frontend`.
   - Framework Preset: **Vite** (`npm run build`, output directory `dist` — pre-configured in `frontend/vercel.json`).
   - Either rely on committed `frontend/.env.production` or set `VITE_API_BASE_URL` in Vercel **Project Settings -> Environment Variables**.
   - Click **Deploy** to get your live URL (e.g. `https://civisight-ai.vercel.app`).
4. **Tighten CORS (optional):** Once Vercel assigns your live URL, set `FRONTEND_ORIGIN=https://your-app.vercel.app` in `backend/.env` and restart `uvicorn`.

See [`docs/LIVE_DEMO.md`](LIVE_DEMO.md) for the current active tunnel URL and pre-presentation restart checklist.
