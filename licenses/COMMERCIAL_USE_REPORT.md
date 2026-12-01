# Commercial Use & Redistribution Compliance Report

## 1. Internal Commercial Documentary Production (Creators & Agencies)
- **Status**: **COMPLIANT** for internal commercial production of YouTube documentaries and educational videos.
- Every default Python/Node library is permissively licensed (MIT, BSD-3-Clause, Apache-2.0, ISC).
- Faster Whisper (`tiny.en`) software and weights are MIT-licensed.
- Noncommercial models (e.g., CC-BY-NC voices or research-only upscalers) are **excluded** from the default workflow.
- Source archival footage is gated by the 11-tier Rights Registry (`engines/licensing/registry.py`), which strictly blocks `RESTRICTED`, `RIGHTS_UNKNOWN`, `NONCOMMERCIAL_ONLY`, and `NO_DERIVATIVES` footage from commercial exports.

## 2. Commercial Software Product Redistribution (Selling / Distributing Installers)
Distinguishing internal usage from software product redistribution highlights three mandatory legal boundaries:
1. **FFmpeg GPL vs. LGPL Builds**: The Ubuntu system package `ffmpeg 6.1.1-3ubuntu5` is compiled with `--enable-gpl` and `libx264`/`libx265`. Do **not** bundle a GPL FFmpeg binary inside a proprietary closed-source installer. Either:
   - Have users install FFmpeg separately (as `setup.ps1` does), OR
   - Bundle an LGPL-only FFmpeg build using `libopenh264` / `libvpx-vp9` / `libsvtav1` and evaluate H.264/HEVC patent pool obligations if distributing codecs commercially.
2. **eSpeak NG (GPL-3.0)**: Used strictly as an optional user-installed CLI subprocess on Linux/Windows. For a closed-source commercial product distribution, bundle Apache-2.0 **Kokoro-82M ONNX** or MIT **Piper** instead of GPL-3.0 `espeak-ng`.
3. **Model Weights vs. Software Licenses**: Always audit `licenses/MODEL_LICENSE_REGISTRY.json` independently for code license, weights license, and training dataset terms before adding new models.
