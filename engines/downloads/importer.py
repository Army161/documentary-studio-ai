"""M02 Download and Media Library: SHA-256 hashing, FFprobe metadata, thumbnails, proxies, and safe imports."""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from backend.core.config import get_config
from backend.database.models import AuditEvent, Download, LicenseRecord, MediaAsset
from backend.security.paths import sanitize_filename, validate_safe_path
from backend.security.subprocess_safe import run_safe_command


SUPPORTED_VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm"}
SUPPORTED_AUDIO_EXTS = {".wav", ".flac", ".mp3", ".aac", ".m4a", ".ogg"}
SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def probe_media_file(file_path: Path) -> dict[str, Any]:
    """Run real FFprobe on a media file and extract normalized technical metadata."""
    res = run_safe_command(
        "ffprobe",
        [
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(file_path),
        ],
        timeout=30,
    )
    if res.returncode != 0:
        raise RuntimeError(f"FFprobe failed for {file_path.name}: {res.stderr.strip()}")
    data = json.loads(res.stdout or "{}")
    fmt = data.get("format", {})
    streams = data.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 0.0
    if v_stream:
        rate_str = v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "0/1"
        if "/" in rate_str:
            num, den = rate_str.split("/", 1)
            if float(den) > 0:
                fps = round(float(num) / float(den), 3)
        else:
            fps = float(rate_str)

    duration = float(fmt.get("duration") or (v_stream or a_stream or {}).get("duration") or 0.0)
    media_type = "video" if v_stream else ("audio" if a_stream else "unknown")
    return {
        "media_type": media_type,
        "file_format": str(fmt.get("format_name", file_path.suffix.lstrip("."))),
        "file_size_bytes": int(fmt.get("size") or file_path.stat().st_size),
        "duration_seconds": round(duration, 3),
        "width": int(v_stream.get("width", 0)) if v_stream else 0,
        "height": int(v_stream.get("height", 0)) if v_stream else 0,
        "fps": fps,
        "video_codec": str(v_stream.get("codec_name", "")) if v_stream else "",
        "audio_codec": str(a_stream.get("codec_name", "")) if a_stream else "",
        "sample_rate": int(a_stream.get("sample_rate", 0)) if a_stream and a_stream.get("sample_rate") else 0,
        "raw_ffprobe": data,
    }


def generate_thumbnail(file_path: Path, asset_id: str, seek_seconds: float = 0.5) -> Path | None:
    """Extract a real JPEG thumbnail frame using FFmpeg."""
    cfg = get_config()
    out_path = cfg.subdir("thumbnails") / f"{asset_id}.jpg"
    res = run_safe_command(
        "ffmpeg",
        [
            "-y",
            "-ss", f"{max(0.0, seek_seconds):.2f}",
            "-i", str(file_path),
            "-vframes", "1",
            "-vf", "scale=480:-2",
            "-q:v", "4",
            str(out_path),
        ],
        timeout=30,
    )
    if res.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0:
        return out_path
    # Retry at timestamp 0 for very short videos
    res2 = run_safe_command(
        "ffmpeg",
        ["-y", "-i", str(file_path), "-vframes", "1", "-vf", "scale=480:-2", "-q:v", "4", str(out_path)],
        timeout=30,
    )
    return out_path if res2.returncode == 0 and out_path.exists() else None


def generate_proxy(file_path: Path, asset_id: str) -> Path | None:
    """Generate a lightweight 640p H.264 editing proxy without altering the original file."""
    cfg = get_config()
    out_path = cfg.subdir("proxies") / f"{asset_id}_proxy.mp4"
    res = run_safe_command(
        "ffmpeg",
        [
            "-y",
            "-i", str(file_path),
            "-vf", "scale=640:-2",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "28",
            "-c:a", "aac",
            "-b:a", "96k",
            "-movflags", "+faststart",
            str(out_path),
        ],
        timeout=180,
    )
    return out_path if res.returncode == 0 and out_path.exists() else None


