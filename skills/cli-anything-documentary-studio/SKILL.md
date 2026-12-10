---
name: "cli-anything-documentary-studio"
description: "Agent-native CLI-Anything harness for Documentary Studio AI: create projects, search public archives, import & verify media rights, detect scenes, transcribe with Faster Whisper, compose evidence-grounded scripts, synthesize local narration, assemble 11-track timelines, and render FFprobe-validated documentary MP4 packages with JSON output."
---

# cli-anything-documentary-studio

Agent-native command-line interface and interactive REPL for **Documentary Studio AI v1.0.0**, built to the **CLI-Anything (v0.2+)** specification (Apache-2.0 methodology inspired by `Army161/CLI-Anything`).

## Prerequisites & Installation
- Python 3.11+ with Documentary Studio AI dependencies installed (`pip install -r backend/requirements.txt`)
- System binaries on `PATH`: `ffmpeg`, `ffprobe`, `tesseract` (optional OCR), `espeak-ng` (local TTS)
- Install editable console script from the repository root:
  ```bash
  pip install -e agent-harness/
  ```

## Invocation Modes
- **Agent / Machine-Readable JSON Mode** (recommended for AI agents):
  ```bash
  cli-anything-documentary-studio --json <group> <command> [options]
  ```
- **Interactive Branded REPL Mode** (default when invoked with no arguments):
  ```bash
  cli-anything-documentary-studio
  ```

## Command Groups
- `system health` / `system economics`: Probe real CPU/RAM/GPU/FFmpeg/Ollama diagnostics and measured production economics.
- `project create|list|use`: Create and manage documentary projects in SQLite WAL.
- `discover search`: Live public archive queries (`internet_archive`, `prelinger_archives`, `fedflix`, `nasa_media`, `wikimedia_commons`, `library_of_congress`, `huggingface_datasets`).
- `media import|list`: Nondestructive media import with FFprobe metadata, SHA-256 deduplication, and thumbnail extraction.
- `rights set`: Manage 11-tier Rights & Provenance Registry clearance (strictly blocks commercial export of `RESTRICTED` / `RIGHTS_UNKNOWN` / `NONCOMMERCIAL_ONLY` assets).
- `restore <asset_id>`: Real FFmpeg archival restoration (`vintage_film`, `government_archive`, etc.).
- `transcribe <asset_id>`: Real local Faster Whisper transcription exporting `TXT`, `JSON`, `SRT`, `VTT`, `ASS`.
- `scenes detect|search`: PySceneDetect + OpenCV + OCR + local semantic scene search.
- `research add-source|add-claim`: Authoritative primary source & claim verification registry.
- `script generate`: Evidence-grounded original documentary script composition & approval.
- `narration synthesize`: Local TTS normalized narration WAV synthesis.
- `timeline assemble`: Auto-assemble editable 11-track timelines from scripts, narration, and eligible footage.
- `render export`: Compile multitrack timeline into a real FFprobe-validated MP4 + `Subtitles.srt`, `Subtitles.vtt`, `Chapters.txt`, `Source_Credits.txt`, `License_Report.json`, `Provenance_Manifest.json`, `Quality_Control_Report.json`, and `Render_Log.txt`.
- `models`: Inspect local AI model software/weights licenses and honest `INSTALLED` vs `BLOCKED` statuses.

## Complete Agent End-to-End Example
```bash
cli-anything-documentary-studio --json project create --name "FDIC History" --topic "Deposit insurance"
cli-anything-documentary-studio --json media import ./clip.mp4 --classification VERIFIED_PUBLIC_DOMAIN
cli-anything-documentary-studio --json scenes detect <ASSET_ID>
cli-anything-documentary-studio --json script generate --domain banking --approve
cli-anything-documentary-studio --json narration synthesize --script-id <SCRIPT_ID>
cli-anything-documentary-studio --json timeline assemble --script-id <SCRIPT_ID>
cli-anything-documentary-studio --json render export --preset youtube_720p_fast
```
