# 00 START HERE — Independent Claude Opus Audit Handoff

- **Application**: Documentary Studio AI (`v1.0.0`, spec `DSAI-NEON-V1`)
- **Absolute Repository Path**: `/home/antigravity/documentary-studio-ai`
- **Public GitHub Repository**: `https://github.com/Army161/documentary-studio-ai`
- **Git Branch**: `main`
- **Git Commit**: Run `git rev-parse HEAD` (also recorded in final delivery report)
- **Local Application URL**: `http://127.0.0.1:8742` (serves both the FastAPI v1 API and the compiled React/Vite workstation UI; Vite HMR dev preview on `http://127.0.0.1:5173`)
- **Independent Audit Status**: **NOT YET AUDITED** (Gate G12 pending your independent verification; do NOT trust any claim here without running the commands yourself).

## Quick Verification Commands
```bash
cd /home/antigravity/documentary-studio-ai

# 1. Run full backend/integration/security/media/E2E suite (Cases T001-T010)
pytest tests/ -v --tb=short

# 2. Verify TypeScript strict check & Vite production bundle
cd apps/desktop && npm run typecheck && npm run build && cd ../..

# 3. Verify Alembic 32-table upgrade/downgrade roundtrip
alembic -c backend/alembic.ini upgrade head

# 4. Run real headless Chrome Playwright smoke test across all 21 UI destinations
python3 tests/end_to_end/test_browser_smoke.py

# 5. Inspect rendered FFprobe-validated documentary MP4 & companion artifacts
ls -lh data/storage/exports/Verified_V1_Sample_Documentary/
ffprobe -v quiet -print_format json -show_format -show_streams data/storage/exports/Verified_V1_Sample_Documentary/FDIC_Documentary_V1.mp4
```

## Key Handoff Index
- `01_MASTER_SPECIFICATION.md` — System identity & engineering contract
- `02_PRODUCT_DESIGN.md` — Visual tokens, 21-view IA, NLE layout
- `03_ARCHITECTURE.md` — Desktop, FastAPI, SQLite WAL, engine, AI provider layers
- `04_REPOSITORY_MAP.md` — Exact file layout of the repository
- `05_FEATURE_MATRIX.json` — Evidence-backed status for M01–M24 & Windows packaging
- `06_IMPLEMENTATION_STATUS.md` — Completed, partial, and blocked summary
- `07_API_CONTRACTS.md` — Versioned `/api/v1/*` contract & error codes
- `08_DATABASE_SCHEMA.md` — All 32 SQLAlchemy/SQLite WAL entities
- `09_DEPENDENCY_LICENSES.md` — Third-party software & codec compliance audit
- `10_MODEL_LICENSES.json` — Software, weights, and dataset license registry
- `11_SECURITY_REPORT.md` — Threat model, controls, and verified security tests
- `12_TEST_RESULTS.md` — Verbatim pytest, build, and Playwright outputs
- `13_KNOWN_ISSUES.md` — Environment blockers (Linux CPU-only host) & backlog
- `14_PERFORMANCE_RESULTS.md` — Measured FFmpeg/Faster-Whisper/Internet Archive benchmarks
- `15_LAUNCH_INSTRUCTIONS.md` — Linux dev preview & Windows 11 launch instructions
- `16_REVIEW_INSTRUCTIONS.md` — Step-by-step independent audit guide
- `17_RELEASE_CHECKLIST.md` — Gates G01–G12 status checklist
- `18_CLAUDE_AUDIT_TASK.md` — Structured audit prompt & severity rubric (P0–P3)
- `screenshots/` — Sanitized headless Chrome captures of the live application
