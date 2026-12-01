"""All 32 persistent SQLAlchemy ORM entities for Documentary Studio AI."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# 1. Projects
class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(500), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    audience_profile: Mapped[str] = mapped_column(String(255), default="American adults aged 50 and older")
    target_duration_minutes: Mapped[int] = mapped_column(Integer, default=15)
    target_resolution: Mapped[str] = mapped_column(String(32), default="1080p")
    status: Mapped[str] = mapped_column(String(64), default="draft", index=True)
    brand_kit_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("brand_kits.id", ondelete="SET NULL"), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 2. Media Sources
class MediaSource(Base):
    __tablename__ = "media_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    connector_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    organization: Mapped[str] = mapped_column(String(255), default="")
    base_url: Mapped[str] = mapped_column(String(1000), default="")
    access_mode: Mapped[str] = mapped_column(String(64), default="programmatic_api")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=30)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 3. Media Assets
class MediaAsset(Base):
    __tablename__ = "media_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("media_sources.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False, index=True)
    creator: Mapped[str] = mapped_column(String(255), default="")
    publisher: Mapped[str] = mapped_column(String(255), default="")
    source_organization: Mapped[str] = mapped_column(String(255), default="")
    original_url: Mapped[str] = mapped_column(String(2000), default="")
    authorized_download_url: Mapped[str] = mapped_column(String(2000), default="")
    file_path: Mapped[str] = mapped_column(String(2000), nullable=False)
    proxy_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    thumbnail_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    media_type: Mapped[str] = mapped_column(String(32), default="video", index=True)
    file_format: Mapped[str] = mapped_column(String(64), default="")
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    fps: Mapped[float] = mapped_column(Float, default=0.0)
    video_codec: Mapped[str] = mapped_column(String(64), default="")
    audio_codec: Mapped[str] = mapped_column(String(64), default="")
    sample_rate: Mapped[int] = mapped_column(Integer, default=0)
    tags_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    category: Mapped[str] = mapped_column(String(128), default="uncategorized")
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False)
    is_reconstructed_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    acquisition_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 4. License Records
class LicenseRecord(Base):
    __tablename__ = "license_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    classification: Mapped[str] = mapped_column(String(64), nullable=False, default="RIGHTS_UNKNOWN", index=True)
    license_identifier: Mapped[str] = mapped_column(String(128), default="UNKNOWN")
    license_url: Mapped[str] = mapped_column(String(2000), default="")
    commercial_use_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    modification_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    redistribution_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=True)
    attribution_text: Mapped[str] = mapped_column(Text, default="")
    third_party_restrictions: Mapped[str] = mapped_column(Text, default="")
    territory_limitations: Mapped[str] = mapped_column(String(500), default="")
    human_review_status: Mapped[str] = mapped_column(String(64), default="pending", index=True)
    reviewer_notes: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 5. License Evidence
class LicenseEvidence(Base):
    __tablename__ = "license_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    license_record_id: Mapped[str] = mapped_column(String(36), ForeignKey("license_records.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_type: Mapped[str] = mapped_column(String(64), default="source_statement")
    source_url: Mapped[str] = mapped_column(String(2000), default="")
    evidence_text: Mapped[str] = mapped_column(Text, default="")
    file_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 6. Downloads
class Download(Base):
    __tablename__ = "downloads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    asset_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True)
    source_connector: Mapped[str] = mapped_column(String(100), default="direct_url")
    source_url: Mapped[str] = mapped_column(String(2000), nullable=False)
    destination_path: Mapped[str] = mapped_column(String(2000), default="")
    status: Mapped[str] = mapped_column(String(64), default="QUEUED", index=True)
    bytes_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    total_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    resumable: Mapped[bool] = mapped_column(Boolean, default=False)
    error_message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# 7. Processing Jobs
class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    job_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="QUEUED", index=True)
    priority: Mapped[int] = mapped_column(Integer, default=50)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    input_assets_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    output_paths_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    checkpoints_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    resource_requirements_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error_details: Mapped[str] = mapped_column(Text, default="")
    logs_text: Mapped[str] = mapped_column(Text, default="")
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=2)
    elapsed_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 8. Job Dependencies
class JobDependency(Base):
    __tablename__ = "job_dependencies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_job_id: Mapped[str] = mapped_column(String(36), ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 9. AI Models
class AIModel(Base):
    __tablename__ = "ai_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    model_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(64), default="local")
    version: Mapped[str] = mapped_column(String(64), default="1.0")
    download_url: Mapped[str] = mapped_column(String(2000), default="")
    size_mb: Mapped[float] = mapped_column(Float, default=0.0)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    min_ram_gb: Mapped[float] = mapped_column(Float, default=2.0)
    requires_gpu: Mapped[bool] = mapped_column(Boolean, default=False)
    installed: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(64), default="NOT_INSTALLED", index=True)
    blocked_reason: Mapped[str] = mapped_column(Text, default="")
    local_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 10. Model Licenses
class ModelLicense(Base):
    __tablename__ = "model_licenses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    model_id: Mapped[str] = mapped_column(String(36), ForeignKey("ai_models.id", ondelete="CASCADE"), nullable=False, unique=True)
    software_license: Mapped[str] = mapped_column(String(128), nullable=False)
    weights_license: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_license: Mapped[str] = mapped_column(String(255), default="Not fully disclosed / check upstream")
    commercial_use_permitted: Mapped[bool] = mapped_column(Boolean, default=False)
    redistribution_permitted: Mapped[bool] = mapped_column(Boolean, default=False)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=True)
    license_url: Mapped[str] = mapped_column(String(2000), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


# 11. Transcripts
class Transcript(Base):
    __tablename__ = "transcripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    engine_name: Mapped[str] = mapped_column(String(100), default="faster-whisper")
    model_name: Mapped[str] = mapped_column(String(100), default="tiny.en")
    language: Mapped[str] = mapped_column(String(32), default="en")
    language_probability: Mapped[float] = mapped_column(Float, default=0.0)
    full_text: Mapped[str] = mapped_column(Text, default="")
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    processing_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    output_paths_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 12. Transcript Segments
class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    transcript_id: Mapped[str] = mapped_column(String(36), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False, index=True)
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    speaker: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    words_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)


# 13. Scenes
class Scene(Base):
    __tablename__ = "scenes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    scene_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    transition_type: Mapped[str] = mapped_column(String(64), default="hard_cut")
    thumbnail_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    motion_score: Mapped[float] = mapped_column(Float, default=0.0)
    visual_quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    speech_activity: Mapped[bool] = mapped_column(Boolean, default=False)
    ocr_text: Mapped[str] = mapped_column(Text, default="")
    transcript_excerpt: Mapped[str] = mapped_column(Text, default="")
    inferred_topics_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    classification_note: Mapped[str] = mapped_column(String(255), default="AI-inferred metadata (not verified historical fact)")
    perceptual_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, default=False)
    footage_evidence_type: Mapped[str] = mapped_column(String(64), default="illustrative")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 14. Scene Embeddings
class SceneEmbedding(Base):
    __tablename__ = "scene_embeddings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scene_id: Mapped[str] = mapped_column(String(36), ForeignKey("scenes.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    model_name: Mapped[str] = mapped_column(String(128), default="local-tfidf-hash-v1")
    dimension: Mapped[int] = mapped_column(Integer, default=256)
    vector_json: Mapped[list[float]] = mapped_column(JSON, default=list)
    indexed_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 15. Visual Overlays
class VisualOverlay(Base):
    __tablename__ = "visual_overlays"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    asset_id: Mapped[str] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False, index=True)
    overlay_type: Mapped[str] = mapped_column(String(64), nullable=False)
    bbox_json: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    first_seen_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    last_seen_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    detected_text: Mapped[str] = mapped_column(Text, default="")
    representative_frame_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    rights_review_required: Mapped[bool] = mapped_column(Boolean, default=False)
    cleanup_authorized: Mapped[bool] = mapped_column(Boolean, default=False)
    cleanup_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 16. Research Sources
class ResearchSource(Base):
    __tablename__ = "research_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    url: Mapped[str] = mapped_column(String(2000), default="")
    publisher: Mapped[str] = mapped_column(String(255), default="")
    authority_tier: Mapped[str] = mapped_column(String(64), default="secondary")
    publication_date: Mapped[str] = mapped_column(String(64), default="")
    access_date: Mapped[str] = mapped_column(String(64), default="")
    excerpt: Mapped[str] = mapped_column(Text, default="")
    sanitized_notes: Mapped[str] = mapped_column(Text, default="")
    prompt_injection_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 17. Research Claims
class ResearchClaim(Base):
    __tablename__ = "research_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("research_sources.id", ondelete="SET NULL"), nullable=True)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="unverified", index=True)
    evidence_excerpt: Mapped[str] = mapped_column(Text, default="")
    contradiction_notes: Mapped[str] = mapped_column(Text, default="")
    outdated_warning: Mapped[bool] = mapped_column(Boolean, default=False)
    reviewer_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 18. Scripts
class Script(Base):
    __tablename__ = "scripts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    domain: Mapped[str] = mapped_column(String(128), default="personal_finance")
    audience_profile: Mapped[str] = mapped_column(String(255), default="American adults aged 50 and older")
    target_duration_minutes: Mapped[int] = mapped_column(Integer, default=15)
    estimated_duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    concept: Mapped[str] = mapped_column(Text, default="")
    audience_problem: Mapped[str] = mapped_column(Text, default="")
    educational_objective: Mapped[str] = mapped_column(Text, default="")
    opening_hook: Mapped[str] = mapped_column(Text, default="")
    chapters_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    full_narration_text: Mapped[str] = mapped_column(Text, default="")
    citations_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    visual_requirements_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    chart_requirements_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    approval_status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    provider_used: Mapped[str] = mapped_column(String(128), default="local-structured-composer")
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 19. Script Revisions
class ScriptRevision(Base):
    __tablename__ = "script_revisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    script_id: Mapped[str] = mapped_column(String(36), ForeignKey("scripts.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_summary: Mapped[str] = mapped_column(String(500), default="")
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 20. Narration Segments
class NarrationSegment(Base):
    __tablename__ = "narration_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    script_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("scripts.id", ondelete="SET NULL"), nullable=True, index=True)
    chapter_index: Mapped[int] = mapped_column(Integer, default=0)
    segment_index: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="local_tts")
    voice_id: Mapped[str] = mapped_column(String(128), default="en-us")
    speed: Mapped[float] = mapped_column(Float, default=1.0)
    pause_after_ms: Mapped[int] = mapped_column(Integer, default=350)
    audio_path: Mapped[str] = mapped_column(String(2000), default="")
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    sha256: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="READY")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 21. Timelines
class Timeline(Base):
    __tablename__ = "timelines"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    width: Mapped[int] = mapped_column(Integer, default=1920)
    height: Mapped[int] = mapped_column(Integer, default=1080)
    fps: Mapped[float] = mapped_column(Float, default=30.0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    chapter_markers_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    undo_stack_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    redo_stack_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 22. Timeline Tracks
class TimelineTrack(Base):
    __tablename__ = "timeline_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    timeline_id: Mapped[str] = mapped_column(String(36), ForeignKey("timelines.id", ondelete="CASCADE"), nullable=False, index=True)
    track_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    track_order: Mapped[int] = mapped_column(Integer, default=0)
    muted: Mapped[bool] = mapped_column(Boolean, default=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    volume: Mapped[float] = mapped_column(Float, default=1.0)


# 23. Timeline Clips
class TimelineClip(Base):
    __tablename__ = "timeline_clips"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    timeline_id: Mapped[str] = mapped_column(String(36), ForeignKey("timelines.id", ondelete="CASCADE"), nullable=False, index=True)
    track_id: Mapped[str] = mapped_column(String(36), ForeignKey("timeline_tracks.id", ondelete="CASCADE"), nullable=False, index=True)
    asset_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("media_assets.id", ondelete="SET NULL"), nullable=True)
    narration_segment_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("narration_segments.id", ondelete="SET NULL"), nullable=True)
    graphic_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("graphics.id", ondelete="SET NULL"), nullable=True)
    label: Mapped[str] = mapped_column(String(255), default="")
    start_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=5.0)
    source_in_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    source_out_seconds: Mapped[float] = mapped_column(Float, default=5.0)
    speed: Mapped[float] = mapped_column(Float, default=1.0)
    volume: Mapped[float] = mapped_column(Float, default=1.0)
    fade_in_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    fade_out_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    transition_in: Mapped[str] = mapped_column(String(64), default="none")
    effects_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    text_content: Mapped[str] = mapped_column(Text, default="")
    footage_evidence_type: Mapped[str] = mapped_column(String(64), default="illustrative")


# 24. Graphics
class Graphic(Base):
    __tablename__ = "graphics"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    graphic_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    data_source: Mapped[str] = mapped_column(String(255), nullable=False)
    date_range: Mapped[str] = mapped_column(String(128), default="")
    units: Mapped[str] = mapped_column(String(128), default="")
    last_updated: Mapped[str] = mapped_column(String(64), default="")
    methodology: Mapped[str] = mapped_column(Text, default="")
    data_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    style_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    image_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    video_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 25. Brand Kits
class BrandKit(Base):
    __tablename__ = "brand_kits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    channel_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    logo_path: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(32), default="#38BDF8")
    secondary_color: Mapped[str] = mapped_column(String(32), default="#6366F1")
    accent_color: Mapped[str] = mapped_column(String(32), default="#22C55E")
    background_color: Mapped[str] = mapped_column(String(32), default="#0B1018")
    font_family: Mapped[str] = mapped_column(String(128), default="DejaVu Sans")
    watermark_text: Mapped[str] = mapped_column(String(128), default="")
    attribution_style: Mapped[str] = mapped_column(String(128), default="bottom_left_subtle")
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 26. Workflows
class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="IDLE", index=True)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 27. Workflow Nodes
class WorkflowNode(Base):
    __tablename__ = "workflow_nodes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    workflow_id: Mapped[str] = mapped_column(String(36), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    node_key: Mapped[str] = mapped_column(String(128), nullable=False)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    depends_on_keys_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_review_gate: Mapped[bool] = mapped_column(Boolean, default=False)
    gate_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED")
    last_job_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("processing_jobs.id", ondelete="SET NULL"), nullable=True)
    output_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


# 28. Export Presets
class ExportPreset(Base):
    __tablename__ = "export_presets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    preset_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    fps: Mapped[float] = mapped_column(Float, default=30.0)
    video_codec: Mapped[str] = mapped_column(String(64), default="libx264")
    audio_codec: Mapped[str] = mapped_column(String(64), default="aac")
    crf: Mapped[int] = mapped_column(Integer, default=20)
    audio_bitrate: Mapped[str] = mapped_column(String(32), default="192k")
    container: Mapped[str] = mapped_column(String(16), default="mp4")
    burn_subtitles: Mapped[bool] = mapped_column(Boolean, default=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


# 29. Exports
class Export(Base):
    __tablename__ = "exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    timeline_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("timelines.id", ondelete="SET NULL"), nullable=True)
    preset_key: Mapped[str] = mapped_column(String(64), default="youtube_1080p")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    output_dir: Mapped[str] = mapped_column(String(2000), default="")
    video_path: Mapped[str] = mapped_column(String(2000), default="")
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", index=True)
    blocked_reason: Mapped[str] = mapped_column(Text, default="")
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    render_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    encoder_used: Mapped[str] = mapped_column(String(64), default="")
    artifacts_json: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    ffprobe_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# 30. Quality Reports
class QualityReport(Base):
    __tablename__ = "quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    export_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("exports.id", ondelete="SET NULL"), nullable=True, index=True)
    overall_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    technical_quality_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    rights_compliance_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    research_verification_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    audio_quality_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    visual_quality_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    human_editorial_status: Mapped[str] = mapped_column(String(32), default="REVIEW_REQUIRED")
    checks_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# 31. Application Settings
class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[Any] = mapped_column(JSON, nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="general", index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# 32. Audit Events
class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(128), default="local_user")
    entity_type: Mapped[str] = mapped_column(String(64), default="")
    entity_id: Mapped[str] = mapped_column(String(64), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)


Index("ix_clips_timeline_start", TimelineClip.timeline_id, TimelineClip.start_seconds)
Index("ix_scenes_asset_index", Scene.asset_id, Scene.scene_index)
Index("ix_jobs_state_priority", ProcessingJob.state, ProcessingJob.priority)
