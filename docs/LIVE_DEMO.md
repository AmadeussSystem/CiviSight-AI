# CiviSight AI — Live Demo Runbook

## Current Cloudflare Quick Tunnel URL

- **Public Backend URL:** `https://results-contract-providing-arbitrary.trycloudflare.com`
- **Health Check URL:** `https://results-contract-providing-arbitrary.trycloudflare.com/api/health`
- **Configured in:** [`frontend/.env.production`](../frontend/.env.production) (`VITE_API_BASE_URL`) and [`frontend/vercel.json`](../frontend/vercel.json)

> **Important:** Cloudflare quick-tunnel URLs (`*.trycloudflare.com`) are **ephemeral**. They stay active only while `tools\cloudflared.exe` is running, and a **new random URL** is generated every time the tunnel or your PC restarts.

---

## If Your PC Restarts Before the Presentation

Follow these steps in order from `C:\Users\Administrator\Documents\CIVICAI\CiviSight-AI`:

### 1. Start the Backend (`uvicorn`)
Open **Terminal 1**:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:FRONTEND_ORIGIN="*"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Confirm `http://localhost:8000/api/health` returns `{"status":"ok","service":"CiviSight AI backend"}`.

### 2. Start the Cloudflare Quick Tunnel
Open **Terminal 2**:
```powershell
.\tools\cloudflared.exe tunnel --url http://localhost:8000
```
Copy the new `https://<new-words>.trycloudflare.com` URL printed in the startup banner. Keep **both** terminals open for the duration of the demo.

### 3. Update Frontend Config & Redeploy to Vercel
Because the tunnel URL changed on restart, update the frontend to point at the new URL:
1. Edit [`frontend/.env.production`](../frontend/.env.production) (no trailing slash):
   ```dotenv
   VITE_API_BASE_URL=https://<new-words>.trycloudflare.com
   ```
2. *(Optional)* Update the destination in [`frontend/vercel.json`](../frontend/vercel.json) to match.
3. Commit and push to GitHub (or update `VITE_API_BASE_URL` in Vercel **Settings -> Environment Variables** and click **Redeploy**):
   ```powershell
   git add frontend/.env.production frontend/vercel.json
   git commit -m "Update live demo tunnel URL"
   git push
   ```
4. Once Vercel finishes rebuilding (~30s), test logging into your Vercel dashboard with a seeded demo account (`operator@civisight.ai` / `operator123`, `reviewer@civisight.ai` / `reviewer123`, or `admin@civisight.ai` / `admin123`).
