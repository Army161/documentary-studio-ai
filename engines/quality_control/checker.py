"""M22 Automated Quality Control: 6-domain technical, rights, research, audio, visual, and editorial verification."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import atomic_write_json
from backend.database.models import (
    Export,
    ExportPreset,
    MediaAsset,
    Project,
    QualityReport,
    Timeline,
    TimelineClip,
)
from backend.security.subprocess_safe import run_safe_command
from engines.downloads.importer import probe_media_file
from engines.licensing.registry import evaluate_commercial_eligibility
from engines.research.workspace import audit_project_research


def run_quality_control(
    db: Session,
    *,
    project: Project,
    export: Export | None = None,
    timeline: Timeline | None = None,
) -> QualityReport:
    """Execute real automated QC checks across all 6 required verification domains."""
    checks: list[dict[str, Any]] = []

    def add_check(domain: str, name: str, passed: bool, severity: str, detail: str) -> None:
        checks.append({"domain": domain, "name": name, "passed": passed, "severity": severity, "detail": detail})

    # 1. Timeline & source asset integrity
    tl = timeline
    if not tl and export and export.timeline_id:
        tl = db.get(Timeline, export.timeline_id)
    clips = db.query(TimelineClip).filter(TimelineClip.timeline_id == tl.id).all() if tl else []
    asset_ids = [c.asset_id for c in clips if c.asset_id]

    missing_assets: list[str] = []
    for aid in set(asset_ids):
        a = db.get(MediaAsset, aid)
        if not a or not Path(a.file_path).exists():
            missing_assets.append(aid)
    add_check(
        "technical",
        "source_assets_exist",
        len(missing_assets) == 0,
        "critical",
        "All referenced timeline source assets exist on disk." if not missing_assets else f"Missing assets: {missing_assets}",
    )

    # 2. Rights compliance
    elig = evaluate_commercial_eligibility(db, asset_ids)
    add_check(
        "rights",
        "commercial_rights_clearance",
        elig["eligible"],
        "critical",
        f"{elig['cleared_count']} assets cleared for commercial export." if elig["eligible"] else f"{elig['violation_count']} rights violations detected.",
    )

    # 3. Research verification
    research_audit = audit_project_research(db, project.id)
    add_check(
        "research",
        "no_unsupported_claims",
        research_audit["ready_for_factual_narration"],
        "warning" if research_audit["claim_count"] > 0 else "info",
        (
            f"{research_audit['claim_count']} claims audited; zero unsupported claims."
            if research_audit["ready_for_factual_narration"]
            else f"{len(research_audit['unsupported_claim_ids'])} unverified/disputed claims require editorial review."
        ),
    )

    # 4. Technical, Audio & Visual checks on rendered output
    tech_pass = len(missing_assets) == 0
    audio_pass = True
    visual_pass = True

    if export and export.video_path and Path(export.video_path).exists():
        vpath = Path(export.video_path)
        probe = probe_media_file(vpath)
        preset = db.query(ExportPreset).filter(ExportPreset.preset_key == export.preset_key).first()

        decoded_ok = probe["duration_seconds"] > 0 and probe["width"] > 0 and probe["height"] > 0
        add_check("technical", "ffprobe_decode_valid", decoded_ok, "critical", f"{probe['width']}x{probe['height']}, {probe['duration_seconds']}s, video={probe['video_codec']}, audio={probe['audio_codec']}.")
        if not decoded_ok:
            tech_pass = False

        if preset:
            res_ok = probe["width"] == preset.width and probe["height"] == preset.height
            add_check("technical", "output_resolution_matches_preset", res_ok, "critical", f"Actual {probe['width']}x{probe['height']} vs preset {preset.width}x{preset.height}.")
            if not res_ok:
                tech_pass = False

        has_audio = bool(probe["audio_codec"])
        add_check("audio", "audio_stream_present", has_audio, "critical", f"Audio codec: {probe['audio_codec'] or 'NONE'}.")
        if not has_audio:
            audio_pass = False

        # Subtitles & attribution artifacts check
        artifacts = export.artifacts_json or {}
        has_subs = bool(artifacts.get("subtitles_srt") and Path(artifacts["subtitles_srt"]).exists())
        has_credits = bool(artifacts.get("source_credits") and Path(artifacts["source_credits"]).exists())
        add_check("technical", "subtitles_generated", has_subs, "warning", "Subtitles.srt present." if has_subs else "Subtitles.srt missing.")
        add_check("rights", "attribution_credits_present", has_credits, "critical", "Source_Credits.txt present." if has_credits else "Source_Credits.txt missing.")

        # Detect excessive silence & unintended black frames via FFmpeg
        av_check = run_safe_command(
            "ffmpeg",
            ["-i", str(vpath), "-vf", "blackdetect=d=1.5:pix_th=0.10", "-af", "silencedetect=noise=-50dB:d=3.0", "-f", "null", "-"],
            timeout=90,
        )
        stderr = av_check.stderr or ""
        black_hits = re.findall(r"black_duration:([0-9.]+)", stderr)
        silence_hits = re.findall(r"silence_duration:\s*([0-9.]+)", stderr)
        add_check("visual", "unintended_black_frames", len(black_hits) == 0, "warning", "No prolonged black-frame sequences (>=1.5s)." if not black_hits else f"Detected {len(black_hits)} black intervals: {black_hits}.")
        add_check("audio", "unintended_long_silence", len(silence_hits) == 0, "warning", "No prolonged silence intervals (>=3.0s)." if not silence_hits else f"Detected {len(silence_hits)} silence intervals: {silence_hits}.")
        if black_hits:
            visual_pass = False
    else:
        add_check("technical", "rendered_export_exists", False, "info", "No rendered video export attached yet (pre-render project QC).")

    tech_status = "PASS" if tech_pass else "FAIL"
    rights_status = "PASS" if elig["eligible"] else "FAIL"
    research_status = "PASS" if research_audit["ready_for_factual_narration"] else "REVIEW_REQUIRED"
    audio_status = "PASS" if audio_pass else "FAIL"
    visual_status = "PASS" if visual_pass else "WARNING"
    editorial_status = "REVIEW_REQUIRED"

    overall = "PASS_PENDING_EDITORIAL_REVIEW"
    if "FAIL" in (tech_status, rights_status, audio_status):
        overall = "FAILED"
    elif research_status != "PASS":
        overall = "REVIEW_REQUIRED"

    report = QualityReport(
        project_id=project.id,
        export_id=export.id if export else None,
        overall_status=overall,
        technical_quality_status=tech_status,
        rights_compliance_status=rights_status,
        research_verification_status=research_status,
        audio_quality_status=audio_status,
        visual_quality_status=visual_status,
        human_editorial_status=editorial_status,
        checks_json=checks,
        summary=(
            f"QC {overall}: technical={tech_status}, rights={rights_status}, research={research_status}, "
            f"audio={audio_status}, visual={visual_status}, editorial={editorial_status}. "
            "Note: Passing technical and rights QC does not guarantee platform monetization eligibility."
        ),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    if export and export.output_dir and Path(export.output_dir).exists():
        atomic_write_json(Path(export.output_dir) / "Quality_Control_Report.json", {
            "schema_version": "1.0.0",
            "report_id": report.id,
            "project_id": project.id,
            "export_id": export.id,
            "overall_status": report.overall_status,
            "domains": {
                "technical_quality": tech_status,
                "rights_compliance": rights_status,
                "research_verification": research_status,
                "audio_quality": audio_status,
                "visual_quality": visual_status,
                "human_editorial_review": editorial_status,
            },
            "monetization_disclaimer": "Automated QC verifies technical, provenance, and workflow checks only; it does not guarantee YouTube monetization eligibility.",
            "checks": checks,
            "summary": report.summary,
        })

    return report
