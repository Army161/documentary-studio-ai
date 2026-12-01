# Acceptance Criteria & Release Gates — Documentary Studio AI v1.0.0

## Verification Test Cases (T001–T010)
- **T001**: Import valid media -> real FFprobe metadata, SHA-256 hash, thumbnail, duplicate detection.
- **T002**: Export restricted footage -> strictly blocked (`HTTP 403 RIGHTS_EXPORT_BLOCKED`) with explicit rights reason.
- **T003**: Run video restoration -> real FFmpeg output MP4 exists, FFprobe validates streams, before/after comparison PNGs exist.
- **T004**: Transcribe spoken audio -> real Faster Whisper `tiny.en` produces timestamped segments + `TXT`/`JSON`/`SRT`/`VTT`/`ASS`.
- **T005**: Cancel running processing job -> cooperative cancellation transitions state cleanly to `CANCELLED`.
- **T006**: Restart during resumable chunked job -> `recover_interrupted_jobs()` resumes from SQLite `checkpoints_json` without redoing completed chunks.
- **T007**: Edit multitrack timeline (trim/delete clip) -> re-rendered MP4 duration reflects the actual edit.
- **T008**: Full 18-step documentary vertical slice -> real playable MP4 validated by FFprobe + synchronized audio + branding + financial chart + subtitles + chapters + thumbnail + `Source_Credits.txt` + `License_Report.json` + `Provenance_Manifest.json` + `Quality_Control_Report.json` + `Render_Log.txt`.
- **T009**: Unauthorized local file path access (`/etc/passwd`, `../../../etc/passwd`) -> strictly rejected (`HTTP 403 PATH_OUT_OF_BOUNDS`).
- **T010**: Disable/unavailable AI model -> honest `DISABLED_UNAVAILABLE` / `BLOCKED` state in API and UI.

## Release Gates (G01–G12)
- **G01–G11**: Target of initial build (environment audit, live app/backend, media/rights, real processing, script/narration/timeline, playable MP4 export, provenance/QC, security/licenses, automated tests, Windows scripts, 19-file Claude Opus handoff).
- **G12**: Independent Claude Opus audit + resolution of release-blocking findings (`NOT_STARTED` — pending external review).
