"""Idempotent system catalog seeding (official connectors, export presets, model registry, default settings).
Strictly seeds system configuration/catalogs only — NEVER fake projects, fake media, or fake metrics.
"""
from __future__ import annotations

import shutil
from sqlalchemy.orm import Session

from backend.core.config import get_config, probe_hardware
from backend.database.models import (
    AIModel,
    ApplicationSetting,
    ExportPreset,
    MediaSource,
    ModelLicense,
)


OFFICIAL_MEDIA_SOURCES = [
    ("internet_archive", "Internet Archive", "Internet Archive", "https://archive.org", "programmatic_api", 30, "Public Search API v1 + metadata/download endpoints."),
    ("prelinger_archives", "Prelinger Archives", "Internet Archive / Prelinger", "https://archive.org/details/prelinger", "programmatic_api", 30, "Scoped Internet Archive collection: prelinger."),
    ("fedflix", "FedFlix", "NTIS / Internet Archive", "https://archive.org/details/fedflix", "programmatic_api", 30, "US Government films collection via Internet Archive."),
    ("us_national_archives", "US National Archives (NARA)", "NARA", "https://catalog.archives.gov", "programmatic_api", 20, "NARA Catalog API v2 / manual import supported."),
    ("library_of_congress", "Library of Congress", "Library of Congress", "https://www.loc.gov", "programmatic_api", 20, "LOC JSON search API (?fo=json)."),
    ("nasa_media", "NASA Image and Video Library", "NASA", "https://images-api.nasa.gov", "programmatic_api", 30, "Official NASA images-api.nasa.gov search endpoint."),
    ("wikimedia_commons", "Wikimedia Commons", "Wikimedia Foundation", "https://commons.wikimedia.org", "programmatic_api", 30, "MediaWiki Action API with license extmetadata."),
    ("dvids", "DVIDS", "Defense Visual Information Distribution Service", "https://www.dvidshub.net", "manual_import", 15, "API requires DVIDS API key; supports authorized manual import or user key."),
    ("noaa_ocean", "NOAA Ocean Exploration", "NOAA", "https://oceanexplorer.noaa.gov", "manual_import", 15, "Public domain US federal ocean exploration footage (manual authorized URL import)."),
    ("usgs", "USGS Media", "US Geological Survey", "https://www.usgs.gov/media", "manual_import", 15, "US federal science media (manual authorized URL import)."),
    ("federal_reserve", "Federal Reserve", "Board of Governors of the Federal Reserve System", "https://www.federalreserve.gov", "manual_import", 15, "Official speeches, hearings, and educational videos."),
    ("fdic", "FDIC", "Federal Deposit Insurance Corporation", "https://www.fdic.gov", "manual_import", 15, "Consumer banking education videos and reports."),
    ("cfpb", "CFPB", "Consumer Financial Protection Bureau", "https://www.consumerfinance.gov", "manual_import", 15, "Consumer financial protection resources."),
    ("ftc", "FTC", "Federal Trade Commission", "https://www.ftc.gov", "manual_import", 15, "Consumer fraud prevention videos and alerts."),
    ("fbi_videos", "FBI Video Repository", "Federal Bureau of Investigation", "https://www.fbi.gov/video-repository", "manual_import", 15, "Public federal law enforcement educational media."),
    ("nist", "NIST Media", "National Institute of Standards and Technology", "https://www.nist.gov", "manual_import", 15, "Federal science, engineering, and cybersecurity media."),
    ("nih_videocast", "NIH VideoCast", "National Institutes of Health", "https://videocast.nih.gov", "manual_import", 15, "Public health and medical research lectures."),
    ("cms", "CMS", "Centers for Medicare & Medicaid Services", "https://www.cms.gov", "manual_import", 15, "Official Medicare education media."),
    ("huggingface_datasets", "Hugging Face Public Datasets", "Hugging Face", "https://huggingface.co/api/datasets", "programmatic_api", 20, "Public dataset metadata API (verify individual dataset license before use)."),
    ("authorized_url", "User-Provided Authorized URL", "User Supplied", "", "direct_url", 60, "Direct download from user-verified authorized URL."),
    ("local_directory", "Local Media Directory", "Local Filesystem", "", "local_scan", 120, "Scan authorized workspace/storage folders."),
]

