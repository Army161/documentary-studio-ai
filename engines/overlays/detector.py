"""M04 Visual Overlay Intelligence: OpenCV + Tesseract OCR detection, border analysis, and authorized cleanup."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytesseract
from sqlalchemy.orm import Session

from backend.core.config import get_config
from backend.database.models import MediaAsset, VisualOverlay
from backend.security.prompt_defense import sanitize_untrusted_text
from backend.security.subprocess_safe import run_safe_command

COPYRIGHT_KEYWORDS = re.compile(
    r"(copyright|©|\(c\)|all rights reserved|getty|shutterstock|alany|reuters|associated press|ap archive|property of|watermark)",
    re.IGNORECASE,
)
TIMECODE_PATTERN = re.compile(r"\b\d{2}:\d{2}:\d{2}[:;]\d{2}\b")


def analyze_visual_overlays(db: Session, asset: MediaAsset, *, sample_count: int = 6) -> list[VisualOverlay]:
    """
    Sample frames from a video asset using OpenCV + Tesseract OCR to detect:
    - Black letterboxing / pillarbox borders
    - Persistent corner graphics / logos (temporal edge stability across sampled frames)
    - Burned-in captions, lower-thirds, timecodes, and copyright/provenance notices
    """
    src_path = Path(asset.file_path)
    if not src_path.exists():
        raise FileNotFoundError(f"Media file missing: {src_path}")

    cap = cv2.VideoCapture(str(src_path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV failed to open video: {src_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    indices = np.linspace(0, max(0, total_frames - 1), num=min(sample_count, max(1, total_frames)), dtype=int)
    frames: list[tuple[float, np.ndarray]] = []
    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, frame = cap.read()
        if ok and frame is not None:
            frames.append((round(float(idx) / fps, 2), frame))
    cap.release()

    if not frames:
        return []

    cfg = get_config()
    rep_frame_dir = cfg.subdir("thumbnails")
    rep_frame_path = rep_frame_dir / f"{asset.id}_overlay_sample.png"
    cv2.imwrite(str(rep_frame_path), frames[len(frames) // 2][1])

    # Clear old overlay detections for fresh scan
    db.query(VisualOverlay).filter(VisualOverlay.asset_id == asset.id).delete()
    detected: list[VisualOverlay] = []

    first_ts = frames[0][0]
    last_ts = frames[-1][0]

    # 1. Black border / letterboxing detection
    grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for _, f in frames]
    mean_gray = np.mean(grays, axis=0)
    row_means = np.mean(mean_gray, axis=1)
    top_border = 0
    while top_border < height // 3 and row_means[top_border] < 12.0:
        top_border += 1
    bottom_border = 0
    while bottom_border < height // 3 and row_means[height - 1 - bottom_border] < 12.0:
        bottom_border += 1

    if top_border >= max(16, int(height * 0.04)) or bottom_border >= max(16, int(height * 0.04)):
        detected.append(VisualOverlay(
            asset_id=asset.id,
            overlay_type="letterboxing_border",
            bbox_json={"x": 0, "y": 0, "width": width, "height": height, "top_crop": top_border, "bottom_crop": bottom_border},
            first_seen_seconds=first_ts,
            last_seen_seconds=last_ts,
            confidence=0.92,
            detected_text=f"top={top_border}px, bottom={bottom_border}px",
            representative_frame_path=str(rep_frame_path),
            rights_review_required=False,
            cleanup_authorized=True,
            cleanup_notes="Letterboxing bars may be cropped nondestructively.",
        ))

    # 2. Temporal persistent corner graphic detection (high edge energy, low temporal variance)
    if len(grays) >= 2:
        std_map = np.std(grays, axis=0)
        corners = [
            ("top_left", 0, 0, width // 4, height // 5),
            ("top_right", width - width // 4, 0, width // 4, height // 5),
            ("bottom_left", 0, height - height // 5, width // 4, height // 5),
            ("bottom_right", width - width // 4, height - height // 5, width // 4, height // 5),
        ]
        for corner_name, cx, cy, cw, ch in corners:
            patch_mean = mean_gray[cy : cy + ch, cx : cx + cw].astype(np.uint8)
            patch_std = std_map[cy : cy + ch, cx : cx + cw]
            edges = cv2.Canny(patch_mean, 60, 150)
            edge_density = float(np.mean(edges > 0))
            low_var_ratio = float(np.mean(patch_std < 8.0))
            if edge_density > 0.035 and low_var_ratio > 0.75:
                detected.append(VisualOverlay(
                    asset_id=asset.id,
                    overlay_type="persistent_corner_graphic",
                    bbox_json={"x": cx, "y": cy, "width": cw, "height": ch, "corner": corner_name},
                    first_seen_seconds=first_ts,
                    last_seen_seconds=last_ts,
                    confidence=round(min(0.95, 0.55 + edge_density * 4.0), 2),
                    detected_text=f"Persistent static structure in {corner_name}",
                    representative_frame_path=str(rep_frame_path),
                    rights_review_required=True,
                    cleanup_authorized=False,
                    cleanup_notes="Requires human rights review before any visual cleanup; never remove third-party copyright watermarks.",
                ))

    # 3. OCR pass on middle frame for captions, timecodes, and copyright notices
    mid_frame = frames[len(frames) // 2][1]
    try:
        ocr_raw = pytesseract.image_to_string(cv2.cvtColor(mid_frame, cv2.COLOR_BGR2RGB), timeout=8)
        ocr_clean = sanitize_untrusted_text(ocr_raw, 1000)
    except Exception:
        ocr_clean = ""

    if ocr_clean:
        if COPYRIGHT_KEYWORDS.search(ocr_clean):
            detected.append(VisualOverlay(
                asset_id=asset.id,
                overlay_type="copyright_or_provenance_notice",
                bbox_json={"x": 0, "y": 0, "width": width, "height": height},
                first_seen_seconds=first_ts,
                last_seen_seconds=last_ts,
                confidence=0.88,
                detected_text=ocr_clean[:300],
                representative_frame_path=str(rep_frame_path),
                rights_review_required=True,
                cleanup_authorized=False,
                cleanup_notes="PROHIBITED: Automated removal of copyright/ownership notices is blocked. Locate an authorized clean master instead.",
            ))
        elif TIMECODE_PATTERN.search(ocr_clean):
            detected.append(VisualOverlay(
                asset_id=asset.id,
                overlay_type="timecode",
                bbox_json={"x": 0, "y": int(height * 0.75), "width": width, "height": int(height * 0.25)},
                first_seen_seconds=first_ts,
                last_seen_seconds=last_ts,
                confidence=0.85,
                detected_text=ocr_clean[:200],
                representative_frame_path=str(rep_frame_path),
                rights_review_required=False,
                cleanup_authorized=False,
                cleanup_notes="Timecode detected; verify whether clean archive master exists before manual authorized cleanup.",
            ))
        elif len(ocr_clean.strip()) >= 4:
            detected.append(VisualOverlay(
                asset_id=asset.id,
                overlay_type="burned_in_text_or_lower_third",
                bbox_json={"x": 0, "y": int(height * 0.7), "width": width, "height": int(height * 0.3)},
                first_seen_seconds=first_ts,
                last_seen_seconds=last_ts,
                confidence=0.72,
                detected_text=ocr_clean[:300],
                representative_frame_path=str(rep_frame_path),
                rights_review_required=False,
                cleanup_authorized=False,
                cleanup_notes="On-screen text detected via OCR; review before cropping or masking.",
            ))

    for ov in detected:
        db.add(ov)
    db.commit()
    for ov in detected:
        db.refresh(ov)
    return detected


def find_clean_source_candidates(db: Session, asset: MediaAsset) -> dict[str, Any]:
    """Search local library for higher-resolution or unbranded alternatives matching asset title."""
    keywords = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", asset.title)]
    candidates: list[dict[str, Any]] = []
    for other in db.query(MediaAsset).filter(MediaAsset.id != asset.id).all():
        other_words = set(w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", other.title))
        overlap = len(set(keywords) & other_words)
        if overlap >= max(1, len(keywords) // 2):
            candidates.append({
                "asset_id": other.id,
                "title": other.title,
                "resolution": f"{other.width}x{other.height}",
                "higher_resolution": (other.width * other.height) > (asset.width * asset.height),
                "source_organization": other.source_organization,
            })
    return {
        "asset_id": asset.id,
        "local_candidates": candidates,
        "recommended_archive_queries": [
            f"{asset.title} master",
            f"{asset.title} unbranded archive",
            f"{asset.title} high resolution",
        ],
    }


def apply_authorized_cleanup_preview(
    db: Session,
    overlay: VisualOverlay,
    asset: MediaAsset,
    *,
    authorize_cleanup: bool = False,
) -> Path:
    """Apply nondestructive crop/delogo preview ONLY when explicitly authorized and NEVER for copyright notices."""
    if overlay.overlay_type == "copyright_or_provenance_notice":
        raise PermissionError("Automated removal of copyright or provenance notices is prohibited.")
    if not (overlay.cleanup_authorized or authorize_cleanup):
        raise PermissionError("Cleanup operation requires explicit user authorization after rights review.")

    cfg = get_config()
    out_path = cfg.subdir("render_cache") / f"{asset.id}_{overlay.id[:8]}_clean_preview.mp4"
    bbox = overlay.bbox_json or {}
    if overlay.overlay_type == "letterboxing_border":
        top = int(bbox.get("top_crop", 0))
        bottom = int(bbox.get("bottom_crop", 0))
        new_h = max(64, (asset.height - top - bottom) // 2 * 2)
        vf = f"crop={asset.width}:{new_h}:0:{top}"
    else:
        x = max(1, int(bbox.get("x", 10)))
        y = max(1, int(bbox.get("y", 10)))
        w = max(8, min(int(bbox.get("width", 64)), max(8, asset.width - x - 2)))
        h = max(8, min(int(bbox.get("height", 32)), max(8, asset.height - y - 2)))
        vf = f"delogo=x={x}:y={y}:w={w}:h={h}"

    res = run_safe_command(
        "ffmpeg",
        ["-y", "-i", asset.file_path, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "copy", str(out_path)],
        timeout=120,
    )
    if res.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"Cleanup preview failed: {res.stderr[-300:]}")
    overlay.cleanup_authorized = True
    db.commit()
    return out_path
