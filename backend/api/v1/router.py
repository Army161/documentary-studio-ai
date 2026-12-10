"""Versioned FastAPI v1 router exposing all 24 Documentary Studio AI modules."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.api.v1 import schemas
from backend.core.config import get_config, probe_hardware
from backend.database.models import (
    ApplicationSetting,
    AuditEvent,
    BrandKit,
    Download,
    Export,
    ExportPreset,
    Graphic,
    LicenseRecord,
    MediaAsset,
    MediaSource,
    NarrationSegment,
    ProcessingJob,
    Project,
    QualityReport,
    ResearchClaim,
    ResearchSource,
    Scene,
    Script,
    ScriptRevision,
    Timeline,
    TimelineClip,
    TimelineTrack,
    Transcript,
    TranscriptSegment,
    VisualOverlay,
    Workflow,
    WorkflowNode,
)
from backend.database.session import get_db
from backend.security.auth import assert_localhost, auth_manager, is_remote_mode, require_session_auth
from backend.security.paths import sanitize_filename, validate_safe_path
from backend.services.ai_providers import detect_providers
from backend.workers.scheduler import scheduler
from engines.audio.processor import restore_audio_asset, separate_audio_stems
from engines.branding.brand_kits import create_brand_kit, export_brand_kit_dict
from engines.discovery.connectors import MANUAL_IMPORT_CONNECTORS, unified_search
from engines.downloads.importer import check_missing_files, download_authorized_url, import_local_media
from engines.economics.telemetry import compute_production_economics
from engines.editing.timeline_engine import (
    auto_assemble_timeline,
    create_timeline,
    match_footage_for_script,
    push_undo_snapshot,
    recompute_timeline_duration,
    redo_timeline,
    split_clip,
    undo_timeline,
)
from engines.graphics.generator import (
    PUBLIC_ECONOMIC_DATA_CONNECTORS,
    fetch_public_economic_series,
    generate_graphic,
    parse_csv_series,
)
from engines.licensing.registry import (
    COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS,
    RIGHTS_CLASSIFICATIONS,
    evaluate_commercial_eligibility,
    update_license_record,
)
from engines.models.manager import list_models_with_licenses, remove_model, set_model_enabled, test_model_compatibility
from engines.narration.tts_engine import (
    AVAILABLE_LOCAL_VOICES,
    import_user_narration,
    synthesize_narration_segment,
    synthesize_script_narration,
)
from engines.overlays.detector import (
    analyze_visual_overlays,
    apply_authorized_cleanup_preview,
    find_clean_source_candidates,
)
from engines.quality_control.checker import run_quality_control
from engines.rendering.renderer import render_documentary_export
from engines.research.workspace import add_research_claim, add_research_source, audit_project_research
from engines.restoration.processor import RESTORATION_PRESETS, restore_video_asset
from engines.scene_detection.analyzer import detect_and_index_scenes
from engines.scripting.studio import SUPPORTED_DOMAINS, generate_original_script, update_script_content
from engines.semantic_search.indexer import semantic_search_scenes
from engines.transcription.whisper_engine import export_transcript_formats, transcribe_asset
from engines.upscaling.enhancer import QUALITY_PROFILES, RESOLUTION_TARGETS, estimate_upscale_cost, upscale_video_resumable
from engines.workflows.dag_engine import SUPPORTED_NODE_TYPES, create_workflow, duplicate_workflow, execute_workflow

router = APIRouter(prefix="/api/v1")


def _model_dict(obj: Any) -> dict[str, Any]:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns}


# ---------------------------------------------------------------------------
# System, Session Bootstrap & Dashboard Overview
# ---------------------------------------------------------------------------
@router.get("/system/session")
def get_localhost_session(request: Request) -> dict[str, Any]:
    """Localhost handshake returning per-process token locally, or signaling API-key auth in remote mode."""
    cfg = get_config()
    if is_remote_mode():
        return {
            "app_name": cfg.app_name,
            "version": cfg.version,
            "remote_mode": True,
            "auth_required": True,
            "session_token": None,
        }
    assert_localhost(request)
    return {
        "app_name": cfg.app_name,
        "version": cfg.version,
        "remote_mode": False,
        "auth_required": False,
        "session_token": auth_manager.token,
        "host": cfg.host,
        "port": cfg.port,
    }


@router.get("/system/health")
def system_health(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = get_config()
    hw = probe_hardware()
    disk = cfg.disk_status()
    providers = detect_providers(db)
    models = list_models_with_licenses(db)
    return {
        "status": "OK",
        "version": cfg.version,
        "hardware": hw,
        "disk": disk,
        "ai_providers": providers,
        "models_summary": {
            "total": len(models),
            "installed": sum(1 for m in models if m["installed"]),
            "blocked": sum(1 for m in models if m["status"] == "BLOCKED"),
        },
        "blocked_environment_capabilities": [
            cap for cap, blocked in [
                ("windows_native_msi_installer", not hw["windows_native_packaging"]),
                ("gpu_hardware_encoders", len(hw["hardware_encoders"]) == 0),
                ("ollama_local_llm", not hw["ollama_available"]),
            ] if blocked
        ],
    }


@router.get("/overview", dependencies=[Depends(require_session_auth)])
def get_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Real dashboard overview strictly computed from persistent SQLite data (zero fabricated metrics)."""
    projects = db.query(Project).order_by(Project.updated_at.desc()).all()
    assets = db.query(MediaAsset).all()
    licenses = db.query(LicenseRecord).all()
    jobs = db.query(ProcessingJob).all()
    exports = db.query(Export).order_by(Export.created_at.desc()).all()

    approved_asset_ids = {
        l.asset_id for l in licenses
        if l.classification in COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS and l.human_review_status == "approved"
    }
    approved_hours = round(
        sum(a.duration_seconds for a in assets if a.id in approved_asset_ids) / 3600.0,
        3,
    )
    pending_reviews = sum(1 for l in licenses if l.human_review_status != "approved" or l.classification not in COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS)

    return {
        "counts": {
            "active_projects": len(projects),
            "imported_assets": len(assets),
            "approved_footage_hours": approved_hours,
            "pending_rights_reviews": pending_reviews,
            "running_jobs": sum(1 for j in jobs if j.state == "RUNNING"),
            "queued_jobs": sum(1 for j in jobs if j.state == "QUEUED"),
            "failed_jobs": sum(1 for j in jobs if j.state == "FAILED"),
            "completed_jobs": sum(1 for j in jobs if j.state == "COMPLETED"),
            "completed_exports": sum(1 for e in exports if e.status == "COMPLETED"),
        },
        "hardware": probe_hardware(),
        "disk": get_config().disk_status(),
        "economics": compute_production_economics(db),
        "recent_projects": [_model_dict(p) for p in projects[:6]],
        "recent_exports": [_model_dict(e) for e in exports[:6]],
    }


