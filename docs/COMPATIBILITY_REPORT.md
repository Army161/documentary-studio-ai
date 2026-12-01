# Documentary Studio AI — Compatibility Report

## Host vs. Target Platform Matrix

| Capability | Host VM (Ubuntu 24.04 CPU-only) | Target Windows 11 Workstation | Status on Host |
|---|---|---|---|
| FastAPI Localhost Backend + SQLite WAL (32 tables) | Supported & Verified | Supported via `setup.ps1` / `start.ps1` | `COMPLETE_AND_VERIFIED` |
| React 18 + TypeScript + Vite + Tailwind + ECharts UI (21 views) | Supported & Verified (Chrome Playwright) | Supported in WebView2 & Browser Preview | `COMPLETE_AND_VERIFIED` |
| FFmpeg / FFprobe Video Processing, Restoration & MP4 Rendering (`libx264`/`aac`) | Supported & Verified | Supported | `COMPLETE_AND_VERIFIED` |
| GPU Hardware Video Encoders (`h264_nvenc`, `hevc_nvenc`, `amf`, `qsv`) | No GPU detected | Auto-detected when NVIDIA/AMD/Intel GPU present | `BLOCKED` |
| Faster Whisper Local Transcription (`tiny.en` int8) | Supported & Verified | Supported (CPU & CUDA) | `COMPLETE_AND_VERIFIED` |
| PySceneDetect + OpenCV + Tesseract OCR | Supported & Verified | Supported | `COMPLETE_AND_VERIFIED` |
| Local TTS Narration (`espeak-ng` + normalized WAV + imported narration) | Supported & Verified | Supported (`espeak-ng`/Kokoro/imported WAV) | `COMPLETE_AND_VERIFIED` |
| Real-ESRGAN AI Super-Resolution | No GPU / weights not downloaded | Supported via Model Manager on GPU hosts | `BLOCKED` |
| Demucs Neural Audio Stem Separation | No GPU / weights not downloaded | Supported via Model Manager on GPU hosts | `BLOCKED` |
| Ollama Local LLM Inference | Ollama not installed / multi-GB model unapproved | Auto-detected at `127.0.0.1:11434` | `BLOCKED` |
| Tauri 2 Native Windows `.msi`/`.exe` Bundling & WebView2 Testing | Linux host cannot build Windows MSI or run WebView2 | Build via `cargo tauri build` on Windows 11 with VS Build Tools & WebView2 | `BLOCKED` |
