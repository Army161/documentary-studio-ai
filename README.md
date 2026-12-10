# Documentary Studio AI (v1.0.0)

Local-first AI media production workstation for transforming legally sourced archival movies, government recordings, public-domain documentaries, and user-owned media into original long-form educational documentaries (8–180 minutes, 720p–4K).

## Key Capabilities
- **M01–M03 Discovery, Downloads & Rights Registry**: Live connectors (Internet Archive, Prelinger, FedFlix, Wikimedia Commons, NASA, Library of Congress, DVIDS, and documented manual-import connectors), SHA-256 integrity, FFprobe metadata, 11-tier Rights & Provenance Registry blocking restricted commercial exports.
- **M04–M06 Visual Overlays, Restoration & Upscaling**: OpenCV + Tesseract OCR watermark/border/copyright-notice detection, 8 FFmpeg/OpenCV restoration presets, 720p–4K FFmpeg Lanczos scaling with resumable checkpoints (plus honest `BLOCKED` adapter for Real-ESRGAN until GPU/weights authorized).
- **M07–M10 Audio, Transcription & Scene Intelligence**: FFmpeg audio restoration (hum/noise/EQ/compression/`-14 LUFS` documentary preset), stem separation utility + Demucs adapter, real **Faster Whisper** (`tiny.en`) transcription (`TXT`/`JSON`/`SRT`/`VTT`/`ASS`), PySceneDetect/OpenCV scene segmentation + local semantic search.
- **M11–M18 Research, Scripts, Narration, Timeline, Graphics & Branding**: Claim-verified research workspace, original script studio with revisions & LLM provider adapters, local TTS narration (`espeak-ng`/Kokoro/Piper + imported audio), intelligent footage matching, 11-track nondestructive timeline editor compiled directly into FFmpeg filter graphs, financial charts (ECharts + Pillow PNG/MP4) with mandatory provenance metadata, brand kits, subtitles & chapters.
- **M19–M24 Automation, Scheduler, Renderer, QC, Models & Economics**: Persistent SQLite-backed job scheduler with safe cancellation & checkpoint crash recovery, DAG workflow builder with review gates, real FFmpeg MP4 documentary renderer + FFprobe validation, 6-domain Automated QC, Local AI Model Manager, and Production Economics telemetry.

## Quick Start (Linux / macOS Dev Preview)
```bash
# 1. Install backend dependencies
pip install -r backend/requirements.txt

# 2. Run database migrations
alembic -c backend/alembic.ini upgrade head

# 3. Start localhost backend (127.0.0.1:8742)
uvicorn backend.main:app --host 127.0.0.1 --port 8742

# 4. Build or run frontend (apps/desktop)
cd apps/desktop && npm install && npm run dev
```

## Windows 11 Scripts
Run from PowerShell on Windows 11 (without modifying global execution policies):
- `powershell -ExecutionPolicy Bypass -File .\setup.ps1`
- `powershell -ExecutionPolicy Bypass -File .\doctor.ps1`
- `powershell -ExecutionPolicy Bypass -File .\start.ps1`
- `powershell -ExecutionPolicy Bypass -File .\backup.ps1`
- `powershell -ExecutionPolicy Bypass -File .\update.ps1`
- `powershell -ExecutionPolicy Bypass -File .\uninstall.ps1`

## Agent-Native CLI (`CLI-Anything` Harness)
Documentary Studio AI ships with a full PEP 420 **CLI-Anything** agent harness (`agent-harness/`) and canonical agent skill ([skills/cli-anything-documentary-studio/SKILL.md](skills/cli-anything-documentary-studio/SKILL.md)):
```bash
pip install -e agent-harness/
cli-anything-documentary-studio --json system health
cli-anything-documentary-studio   # Interactive branded REPL
```

## Cloud Deployment (Optional: Vercel Frontend + Persistent-Disk Backend)
To host the workstation UI on **Vercel** connected to the real Python/FFmpeg/Faster-Whisper backend on **Render** or **Railway**, see [docs/CLOUD_DEPLOYMENT.md](docs/CLOUD_DEPLOYMENT.md) (`vercel.json`, `Dockerfile`, `render.yaml`, `railway.toml`).

## Verification & Independent Audit Handoff
- Run full test suite: `pytest tests/ -v --tb=short`
- See `docs/FEATURE_MATRIX.json` and `HANDOFF/00_START_HERE.md` for verified evidence and honest `BLOCKED` capability disclosures.
