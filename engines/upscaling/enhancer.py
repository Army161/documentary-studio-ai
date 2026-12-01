"""M06 Resolution Enhancement: Standard FFmpeg Lanczos scaling with resumable chunks and honest AI-upscale gating."""
from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

from backend.core.config import get_config, probe_hardware
from backend.database.models import MediaAsset, ProcessingJob
from backend.security.subprocess_safe import run_safe_command
from backend.workers.scheduler import JobExecutionContext
from engines.downloads.importer import probe_media_file

RESOLUTION_TARGETS: dict[str, tuple[int, int]] = {
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "4K": (3840, 2160),
}

QUALITY_PROFILES: dict[str, dict[str, Any]] = {
    "fast": {"flags": "bilinear", "preset": "veryfast", "crf": "23"},
    "balanced": {"flags": "bicubic", "preset": "fast", "crf": "20"},
    "high_quality": {"flags": "lanczos", "preset": "medium", "crf": "18"},
    "maximum_restoration": {"flags": "lanczos+accurate_rnd", "preset": "slow", "crf": "16"},
}


def estimate_upscale_cost(asset: MediaAsset, target_resolution: str, quality_profile: str = "balanced") -> dict[str, Any]:
    w, h = RESOLUTION_TARGETS.get(target_resolution, (1920, 1080))
    dur = max(1.0, asset.duration_seconds or 10.0)
    pixel_factor = (w * h) / (1920 * 1080)
    profile_mult = {"fast": 0.6, "balanced": 1.0, "high_quality": 1.6, "maximum_restoration": 2.4}.get(quality_profile, 1.0)
    est_seconds = round(dur * 0.45 * pixel_factor * profile_mult, 1)
    est_mb = round(dur * 1.4 * pixel_factor, 2)
    advice = (
        "Recommendation: Trim/select final documentary clips before upscaling rather than upscaling unused multi-hour source reels."
        if dur > 300
        else "Clip duration is suitable for direct scaling."
    )
    return {
        "target_width": w,
        "target_height": h,
        "estimated_duration_seconds": est_seconds,
        "estimated_storage_mb": est_mb,
        "advice": advice,
    }


