# 15 Launch Instructions — Documentary Studio AI v1.0.0

## Linux / macOS Development & Audit Verification (Verified Live)
```bash
cd /home/antigravity/documentary-studio-ai

# 1. Apply SQLite WAL migrations (idempotent)
alembic -c backend/alembic.ini upgrade head

# 2. Start localhost FastAPI server (also serves compiled React/Vite UI at http://127.0.0.1:8742)
uvicorn backend.main:app --host 127.0.0.1 --port 8742
```
- **Local Web Application URL**: `http://127.0.0.1:8742`
- **Interactive OpenAPI Docs**: `http://127.0.0.1:8742/docs`
- **Optional Vite Dev Server (hot reload)**:
  ```bash
  cd apps/desktop && npm run dev
  # Opens on http://127.0.0.1:5173 and proxies /api -> http://127.0.0.1:8742
  ```

## Windows 11 Workstation Setup & Launch (Target Platform)
Run from PowerShell inside the cloned repository (never alters global PowerShell execution policy):
```powershell
# 1. Setup isolated .venv, install dependencies, initialize SQLite DB, build frontend
powershell -ExecutionPolicy Bypass -File .\setup.ps1

# 2. Run hardware, GPU, FFmpeg, and dependency diagnostics
powershell -ExecutionPolicy Bypass -File .\doctor.ps1

# 3. Launch localhost backend & open browser workstation
powershell -ExecutionPolicy Bypass -File .\start.ps1

# 4. Build native Windows desktop installer (requires Rust + VS Build Tools + WebView2)
cd apps\desktop
npx @tauri-apps/cli build
```
