"""Register real background job handlers with the PersistentJobScheduler."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import atomic_write_text, get_config
from backend.database.models import MediaAsset, ProcessingJob, Project, Timeline
from backend.workers.scheduler import JobExecutionContext, scheduler
from engines.audio.processor import restore_audio_asset
from engines.rendering.renderer import render_documentary_export
from engines.restoration.processor import restore_video_asset
from engines.scene_detection.analyzer import detect_and_index_scenes
from engines.transcription.whisper_engine import transcribe_asset
from engines.upscaling.enhancer import upscale_video_resumable


def _handle_video_restoration(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    asset_id = (job.input_assets_json or [None])[0]
    asset = db.get(MediaAsset, asset_id) if asset_id else None
    if not asset:
        raise ValueError(f"Asset '{asset_id}' not found.")
    ctx.update_progress(15.0, log_line=f"Starting restoration ({job.config_json.get('preset', 'government_archive')}) on '{asset.title}'.")
    ctx.check_cancelled()
    res = restore_video_asset(
        asset,
        preset=job.config_json.get("preset", "government_archive"),
        options=job.config_json.get("options"),
    )
    return {
        "output_paths": [res["output_path"]],
        "metrics": {"restoration_fps": res["restoration_fps"], "elapsed_seconds": res["elapsed_seconds"]},
        "checkpoints": {"result": res},
    }


def _handle_video_upscaling(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    asset_id = (job.input_assets_json or [None])[0]
    asset = db.get(MediaAsset, asset_id) if asset_id else None
    if not asset:
        raise ValueError(f"Asset '{asset_id}' not found.")
    res = upscale_video_resumable(
        asset,
        target_resolution=job.config_json.get("target_resolution", "1080p"),
        custom_width=job.config_json.get("custom_width"),
        custom_height=job.config_json.get("custom_height"),
        quality_profile=job.config_json.get("quality_profile", "balanced"),
        method=job.config_json.get("method", "ffmpeg_lanczos"),
        preserve_aspect_ratio=bool(job.config_json.get("preserve_aspect_ratio", True)),
        chunk_seconds=float(job.config_json.get("chunk_seconds", 4.0)),
        job=job,
        ctx=ctx,
    )
    return {
        "output_paths": [res["output_path"]],
        "metrics": {"upscale_fps": res["upscale_fps"], "reused_chunks": res["reused_chunks"]},
        "checkpoints": {"result": res},
    }


def _handle_audio_restoration(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    asset_id = (job.input_assets_json or [None])[0]
    asset = db.get(MediaAsset, asset_id) if asset_id else None
    if not asset:
        raise ValueError(f"Asset '{asset_id}' not found.")
    ctx.check_cancelled()
    res = restore_audio_asset(asset, **{k: v for k, v in (job.config_json or {}).items() if k in {
        "highpass_hz", "lowpass_hz", "hum_freq_hz", "denoise", "declick", "compress",
        "normalize_loudness", "target_lufs", "true_peak_db", "output_format", "channels",
    }})
    return {
        "output_paths": [res["output_path"]],
        "metrics": {"elapsed_seconds": res["elapsed_seconds"]},
        "checkpoints": {"result": res},
    }


def _handle_transcription(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    asset_id = (job.input_assets_json or [None])[0]
    asset = db.get(MediaAsset, asset_id) if asset_id else None
    if not asset:
        raise ValueError(f"Asset '{asset_id}' not found.")
    ctx.check_cancelled()
    tr = transcribe_asset(
        db,
        asset,
        model_name=job.config_json.get("model_name", "tiny.en"),
        language=job.config_json.get("language", "en"),
    )
    return {
        "output_paths": list((tr.output_paths_json or {}).values()),
        "metrics": {"processing_seconds": tr.processing_seconds, "duration_seconds": tr.duration_seconds},
        "checkpoints": {"transcript_id": tr.id},
    }


def _handle_scene_detection(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    asset_id = (job.input_assets_json or [None])[0]
    asset = db.get(MediaAsset, asset_id) if asset_id else None
    if not asset:
        raise ValueError(f"Asset '{asset_id}' not found.")
    ctx.check_cancelled()
    scenes = detect_and_index_scenes(db, asset, threshold=float(job.config_json.get("threshold", 24.0)))
    thumbs = [s.thumbnail_path for s in scenes if s.thumbnail_path]
    return {
        "output_paths": thumbs,
        "metrics": {"scenes_detected": len(scenes)},
        "checkpoints": {"scene_ids": [s.id for s in scenes]},
    }


def _handle_documentary_render(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    project = db.get(Project, job.project_id) if job.project_id else None
    timeline_id = job.config_json.get("timeline_id")
    timeline = db.get(Timeline, timeline_id) if timeline_id else None
    if not project or not timeline:
        raise ValueError("Valid project_id and timeline_id are required for documentary rendering.")
    ctx.check_cancelled()
    exp = render_documentary_export(
        db,
        project=project,
        timeline=timeline,
        preset_key=job.config_json.get("preset_key", "youtube_1080p"),
        title=job.config_json.get("title"),
        burn_subtitles=job.config_json.get("burn_subtitles"),
        commercial_export=bool(job.config_json.get("commercial_export", True)),
    )
    return {
        "output_paths": [exp.video_path],
        "metrics": {"render_seconds": exp.render_seconds, "duration_seconds": exp.duration_seconds},
        "checkpoints": {"export_id": exp.id},
    }


def _handle_resumable_batch(job: ProcessingJob, ctx: JobExecutionContext, db: Session) -> dict[str, Any]:
    """Resumable chunked processor verifying durable checkpoint preservation across restarts and cancellations."""
    total_chunks = int(job.config_json.get("total_chunks", 4))
    delay = float(job.config_json.get("chunk_delay_seconds", 0.05))
    ckpt = dict(job.checkpoints_json or {})
    done: list[int] = list(ckpt.get("completed_chunks", []))
    reused = len(done)

    out_dir = get_config().subdir("render_cache") / "batch_jobs" / job.id[:12]
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[str] = []

    for idx in range(total_chunks):
        ctx.check_cancelled()
        chunk_file = out_dir / f"part_{idx:03d}.txt"
        outputs.append(str(chunk_file))
        if idx in done and chunk_file.exists():
            continue
        if delay > 0:
            steps = max(1, int(delay / 0.05))
            for _ in range(steps):
                ctx.check_cancelled()
                time.sleep(min(0.05, delay))
        atomic_write_text(chunk_file, f"job={job.id} chunk={idx}\n")
        done.append(idx)
        ctx.update_progress(
            round((len(done) / total_chunks) * 100.0, 1),
            log_line=f"Processed chunk {idx + 1}/{total_chunks}.",
            checkpoint={"completed_chunks": sorted(set(done)), "reused_chunks": reused},
        )
    return {"output_paths": outputs, "metrics": {"reused_chunks": reused, "total_chunks": total_chunks}}


def register_all_handlers() -> None:
    scheduler.register_handler("video_restoration", _handle_video_restoration)
    scheduler.register_handler("video_upscaling", _handle_video_upscaling)
    scheduler.register_handler("audio_restoration", _handle_audio_restoration)
    scheduler.register_handler("transcription", _handle_transcription)
    scheduler.register_handler("scene_detection", _handle_scene_detection)
    scheduler.register_handler("documentary_render", _handle_documentary_render)
    scheduler.register_handler("resumable_batch", _handle_resumable_batch)
