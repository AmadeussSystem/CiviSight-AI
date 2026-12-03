# CiviSight AI — Free Live Deployment Guide (Hugging Face Spaces + Vercel)

This guide walks through deploying CiviSight AI completely for free for a live project demo or presentation:
- **Backend (FastAPI + YOLOv8 + EasyOCR):** Hosted on **Hugging Face Spaces** using the **Docker SDK** (free CPU Basic tier, 16 GB RAM, port `7860`).
- **Frontend (React + Vite):** Hosted on **Vercel** (free Hobby tier).

> **Important Note Before Your Presentation:**
> 1. **CPU-only inference speed:** Hugging Face Spaces' free CPU tier has no GPU. While local runs may hit ~20 FPS, expect free cloud CPU inference with YOLOv8n + EasyOCR to be significantly slower (roughly **1–4 seconds per frame** when OCR triggers).
> 2. **Cold starts / Sleep:** Free Spaces go to sleep after ~48 hours of inactivity (or shorter under high load) and can take **30–60 seconds** to wake up on the first request. **Open your Space URL and frontend in a browser tab 5–10 minutes before your presentation** to warm up the container and pre-load the models.
> 3. **Ephemeral disk on free tier:** On the free HF Spaces tier, SQLite records and captured evidence images reset whenever the Space restarts or rebuilds. Startup automatically re-runs `scripts/init_db.py`, so the demo accounts (`operator@civisight.ai`, `reviewer@civisight.ai`, `admin@civisight.ai`) are always ready.

---

## Part 1 — Deploy the Backend to Hugging Face Spaces

### Step 1: Create a free Hugging Face account
1. Go to [https://huggingface.co/join](https://huggingface.co/join) and create a free account (verify your email).
2. Go to **Settings -> Access Tokens** ([https://huggingface.co/settings/tokens](https://huggingface.co/settings/tokens)), click **Create new token**, choose **Write** permissions, and copy the token (you will use this as your password when `git push`ing to Hugging Face).

### Step 2: Create a new Docker Space
1. Click **+ New** -> **New Space** (or visit [https://huggingface.co/new-space](https://huggingface.co/new-space)).
2. Fill in:
   - **Space name:** `civisight-ai-backend`
   - **License:** `mit`
   - **Select the Space SDK:** Choose **Docker** -> **Blank**
   - **Space hardware:** Keep **CPU basic · 2 vCPU · 16 GB · FREE**
   - **Visibility:** **Public** (or Private if you only want to access it while logged in, though Public is easiest for Vercel frontend calls)
3. Click **Create Space**.

### Step 3: Push `backend/` to the Hugging Face Space repo
Hugging Face Spaces expects `Dockerfile` and `README.md` (with `sdk: docker` and `app_port: 7860` YAML frontmatter) at the **root** of the Space repository. Those files are already prepared inside `backend/` (`backend/Dockerfile` and `backend/README.md`).

From a terminal inside `CiviSight-AI/backend/`:
```bash
# 1. Clone your empty HF Space repo into a temporary folder (replace YOUR_HF_USERNAME)
git clone https://huggingface.co/spaces/YOUR_HF_USERNAME/civisight-ai-backend ../hf-space-temp

# 2. Copy all backend files into the Space folder (excluding .venv, .db, .pytest_cache)
# On Windows PowerShell:
robocopy . ..\hf-space-temp /E /XD .venv __pycache__ .pytest_cache data\evidence
del ..\hf-space-temp\civisight.db 2>$null

# 3. Commit and push to Hugging Face
cd ..\hf-space-temp
git add .
git commit -m "Deploy CiviSight AI backend"
git push
```
*(When prompted for username/password by Git, enter your Hugging Face username and paste the **Access Token** from Step 1 as the password.)*

### Step 4: Verify the Space builds and starts
1. Open `https://huggingface.co/spaces/YOUR_HF_USERNAME/civisight-ai-backend` in your browser.
2. Watch the **Logs** tab while Docker builds (~3–6 minutes on the first build because PyTorch + EasyOCR + OpenCV are installed).
3. Once status turns **Running**, your live backend URL is:
   ```text
   https://YOUR_HF_USERNAME-civisight-ai-backend.hf.space
   ```
   Test it by opening `https://YOUR_HF_USERNAME-civisight-ai-backend.hf.space/api/health` — you should see `{"status":"ok","service":"CiviSight AI backend"}`.

---

## Part 2 — Deploy the Frontend to Vercel

### Step 1: Push your project to GitHub
1. Create a new repository on [https://github.com/new](https://github.com/new) (e.g. `CiviSight-AI`).
2. From the `CiviSight-AI/` root directory, push your `main` branch:
   ```bash
   git remote add origin https://github.com/YOUR_GITHUB_USERNAME/CiviSight-AI.git
   git push -u origin main
   ```

### Step 2: Import the `frontend/` folder on Vercel
1. Go to [https://vercel.com/signup](https://vercel.com/signup) and sign in with your **GitHub** account (free Hobby plan).
2. Click **Add New... -> Project** and import your `CiviSight-AI` GitHub repository.
3. Under **Configure Project**:
   - **Root Directory:** Click **Edit** and select `frontend`
   - **Framework Preset:** `Vite` (auto-detected from `frontend/vercel.json`)
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Open **Environment Variables** and add:
   - **Name:** `VITE_API_BASE_URL`
   - **Value:** `https://YOUR_HF_USERNAME-civisight-ai-backend.hf.space` *(replace with your real Space URL from Part 1, no trailing slash)*
5. *(Optional)* If you also want Vercel's `/api/*` rewrite in `frontend/vercel.json` to work as a fallback proxy, replace `YOUR_HF_USERNAME-civisight-ai-backend.hf.space` inside `frontend/vercel.json` before pushing to GitHub. Note that `VITE_API_BASE_URL` already configures `frontend/src/api.js` to call your Space directly.
6. Click **Deploy**. In ~30 seconds Vercel will give you a live URL such as `https://civisight-ai.vercel.app`.

### Step 3: Lock down CORS on the Backend (Recommended)
1. Go back to your Hugging Face Space -> **Settings -> Variables and secrets**.
2. Add a **New variable**:
   - **Name:** `FRONTEND_ORIGIN`
   - **Value:** `https://your-vercel-app.vercel.app` *(your actual Vercel URL)*
3. Also add a **New secret** `CIVISIGHT_SECRET_KEY` with a random string for JWT signing.
4. The Space will restart briefly and only allow browser requests from your Vercel frontend.

---

## Part 3 — Pre-Presentation Checklist

1. **10 minutes before presenting:** Visit `https://YOUR_HF_USERNAME-civisight-ai-backend.hf.space/api/health` and wait until it responds `{"status":"ok",...}` (wakes up any sleeping container).
2. Open your Vercel URL and sign in with one of the seeded demo accounts:
   - Operator: `operator@civisight.ai` / `operator123`
   - Reviewer: `reviewer@civisight.ai` / `reviewer123`
   - Admin: `admin@civisight.ai` / `admin123`
3. If demonstrating video inference on the live Space, keep test clips short (or pass a lower `max-frames` / local synthetic clip) because free-tier CPU inference is much slower than your local laptop.
