# Cloud Deployment Guide — Vercel (Frontend) + Persistent-Disk Backend (Railway / Render)

Documentary Studio AI defaults to **local-first (`127.0.0.1:8742`)** on Windows 11. When you want a hosted cloud deployment with full FFmpeg, Faster Whisper, OpenCV, Tesseract, and SQLite WAL persistence, deploy the split architecture below:

## Architecture
- **Vercel**: Hosts the compiled React + TypeScript + Vite + Apache ECharts frontend (root `vercel.json` builds `apps/desktop/dist` automatically — leave Root Directory at `.`).
- **Railway or Render (Docker + Persistent Volume `/data`)**: Runs `Dockerfile` (or prebuilt `ghcr.io/army161/documentary-studio-ai:latest`) containing Python 3.12, FastAPI, FFmpeg/FFprobe, Tesseract OCR, eSpeak NG, Faster Whisper, and SQLite WAL mounted on `/data`.
- **Fail-Closed Security**: When `DSAI_REMOTE_MODE=true`, the backend **refuses to start** unless `DSAI_API_KEY` (`>= 16` chars) is configured. `/api/v1/system/session` never reveals `DSAI_API_KEY`; the Vercel UI prompts for it once per browser session and sends `Authorization: Bearer <DSAI_API_KEY>`.

## 1-Click Cloud Launch Links
- **1-Click Vercel Frontend Import**: https://vercel.com/new/import?s=https://github.com/Army161/documentary-studio-ai
- **1-Click Render Backend Blueprint**: https://render.com/deploy?repo=https://github.com/Army161/documentary-studio-ai
- **Automated CI Vercel Deploy (Optional)**: Add `VERCEL_TOKEN`, `VERCEL_ORG_ID`, and `VERCEL_PROJECT_ID` to GitHub repo secrets and `.github/workflows/cloud-docker-and-vercel.yml` deploys automatically on every push to `main`.

---

## Step 1: Deploy Backend Container (Railway or Render)

### Option A — Render (1-Click Blueprint via `render.yaml`)
1. Open [Render 1-Click Blueprint](https://render.com/deploy?repo=https://github.com/Army161/documentary-studio-ai) (or Render Dashboard → **New** → **Blueprint** → select `Army161/documentary-studio-ai`).
2. Render automatically provisions the Docker service, attaches a **20 GB persistent disk** at `/data`, and generates a strong `DSAI_API_KEY`.
3. Copy your backend HTTPS URL (e.g., `https://documentary-studio-ai-backend.onrender.com`) and copy the generated `DSAI_API_KEY` from **Environment**.

### Option B — Railway (`railway.toml` + `Dockerfile`)
1. Open [Railway](https://railway.app) → **New Project** → **Deploy from GitHub Repo** → select `Army161/documentary-studio-ai`.
2. Attach a **Volume** mounted at `/data`.
3. Add Environment Variables:
   - `DSAI_REMOTE_MODE=true`
   - `DSAI_API_KEY=<generate a 32+ character random secret>`
   - `DSAI_CORS_ORIGINS=https://your-project.vercel.app` (update after Step 2)
   - `DSAI_STORAGE_ROOT=/data/storage`
   - `DSAI_DB_PATH=/data/documentary_studio.db`
4. Generate a public domain in Railway **Networking** and copy the HTTPS URL.

---

## Step 2: Deploy Frontend to Vercel (`vercel.json`)
1. Open [1-Click Vercel Import](https://vercel.com/new/import?s=https://github.com/Army161/documentary-studio-ai) and leave **Root Directory** at repository root (`.`) — `vercel.json` builds `apps/desktop` automatically.
2. Under **Environment Variables**, add:
   - `VITE_API_BASE_URL` = `https://<your-railway-or-render-backend-url>` (no trailing slash)
3. Click **Deploy** and copy your live `https://<your-app>.vercel.app` URL.

---

## Step 3: Lock Backend CORS to Your Exact Vercel URL
1. In Railway or Render, set:
   - `DSAI_CORS_ORIGINS=https://<your-app>.vercel.app`
2. Restart/redeploy the backend.

---

## Step 4: Verify End-to-End Live
1. Visit `https://<your-app>.vercel.app`.
2. Enter your `DSAI_API_KEY` in the **Connect to Documentary Studio AI Backend** unlock card.
3. Verify all 21 views load, create a project, upload/import media, run scene detection/transcription, and render a verified MP4 documentary!
