# Known Issues & Environment Blockers — Documentary Studio AI v1.0.0

## Environment-Specific Blockers (Not Defects)
1. **Windows 11 Native Packaging (`BLOCKED`)**: Build host is Ubuntu 24.04 Linux x86_64. Tauri 2 Rust sources (`apps/desktop/src-tauri/`) and Windows PowerShell scripts (`setup.ps1`, `start.ps1`, `doctor.ps1`, `update.ps1`, `backup.ps1`, `uninstall.ps1`) have been authored and reviewed statically, but `.msi`/`.exe` bundling and Windows WebView2 execution must be verified on Windows 11.
2. **GPU Hardware Acceleration (`BLOCKED`)**: Build host has no GPU. Hardware video encoders (`h264_nvenc`, `hevc_nvenc`, `h264_amf`, `h264_qsv`), Real-ESRGAN AI super-resolution, and Demucs neural stem separation are implemented as gated adapters returning honest `BLOCKED` states until executed on GPU hardware with authorized weights.
3. **Ollama Local LLM (`BLOCKED`)**: Ollama is not installed on this 2-vCPU/7.8 GiB RAM VM and multi-GB LLM weights were not downloaded without authorization. The Ollama adapter (`backend/services/ai_providers.py`) auto-connects when Ollama runs at `127.0.0.1:11434`.

## Known Limitations / Backlog for Post-Audit Iteration
1. **TTS Redistribution License**: `espeak-ng` (GPL-3.0) works cleanly as an external subprocess for internal commercial documentary creation, but commercial software product redistribution should default to Apache-2.0 **Kokoro-82M ONNX** or MIT **Piper** weights.
2. **FFmpeg GPL Codec Build**: System `ffmpeg` on Ubuntu includes GPL `libx264`. Commercial closed-source software distribution requires either user-installed FFmpeg (`setup.ps1`) or an LGPL build (`libopenh264`/`libvpx-vp9`).
3. **Frontend Bundle Chunking**: Vite warns that `dist/assets/index-*.js` is ~1.33 MB (430 KB gzipped) largely due to bundling Apache ECharts; dynamic route-level code splitting can reduce initial load size.
4. **US Treasury API Sandbox Connectivity**: `api.fiscaldata.treasury.gov` timed out from the remote VM egress environment; the connector handles failure gracefully without fabricating data.
5. **Independent Audit Pending**: Gate **G12** (Claude Opus independent audit) has not yet occurred.
