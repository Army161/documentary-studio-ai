# Changelog

All notable changes to Documentary Studio AI (`DSAI-NEON-V1`) are documented in this file.

## [1.0.0] - 2026-11-30
### Added
- Initial architecture, PRD, product design, database schema (32 SQLite WAL entities + Alembic migrations), and API contracts (`docs/`).
- Localhost-only FastAPI backend (`127.0.0.1:8742`) with per-session Bearer token authentication, strict storage path boundary guards, safe argument-array subprocess execution, and prompt-injection sanitization.
- Persistent SQLite-backed job scheduler with cooperative cancellation, durable chunk checkpoints, and crash recovery.
- Modular engines covering M01–M24: live public archive discovery, resumable downloads, 11-tier Rights & Provenance Registry, OpenCV+Tesseract overlay detection, FFmpeg/OpenCV video restoration and scaling, FFmpeg audio restoration, Faster Whisper (`tiny.en`) transcription, PySceneDetect/OpenCV scene intelligence + semantic indexing, Research & Claim Verification, Original Script Studio + AI Provider adapters, local TTS narration + imported narration, Intelligent Footage Matching, 11-track Nondestructive Timeline Editor, Financial Charts & Graphics Studio, Brand Kits, Subtitles/Chapters/Publishing Packager, DAG Automation Builder, FFmpeg MP4 Documentary Renderer + FFprobe QC, Local Model Manager, and Production Economics.
- React 18 + TypeScript + Vite + Tailwind + Zustand + TanStack Query + Apache ECharts workstation implementing all 21 navigation destinations plus Tauri 2 desktop shell (`apps/desktop/src-tauri/`).
- Windows 11 PowerShell management scripts (`setup.ps1`, `start.ps1`, `doctor.ps1`, `update.ps1`, `backup.ps1`, `uninstall.ps1`).
- Automated test suite covering Cases T001–T010, Alembic migrations, Playwright browser smoke tests, and real playable documentary MP4 export validated with FFprobe.
- Complete 19-file independent audit handoff package (`HANDOFF/`).
