# API Contracts — Documentary Studio AI (`/api/v1`)

All endpoints bind exclusively to `http://127.0.0.1:8742`. Except for `/api/v1/system/session` (localhost-only handshake) and `/api/v1/system/health`, every endpoint requires `Authorization: Bearer <session_token>` or `X-Session-Token`.

## Core Route Groups
- **System & Files**: `GET /system/session`, `GET /system/health`, `GET /overview`, `GET /files/read?path=...` (strict storage-root boundary guard).
- **Projects**: `GET/POST /projects`, `GET/PATCH/DELETE /projects/{id}`.
- **M01 Discovery**: `GET /discovery/sources`, `POST /discovery/search`.
- **M02 Media Library & Downloads**: `GET /media`, `POST /media/import-path`, `POST /media/upload`, `POST /media/download-url`, `GET /media/downloads`, `POST /media/check-missing`.
- **M03 Rights Registry**: `GET /rights`, `PUT /rights/{asset_id}`, `POST /rights/check-eligibility`.
- **M04 Overlays**: `POST /overlays/analyze/{asset_id}`, `GET /overlays/{asset_id}`, `POST /overlays/{overlay_id}/cleanup-preview`.
- **M05–M06 Restoration & Upscaling**: `GET /restoration/presets`, `POST /restoration/run`, `GET /upscaling/options`, `POST /upscaling/estimate`, `POST /upscaling/run`.
- **M07–M08 Audio**: `POST /audio/restore`, `POST /audio/separate`.
- **M09 Transcription**: `POST /transcription/run`, `GET /transcription`, `PATCH /transcription/segments/{id}`.
- **M10 Scenes & Semantic Search**: `POST /scenes/detect/{asset_id}`, `GET /scenes`, `POST /scenes/search`, `PATCH /scenes/{id}/bookmark`.
- **M11 Research**: `GET/POST /research/sources`, `GET/POST /research/claims`, `GET /research/audit/{project_id}`.
- **M12 Scripts**: `GET /scripts/domains`, `POST /scripts/generate`, `GET /scripts`, `PATCH /scripts/{id}`, `GET /scripts/{id}/revisions`.
- **M13 Narration**: `GET /narration/voices`, `POST /narration/synthesize`, `POST /narration/import`, `GET /narration`.
- **M14–M15 Matching & Timelines**: `POST /matching/script/{script_id}`, `GET/POST /timelines`, `POST /timelines/auto-assemble`, `GET /timelines/{id}`, `POST/PATCH/DELETE /timelines/{id}/clips[/{clip_id}]`, `POST /timelines/{id}/clips/{clip_id}/split`, `POST /timelines/{id}/undo`, `POST /timelines/{id}/redo`.
- **M16–M17 Graphics & Branding**: `GET /graphics/connectors`, `GET /graphics/fetch/{connector_id}`, `GET/POST /graphics`, `GET/POST /brand-kits`, `GET /brand-kits/{id}/export`.
- **M19–M20 Workflows & Scheduler**: `GET /workflows/node-types`, `GET/POST /workflows`, `POST /workflows/{id}/duplicate`, `POST /workflows/{id}/nodes/{key}/approve`, `POST /workflows/{id}/run`, `GET/POST /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/{cancel|pause|resume}`.
- **M21–M24 Exports, QC, Models, Economics & Settings**: `GET /exports/presets`, `GET /exports`, `POST /exports/render`, `POST /qc/run`, `GET /qc`, `GET /models`, `POST /models/{key}/toggle`, `POST /models/{key}/test`, `DELETE /models/{key}`, `GET /economics`, `GET /settings`, `PUT /settings/{key}`, `GET /audit-events`.

## Structured Error Codes
- `401 UNAUTHORIZED` — Missing or invalid per-session Bearer token.
- `403 PATH_OUT_OF_BOUNDS` — Unauthorized local file access attempt (Case T009).
- `403 RIGHTS_EXPORT_BLOCKED` — Commercial export blocked due to asset rights classification/review status (Case T002).
- `403 CLEANUP_PROHIBITED` — Attempted removal of copyright notice or unapproved visual overlay.
- `409 CAPABILITY_BLOCKED` / `MODEL_DISABLED_OR_BLOCKED` — Honest blocked response when GPU/model is unavailable or disabled (Case T010).