def import_local_media(
    db: Session,
    *,
    source_path: str | Path,
    project_id: str | None = None,
    title: str | None = None,
    creator: str = "",
    publisher: str = "",
    source_organization: str = "Local Import",
    original_url: str = "",
    classification: str = "RIGHTS_UNKNOWN",
    license_identifier: str = "UNKNOWN",
    license_url: str = "",
    attribution_text: str = "",
    tags: list[str] | None = None,
    category: str = "archive",
    create_proxy: bool = False,
    copy_into_storage: bool = True,
) -> tuple[MediaAsset, bool]:
    """
    Validate and import a local media file into the asset library.
    Never modifies or deletes the original file. Returns (MediaAsset, is_duplicate).
    """
    safe_src = validate_safe_path(source_path, must_exist=True, allow_directory=False)
    ext = safe_src.suffix.lower()
    if ext not in (SUPPORTED_VIDEO_EXTS | SUPPORTED_AUDIO_EXTS | SUPPORTED_IMAGE_EXTS):
        raise ValueError(f"Unsupported media file extension: {ext}")

    sha = compute_sha256(safe_src)
    existing = db.query(MediaAsset).filter(MediaAsset.sha256 == sha, MediaAsset.project_id == project_id).first()
    if existing and Path(existing.file_path).exists():
        return existing, True

    cfg = get_config()
    if copy_into_storage:
        dest_name = f"{sha[:12]}_{sanitize_filename(safe_src.name)}"
        dest_path = cfg.subdir("originals") / dest_name
        if not dest_path.exists():
            shutil.copy2(safe_src, dest_path)
    else:
        dest_path = safe_src

    meta = probe_media_file(dest_path)
    asset = MediaAsset(
        project_id=project_id,
        title=title or safe_src.stem,
        creator=creator,
        publisher=publisher,
        source_organization=source_organization,
        original_url=original_url,
        file_path=str(dest_path),
        sha256=sha,
        media_type=meta["media_type"],
        file_format=meta["file_format"],
        file_size_bytes=meta["file_size_bytes"],
        duration_seconds=meta["duration_seconds"],
        width=meta["width"],
        height=meta["height"],
        fps=meta["fps"],
        video_codec=meta["video_codec"],
        audio_codec=meta["audio_codec"],
        sample_rate=meta["sample_rate"],
        tags_json=tags or [],
        category=category,
        metadata_json={"streams": len(meta["raw_ffprobe"].get("streams", []))},
    )
    db.add(asset)
    db.flush()

    if meta["media_type"] == "video":
        thumb = generate_thumbnail(dest_path, asset.id, seek_seconds=min(0.5, meta["duration_seconds"] / 2.0))
        if thumb:
            asset.thumbnail_path = str(thumb)
        if create_proxy:
            proxy = generate_proxy(dest_path, asset.id)
            if proxy:
                asset.proxy_path = str(proxy)

    # Create default rights record (requires explicit classification/review for commercial export)
    from engines.licensing.registry import build_license_defaults
    defaults = build_license_defaults(classification)
    lic = LicenseRecord(
        asset_id=asset.id,
        classification=classification,
        license_identifier=license_identifier,
        license_url=license_url,
        commercial_use_allowed=defaults["commercial_use_allowed"],
        modification_allowed=defaults["modification_allowed"],
        redistribution_allowed=defaults["redistribution_allowed"],
        attribution_required=defaults["attribution_required"],
        attribution_text=attribution_text or f"{asset.title} — {source_organization}",
        human_review_status="approved" if defaults["commercial_use_allowed"] and classification != "RIGHTS_UNKNOWN" else "pending",
    )
    db.add(lic)
    db.add(AuditEvent(
        project_id=project_id,
        event_type="media.imported",
        entity_type="media_asset",
        entity_id=asset.id,
        summary=f"Imported media asset '{asset.title}' ({meta['media_type']}, {meta['duration_seconds']}s, sha256={sha[:12]}).",
    ))
    db.commit()
    db.refresh(asset)
    return asset, False


def download_authorized_url(
    db: Session,
    *,
    url: str,
    project_id: str | None = None,
    title: str | None = None,
    source_connector: str = "authorized_url",
    source_organization: str = "",
    classification: str = "RIGHTS_UNKNOWN",
    license_url: str = "",
) -> Download:
    """Safely stream an authorized HTTP(S) download with size limits, resume check, SHA-256, and auto-import."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Only valid http:// or https:// URLs are permitted.")
    if parsed.hostname in ("127.0.0.1", "localhost", "::1", "0.0.0.0") or (parsed.hostname or "").startswith("169.254."):
        raise PermissionError("Downloads from localhost/link-local addresses are blocked (SSRF protection).")

    cfg = get_config()
    filename = sanitize_filename(Path(parsed.path).name or "download.mp4")
    dest = cfg.subdir("downloads") / filename
    dl = Download(
        project_id=project_id,
        source_connector=source_connector,
        source_url=url,
        destination_path=str(dest),
        status="RUNNING",
    )
    db.add(dl)
    db.commit()
    db.refresh(dl)

    try:
        headers = {"User-Agent": "DocumentaryStudioAI/1.0"}
        existing_size = dest.stat().st_size if dest.exists() else 0
        mode = "wb"
        if existing_size > 0:
            headers["Range"] = f"bytes={existing_size}-"

        with httpx.Client(timeout=60.0, follow_redirects=True) as client:
            with client.stream("GET", url, headers=headers) as resp:
                if resp.status_code == 206:
                    dl.resumable = True
                    mode = "ab"
                    downloaded = existing_size
                else:
                    resp.raise_for_status()
                    downloaded = 0
                total_len = int(resp.headers.get("content-length") or 0) + (existing_size if mode == "ab" else 0)
                if total_len > cfg.max_download_bytes:
                    raise ValueError(f"Remote file exceeds configured download limit ({cfg.max_download_bytes} bytes).")
                dl.total_bytes = total_len

                with dest.open(mode) as f:
                    for chunk in resp.iter_bytes(chunk_size=65536):
                        downloaded += len(chunk)
                        if downloaded > cfg.max_download_bytes:
                            raise ValueError("Download exceeded configured maximum size limit.")
                        f.write(chunk)
                dl.bytes_downloaded = downloaded

        sha = compute_sha256(dest)
        dl.sha256 = sha
        asset, _ = import_local_media(
            db,
            source_path=dest,
            project_id=project_id,
            title=title or dest.stem,
            source_organization=source_organization or parsed.netloc,
            original_url=url,
            classification=classification,
            license_url=license_url,
            copy_into_storage=True,
        )
        asset.authorized_download_url = url
        dl.asset_id = asset.id
        dl.status = "COMPLETED"
        dl.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(dl)
        return dl
    except Exception as exc:
        dl.status = "FAILED"
        dl.error_message = str(exc)
        db.commit()
        db.refresh(dl)
        return dl


def check_missing_files(db: Session, project_id: str | None = None) -> list[dict[str, Any]]:
    q = db.query(MediaAsset)
    if project_id:
        q = q.filter(MediaAsset.project_id == project_id)
    missing: list[dict[str, Any]] = []
    for asset in q.all():
        exists = Path(asset.file_path).exists()
        if asset.is_missing != (not exists):
            asset.is_missing = not exists
        if not exists:
            missing.append({"asset_id": asset.id, "title": asset.title, "file_path": asset.file_path})
    db.commit()
    return missing