DEFAULT_EXPORT_PRESETS = [
    ("youtube_1080p", "YouTube 1080p (H.264 / AAC)", 1920, 1080, 30.0, "libx264", "aac", 20, "192k", "mp4", False, {"pixel_format": "yuv420p", "preset": "medium", "loudnorm_lufs": -14.0}),
    ("youtube_4k", "YouTube 4K UHD (2160p)", 3840, 2160, 30.0, "libx264", "aac", 18, "256k", "mp4", False, {"pixel_format": "yuv420p", "preset": "medium", "loudnorm_lufs": -14.0}),
    ("youtube_720p_fast", "YouTube 720p Fast Preview", 1280, 720, 30.0, "libx264", "aac", 22, "160k", "mp4", False, {"pixel_format": "yuv420p", "preset": "veryfast", "loudnorm_lufs": -14.0}),
    ("vertical_social_9x16", "Vertical Social (1080x1920 9:16)", 1080, 1920, 30.0, "libx264", "aac", 20, "192k", "mp4", True, {"pixel_format": "yuv420p", "preset": "medium", "aspect": "9:16"}),
    ("archival_master", "Archival Master (High Bitrate / Pro Intermediate)", 1920, 1080, 30.0, "libx264", "flac", 12, "320k", "mkv", False, {"pixel_format": "yuv420p", "preset": "slow", "preserve_metadata": True}),
]

MODEL_CATALOG = [
    {
        "model_key": "faster-whisper-tiny.en",
        "display_name": "Faster Whisper tiny.en (CTranslate2 int8)",
        "category": "transcription",
        "provider": "local",
        "version": "tiny.en",
        "download_url": "https://huggingface.co/Systran/faster-whisper-tiny.en",
        "size_mb": 75.0,
        "min_ram_gb": 1.0,
        "requires_gpu": False,
        "software_license": "MIT",
        "weights_license": "MIT",
        "dataset_license": "OpenAI Whisper training corpus (public web audio; MIT weights release)",
        "commercial_use_permitted": True,
        "redistribution_permitted": True,
        "attribution_required": True,
        "license_url": "https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE",
        "notes": "CPU-friendly English transcription model verified for commercial production workflows.",
    },
    {
        "model_key": "espeak-ng-local",
        "display_name": "eSpeak NG Local Speech Synthesizer",
        "category": "tts",
        "provider": "local",
        "version": "1.51",
        "download_url": "https://github.com/espeak-ng/espeak-ng",
        "size_mb": 12.0,
        "min_ram_gb": 0.2,
        "requires_gpu": False,
        "software_license": "GPL-3.0",
        "weights_license": "GPL-3.0",
        "dataset_license": "Formant synthesis (no neural voice cloning dataset)",
        "commercial_use_permitted": True,
        "redistribution_permitted": False,
        "attribution_required": True,
        "license_url": "https://github.com/espeak-ng/espeak-ng/blob/master/COPYING",
        "notes": "Deterministic local speech synthesis for internal commercial generation; GPL-3.0 restricts proprietary closed-source bundling.",
    },
    {
        "model_key": "kokoro-82m-onnx",
        "display_name": "Kokoro-82M ONNX Neural Documentary TTS",
        "category": "tts",
        "provider": "local",
        "version": "v1.0",
        "download_url": "https://huggingface.co/hexgrad/Kokoro-82M",
        "size_mb": 88.0,
        "min_ram_gb": 1.5,
        "requires_gpu": False,
        "software_license": "Apache-2.0",
        "weights_license": "Apache-2.0",
        "dataset_license": "Public domain & CC-licensed speech datasets (per upstream model card)",
        "commercial_use_permitted": True,
        "redistribution_permitted": True,
        "attribution_required": True,
        "license_url": "https://huggingface.co/hexgrad/Kokoro-82M",
        "notes": "Commercially permitted Apache-2.0 neural TTS; installable via Model Manager.",
    },
    {
        "model_key": "local-tfidf-semantic-v1",
        "display_name": "Local Deterministic TF-IDF/Hash Scene Indexer",
        "category": "embeddings",
        "provider": "local",
        "version": "1.0.0",
        "download_url": "builtin://engines/semantic_search",
        "size_mb": 0.1,
        "min_ram_gb": 0.2,
        "requires_gpu": False,
        "software_license": "MIT",
        "weights_license": "N/A (deterministic projection)",
        "dataset_license": "None (no external training data)",
        "commercial_use_permitted": True,
        "redistribution_permitted": True,
        "attribution_required": False,
        "license_url": "",
        "notes": "Zero-download deterministic local vector index stored in SQLite.",
    },
    {
        "model_key": "ollama-qwen2.5-7b",
        "display_name": "Ollama Qwen 2.5 7B Instruct (Local LLM)",
        "category": "llm",
        "provider": "ollama",
        "version": "7b-q4_K_M",
        "download_url": "https://ollama.com/library/qwen2.5",
        "size_mb": 4700.0,
        "min_ram_gb": 8.0,
        "requires_gpu": True,
        "software_license": "MIT (Ollama)",
        "weights_license": "Apache-2.0",
        "dataset_license": "Upstream Qwen 2.5 pretraining corpus (Apache-2.0 weights)",
        "commercial_use_permitted": True,
        "redistribution_permitted": True,
        "attribution_required": True,
        "license_url": "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/LICENSE",
        "notes": "Requires local Ollama runtime + >=8GB RAM/VRAM; explicit download authorization required.",
    },
    {
        "model_key": "realesrgan-x4plus",
        "display_name": "Real-ESRGAN x4plus Super-Resolution",
        "category": "upscaling",
        "provider": "local",
        "version": "v0.2.5",
        "download_url": "https://github.com/xinntao/Real-ESRGAN/releases",
        "size_mb": 64.0,
        "min_ram_gb": 4.0,
        "requires_gpu": True,
        "software_license": "BSD-3-Clause",
        "weights_license": "BSD-3-Clause",
        "dataset_license": "DIV2K / Flickr2K / OST (verify commercial redistribution obligations)",
        "commercial_use_permitted": True,
        "redistribution_permitted": True,
        "attribution_required": True,
        "license_url": "https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE",
        "notes": "Requires GPU acceleration and explicit weights authorization; CPU fallback uses FFmpeg Lanczos.",
    },
    {
        "model_key": "demucs-htdemucs",
        "display_name": "Demucs HTDemucs Audio Stem Separation",
        "category": "audio_separation",
        "provider": "local",
        "version": "4.0",
        "download_url": "https://github.com/adefossez/demucs",
        "size_mb": 85.0,
        "min_ram_gb": 4.0,
        "requires_gpu": True,
        "software_license": "MIT",
        "weights_license": "MIT",
        "dataset_license": "MUSDB18-HQ + internal training set (check upstream terms)",
        "commercial_use_permitted": True,
        "redistribution_permitted": True,
        "attribution_required": True,
        "license_url": "https://github.com/adefossez/demucs/blob/main/LICENSE",
        "notes": "Requires PyTorch + neural weights authorization; blocked when uninstalled.",
    },
]

