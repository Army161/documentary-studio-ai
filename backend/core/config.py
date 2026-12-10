"""Application configuration, storage layout, atomic I/O, and hardware probing."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psutil


REPO_ROOT = Path(__file__).resolve().parents[2]


def _augment_windows_tool_path() -> None:
    """On Windows, ensure standard per-user WinGet/Ollama/Tesseract/eSpeak directories are on PATH."""
    if platform.system() != "Windows":
        return
    local_app = os.environ.get("LOCALAPPDATA", "")
    prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    candidates = [
        Path(local_app) / "Microsoft" / "WinGet" / "Links" if local_app else None,
        Path(local_app) / "Programs" / "Ollama" if local_app else None,
        Path(prog_files) / "Tesseract-OCR",
        Path(prog_files) / "eSpeak NG",
    ]
    current_parts = os.environ.get("PATH", "").split(os.pathsep)
    existing_lower = {p.lower() for p in current_parts if p}
    added = False
    for cand in candidates:
        if cand and cand.is_dir() and str(cand).lower() not in existing_lower:
            current_parts.append(str(cand))
            existing_lower.add(str(cand).lower())
            added = True
    if added:
        os.environ["PATH"] = os.pathsep.join(current_parts)


_augment_windows_tool_path()

DEFAULT_STORAGE_ROOT = Path(
    os.environ.get("DSAI_STORAGE_ROOT", str(REPO_ROOT / "data" / "storage"))
).resolve()
DEFAULT_DB_PATH = Path(
    os.environ.get("DSAI_DB_PATH", str(REPO_ROOT / "data" / "documentary_studio.db"))
).resolve()

STORAGE_SUBDIRS = (
    "originals",
    "downloads",
    "models",
    "proxies",
    "temp",
    "stems",
    "transcripts",
    "thumbnails",
    "embeddings",
    "projects",
    "graphics",
    "narration",
    "render_cache",
    "exports",
    "license_evidence",
    "logs",
    "backups",
)


@dataclass
class AppConfig:
    app_name: str = "Documentary Studio AI"
    version: str = "1.0.0"
    host: str = "127.0.0.1"
    port: int = int(os.environ.get("DSAI_PORT", "8742"))
    storage_root: Path = field(default_factory=lambda: DEFAULT_STORAGE_ROOT)
    db_path: Path = field(default_factory=lambda: DEFAULT_DB_PATH)
    max_download_bytes: int = int(os.environ.get("DSAI_MAX_DOWNLOAD_BYTES", str(2 * 1024 * 1024 * 1024)))
    max_concurrent_jobs: int = int(os.environ.get("DSAI_MAX_CONCURRENT_JOBS", "2"))
    min_free_disk_bytes: int = 512 * 1024 * 1024  # 512 MB safety floor
    telemetry_enabled: bool = False
    cloud_ai_enabled: bool = False
    auto_publish_enabled: bool = False

    def ensure_storage_layout(self) -> dict[str, Path]:
        self.storage_root.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        paths: dict[str, Path] = {}
        for sub in STORAGE_SUBDIRS:
            p = self.storage_root / sub
            p.mkdir(parents=True, exist_ok=True)
            paths[sub] = p
        return paths

    def subdir(self, name: str) -> Path:
        if name not in STORAGE_SUBDIRS:
            raise ValueError(f"Unknown storage subdirectory: {name}")
        p = self.storage_root / name
        p.mkdir(parents=True, exist_ok=True)
        return p

    def disk_status(self) -> dict[str, Any]:
        self.storage_root.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(self.storage_root)
        return {
            "storage_root": str(self.storage_root),
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "free_gb": round(usage.free / (1024**3), 2),
            "sufficient_space": usage.free >= self.min_free_disk_bytes,
        }


_config: AppConfig | None = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        _config = AppConfig()
        _config.ensure_storage_layout()
    return _config


def set_config(cfg: AppConfig) -> AppConfig:
    global _config
    cfg.ensure_storage_layout()
    _config = cfg
    return _config


def atomic_write_bytes(target: Path, data: bytes) -> Path:
    """Write bytes atomically using a sibling temp file + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, target)
        return target
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def atomic_write_json(target: Path, payload: Any) -> Path:
    return atomic_write_bytes(target, json.dumps(payload, indent=2, default=str).encode("utf-8"))


def atomic_write_text(target: Path, text: str) -> Path:
    return atomic_write_bytes(target, text.encode("utf-8"))


def probe_hardware() -> dict[str, Any]:
    """Probe actual host OS, CPU, RAM, GPU, and FFmpeg encoder availability."""
    mem = psutil.virtual_memory()
    gpu_info: dict[str, Any] = {
        "detected": False,
        "vendor": None,
        "model": None,
        "vram_mb": None,
        "cuda_available": False,
        "utilization_percent": None,
        "memory_used_mb": None,
    }
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            res = subprocess.run(
                [nvidia_smi, "--query-gpu=name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                parts = [p.strip() for p in res.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 4:
                    gpu_info = {
                        "detected": True,
                        "vendor": "NVIDIA",
                        "model": parts[0],
                        "vram_mb": int(float(parts[1])),
                        "memory_used_mb": int(float(parts[2])),
                        "utilization_percent": float(parts[3]),
                        "cuda_available": True,
                    }
        except Exception:
            pass

    ffmpeg_path = shutil.which("ffmpeg")
    encoders_available: list[str] = []
    hw_encoders: list[str] = []
    if ffmpeg_path:
        try:
            res = subprocess.run([ffmpeg_path, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=5, check=False)
            if res.returncode == 0:
                for enc in ("libx264", "libx265", "libsvtav1", "libvpx-vp9", "aac", "libmp3lame", "flac"):
                    if f" {enc} " in res.stdout:
                        encoders_available.append(enc)
                # Only claim hardware encoders if GPU hardware actually supports them
                if gpu_info["cuda_available"]:
                    for enc in ("h264_nvenc", "hevc_nvenc", "av1_nvenc"):
                        if f" {enc} " in res.stdout:
                            hw_encoders.append(enc)
        except Exception:
            pass

    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "architecture": platform.machine(),
        "cpu_count_logical": os.cpu_count() or 1,
        "cpu_count_physical": psutil.cpu_count(logical=False) or 1,
        "cpu_percent": psutil.cpu_percent(interval=0.05),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "ram_available_gb": round(mem.available / (1024**3), 2),
        "ram_percent": mem.percent,
        "gpu": gpu_info,
        "ffmpeg_available": ffmpeg_path is not None,
        "ffprobe_available": shutil.which("ffprobe") is not None,
        "tesseract_available": shutil.which("tesseract") is not None,
        "espeak_available": shutil.which("espeak-ng") is not None,
        "ollama_available": shutil.which("ollama") is not None,
        "software_encoders": encoders_available,
        "hardware_encoders": hw_encoders,
        "windows_native_packaging": platform.system() == "Windows",
    }