# ---------------------------------------------------------------------------
# Safe Local File Streaming (Strict Storage Boundary Enforced — Case T009)
# ---------------------------------------------------------------------------
@router.get("/files/read", dependencies=[Depends(require_session_auth)])
def read_authorized_file(path: str = Query(..., description="Path strictly inside authorized storage root")) -> FileResponse:
    safe_path = validate_safe_path(path, must_exist=True, allow_directory=False)
    return FileResponse(str(safe_path))


# ---------------------------------------------------------------------------
# Projects CRUD
# ---------------------------------------------------------------------------
@router.get("/projects", dependencies=[Depends(require_session_auth)])
def list_projects(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(p) for p in db.query(Project).order_by(Project.updated_at.desc()).all()]


@router.post("/projects", dependencies=[Depends(require_session_auth)], status_code=201)
def create_project(payload: schemas.ProjectCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = Project(**payload.model_dump())
    db.add(proj)
    db.flush()
    db.add(AuditEvent(project_id=proj.id, event_type="project.created", entity_type="project", entity_id=proj.id, summary=f"Created project '{proj.name}'."))
    db.commit()
    db.refresh(proj)
    return _model_dict(proj)


@router.get("/projects/{project_id}", dependencies=[Depends(require_session_auth)])
def get_project(project_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project not found."})
    return _model_dict(proj)


@router.patch("/projects/{project_id}", dependencies=[Depends(require_session_auth)])
def update_project(project_id: str, payload: schemas.ProjectUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project not found."})
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(proj, k, v)
    db.commit()
    db.refresh(proj)
    return _model_dict(proj)


@router.delete("/projects/{project_id}", dependencies=[Depends(require_session_auth)])
def delete_project(project_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project not found."})
    # Note: MediaAssets have ondelete=SET NULL so original source media is NEVER deleted
    db.delete(proj)
    db.commit()
    return {"deleted": True, "project_id": project_id, "original_media_preserved": True}


# ---------------------------------------------------------------------------
# M01 Media Discovery
# ---------------------------------------------------------------------------
@router.get("/discovery/sources", dependencies=[Depends(require_session_auth)])
def list_discovery_sources(db: Session = Depends(get_db)) -> dict[str, Any]:
    sources = [_model_dict(s) for s in db.query(MediaSource).order_by(MediaSource.name.asc()).all()]
    return {"sources": sources, "manual_import_guides": MANUAL_IMPORT_CONNECTORS}


@router.post("/discovery/search", dependencies=[Depends(require_session_auth)])
def search_discovery(payload: schemas.DiscoverySearchRequest) -> dict[str, Any]:
    return unified_search(
        payload.connector,
        payload.query,
        page=payload.page,
        rows=payload.rows,
        year_from=payload.year_from,
        year_to=payload.year_to,
        local_dir=payload.local_dir,
    )


# ---------------------------------------------------------------------------
# M02 Downloads & Media Library
# ---------------------------------------------------------------------------
@router.get("/media", dependencies=[Depends(require_session_auth)])
def list_media(
    project_id: str | None = None,
    media_type: str | None = None,
    q: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(MediaAsset, LicenseRecord).outerjoin(LicenseRecord, LicenseRecord.asset_id == MediaAsset.id)
    if project_id:
        query = query.filter(MediaAsset.project_id == project_id)
    if media_type:
        query = query.filter(MediaAsset.media_type == media_type)
    if q:
        query = query.filter(MediaAsset.title.ilike(f"%{q}%"))
    items: list[dict[str, Any]] = []
    for asset, lic in query.order_by(MediaAsset.created_at.desc()).all():
        row = _model_dict(asset)
        row["rights"] = _model_dict(lic) if lic else None
        items.append(row)
    return items


@router.post("/media/import-path", dependencies=[Depends(require_session_auth)], status_code=201)
def import_media_by_path(payload: schemas.MediaImportPathRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        asset, is_dup = import_local_media(db, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_MEDIA", "message": str(exc)})
    lic = db.query(LicenseRecord).filter(LicenseRecord.asset_id == asset.id).first()
    return {"asset": _model_dict(asset), "rights": _model_dict(lic) if lic else None, "is_duplicate": is_dup}


@router.post("/media/upload", dependencies=[Depends(require_session_auth)], status_code=201)
async def upload_media_file(
    file: UploadFile = File(...),
    project_id: str | None = Form(default=None),
    title: str | None = Form(default=None),
    classification: str = Form(default="RIGHTS_UNKNOWN"),
    source_organization: str = Form(default="User Upload"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cfg = get_config()
    safe_name = sanitize_filename(file.filename or "upload.mp4")
    dest = cfg.subdir("downloads") / safe_name
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    try:
        asset, is_dup = import_local_media(
            db,
            source_path=dest,
            project_id=project_id,
            title=title or Path(safe_name).stem,
            source_organization=source_organization,
            classification=classification,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_MEDIA", "message": str(exc)})
    lic = db.query(LicenseRecord).filter(LicenseRecord.asset_id == asset.id).first()
    return {"asset": _model_dict(asset), "rights": _model_dict(lic) if lic else None, "is_duplicate": is_dup}


@router.post("/media/download-url", dependencies=[Depends(require_session_auth)])
def download_media_url(payload: schemas.DownloadUrlRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        dl = download_authorized_url(db, **payload.model_dump())
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail={"code": "SSRF_BLOCKED", "message": str(exc)})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_URL", "message": str(exc)})
    return _model_dict(dl)


@router.get("/media/downloads", dependencies=[Depends(require_session_auth)])
def list_downloads(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(d) for d in db.query(Download).order_by(Download.created_at.desc()).all()]


@router.post("/media/check-missing", dependencies=[Depends(require_session_auth)])
def run_missing_check(project_id: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    missing = check_missing_files(db, project_id=project_id)
    return {"missing_count": len(missing), "missing": missing}


# ---------------------------------------------------------------------------
# M03 Rights & Provenance Registry
# ---------------------------------------------------------------------------
@router.get("/rights", dependencies=[Depends(require_session_auth)])
def list_rights(project_id: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    q = db.query(LicenseRecord, MediaAsset).join(MediaAsset, MediaAsset.id == LicenseRecord.asset_id)
    if project_id:
        q = q.filter(MediaAsset.project_id == project_id)
    records = []
    for lic, asset in q.order_by(LicenseRecord.updated_at.desc()).all():
        d = _model_dict(lic)
        d["asset_title"] = asset.title
        d["source_organization"] = asset.source_organization
        d["sha256"] = asset.sha256
        d["commercial_eligible"] = (
            lic.classification in COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS
            and lic.commercial_use_allowed
            and lic.modification_allowed
            and lic.human_review_status == "approved"
        )
        records.append(d)
    return {"classifications": sorted(RIGHTS_CLASSIFICATIONS.keys()), "records": records}


@router.put("/rights/{asset_id}", dependencies=[Depends(require_session_auth)])
def update_asset_rights(asset_id: str, payload: schemas.RightsUpdateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    if not db.get(MediaAsset, asset_id):
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Media asset not found."})
    try:
        lic = update_license_record(db, asset_id=asset_id, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_CLASSIFICATION", "message": str(exc)})
    return _model_dict(lic)


@router.post("/rights/check-eligibility", dependencies=[Depends(require_session_auth)])
def check_rights_eligibility(asset_ids: list[str], db: Session = Depends(get_db)) -> dict[str, Any]:
    return evaluate_commercial_eligibility(db, asset_ids)


# ---------------------------------------------------------------------------
# M04 Visual Overlay Intelligence
# ---------------------------------------------------------------------------
@router.post("/overlays/analyze/{asset_id}", dependencies=[Depends(require_session_auth)])
def run_overlay_analysis(asset_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    overlays = analyze_visual_overlays(db, asset)
    clean_sources = find_clean_source_candidates(db, asset)
    return {"overlays": [_model_dict(o) for o in overlays], "clean_source_discovery": clean_sources}


@router.get("/overlays/{asset_id}", dependencies=[Depends(require_session_auth)])
def list_overlays(asset_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(o) for o in db.query(VisualOverlay).filter(VisualOverlay.asset_id == asset_id).all()]


@router.post("/overlays/{overlay_id}/cleanup-preview", dependencies=[Depends(require_session_auth)])
def overlay_cleanup_preview(overlay_id: str, authorize: bool = False, db: Session = Depends(get_db)) -> dict[str, Any]:
    ov = db.get(VisualOverlay, overlay_id)
    if not ov:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Overlay record not found."})
    asset = db.get(MediaAsset, ov.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    try:
        out = apply_authorized_cleanup_preview(db, ov, asset, authorize_cleanup=authorize)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail={"code": "CLEANUP_PROHIBITED", "message": str(exc)})
    return {"preview_path": str(out), "overlay_id": ov.id}


# ---------------------------------------------------------------------------
# M05 Video Restoration & M06 Upscaling
# ---------------------------------------------------------------------------
@router.get("/restoration/presets", dependencies=[Depends(require_session_auth)])
def list_restoration_presets() -> dict[str, Any]:
    return {"presets": RESTORATION_PRESETS}


@router.post("/restoration/run", dependencies=[Depends(require_session_auth)])
def run_restoration(payload: schemas.RestorationRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    if payload.async_job:
        job = scheduler.enqueue(
            db,
            job_type="video_restoration",
            project_id=asset.project_id,
            input_assets=[asset.id],
            config={"preset": payload.preset, "options": payload.options},
        )
        return {"job": _model_dict(job)}
    try:
        return restore_video_asset(asset, preset=payload.preset, options=payload.options)
    except RuntimeError as exc:
        if "BLOCKED:" in str(exc):
            raise HTTPException(status_code=409, detail={"code": "CAPABILITY_BLOCKED", "message": str(exc)})
        raise HTTPException(status_code=500, detail={"code": "RESTORATION_FAILED", "message": str(exc)})


@router.get("/upscaling/options", dependencies=[Depends(require_session_auth)])
def list_upscaling_options() -> dict[str, Any]:
    hw = probe_hardware()
    return {
        "resolutions": RESOLUTION_TARGETS,
        "quality_profiles": list(QUALITY_PROFILES.keys()),
        "methods": [
            {"id": "ffmpeg_lanczos", "name": "Standard FFmpeg Lanczos Scaling", "status": "AVAILABLE"},
            {
                "id": "realesrgan_ai",
                "name": "Real-ESRGAN AI Super-Resolution",
                "status": "AVAILABLE" if hw["gpu"]["detected"] else "BLOCKED",
                "blocked_reason": "" if hw["gpu"]["detected"] else "No GPU detected and Real-ESRGAN weights not authorized/installed.",
            },
        ],
    }


@router.post("/upscaling/estimate", dependencies=[Depends(require_session_auth)])
def estimate_upscale(payload: schemas.UpscaleRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    return estimate_upscale_cost(asset, payload.target_resolution, payload.quality_profile)


@router.post("/upscaling/run", dependencies=[Depends(require_session_auth)])
def run_upscale(payload: schemas.UpscaleRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    if payload.async_job:
        job = scheduler.enqueue(
            db,
            job_type="video_upscaling",
            project_id=asset.project_id,
            input_assets=[asset.id],
            config=payload.model_dump(exclude={"asset_id", "async_job"}),
        )
        return {"job": _model_dict(job)}
    try:
        return upscale_video_resumable(
            asset,
            target_resolution=payload.target_resolution,
            custom_width=payload.custom_width,
            custom_height=payload.custom_height,
            quality_profile=payload.quality_profile,
            method=payload.method,
            preserve_aspect_ratio=payload.preserve_aspect_ratio,
            chunk_seconds=payload.chunk_seconds,
        )
    except RuntimeError as exc:
        if "BLOCKED:" in str(exc):
            raise HTTPException(status_code=409, detail={"code": "CAPABILITY_BLOCKED", "message": str(exc)})
        raise HTTPException(status_code=500, detail={"code": "UPSCALE_FAILED", "message": str(exc)})


# ---------------------------------------------------------------------------
# M07 Audio Restoration & M08 Stem Separation
# ---------------------------------------------------------------------------
@router.post("/audio/restore", dependencies=[Depends(require_session_auth)])
def run_audio_restore(payload: schemas.AudioRestoreRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    return restore_audio_asset(asset, **payload.model_dump(exclude={"asset_id"}))


@router.post("/audio/separate", dependencies=[Depends(require_session_auth)])
def run_stem_separate(payload: schemas.StemSeparateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    try:
        return separate_audio_stems(asset, engine=payload.engine)
    except RuntimeError as exc:
        if "BLOCKED:" in str(exc):
            raise HTTPException(status_code=409, detail={"code": "CAPABILITY_BLOCKED", "message": str(exc)})
        raise HTTPException(status_code=500, detail={"code": "SEPARATION_FAILED", "message": str(exc)})


# ---------------------------------------------------------------------------
# M09 Transcription
# ---------------------------------------------------------------------------
@router.post("/transcription/run", dependencies=[Depends(require_session_auth)])
def run_transcription(payload: schemas.TranscribeRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    asset = db.get(MediaAsset, payload.asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    try:
        tr = transcribe_asset(db, asset, model_name=payload.model_name, language=payload.language)
    except RuntimeError as exc:
        if "BLOCKED:" in str(exc):
            raise HTTPException(status_code=409, detail={"code": "MODEL_DISABLED_OR_BLOCKED", "message": str(exc)})
        raise HTTPException(status_code=500, detail={"code": "TRANSCRIPTION_FAILED", "message": str(exc)})
    segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == tr.id).order_by(TranscriptSegment.segment_index.asc()).all()
    return {"transcript": _model_dict(tr), "segments": [_model_dict(s) for s in segs]}


@router.get("/transcription", dependencies=[Depends(require_session_auth)])
def list_transcripts(project_id: str | None = None, asset_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Transcript)
    if project_id:
        q = q.filter(Transcript.project_id == project_id)
    if asset_id:
        q = q.filter(Transcript.asset_id == asset_id)
    out = []
    for tr in q.order_by(Transcript.created_at.desc()).all():
        d = _model_dict(tr)
        segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == tr.id).order_by(TranscriptSegment.segment_index.asc()).all()
        d["segments"] = [_model_dict(s) for s in segs]
        out.append(d)
    return out


@router.patch("/transcription/segments/{segment_id}", dependencies=[Depends(require_session_auth)])
def edit_transcript_segment(segment_id: str, payload: schemas.TranscriptSegmentUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    seg = db.get(TranscriptSegment, segment_id)
    if not seg:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Segment not found."})
    seg.text = payload.text.strip()
    db.flush()
    tr = db.get(Transcript, seg.transcript_id)
    assert tr is not None
    all_segs = db.query(TranscriptSegment).filter(TranscriptSegment.transcript_id == tr.id).order_by(TranscriptSegment.segment_index.asc()).all()
    tr.full_text = " ".join(s.text for s in all_segs).strip()
    tr.output_paths_json = export_transcript_formats(tr.id, [
        {"segment_index": s.segment_index, "start_seconds": s.start_seconds, "end_seconds": s.end_seconds, "text": s.text, "confidence": s.confidence, "words": s.words_json}
        for s in all_segs
    ])
    db.commit()
    return _model_dict(seg)


# ---------------------------------------------------------------------------
# M10 Scene & Semantic Intelligence
# ---------------------------------------------------------------------------
@router.post("/scenes/detect/{asset_id}", dependencies=[Depends(require_session_auth)])
def run_scene_detection(asset_id: str, threshold: float = 24.0, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    asset = db.get(MediaAsset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Asset not found."})
    scenes = detect_and_index_scenes(db, asset, threshold=threshold)
    return [_model_dict(s) for s in scenes]


@router.get("/scenes", dependencies=[Depends(require_session_auth)])
def list_scenes(project_id: str | None = None, asset_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Scene)
    if project_id:
        q = q.filter(Scene.project_id == project_id)
    if asset_id:
        q = q.filter(Scene.asset_id == asset_id)
    return [_model_dict(s) for s in q.order_by(Scene.created_at.desc(), Scene.scene_index.asc()).all()]


@router.post("/scenes/search", dependencies=[Depends(require_session_auth)])
def search_scenes(payload: schemas.SceneSearchRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    results = semantic_search_scenes(
        db,
        payload.query,
        project_id=payload.project_id,
        only_commercial_eligible=payload.only_commercial_eligible,
        limit=payload.limit,
    )
    return {"query": payload.query, "count": len(results), "results": results}


@router.patch("/scenes/{scene_id}/bookmark", dependencies=[Depends(require_session_auth)])
def toggle_scene_bookmark(scene_id: str, bookmarked: bool = True, evidence_type: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Scene not found."})
    scene.is_bookmarked = bookmarked
    if evidence_type in ("verified_event", "illustrative"):
        scene.footage_evidence_type = evidence_type
    db.commit()
    db.refresh(scene)
    return _model_dict(scene)


# ---------------------------------------------------------------------------
# M11 Research & Verification Workspace
# ---------------------------------------------------------------------------
@router.post("/research/sources", dependencies=[Depends(require_session_auth)], status_code=201)
def create_research_source(payload: schemas.ResearchSourceCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    src = add_research_source(db, **payload.model_dump())
    return _model_dict(src)


@router.get("/research/sources", dependencies=[Depends(require_session_auth)])
def list_research_sources(project_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(s) for s in db.query(ResearchSource).filter(ResearchSource.project_id == project_id).order_by(ResearchSource.created_at.desc()).all()]


@router.post("/research/claims", dependencies=[Depends(require_session_auth)], status_code=201)
def create_research_claim(payload: schemas.ResearchClaimCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        claim = add_research_claim(db, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_CLAIM", "message": str(exc)})
    return _model_dict(claim)


@router.get("/research/claims", dependencies=[Depends(require_session_auth)])
def list_research_claims(project_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(c) for c in db.query(ResearchClaim).filter(ResearchClaim.project_id == project_id).order_by(ResearchClaim.created_at.desc()).all()]


@router.get("/research/audit/{project_id}", dependencies=[Depends(require_session_auth)])
def get_research_audit(project_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return audit_project_research(db, project_id)


# ---------------------------------------------------------------------------
# M12 Original Script Studio
# ---------------------------------------------------------------------------
@router.get("/scripts/domains", dependencies=[Depends(require_session_auth)])
def list_script_domains() -> dict[str, Any]:
    return {"domains": SUPPORTED_DOMAINS, "default_audience": "American adults aged 50 and older"}


@router.post("/scripts/generate", dependencies=[Depends(require_session_auth)], status_code=201)
def create_original_script(payload: schemas.ScriptGenerateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = db.get(Project, payload.project_id)
    if not proj:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project not found."})
    sc = generate_original_script(
        db,
        project=proj,
        domain=payload.domain,
        audience_profile=payload.audience_profile,
        target_duration_minutes=payload.target_duration_minutes,
        custom_angle=payload.custom_angle,
        include_cta=payload.include_cta,
    )
    return _model_dict(sc)


@router.get("/scripts", dependencies=[Depends(require_session_auth)])
def list_scripts(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Script)
    if project_id:
        q = q.filter(Script.project_id == project_id)
    return [_model_dict(s) for s in q.order_by(Script.updated_at.desc()).all()]


@router.patch("/scripts/{script_id}", dependencies=[Depends(require_session_auth)])
def edit_script(script_id: str, payload: schemas.ScriptUpdateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    sc = db.get(Script, script_id)
    if not sc:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Script not found."})
    updated = update_script_content(db, sc, **payload.model_dump())
    return _model_dict(updated)


@router.get("/scripts/{script_id}/revisions", dependencies=[Depends(require_session_auth)])
def list_script_revisions(script_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(r) for r in db.query(ScriptRevision).filter(ScriptRevision.script_id == script_id).order_by(ScriptRevision.version_number.desc()).all()]


# ---------------------------------------------------------------------------
# M13 Local AI Narration
# ---------------------------------------------------------------------------
@router.get("/narration/voices", dependencies=[Depends(require_session_auth)])
def list_voices() -> dict[str, Any]:
    return {"voices": AVAILABLE_LOCAL_VOICES}


@router.post("/narration/synthesize", dependencies=[Depends(require_session_auth)], status_code=201)
def run_narration_synthesis(payload: schemas.NarrationSynthesizeRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        if payload.script_id and not payload.text:
            sc = db.get(Script, payload.script_id)
            if not sc:
                raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Script not found."})
            segs = synthesize_script_narration(
                db,
                sc,
                voice_id=payload.voice_id,
                speed=payload.speed,
                pause_after_ms=payload.pause_after_ms,
                pronunciation_dict=payload.pronunciation_dict,
            )
            return {"segments": [_model_dict(s) for s in segs]}
        seg = synthesize_narration_segment(
            db,
            project_id=payload.project_id,
            script_id=payload.script_id,
            text=payload.text or "Documentary Studio AI narration preview.",
            voice_id=payload.voice_id,
            speed=payload.speed,
            pause_after_ms=payload.pause_after_ms,
            pronunciation_dict=payload.pronunciation_dict,
        )
        return {"segments": [_model_dict(seg)]}
    except RuntimeError as exc:
        if "BLOCKED:" in str(exc):
            raise HTTPException(status_code=409, detail={"code": "MODEL_DISABLED_OR_BLOCKED", "message": str(exc)})
        raise HTTPException(status_code=500, detail={"code": "NARRATION_FAILED", "message": str(exc)})


@router.post("/narration/import", dependencies=[Depends(require_session_auth)], status_code=201)
def import_narration_audio(payload: schemas.NarrationImportRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    seg = import_user_narration(db, **payload.model_dump())
    return _model_dict(seg)


@router.get("/narration", dependencies=[Depends(require_session_auth)])
def list_narration_segments(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(NarrationSegment)
    if project_id:
        q = q.filter(NarrationSegment.project_id == project_id)
    return [_model_dict(s) for s in q.order_by(NarrationSegment.chapter_index.asc(), NarrationSegment.segment_index.asc()).all()]


# ---------------------------------------------------------------------------
# M14 Footage Matching & M15 Multitrack Timeline Editor
# ---------------------------------------------------------------------------
@router.post("/matching/script/{script_id}", dependencies=[Depends(require_session_auth)])
def match_script_footage(script_id: str, only_commercial_eligible: bool = True, db: Session = Depends(get_db)) -> dict[str, Any]:
    sc = db.get(Script, script_id)
    if not sc:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Script not found."})
    shot_list = match_footage_for_script(db, project_id=sc.project_id, script=sc, only_commercial_eligible=only_commercial_eligible)
    return {"script_id": sc.id, "shot_list": shot_list}


@router.post("/timelines", dependencies=[Depends(require_session_auth)], status_code=201)
def api_create_timeline(payload: schemas.TimelineCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = create_timeline(db, **payload.model_dump())
    return get_timeline_detail(tl.id, db)


@router.post("/timelines/auto-assemble", dependencies=[Depends(require_session_auth)], status_code=201)
def api_auto_assemble(payload: schemas.TimelineAutoAssembleRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    sc = db.get(Script, payload.script_id)
    if not sc:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Script not found."})
    tl = auto_assemble_timeline(db, project_id=payload.project_id, script=sc, name=payload.name)
    return get_timeline_detail(tl.id, db)


@router.get("/timelines", dependencies=[Depends(require_session_auth)])
def list_timelines(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Timeline)
    if project_id:
        q = q.filter(Timeline.project_id == project_id)
    return [_model_dict(t) for t in q.order_by(Timeline.updated_at.desc()).all()]


@router.get("/timelines/{timeline_id}", dependencies=[Depends(require_session_auth)])
def get_timeline_detail(timeline_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    if not tl:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline not found."})
    tracks = db.query(TimelineTrack).filter(TimelineTrack.timeline_id == tl.id).order_by(TimelineTrack.track_order.asc()).all()
    clips = db.query(TimelineClip).filter(TimelineClip.timeline_id == tl.id).order_by(TimelineClip.start_seconds.asc()).all()
    return {
        "timeline": _model_dict(tl),
        "tracks": [_model_dict(tr) for tr in tracks],
        "clips": [_model_dict(c) for c in clips],
    }


@router.post("/timelines/{timeline_id}/clips", dependencies=[Depends(require_session_auth)], status_code=201)
def add_timeline_clip(timeline_id: str, payload: schemas.TimelineClipCreate, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    if not tl:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline not found."})
    push_undo_snapshot(db, tl)
    clip = TimelineClip(timeline_id=tl.id, **payload.model_dump())
    db.add(clip)
    db.flush()
    recompute_timeline_duration(db, tl)
    db.commit()
    db.refresh(clip)
    return _model_dict(clip)


@router.patch("/timelines/{timeline_id}/clips/{clip_id}", dependencies=[Depends(require_session_auth)])
def update_timeline_clip(timeline_id: str, clip_id: str, payload: schemas.TimelineClipUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    clip = db.get(TimelineClip, clip_id)
    if not tl or not clip or clip.timeline_id != tl.id:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline clip not found."})
    push_undo_snapshot(db, tl)
    for k, v in payload.model_dump(exclude_none=True).items():
        setattr(clip, k, v)
    recompute_timeline_duration(db, tl)
    db.commit()
    db.refresh(clip)
    return _model_dict(clip)


@router.delete("/timelines/{timeline_id}/clips/{clip_id}", dependencies=[Depends(require_session_auth)])
def delete_timeline_clip(timeline_id: str, clip_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    clip = db.get(TimelineClip, clip_id)
    if not tl or not clip or clip.timeline_id != tl.id:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline clip not found."})
    push_undo_snapshot(db, tl)
    db.delete(clip)
    db.flush()
    recompute_timeline_duration(db, tl)
    db.commit()
    return {"deleted": True, "clip_id": clip_id, "timeline_duration_seconds": tl.duration_seconds}


@router.post("/timelines/{timeline_id}/clips/{clip_id}/split", dependencies=[Depends(require_session_auth)])
def api_split_clip(timeline_id: str, clip_id: str, payload: schemas.SplitClipRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    clip = db.get(TimelineClip, clip_id)
    if not tl or not clip or clip.timeline_id != tl.id:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline clip not found."})
    try:
        first, second = split_clip(db, tl, clip, payload.split_at_seconds)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_SPLIT", "message": str(exc)})
    return {"first": _model_dict(first), "second": _model_dict(second)}


@router.post("/timelines/{timeline_id}/undo", dependencies=[Depends(require_session_auth)])
def api_undo_timeline(timeline_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    if not tl:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline not found."})
    ok = undo_timeline(db, tl)
    return {"undone": ok, **get_timeline_detail(tl.id, db)}


@router.post("/timelines/{timeline_id}/redo", dependencies=[Depends(require_session_auth)])
def api_redo_timeline(timeline_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    tl = db.get(Timeline, timeline_id)
    if not tl:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Timeline not found."})
    ok = redo_timeline(db, tl)
    return {"redone": ok, **get_timeline_detail(tl.id, db)}


# ---------------------------------------------------------------------------
# M16 Graphics & Financial Charts
# ---------------------------------------------------------------------------
@router.get("/graphics/connectors", dependencies=[Depends(require_session_auth)])
def list_economic_connectors() -> dict[str, Any]:
    return {"connectors": PUBLIC_ECONOMIC_DATA_CONNECTORS}


@router.get("/graphics/fetch/{connector_id}", dependencies=[Depends(require_session_auth)])
def fetch_economic_data(connector_id: str) -> dict[str, Any]:
    try:
        return fetch_public_economic_series(connector_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_CONNECTOR", "message": str(exc)})


@router.post("/graphics", dependencies=[Depends(require_session_auth)], status_code=201)
def create_graphic(payload: schemas.GraphicCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    data = dict(payload.data or {})
    if payload.csv_text:
        try:
            data.update(parse_csv_series(payload.csv_text))
        except Exception as exc:
            raise HTTPException(status_code=400, detail={"code": "INVALID_CSV", "message": str(exc)})
    try:
        g = generate_graphic(
            db,
            project_id=payload.project_id,
            graphic_type=payload.graphic_type,
            title=payload.title,
            data_source=payload.data_source,
            date_range=payload.date_range,
            units=payload.units,
            last_updated=payload.last_updated,
            methodology=payload.methodology,
            data=data,
            style=payload.style,
            render_animation=payload.render_animation,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_GRAPHIC", "message": str(exc)})
    return _model_dict(g)


@router.get("/graphics", dependencies=[Depends(require_session_auth)])
def list_graphics(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Graphic)
    if project_id:
        q = q.filter(Graphic.project_id == project_id)
    return [_model_dict(g) for g in q.order_by(Graphic.created_at.desc()).all()]


# ---------------------------------------------------------------------------
# M17 Channel Brand Kits
# ---------------------------------------------------------------------------
@router.get("/brand-kits", dependencies=[Depends(require_session_auth)])
def list_brand_kits(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(k) for k in db.query(BrandKit).order_by(BrandKit.created_at.desc()).all()]


@router.post("/brand-kits", dependencies=[Depends(require_session_auth)], status_code=201)
def api_create_brand_kit(payload: schemas.BrandKitCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    kit = create_brand_kit(db, **payload.model_dump())
    return _model_dict(kit)


@router.get("/brand-kits/{kit_id}/export", dependencies=[Depends(require_session_auth)])
def api_export_brand_kit(kit_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    kit = db.get(BrandKit, kit_id)
    if not kit:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Brand kit not found."})
    return export_brand_kit_dict(kit)


# ---------------------------------------------------------------------------
# M19 Automation Workflow Builder
# ---------------------------------------------------------------------------
@router.get("/workflows/node-types", dependencies=[Depends(require_session_auth)])
def list_workflow_node_types() -> dict[str, Any]:
    return {"node_types": SUPPORTED_NODE_TYPES}


@router.get("/workflows", dependencies=[Depends(require_session_auth)])
def list_workflows(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Workflow)
    if project_id:
        q = q.filter(Workflow.project_id == project_id)
    result = []
    for wf in q.order_by(Workflow.updated_at.desc()).all():
        nodes = db.query(WorkflowNode).filter(WorkflowNode.workflow_id == wf.id).all()
        d = _model_dict(wf)
        d["nodes"] = [_model_dict(n) for n in nodes]
        result.append(d)
    return result


@router.post("/workflows", dependencies=[Depends(require_session_auth)], status_code=201)
def api_create_workflow(payload: schemas.WorkflowCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        wf = create_workflow(db, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "INVALID_WORKFLOW", "message": str(exc)})
    nodes = db.query(WorkflowNode).filter(WorkflowNode.workflow_id == wf.id).all()
    d = _model_dict(wf)
    d["nodes"] = [_model_dict(n) for n in nodes]
    return d


@router.post("/workflows/{workflow_id}/duplicate", dependencies=[Depends(require_session_auth)], status_code=201)
def api_duplicate_workflow(workflow_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Workflow not found."})
    dup = duplicate_workflow(db, wf)
    nodes = db.query(WorkflowNode).filter(WorkflowNode.workflow_id == dup.id).all()
    d = _model_dict(dup)
    d["nodes"] = [_model_dict(n) for n in nodes]
    return d


@router.post("/workflows/{workflow_id}/nodes/{node_key}/approve", dependencies=[Depends(require_session_auth)])
def approve_workflow_gate(workflow_id: str, node_key: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    node = db.query(WorkflowNode).filter(WorkflowNode.workflow_id == workflow_id, WorkflowNode.node_key == node_key).first()
    if not node:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Workflow node not found."})
    node.gate_approved = True
    node.status = "QUEUED"
    db.commit()
    db.refresh(node)
    return _model_dict(node)


@router.post("/workflows/{workflow_id}/run", dependencies=[Depends(require_session_auth)])
def run_workflow(workflow_id: str, single_node_key: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    wf = db.get(Workflow, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Workflow not found."})
    try:
        return execute_workflow(db, wf, single_node_key=single_node_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "WORKFLOW_ERROR", "message": str(exc)})


# ---------------------------------------------------------------------------
# M20 Persistent Processing Scheduler & Jobs
# ---------------------------------------------------------------------------
@router.get("/jobs", dependencies=[Depends(require_session_auth)])
def list_jobs(project_id: str | None = None, state: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(ProcessingJob)
    if project_id:
        q = q.filter(ProcessingJob.project_id == project_id)
    if state:
        q = q.filter(ProcessingJob.state == state)
    return [_model_dict(j) for j in q.order_by(ProcessingJob.created_at.desc()).all()]


@router.post("/jobs", dependencies=[Depends(require_session_auth)], status_code=201)
def enqueue_job(payload: schemas.JobEnqueueRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = scheduler.enqueue(db, **payload.model_dump())
    return _model_dict(job)


@router.get("/jobs/{job_id}", dependencies=[Depends(require_session_auth)])
def get_job(job_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = db.get(ProcessingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Job not found."})
    return _model_dict(job)


@router.post("/jobs/{job_id}/cancel", dependencies=[Depends(require_session_auth)])
def cancel_job(job_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = scheduler.cancel(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Job not found."})
    return _model_dict(job)


@router.post("/jobs/{job_id}/pause", dependencies=[Depends(require_session_auth)])
def pause_job(job_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = scheduler.pause(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Job not found."})
    return _model_dict(job)


@router.post("/jobs/{job_id}/resume", dependencies=[Depends(require_session_auth)])
def resume_job(job_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    job = scheduler.resume(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Job not found."})
    return _model_dict(job)


# ---------------------------------------------------------------------------
# M21 Rendering & Exports + M22 Automated Quality Control
# ---------------------------------------------------------------------------
@router.get("/exports/presets", dependencies=[Depends(require_session_auth)])
def list_export_presets(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(p) for p in db.query(ExportPreset).all()]


@router.get("/exports", dependencies=[Depends(require_session_auth)])
def list_exports(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Export)
    if project_id:
        q = q.filter(Export.project_id == project_id)
    return [_model_dict(e) for e in q.order_by(Export.created_at.desc()).all()]


@router.post("/exports/render", dependencies=[Depends(require_session_auth)], status_code=201)
def api_render_export(payload: schemas.RenderExportRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = db.get(Project, payload.project_id)
    tl = db.get(Timeline, payload.timeline_id)
    if not proj or not tl:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project or timeline not found."})
    if payload.async_job:
        job = scheduler.enqueue(
            db,
            job_type="documentary_render",
            project_id=proj.id,
            config=payload.model_dump(exclude={"project_id", "async_job"}),
        )
        return {"job": _model_dict(job)}
    try:
        exp = render_documentary_export(
            db,
            project=proj,
            timeline=tl,
            preset_key=payload.preset_key,
            title=payload.title,
            burn_subtitles=payload.burn_subtitles,
            commercial_export=payload.commercial_export,
        )
        return _model_dict(exp)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail={"code": "RIGHTS_EXPORT_BLOCKED", "message": str(exc)})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "RENDER_VALIDATION_ERROR", "message": str(exc)})


@router.post("/qc/run", dependencies=[Depends(require_session_auth)], status_code=201)
def api_run_qc(project_id: str, export_id: str | None = None, timeline_id: str | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project not found."})
    exp = db.get(Export, export_id) if export_id else None
    tl = db.get(Timeline, timeline_id) if timeline_id else None
    qr = run_quality_control(db, project=proj, export=exp, timeline=tl)
    return _model_dict(qr)


@router.get("/qc", dependencies=[Depends(require_session_auth)])
def list_qc_reports(project_id: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(QualityReport)
    if project_id:
        q = q.filter(QualityReport.project_id == project_id)
    return [_model_dict(r) for r in q.order_by(QualityReport.created_at.desc()).all()]


# ---------------------------------------------------------------------------
# M23 Local AI Model Manager
# ---------------------------------------------------------------------------
@router.get("/models", dependencies=[Depends(require_session_auth)])
def api_list_models(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"models": list_models_with_licenses(db), "providers": detect_providers(db)}


@router.post("/models/{model_key}/toggle", dependencies=[Depends(require_session_auth)])
def api_toggle_model(model_key: str, enabled: bool = True, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        m = set_model_enabled(db, model_key, enabled)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": str(exc)})
    return _model_dict(m)


@router.post("/models/{model_key}/test", dependencies=[Depends(require_session_auth)])
def api_test_model(model_key: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        return test_model_compatibility(db, model_key)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": str(exc)})


@router.delete("/models/{model_key}", dependencies=[Depends(require_session_auth)])
def api_remove_model(model_key: str, confirm: bool = False, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        return remove_model(db, model_key, confirm=confirm)
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail={"code": "CONFIRMATION_REQUIRED", "message": str(exc)})
    except KeyError as exc:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": str(exc)})


# ---------------------------------------------------------------------------
# M24 Production Economics & Settings
# ---------------------------------------------------------------------------
@router.get("/economics", dependencies=[Depends(require_session_auth)])
def api_get_economics(db: Session = Depends(get_db)) -> dict[str, Any]:
    return compute_production_economics(db)


@router.get("/settings", dependencies=[Depends(require_session_auth)])
def list_settings(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_model_dict(s) for s in db.query(ApplicationSetting).order_by(ApplicationSetting.category.asc(), ApplicationSetting.key.asc()).all()]


@router.put("/settings/{key}", dependencies=[Depends(require_session_auth)])
def update_setting(key: str, payload: schemas.SettingUpdateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    row = db.get(ApplicationSetting, key)
    if not row:
        row = ApplicationSetting(key=key, value_json=payload.value, category=payload.category, description=payload.description)
        db.add(row)
    else:
        row.value_json = payload.value
        if payload.description:
            row.description = payload.description
    db.commit()
    db.refresh(row)
    return _model_dict(row)


@router.get("/audit-events", dependencies=[Depends(require_session_auth)])
def list_audit_events(project_id: str | None = None, limit: int = 50, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(AuditEvent)
    if project_id:
        q = q.filter(AuditEvent.project_id == project_id)
    return [_model_dict(e) for e in q.order_by(AuditEvent.created_at.desc()).limit(min(limit, 200)).all()]


# ---------------------------------------------------------------------------
# Guided YouTube Documentary Generator & Inline Publishing Kit
# ---------------------------------------------------------------------------
@router.post("/projects/{project_id}/generate-youtube-documentary", dependencies=[Depends(require_session_auth)], status_code=201)
def generate_youtube_documentary_pipeline(
    project_id: str,
    payload: schemas.GuidedYoutubeDocumentaryRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    End-to-end guided YouTube documentary generator:
    1. Enforces M03 commercial rights clearance on project video assets (refuses if none cleared).
    2. Indexes scenes if not yet indexed.
    3. Generates & approves an evidence-grounded original script.
    4. Synthesizes local TTS narration (if local TTS available; skips gracefully if user imported narration exists).
    5. Auto-assembles an editable 11-track timeline.
    6. Renders real FFprobe-validated MP4 + full YouTube Publishing Package (Thumbnail, SRT, VTT, Chapters, Description, Credits, QC).
    """
    proj = db.get(Project, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Project not found."})

    video_assets = (
        db.query(MediaAsset)
        .filter(MediaAsset.project_id == proj.id, MediaAsset.media_type == "video")
        .all()
    )
    if not video_assets:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "NO_VIDEO_ASSETS",
                "message": "Import at least one video asset into Media Library (04) and clear its rights in Rights Registry (05) before generating a YouTube documentary.",
            },
        )

    elig = evaluate_commercial_eligibility(db, [a.id for a in video_assets])
    cleared_ids = {c["asset_id"] for c in elig["cleared_assets"]}
    if not cleared_ids:
        reasons = "; ".join(v["reason"] for v in elig["violations"][:3])
        raise HTTPException(
            status_code=403,
            detail={
                "code": "RIGHTS_EXPORT_BLOCKED",
                "message": f"No commercially cleared video assets found for this project: {reasons}",
            },
        )

    # Index scenes for any cleared video assets missing scenes
    scenes_indexed = 0
    for asset in video_assets:
        if asset.id in cleared_ids:
            existing = db.query(Scene).filter(Scene.asset_id == asset.id).count()
            if existing == 0:
                scenes_indexed += len(detect_and_index_scenes(db, asset))

    # Generate & approve original script
    sc = generate_original_script(
        db,
        project=proj,
        domain=payload.domain,
        target_duration_minutes=payload.target_duration_minutes,
        custom_angle=payload.custom_angle,
        include_cta=payload.include_cta,
    )
    sc = update_script_content(db, sc, approval_status="approved", change_summary="Approved via Guided YouTube Documentary Generator")

    # Synthesize local narration if available, else reuse existing imported narration
    narration_note = "synthesized_local_tts"
    try:
        segs = synthesize_script_narration(db, sc, voice_id=payload.voice_id, speed=payload.speed)
    except RuntimeError as exc:
        existing_narr = db.query(NarrationSegment).filter(NarrationSegment.project_id == proj.id).all()
        if existing_narr:
            segs = existing_narr
            narration_note = f"reused_existing_narration ({exc})"
        else:
            segs = []
            narration_note = f"no_tts_fallback_source_audio ({exc})"

    # Auto-assemble 11-track timeline & render real YouTube MP4 + package
    tl = auto_assemble_timeline(db, project_id=proj.id, script=sc, name=f"{payload.title or proj.name} — YouTube Cut")
    try:
        exp = render_documentary_export(
            db,
            project=proj,
            timeline=tl,
            preset_key=payload.preset_key,
            title=payload.title or proj.name,
            burn_subtitles=payload.burn_subtitles,
            commercial_export=True,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail={"code": "RIGHTS_EXPORT_BLOCKED", "message": str(exc)})

    return {
        "project_id": proj.id,
        "script_id": sc.id,
        "timeline_id": tl.id,
        "scenes_newly_indexed": scenes_indexed,
        "narration_segments": len(segs),
        "narration_mode": narration_note,
        "export": _model_dict(exp),
    }


@router.get("/exports/{export_id}/youtube-kit", dependencies=[Depends(require_session_auth)])
def get_export_youtube_kit(export_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return copy-ready YouTube publishing package contents directly from verified generated artifacts."""
    exp = db.get(Export, export_id)
    if not exp:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Export not found."})
    proj = db.get(Project, exp.project_id)
    artifacts = exp.artifacts_json or {}

    def _read_text(key: str) -> str:
        p = artifacts.get(key)
        if p and Path(p).exists():
            return Path(p).read_text(encoding="utf-8", errors="replace")
        return ""

    topic = (proj.topic if proj and proj.topic else exp.title)
    title_suggestions = [
        f"{exp.title}: What the Primary Records Actually Show",
        f"Inside {topic} — A Source-Backed Educational Documentary",
        f"The Complete Guide to {topic} (Verified Archive Edition)",
    ]
    keywords = list(dict.fromkeys([
        w.lower() for w in topic.replace("-", " ").split() if len(w) >= 3
    ] + ["documentary", "educational", "archive", "history", "explained"]))[:12]

    return {
        "export_id": exp.id,
        "title": exp.title,
        "preset_key": exp.preset_key,
        "thumbnail_path": artifacts.get("thumbnail_png"),
        "description": _read_text("description_txt"),
        "chapters": _read_text("chapters_txt"),
        "subtitles_srt": _read_text("subtitles_srt"),
        "source_credits": _read_text("source_credits"),
        "title_suggestions": title_suggestions,
        "keyword_suggestions": keywords,
        "editorial_disclaimer": "Generated editorial recommendations only — NOT measured YouTube search volume, competition scores, or projected RPM/earnings. Automatic YouTube upload is disabled by default.",
    }


# ---------------------------------------------------------------------------
# CLI-Anything & Craft-Anything Safe External Tool Bridge (Zero API Keys / Zero MCPs)
# ---------------------------------------------------------------------------
@router.get("/integrations/cli-bridge", dependencies=[Depends(require_session_auth)])
def get_cli_bridge_status() -> dict[str, Any]:
    from engines.integrations.cli_bridge import detect_cli_ecosystem
    return detect_cli_ecosystem()


@router.post("/integrations/cli-bridge/{tool_id}/probe", dependencies=[Depends(require_session_auth)])
def probe_cli_bridge_tool(tool_id: str) -> dict[str, Any]:
    from engines.integrations.cli_bridge import run_safe_bridge_probe
    try:
        return run_safe_bridge_probe(tool_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail={"code": "TOOL_NOT_ALLOWLISTED", "message": str(exc)})

