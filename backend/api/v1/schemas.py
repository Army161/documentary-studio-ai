"""Versioned Pydantic v2 API request schemas for Documentary Studio AI."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    topic: str = ""
    description: str = ""
    audience_profile: str = "American adults aged 50 and older"
    target_duration_minutes: int = Field(default=15, ge=1, le=180)
    target_resolution: str = "1080p"
    brand_kit_id: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    topic: str | None = None
    description: str | None = None
    audience_profile: str | None = None
    target_duration_minutes: int | None = None
    target_resolution: str | None = None
    status: str | None = None
    brand_kit_id: str | None = None


class DiscoverySearchRequest(BaseModel):
    connector: str = "internet_archive"
    query: str = ""
    page: int = 1
    rows: int = 15
    year_from: int | None = None
    year_to: int | None = None
    local_dir: str | None = None


class MediaImportPathRequest(BaseModel):
    source_path: str
    project_id: str | None = None
    title: str | None = None
    creator: str = ""
    publisher: str = ""
    source_organization: str = "Local Import"
    original_url: str = ""
    classification: str = "RIGHTS_UNKNOWN"
    license_identifier: str = "UNKNOWN"
    license_url: str = ""
    attribution_text: str = ""
    tags: list[str] = Field(default_factory=list)
    category: str = "archive"
    create_proxy: bool = False


class DownloadUrlRequest(BaseModel):
    url: str
    project_id: str | None = None
    title: str | None = None
    source_connector: str = "authorized_url"
    source_organization: str = ""
    classification: str = "RIGHTS_UNKNOWN"
    license_url: str = ""


class RightsUpdateRequest(BaseModel):
    classification: str
    license_identifier: str | None = None
    license_url: str | None = None
    attribution_text: str | None = None
    third_party_restrictions: str | None = None
    territory_limitations: str | None = None
    human_review_status: str = "approved"
    reviewer_notes: str = ""
    evidence_text: str | None = None
    evidence_url: str | None = None


class RestorationRequest(BaseModel):
    asset_id: str
    preset: str = "government_archive"
    options: dict[str, Any] = Field(default_factory=dict)
    async_job: bool = False


class UpscaleRequest(BaseModel):
    asset_id: str
    target_resolution: str = "1080p"
    custom_width: int | None = None
    custom_height: int | None = None
    quality_profile: str = "balanced"
    method: str = "ffmpeg_lanczos"
    preserve_aspect_ratio: bool = True
    chunk_seconds: float = 4.0
    async_job: bool = False


class AudioRestoreRequest(BaseModel):
    asset_id: str
    highpass_hz: int = 80
    lowpass_hz: int = 16000
    hum_freq_hz: int | None = 60
    denoise: bool = True
    declick: bool = True
    compress: bool = True
    normalize_loudness: bool = True
    target_lufs: float = -14.0
    true_peak_db: float = -1.5
    output_format: str = "wav"
    channels: int | None = None


class StemSeparateRequest(BaseModel):
    asset_id: str
    engine: str = "ffmpeg_bandpass_midside"


class TranscribeRequest(BaseModel):
    asset_id: str
    model_name: str = "tiny.en"
    language: str | None = "en"


class TranscriptSegmentUpdate(BaseModel):
    text: str


class SceneSearchRequest(BaseModel):
    query: str
    project_id: str | None = None
    only_commercial_eligible: bool = False
    limit: int = 20


class ResearchSourceCreate(BaseModel):
    project_id: str
    title: str
    url: str = ""
    publisher: str = ""
    publication_date: str = ""
    excerpt: str = ""
    fetch_live: bool = False


class ResearchClaimCreate(BaseModel):
    project_id: str
    claim_text: str
    source_id: str | None = None
    verification_status: str = "unverified"
    evidence_excerpt: str = ""
    reviewer_notes: str = ""


class ScriptGenerateRequest(BaseModel):
    project_id: str
    domain: str = "personal_finance"
    audience_profile: str | None = None
    target_duration_minutes: int | None = None
    custom_angle: str = ""
    include_cta: bool = False


class ScriptUpdateRequest(BaseModel):
    title: str | None = None
    chapters: list[dict[str, Any]] | None = None
    full_narration_text: str | None = None
    approval_status: str | None = None
    change_summary: str = "Editorial edit"


class NarrationSynthesizeRequest(BaseModel):
    project_id: str
    script_id: str | None = None
    text: str | None = None
    voice_id: str = "en-us"
    speed: float = 1.0
    pause_after_ms: int = 350
    pronunciation_dict: dict[str, str] = Field(default_factory=dict)


class NarrationImportRequest(BaseModel):
    project_id: str
    source_audio_path: str
    text: str = "User-recorded narration"
    script_id: str | None = None


class TimelineCreateRequest(BaseModel):
    project_id: str
    name: str
    width: int = 1920
    height: int = 1080
    fps: float = 30.0


class TimelineAutoAssembleRequest(BaseModel):
    project_id: str
    script_id: str
    name: str | None = None


class TimelineClipCreate(BaseModel):
    track_id: str
    asset_id: str | None = None
    narration_segment_id: str | None = None
    graphic_id: str | None = None
    label: str = "Clip"
    start_seconds: float = 0.0
    duration_seconds: float = 4.0
    source_in_seconds: float = 0.0
    source_out_seconds: float = 4.0
    speed: float = 1.0
    volume: float = 1.0
    fade_in_seconds: float = 0.0
    fade_out_seconds: float = 0.0
    transition_in: str = "none"
    effects_json: dict[str, Any] = Field(default_factory=dict)
    text_content: str = ""


class TimelineClipUpdate(BaseModel):
    start_seconds: float | None = None
    duration_seconds: float | None = None
    source_in_seconds: float | None = None
    source_out_seconds: float | None = None
    speed: float | None = None
    volume: float | None = None
    fade_in_seconds: float | None = None
    fade_out_seconds: float | None = None
    transition_in: str | None = None
    label: str | None = None
    text_content: str | None = None
    asset_id: str | None = None


class SplitClipRequest(BaseModel):
    split_at_seconds: float


class GraphicCreateRequest(BaseModel):
    project_id: str
    graphic_type: str = "bar_chart"
    title: str
    data_source: str
    date_range: str = ""
    units: str = ""
    last_updated: str = ""
    methodology: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    csv_text: str | None = None
    style: dict[str, Any] = Field(default_factory=dict)
    render_animation: bool = False


class BrandKitCreateRequest(BaseModel):
    channel_name: str
    primary_color: str = "#38BDF8"
    secondary_color: str = "#6366F1"
    accent_color: str = "#22C55E"
    background_color: str = "#0B1018"
    font_family: str = "DejaVu Sans"
    watermark_text: str | None = None
    attribution_style: str = "bottom_left_subtle"


class WorkflowCreateRequest(BaseModel):
    name: str
    project_id: str | None = None
    description: str = ""
    nodes: list[dict[str, Any]] | None = None


class RenderExportRequest(BaseModel):
    project_id: str
    timeline_id: str
    preset_key: str = "youtube_1080p"
    title: str | None = None
    burn_subtitles: bool | None = None
    commercial_export: bool = True
    async_job: bool = False


class GuidedYoutubeDocumentaryRequest(BaseModel):
    domain: str = "personal_finance"
    target_duration_minutes: int = Field(default=15, ge=1, le=180)
    preset_key: str = "youtube_1080p"
    voice_id: str = "en-us"
    speed: float = 1.05
    burn_subtitles: bool = False
    include_cta: bool = False
    custom_angle: str = ""
    title: str | None = None


class JobEnqueueRequest(BaseModel):
    job_type: str
    project_id: str | None = None
    input_assets: list[str] = Field(default_factory=list)
    config: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    priority: int = 50
    auto_dispatch: bool = True


class SettingUpdateRequest(BaseModel):
    value: Any
    category: str = "general"
    description: str = ""
