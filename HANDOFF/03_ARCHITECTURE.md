# Architecture Document — Documentary Studio AI v1.0.0

## High-Level Layers
1. **Desktop & Web Client (`apps/desktop/`)**:
   - React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3.4, Lucide icons, Zustand 5, TanStack Query 5, Apache ECharts 5.6.
   - Tauri 2 native shell (`apps/desktop/src-tauri/`) with strict localhost-only CSP (`connect-src 'self' http://127.0.0.1:8742`) and least-privilege capability manifest.
   - Served either via Vite dev server (`127.0.0.1:5173`) or directly from FastAPI (`127.0.0.1:8742`) using the compiled `dist/` bundle.
2. **Backend Service Layer (`backend/`)**:
   - FastAPI bound strictly to `127.0.0.1:8742`, per-session Bearer token authentication (`backend/security/auth.py`), strict storage path boundary guard (`backend/security/paths.py`), argument-array-only subprocess wrapper (`backend/security/subprocess_safe.py`), and prompt-injection sanitizer (`backend/security/prompt_defense.py`).
   - SQLAlchemy 2.0 + Alembic migrations managing 32 persistent tables on SQLite in WAL mode (`PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`).
   - Persistent `ThreadPoolExecutor` job scheduler (`backend/workers/scheduler.py`) storing job state, dependencies, progress, metrics, logs, and durable chunk checkpoints in SQLite.
3. **Modular Processing Engines (`engines/`)**:
   - Independent Python packages for every domain (`discovery`, `downloads`, `licensing`, `overlays`, `restoration`, `upscaling`, `audio`, `transcription`, `scene_detection`, `semantic_search`, `research`, `scripting`, `narration`, `editing`, `graphics`, `branding`, `subtitles`, `rendering`, `quality_control`, `workflows`, `models`, `economics`).
4. **AI Provider Architecture (`backend/services/ai_providers.py`)**:
   - Unified capability probing for Ollama (`127.0.0.1:11434`), local OpenAI-compatible servers, and strictly opt-in cloud providers (`gemini_cloud`, `anthropic_cloud`), never sending data to cloud APIs unless `cloud_ai_enabled` is explicitly enabled.

## Material Deviations from Suggested Structure
- `apps/desktop/src/{components,pages,hooks,stores,styles,lib}` keeps all TypeScript sources cleanly under `src/` to follow standard Vite/TypeScript resolution conventions.
- Added `engines/workflows/`, `engines/models/`, and `engines/economics/` alongside the 19 listed engine folders so M19, M23, and M24 remain strictly decoupled from HTTP route handlers.