DEFAULT_SETTINGS = [
    ("storage_root", None, "storage", "Root directory for media originals, proxies, transcripts, and exports."),
    ("default_audience", "American adults aged 50 and older", "editorial", "Default documentary target audience profile."),
    ("default_export_preset", "youtube_1080p", "rendering", "Default render preset for documentary exports."),
    ("documentary_loudness_lufs", -14.0, "audio", "Configurable studio documentary loudness target in LUFS (not a mandatory platform spec)."),
    ("documentary_true_peak_db", -1.5, "audio", "True peak ceiling in dBTP for audio normalization."),
    ("telemetry_enabled", False, "privacy", "Explicit telemetry control (disabled by default)."),
    ("cloud_ai_enabled", False, "ai", "Allow sending prompts to optional user-configured cloud AI APIs (disabled by default)."),
    ("auto_publish_enabled", False, "publishing", "Automatic external publishing (strictly disabled by default)."),
    ("economics_assumptions", {
        "electricity_usd_per_kwh": 0.16,
        "estimated_system_watts": 95.0,
        "hardware_cost_usd": 1500.0,
        "hardware_lifespan_hours": 8000.0,
        "optional_cloud_cost_usd": 0.0,
        "optional_software_cost_usd": 0.0,
        "user_labor_usd_per_hour": 35.0,
        "hypothetical_rpm_usd": 12.0,
        "hypothetical_views_per_video": 25000,
    }, "economics", "Editable production-cost and hypothetical revenue assumptions (explicitly marked as estimates)."),
    ("onboarding_completed", False, "ux", "Tracks whether first-run onboarding has been completed."),
]


