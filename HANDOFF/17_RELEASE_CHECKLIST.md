# 17 Release Checklist — Documentary Studio AI v1.0.0

| Gate | Requirement | Status | Evidence |
|---|---|---|---|
| **G01** | Environment inspected and dependencies documented | **PASSED** | `docs/SYSTEM_AUDIT.md`, `docs/HARDWARE_PROFILE.json`, `docs/DEPENDENCY_STATUS.json`, `docs/COMPATIBILITY_REPORT.md` |
| **G02** | Application launches and real backend is accessible | **PASSED** | `tests/end_to_end/test_browser_smoke.py` (all 21 views live on `127.0.0.1:8749`, 0 console/page errors) |
| **G03** | Media import, metadata, rights, and library work | **PASSED** | `test_case_t001_import_valid_media_metadata_and_dedup`, `test_case_t002_block_restricted_footage_export` |
| **G04** | Core processing operations generate real outputs | **PASSED** | `test_case_t003` (restoration + 720p upscale), `test_case_t004` (Faster Whisper `tiny.en`), M04/M07/M08/M10 integration tests |
| **G05** | Original script, narration, and editing pipeline works | **PASSED** | `test_case_t007_and_t008_full_vertical_slice_and_timeline_edit` (research -> script -> TTS -> matching -> 11-track timeline -> edit changes MP4) |
| **G06** | Actual playable documentary export exists | **PASSED** | `data/storage/exports/Verified_V1_Sample_Documentary/FDIC_Documentary_V1.mp4` (`1280x720`, H.264/AAC, `10.27s`, 924 KB, FFprobe verified) |
| **G07** | Rights and provenance records are complete | **PASSED** | `Source_Credits.txt`, `License_Report.json`, `Provenance_Manifest.json`, `Quality_Control_Report.json` inside sample export |
| **G08** | Security and dependency reviews are recorded | **PASSED** | `HANDOFF/11_SECURITY_REPORT.md`, `licenses/THIRD_PARTY_LICENSES.md`, `licenses/COMMERCIAL_USE_REPORT.md`, `licenses/MODEL_LICENSE_REGISTRY.json`, `licenses/SOFTWARE_BILL_OF_MATERIALS.json` |
| **G09** | Relevant automated tests pass | **PASSED** | `pytest tests/ -v --tb=short` -> `17 passed in 50.00s`; `npm run build` -> `0 errors` |
| **G10** | Windows setup and launch instructions are reproducible | **PARTIALLY_VERIFIED (BLOCKED ON LINUX)** | `setup.ps1`, `start.ps1`, `doctor.ps1`, `update.ps1`, `backup.ps1`, `uninstall.ps1` + Tauri 2 shell authored; native Windows `.msi` & PowerShell execution blocked on Linux host |
| **G11** | Independent-review handoff is complete | **PASSED** | All 19 required files + 4 sanitized screenshots in `HANDOFF/` |
| **G12** | Independent Claude Opus audit completed & release blockers resolved | **NOT_STARTED** | Awaiting external Claude Opus audit |
