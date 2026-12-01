# Database Schema — Documentary Studio AI v1.0.0

- **Engine**: SQLite 3 with `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`.
- **Migrations**: Managed via Alembic (`backend/alembic.ini`, initial revision `f500419940bb_initial_32_entity_schema.py`), verified via full `upgrade head` -> `downgrade base` -> `upgrade head` automated test.

## All 32 Persistent Entities (`backend/database/models.py`)
1. `projects` — Documentary workspaces, audience profile, target runtime/resolution, brand kit FK.
2. `media_sources` — Official archive connector definitions and rate limits.
3. `media_assets` — Immutable original file paths, SHA-256 hashes, FFprobe technical specs, proxy/thumbnail paths, AI reconstruction flag.
4. `license_records` — 11-tier rights classification, commercial/modification/redistribution flags, attribution, human review status.
5. `license_evidence` — Provenance URLs, captured statements, and evidence hashes.
6. `downloads` — Resumable HTTP download queue records and completion status.
7. `processing_jobs` — Persistent scheduler jobs, states, priority, progress, durable `checkpoints_json`, `metrics_json`, logs, elapsed seconds.
8. `job_dependencies` — Directed edges between dependent `processing_jobs`.
9. `ai_models` — Local/remote AI model registry, hardware constraints, enabled/active/blocked states.
10. `model_licenses` — Distinct software, weights, and dataset licenses per model.
11. `transcripts` — Faster Whisper transcription headers, language probability, RTF timing, export format paths.
12. `transcript_segments` — Timestamped editable segments with word timestamps and confidence scores.
13. `scenes` — Detected shot boundaries, thumbnails, motion/quality scores, pHash, OCR, transcript alignment, inferred topics, `footage_evidence_type`.
14. `scene_embeddings` — Local semantic vectors stored per scene for natural-language retrieval.
15. `visual_overlays` — Detected logos, letterboxing borders, captions, timecodes, copyright notices, rights-review flags.
16. `research_sources` — Authoritative primary/secondary sources with prompt-injection flags and sanitized excerpts.
17. `research_claims` — Claims classified as `verified`, `disputed`, `inferred`, `outdated`, or `unverified` with contradiction/outdated warnings.
18. `scripts` — Evidence-grounded original documentary scripts, chapters JSON, citations, visual/chart specs, approval status.
19. `script_revisions` — Full versioned revision history snapshots per script.
20. `narration_segments` — Cached local TTS or user-recorded voiceover WAV paths, SHA-256, and measured durations.
21. `timelines` — Versioned nondestructive timelines with chapter markers and undo/redo stacks.
22. `timeline_tracks` — The 11 required multitrack lanes per timeline.
23. `timeline_clips` — Nondestructive clip placements referencing assets, narration segments, or graphics.
24. `graphics` — Financial charts and editorial cards with mandatory provenance metadata and PNG/MP4 paths.
25. `brand_kits` — Reusable multi-channel styling, watermarks, and attribution configuration.
26. `workflows` — Versioned persistent DAG automation pipelines.
27. `workflow_nodes` — Individual nodes, dependency keys, review-gate flags, and execution outputs.
28. `export_presets` — YouTube 1080p, YouTube 4K, YouTube 720p Fast, Vertical 9:16, Archival Master presets.
29. `exports` — Rendered documentary packages, encoder metadata, FFprobe verification JSON, artifact paths, and blocked reasons.
30. `quality_reports` — 6-domain Automated Quality Control reports.
31. `application_settings` — Persisted workstation configuration and economics assumptions.
32. `audit_events` — Chronological provenance and security audit log.
