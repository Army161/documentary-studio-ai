"""M24 Production Economics: Real measured telemetry vs. clearly labeled editable cost/revenue assumptions."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import get_config, probe_hardware
from backend.database.models import ApplicationSetting, Export, MediaAsset, ProcessingJob, Transcript


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def compute_production_economics(db: Session) -> dict[str, Any]:
    """Return measured production telemetry separated strictly from user-editable economic estimates."""
    cfg = get_config()
    hw = probe_hardware()

    jobs = db.query(ProcessingJob).all()
    exports = db.query(Export).filter(Export.status == "COMPLETED").all()
    transcripts = db.query(Transcript).all()
    assets = db.query(MediaAsset).all()

    total_jobs = len(jobs)
    failed_jobs = sum(1 for j in jobs if j.state == "FAILED")
    retried_jobs = sum(1 for j in jobs if (j.retry_count or 0) > 0)
    total_job_seconds = round(sum(float(j.elapsed_seconds or 0.0) for j in jobs), 3)

    restoration_fps_vals = [float(j.metrics_json["restoration_fps"]) for j in jobs if j.metrics_json and "restoration_fps" in j.metrics_json]
    upscale_fps_vals = [float(j.metrics_json["upscale_fps"]) for j in jobs if j.metrics_json and "upscale_fps" in j.metrics_json]

    total_tr_audio = sum(float(t.duration_seconds or 0.0) for t in transcripts)
    total_tr_proc = sum(float(t.processing_seconds or 0.0) for t in transcripts)
    transcription_rtf = round(total_tr_proc / total_tr_audio, 4) if total_tr_audio > 0 else None

    total_finished_sec = sum(float(e.duration_seconds or 0.0) for e in exports)
    total_render_sec = sum(float(e.render_seconds or 0.0) for e in exports)
    render_throughput_x = round(total_finished_sec / total_render_sec, 3) if total_render_sec > 0 else None

    total_source_sec = sum(float(a.duration_seconds or 0.0) for a in assets)
    proc_sec_per_finished_min = round((total_render_sec / (total_finished_sec / 60.0)), 2) if total_finished_sec > 0 else None

    storage_total_bytes = _dir_size_bytes(cfg.storage_root)
    cache_bytes = _dir_size_bytes(cfg.subdir("render_cache")) + _dir_size_bytes(cfg.subdir("temp"))

    assumptions_row = db.get(ApplicationSetting, "economics_assumptions")
    assumptions: dict[str, Any] = (assumptions_row.value_json if assumptions_row else None) or {
        "electricity_usd_per_kwh": 0.16,
        "estimated_system_watts": 95.0,
        "hardware_cost_usd": 1500.0,
        "hardware_lifespan_hours": 8000.0,
        "optional_cloud_cost_usd": 0.0,
        "optional_software_cost_usd": 0.0,
        "user_labor_usd_per_hour": 35.0,
        "hypothetical_rpm_usd": 12.0,
        "hypothetical_views_per_video": 25000,
    }

    # Estimate cost per finished documentary hour based on actual measured compute time + editable assumptions
    compute_hours = max(total_job_seconds, total_render_sec) / 3600.0
    kwh_used = compute_hours * (float(assumptions.get("estimated_system_watts", 95.0)) / 1000.0)
    electricity_cost = round(kwh_used * float(assumptions.get("electricity_usd_per_kwh", 0.16)), 4)
    depreciation_per_hr = float(assumptions.get("hardware_cost_usd", 1500.0)) / max(1.0, float(assumptions.get("hardware_lifespan_hours", 8000.0)))
    depreciation_cost = round(compute_hours * depreciation_per_hr, 4)
    total_measured_compute_cost = round(
        electricity_cost
        + depreciation_cost
        + float(assumptions.get("optional_cloud_cost_usd", 0.0))
        + float(assumptions.get("optional_software_cost_usd", 0.0)),
        4,
    )
    hypothetical_rev = round(
        (float(assumptions.get("hypothetical_views_per_video", 25000)) / 1000.0)
        * float(assumptions.get("hypothetical_rpm_usd", 12.0)),
        2,
    )

    return {
        "measured_observations": {
            "total_jobs": total_jobs,
            "failed_job_rate": round(failed_jobs / total_jobs, 4) if total_jobs else 0.0,
            "retry_rate": round(retried_jobs / total_jobs, 4) if total_jobs else 0.0,
            "restoration_fps_avg": round(sum(restoration_fps_vals) / len(restoration_fps_vals), 2) if restoration_fps_vals else None,
            "upscaling_fps_avg": round(sum(upscale_fps_vals) / len(upscale_fps_vals), 2) if upscale_fps_vals else None,
            "transcription_real_time_factor": transcription_rtf,
            "render_throughput_realtime_x": render_throughput_x,
            "processing_seconds_per_finished_minute": proc_sec_per_finished_min,
            "total_source_minutes": round(total_source_sec / 60.0, 2),
            "total_finished_minutes": round(total_finished_sec / 60.0, 2),
            "total_exports_completed": len(exports),
            "total_compute_seconds": round(max(total_job_seconds, total_render_sec), 2),
            "storage_used_mb": round(storage_total_bytes / (1024**2), 2),
            "cache_used_mb": round(cache_bytes / (1024**2), 2),
            "gpu_utilization_percent": hw["gpu"]["utilization_percent"],
        },
        "editable_assumptions": assumptions,
        "hypothetical_estimates": {
            "disclaimer": "Estimates based on user-editable assumptions — NOT actual platform earnings or guaranteed YouTube RPM.",
            "estimated_electricity_usd": electricity_cost,
            "estimated_depreciation_usd": depreciation_cost,
            "estimated_total_compute_cost_usd": total_measured_compute_cost,
            "hypothetical_revenue_per_video_usd": hypothetical_rev,
        },
    }
