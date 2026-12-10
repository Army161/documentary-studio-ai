# Third-Party Licenses — Documentary Studio AI v1.0.0

All dependencies are audited separately for **(A) internal commercial documentary production** vs. **(B) redistributing a commercial software binary**.

## Python Backend & Media Engines
| Package | License | Internal Commercial Use | Product Redistribution Notes |
|---|---|---|---|
| FastAPI | MIT | Permitted | Permitted with copyright notice |
| Uvicorn | BSD-3-Clause | Permitted | Permitted with notice |
| Pydantic | MIT | Permitted | Permitted with notice |
| SQLAlchemy | MIT | Permitted | Permitted with notice |
| Alembic | MIT | Permitted | Permitted with notice |
| HTTPX | BSD-3-Clause | Permitted | Permitted with notice |
| OpenCV (`opencv-python-headless`) | Apache-2.0 | Permitted | Permitted with Apache-2.0 NOTICE |
| NumPy | BSD-3-Clause | Permitted | Permitted with notice |
| Pillow | MIT-CMU | Permitted | Permitted with notice |
| Faster Whisper (`faster-whisper` / CTranslate2) | MIT | Permitted | Permitted with notice |
| PySceneDetect (`scenedetect`) | BSD-3-Clause | Permitted | Permitted with notice |
| pytesseract | Apache-2.0 | Permitted | Permitted with notice |
| SoundFile | BSD-3-Clause | Permitted | Permitted with notice (`libsndfile` LGPL-2.1 dynamically linked) |
| Matplotlib | PSF-based (BSD-compatible) | Permitted | Permitted with notice |
| psutil | BSD-3-Clause | Permitted | Permitted with notice |
| pytest / pytest-asyncio | MIT / Apache-2.0 | Dev/Test only | Not bundled in production runtime |
| Click (CLI-Anything harness) | BSD-3-Clause | Permitted | Permitted with notice |
| CLI-Anything methodology (`Army161/CLI-Anything`) | Apache-2.0 | Permitted | Agent-native PEP 420 harness architecture & SKILL.md pattern |

## System Media & OCR Binaries (External Invoked Subprocesses — Not Statically Linked)
| Binary | License | Internal Commercial Use | Product Redistribution Notes |
|---|---|---|---|
| FFmpeg / FFprobe 6.1.1 (Ubuntu build w/ `--enable-gpl` & `libx264`) | GPL-2.0+ (LGPL-2.1+ without GPL codecs) | Permitted for internal commercial video production | **IMPORTANT**: Shipping a GPL-enabled FFmpeg binary inside a proprietary installer triggers GPL compliance; for proprietary redistribution, either let the user install FFmpeg separately via `setup.ps1` OR ship an LGPL build using `libopenh264`/`libvpx-vp9`. H.264/HEVC patent licensing obligations depend on distribution volume. |
| Tesseract OCR 5.3.4 | Apache-2.0 | Permitted | Permitted with Apache-2.0 NOTICE |
| eSpeak NG 1.51 | GPL-3.0 | Permitted for internal commercial voiceover generation | **IMPORTANT**: Invoked as a separate user-installed subprocess; do NOT statically link or bundle inside a closed-source installer without GPL-3.0 compliance. Prefer Apache-2.0 Kokoro ONNX for commercial redistribution. |
| Craft-Anything CLI (`Army161/craft-anything`, optional) | Apache-2.0 | Permitted | Optional external subprocess restricted strictly to read-only `--clean-room` mode; never bundled or enabled with `--deep`, Frida, or ADB. |

## Frontend Desktop/Web Dependencies
| Package | License | Internal Commercial Use | Product Redistribution Notes |
|---|---|---|---|
| React / ReactDOM 18.3.1 | MIT | Permitted | Permitted |
| TypeScript 5.7.3 | Apache-2.0 | Build tool | Permitted |
| Vite 6.x | MIT | Build tool | Permitted |
| Tailwind CSS 3.4.x | MIT | Permitted | Permitted |
| Lucide React | ISC | Permitted | Permitted |
| Zustand 5.x | MIT | Permitted | Permitted |
| TanStack Query 5.x | MIT | Permitted | Permitted |
| Apache ECharts 5.6.x | Apache-2.0 | Permitted | Permitted with Apache-2.0 NOTICE |
| Tauri 2 (Rust shell) | Apache-2.0 / MIT | Permitted | Permitted |
