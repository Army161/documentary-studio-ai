# 16 Independent Review Instructions (For Claude Opus)

Please treat every completion claim in this repository as **unverified until you reproduce it independently**.

## Recommended Audit Sequence
1. **Verify Repository State & Hygiene**:
   - Check `git status`, `git log -n 5`, and grep for accidentally committed tokens, secrets, or mock/fake dashboard fixtures.
2. **Audit Database & Migrations**:
   - Run `pytest tests/unit/test_security_and_migrations.py -v` and inspect `backend/database/models.py` (32 tables) and `backend/migrations/versions/`.
3. **Audit Security Boundaries**:
   - Inspect `backend/security/auth.py`, `backend/security/paths.py`, `backend/security/subprocess_safe.py`, `backend/security/prompt_defense.py`, `backend/main.py` CORS, and `apps/desktop/src-tauri/tauri.conf.json`.
   - Confirm Case T009 path traversal and SSRF localhost downloads are rejected with `403`.
4. **Re-Run Real Media Processing & E2E Documentary Render**:
   - Run `pytest tests/ -v --tb=short`.
   - Inspect `data/storage/exports/Verified_V1_Sample_Documentary/` directly using `ffprobe` and inspect `Quality_Control_Report.json`, `Provenance_Manifest.json`, `License_Report.json`, `Source_Credits.txt`, `Subtitles.srt`, `Chapters.txt`, and `Render_Log.txt`.
5. **Audit Frontend & Honest Blocked UI States**:
   - Run `cd apps/desktop && npm run typecheck && npm run build`.
   - Run `python3 tests/end_to_end/test_browser_smoke.py` and inspect `HANDOFF/screenshots/*.png`.
   - Verify Overview shows zero fake projects/earnings and Model Manager honestly displays `BLOCKED` banners for CPU-unavailable GPU/Ollama models.
6. **Audit Dependency & Model Licenses**:
   - Review `licenses/THIRD_PARTY_LICENSES.md`, `licenses/MODEL_LICENSE_REGISTRY.json`, `licenses/COMMERCIAL_USE_REPORT.md`, and `licenses/SOFTWARE_BILL_OF_MATERIALS.json`.
7. **Classify Findings**:
   - Report all findings using P0/P1/P2/P3 severity per `18_CLAUDE_AUDIT_TASK.md`.
