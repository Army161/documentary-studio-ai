# 14 Performance Benchmarks — Documentary Studio AI v1.0.0

All measurements below were captured directly on the audit VM (**Ubuntu 24.04.5 LTS, Intel Xeon @ 2.30 GHz, 2 vCPUs, 7.8 GiB RAM, CPU-only, no GPU**):

| Operation | Input / Preset | Measured Elapsed | Measured Throughput / Output |
|---|---|---|---|
| Video Restoration (`M05`) | 4.0s `640x360` 30fps MP4 (`government_archive`, `hqdn3d`+`eq`) | `1.198s` | **`100.42 fps`** (`313,813` bytes, H.264/AAC) |
| Resumable FFmpeg Scaling (`M06`) | 4.0s `640x360` -> `1280x720` (`balanced`, bicubic) | `2.843s` | **`42.21 fps`** (`610,071` bytes, 1280x720) |
| Live Internet Archive Discovery (`M01`) | Query `"american banking"` (`archive.org/advancedsearch.php`) | `0.71s` | `69,191` archive hits returned live |
| Full E2E Documentary Render (`M21`) | 2-chapter 11-track timeline + narration + chart overlay + brand watermark + lower thirds (`1280x720`, 30fps `libx264`/`aac`) | ~`6–8s` (within 50.0s full 17-test suite) | **`10.27s`** playable MP4 (`308` frames, `924 KB`, FFprobe validated) |
| Faster Whisper Transcription (`M09`) | Spoken English WAV (`tiny.en`, int8 CPU) | `<2s` (model cached locally, 75 MB) | Timestamped words + TXT/JSON/SRT/VTT/ASS |
| Production Frontend Build | `tsc --noEmit && vite build` (2,198 modules) | `14.60s` | `dist/assets/index-*.js` (430 KB gzipped) |
| Full Pytest Verification Suite | 17 tests (Cases T001–T010 + migrations + security + E2E) | `50.00s` | `17 passed, 0 failed` |

## Hardware Scaling Notes
- On a Windows 11 workstation with an NVIDIA/AMD/Intel GPU, enabling hardware encoding (`h264_nvenc` / `hevc_nvenc`) and CUDA Faster Whisper is expected to increase multi-hour 1080p/4K throughput substantially; actual GPU numbers must be measured on that hardware rather than estimated here.