def seed_system_catalogs(db: Session) -> None:
    cfg = get_config()
    hw = probe_hardware()

    # 1. Official Media Sources
    existing_sources = {s.connector_id for s in db.query(MediaSource).all()}
    for cid, name, org, url, mode, rpm, notes in OFFICIAL_MEDIA_SOURCES:
        if cid not in existing_sources:
            db.add(MediaSource(
                connector_id=cid,
                name=name,
                organization=org,
                base_url=url,
                access_mode=mode,
                enabled=True,
                rate_limit_rpm=rpm,
                notes=notes,
            ))

    # 2. Export Presets
    existing_presets = {p.preset_key for p in db.query(ExportPreset).all()}
    for key, name, w, h, fps, vc, ac, crf, abr, container, burn, cjson in DEFAULT_EXPORT_PRESETS:
        if key not in existing_presets:
            db.add(ExportPreset(
                preset_key=key,
                name=name,
                width=w,
                height=h,
                fps=fps,
                video_codec=vc,
                audio_codec=ac,
                crf=crf,
                audio_bitrate=abr,
                container=container,
                burn_subtitles=burn,
                config_json=cjson,
            ))

    # 3. Verified AI Model Registry
    existing_models = {m.model_key: m for m in db.query(AIModel).all()}
    for entry in MODEL_CATALOG:
        key = entry["model_key"]
        if key in existing_models:
            continue
        installed = False
        active = False
        status = "NOT_INSTALLED"
        blocked_reason = ""
        local_path = None

        if key == "espeak-ng-local" and shutil.which("espeak-ng"):
            installed = True
            active = True
            status = "INSTALLED"
            local_path = shutil.which("espeak-ng")
        elif key == "local-tfidf-semantic-v1":
            installed = True
            active = True
            status = "INSTALLED"
            local_path = "builtin"
        elif key == "faster-whisper-tiny.en":
            model_dir = cfg.subdir("models") / "faster-whisper-tiny.en"
            if model_dir.exists() and any(model_dir.iterdir()):
                installed = True
                active = True
                status = "INSTALLED"
                local_path = str(model_dir)
            else:
                status = "NOT_INSTALLED"
                blocked_reason = "Model weights not yet downloaded (75 MB MIT model; install via Model Manager)."
        elif key == "ollama-qwen2.5-7b":
            status = "BLOCKED"
            blocked_reason = "Ollama runtime not installed and multi-GB model download requires explicit authorization." if not hw["ollama_available"] else "Multi-GB model download requires explicit authorization."
        elif key in ("realesrgan-x4plus", "demucs-htdemucs"):
            status = "BLOCKED"
            blocked_reason = (
                "No GPU detected on host and neural model weights are not installed (download requires explicit authorization)."
                if not hw["gpu"]["detected"]
                else "Model weights not installed (download requires explicit authorization)."
            )
        else:
            status = "NOT_INSTALLED"
            blocked_reason = "Optional model not yet downloaded."

        m = AIModel(
            model_key=key,
            display_name=entry["display_name"],
            category=entry["category"],
            provider=entry["provider"],
            version=entry["version"],
            download_url=entry["download_url"],
            size_mb=entry["size_mb"],
            min_ram_gb=entry["min_ram_gb"],
            requires_gpu=entry["requires_gpu"],
            installed=installed,
            active=active,
            enabled=True,
            status=status,
            blocked_reason=blocked_reason,
            local_path=local_path,
        )
        db.add(m)
        db.flush()
        db.add(ModelLicense(
            model_id=m.id,
            software_license=entry["software_license"],
            weights_license=entry["weights_license"],
            dataset_license=entry["dataset_license"],
            commercial_use_permitted=entry["commercial_use_permitted"],
            redistribution_permitted=entry["redistribution_permitted"],
            attribution_required=entry["attribution_required"],
            license_url=entry["license_url"],
            notes=entry["notes"],
        ))

    # 4. Default Application Settings
    existing_settings = {s.key for s in db.query(ApplicationSetting).all()}
    for key, val, cat, desc in DEFAULT_SETTINGS:
        if key not in existing_settings:
            actual_val = str(cfg.storage_root) if key == "storage_root" else val
            db.add(ApplicationSetting(key=key, value_json=actual_val, category=cat, description=desc))

    db.commit()
