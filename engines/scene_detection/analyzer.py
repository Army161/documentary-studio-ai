"""M10 Scene Intelligence: Real PySceneDetect / OpenCV scene segmentation, thumbnails, OCR, and quality metrics."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytesseract
from sqlalchemy.orm import Session

from backend.core.config import get_config
from backend.database.models import MediaAsset, Scene, Transcript, TranscriptSegment
from backend.security.prompt_defense import sanitize_untrusted_text
from engines.semantic_search.indexer import index_scene_embedding


def _compute_dhash(gray: np.ndarray, hash_size: int = 8) -> str:
    resized = cv2.resize(gray, (hash_size + 1, hash_size))
    diff = resized[:, 1:] > resized[:, :-1]
    bits = "".join("1" if b else "0" for b in diff.flatten())
    return f"{int(bits, 2):016x}"


def _infer_topics(text: str) -> list[str]:
    lower = text.lower()
    topic_map = {
        "banking": ["bank", "fdic", "deposit", "checking", "savings", "federal reserve", "currency", "finance"],
        "retirement": ["retire", "pension", "social security", "401k", "medicare", "senior", "older"],
        "stock_market": ["stock", "market", "exchange", "trading", "wall street", "bond", "inflation"],
        "government": ["congress", "hearing", "federal", "senate", "capitol", "agency", "treasury", "law"],
        "technology": ["computer", "chip", "ai", "cyber", "software", "network", "silicon", "data"],
        "science_space": ["nasa", "rocket", "orbit", "ocean", "climate", "research", "laboratory", "space"],
        "suburbs_housing": ["house", "home", "suburb", "mortgage", "real estate", "neighborhood"],
    }
    found = [topic for topic, kws in topic_map.items() if any(kw in lower for kw in kws)]
    return found or ["general_archival"]


def detect_and_index_scenes(db: Session, asset: MediaAsset, *, threshold: float = 24.0) -> list[Scene]:
    """Detect shot boundaries using PySceneDetect (ContentDetector) with OpenCV keyframe/quality/OCR analysis."""
    src = Path(asset.file_path)
    if not src.exists():
        raise FileNotFoundError(f"Video file missing: {src}")

    boundaries: list[tuple[float, float]] = []
    try:
        from scenedetect import ContentDetector, detect
        scene_list = detect(str(src), ContentDetector(threshold=threshold))
        for start_tc, end_tc in scene_list:
            boundaries.append((round(start_tc.seconds, 3), round(end_tc.seconds, 3)))
    except Exception:
        boundaries = []

    dur = max(0.5, asset.duration_seconds or 1.0)
    if not boundaries:
        # Guarantee at least one scene covering the clip (or 5s segments for long clips)
        if dur <= 8.0:
            boundaries = [(0.0, round(dur, 3))]
        else:
            step = max(4.0, dur / min(12, int(math.ceil(dur / 5.0))))
            t = 0.0
            while t < dur - 0.1:
                boundaries.append((round(t, 3), round(min(dur, t + step), 3)))
                t += step

    # Fetch aligned transcript segments if present
    transcript = (
        db.query(Transcript)
        .filter(Transcript.asset_id == asset.id)
        .order_by(Transcript.created_at.desc())
        .first()
    )
    t_segments = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.transcript_id == transcript.id)
        .order_by(TranscriptSegment.segment_index.asc())
        .all()
        if transcript
        else []
    )

    # Clear existing scenes for asset before re-indexing
    db.query(Scene).filter(Scene.asset_id == asset.id).delete()
    db.flush()

    cap = cv2.VideoCapture(str(src))
    fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0
    cfg = get_config()
    thumb_dir = cfg.subdir("thumbnails") / "scenes"
    thumb_dir.mkdir(parents=True, exist_ok=True)

    created_scenes: list[Scene] = []
    for idx, (st, en) in enumerate(boundaries):
        mid = (st + en) / 2.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(mid * fps))
        ok1, frame_mid = cap.read()
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(min(en, mid + 0.35) * fps))
        ok2, frame_next = cap.read()

        thumb_path_str: str | None = None
        motion_score = 0.0
        quality_score = 0.5
        phash = ""
        ocr_text = ""

        if ok1 and frame_mid is not None:
            thumb_file = thumb_dir / f"{asset.id}_scene_{idx:03d}.jpg"
            cv2.imwrite(str(thumb_file), frame_mid)
            thumb_path_str = str(thumb_file)

            gray1 = cv2.cvtColor(frame_mid, cv2.COLOR_BGR2GRAY)
            phash = _compute_dhash(gray1)
            sharpness = float(cv2.Laplacian(gray1, cv2.CV_64F).var())
            brightness = float(np.mean(gray1)) / 255.0
            # Normalized heuristic visual quality score [0..1]
            sharp_norm = min(1.0, sharpness / 400.0)
            exp_norm = max(0.0, 1.0 - abs(brightness - 0.5) * 1.8)
            quality_score = round(0.6 * sharp_norm + 0.4 * exp_norm, 3)

            if ok2 and frame_next is not None:
                gray2 = cv2.cvtColor(frame_next, cv2.COLOR_BGR2GRAY)
                motion_score = round(min(1.0, float(np.mean(cv2.absdiff(gray1, gray2))) / 45.0), 3)

            try:
                raw_ocr = pytesseract.image_to_string(cv2.cvtColor(frame_mid, cv2.COLOR_BGR2RGB), timeout=4)
                ocr_text = sanitize_untrusted_text(raw_ocr, 400)
            except Exception:
                ocr_text = ""

        aligned = [s.text for s in t_segments if s.end_seconds >= st and s.start_seconds <= en]
        excerpt = " ".join(aligned).strip()
        combined_text = f"{asset.title} {' '.join(asset.tags_json or [])} {asset.category} {ocr_text} {excerpt}"
        topics = _infer_topics(combined_text)

        scene = Scene(
            asset_id=asset.id,
            project_id=asset.project_id,
            scene_index=idx,
            start_seconds=st,
            end_seconds=en,
            duration_seconds=round(max(0.1, en - st), 3),
            transition_type="hard_cut" if idx > 0 else "start",
            thumbnail_path=thumb_path_str,
            motion_score=motion_score,
            visual_quality_score=quality_score,
            speech_activity=bool(excerpt),
            ocr_text=ocr_text,
            transcript_excerpt=excerpt,
            inferred_topics_json=topics,
            classification_note="Inferred semantic classification (not verified historical fact)",
            perceptual_hash=phash,
            footage_evidence_type="illustrative",
        )
        db.add(scene)
        db.flush()
        index_scene_embedding(db, scene, asset)
        created_scenes.append(scene)

    cap.release()
    db.commit()
    for s in created_scenes:
        db.refresh(s)
    return created_scenes
