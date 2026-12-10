# DOCUMENTARY_STUDIO.md — CLI-Anything Harness Analysis & SOP

- **Target Software**: Documentary Studio AI v1.0.0 (`backend/` + `engines/` + SQLite WAL)
- **Methodology Reference**: `Army161/CLI-Anything` (Apache-2.0) — PEP 420 namespace package (`cli_anything/documentary_studio`, no `__init__.py` in `cli_anything/`), dual `--json` / branded REPL modes, locked session persistence, real backend invocation, and subprocess E2E output verification.

## Backend Architecture Mapping
- **Data Layer**: SQLite WAL (`32` SQLAlchemy models) via `open_backend_session()` honoring `DSAI_DB_PATH` and `DSAI_STORAGE_ROOT`.
- **Real Media & AI Processing**: Direct invocation of `engines/` (`discovery`, `downloads`, `licensing`, `restoration`, `transcription`, `scene_detection`, `semantic_search`, `research`, `scripting`, `narration`, `editing`, `rendering`, `quality_control`, `models`, `economics`) backed by real `ffmpeg`, `ffprobe`, `tesseract`, `espeak-ng`, `faster-whisper`, and `scenedetect`.
- **Truthfulness Guarantee**: Never simulates renders or fabricates metrics; GPU-only capabilities (`realesrgan-x4plus`, `demucs-htdemucs`, `ollama-qwen2.5-7b`) report honest `BLOCKED` status in `models` and `system health`.