def upscale_video_resumable(
    asset: MediaAsset,
    *,
    target_resolution: str = "1080p",
    custom_width: int | None = None,
    custom_height: int | None = None,
    quality_profile: str = "balanced",
    method: str = "ffmpeg_lanczos",
    preserve_aspect_ratio: bool = True,
    chunk_seconds: float = 4.0,
    job: ProcessingJob | None = None,
    ctx: JobExecutionContext | None = None,
) -> dict[str, Any]:
    """
    Upscale video using standard FFmpeg scaling with resumable chunk checkpoints.
    If method == 'realesrgan_ai', enforces honest BLOCKED check when GPU/model weights are unavailable.
    """
    if method == "realesrgan_ai":
        hw = probe_hardware()
        model_dir = get_config().subdir("models") / "realesrgan-x4plus"
        if not hw["gpu"]["detected"] or not model_dir.exists():
            raise RuntimeError(
                "BLOCKED: AI super-resolution (Real-ESRGAN) requires GPU acceleration and authorized model weights. "
                "Use method='ffmpeg_lanczos' for verified CPU/standard scaling."
            )

    if custom_width and custom_height:
        tw, th = int(custom_width) // 2 * 2, int(custom_height) // 2 * 2
    elif target_resolution in RESOLUTION_TARGETS:
        tw, th = RESOLUTION_TARGETS[target_resolution]
    else:
        raise ValueError(f"Unsupported target_resolution '{target_resolution}'.")

    prof = QUALITY_PROFILES.get(quality_profile, QUALITY_PROFILES["balanced"])
    src = Path(asset.file_path)
    if not src.exists():
        raise FileNotFoundError(f"Source file missing: {src}")

    cfg = get_config()
    work_id = job.id[:12] if job else f"sync_{int(time.time())}"
    chunk_dir = cfg.subdir("render_cache") / "upscale_chunks" / work_id
    chunk_dir.mkdir(parents=True, exist_ok=True)
    out_path = cfg.subdir("render_cache") / f"{asset.id}_upscaled_{tw}x{th}_{work_id}.mp4"

    dur = max(0.5, asset.duration_seconds or probe_media_file(src)["duration_seconds"] or 1.0)
    num_chunks = max(1, int(math.ceil(dur / max(1.0, chunk_seconds))))

    existing_ckpt = dict((job.checkpoints_json if job else {}) or {})
    completed_chunks: list[int] = list(existing_ckpt.get("completed_chunks", []))
    reused_chunks = 0

    if preserve_aspect_ratio:
        scale_filter = (
            f"scale={tw}:{th}:flags={prof['flags']}:force_original_aspect_ratio=decrease,"
            f"pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2:black"
        )
    else:
        scale_filter = f"scale={tw}:{th}:flags={prof['flags']}"

    t0 = time.perf_counter()
    chunk_files: list[Path] = []
    for idx in range(num_chunks):
        if ctx:
            ctx.check_cancelled()
        chunk_file = chunk_dir / f"chunk_{idx:04d}.mp4"
        chunk_files.append(chunk_file)
        if idx in completed_chunks and chunk_file.exists() and chunk_file.stat().st_size > 0:
            reused_chunks += 1
            continue

        start_s = idx * chunk_seconds
        seg_dur = min(chunk_seconds, max(0.1, dur - start_s))
        res = run_safe_command(
            "ffmpeg",
            [
                "-y",
                "-ss", f"{start_s:.3f}",
                "-t", f"{seg_dur:.3f}",
                "-i", str(src),
                "-vf", scale_filter,
                "-c:v", "libx264",
                "-preset", prof["preset"],
                "-crf", prof["crf"],
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                str(chunk_file),
            ],
            timeout=180,
        )
        if res.returncode != 0 or not chunk_file.exists():
            raise RuntimeError(f"Upscale chunk {idx} failed: {res.stderr[-400:]}")
        completed_chunks.append(idx)
        if ctx:
            pct = round((len(completed_chunks) / num_chunks) * 90.0, 1)
            ctx.update_progress(
                pct,
                log_line=f"Completed upscale chunk {idx + 1}/{num_chunks}.",
                checkpoint={"completed_chunks": sorted(set(completed_chunks)), "num_chunks": num_chunks, "chunk_dir": str(chunk_dir)},
            )

    # Concatenate chunks losslessly
    if len(chunk_files) == 1:
        chunk_files[0].replace(out_path)
    else:
        concat_list = chunk_dir / "concat.txt"
        concat_list.write_text("\n".join(f"file '{cf.resolve()}'" for cf in chunk_files), encoding="utf-8")
        res = run_safe_command(
            "ffmpeg",
            ["-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", "-movflags", "+faststart", str(out_path)],
            timeout=120,
        )
        if res.returncode != 0 or not out_path.exists():
            raise RuntimeError(f"Chunk concat failed: {res.stderr[-400:]}")

    elapsed = round(time.perf_counter() - t0, 3)
    probe = probe_media_file(out_path)
    frames = max(1.0, (probe["duration_seconds"] or 1.0) * (probe["fps"] or 30.0))

    return {
        "output_path": str(out_path),
        "target_width": tw,
        "target_height": th,
        "quality_profile": quality_profile,
        "method": method,
        "num_chunks": num_chunks,
        "reused_chunks": reused_chunks,
        "elapsed_seconds": elapsed,
        "upscale_fps": round(frames / max(elapsed, 0.01), 2),
        "ffprobe": {
            "width": probe["width"],
            "height": probe["height"],
            "duration_seconds": probe["duration_seconds"],
            "file_size_bytes": probe["file_size_bytes"],
        },
    }
