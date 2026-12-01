"""M10 Semantic Indexing & Natural-Language Scene Search (deterministic local vector projection in SQLite)."""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from backend.database.models import LicenseRecord, MediaAsset, Scene, SceneEmbedding
from engines.licensing.registry import COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS

EMBEDDING_DIM = 256
_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def compute_local_embedding(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """
    Compute a deterministic, normalized local bag-of-ngrams hashed feature vector.
    Zero external downloads, commercially unrestricted, supports fast NumPy cosine search.
    """
    vec = np.zeros(dim, dtype=np.float32)
    tokens = _TOKEN_RE.findall((text or "").lower())
    if not tokens:
        return vec.tolist()

    features: list[str] = list(tokens)
    for i in range(len(tokens) - 1):
        features.append(f"{tokens[i]}_{tokens[i + 1]}")
    for tok in tokens:
        if len(tok) >= 4:
            features.append(tok[:4])

    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        bucket = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[bucket] += sign

    norm = float(np.linalg.norm(vec))
    if norm > 1e-8:
        vec = vec / norm
    return [round(float(x), 5) for x in vec.tolist()]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom <= 1e-8:
        return 0.0
    return float(np.dot(va, vb) / denom)


def index_scene_embedding(db: Session, scene: Scene, asset: MediaAsset) -> SceneEmbedding:
    indexed_text = " ".join(filter(None, [
        asset.title,
        asset.creator,
        asset.source_organization,
        asset.category,
        " ".join(asset.tags_json or []),
        scene.ocr_text,
        scene.transcript_excerpt,
        " ".join(scene.inferred_topics_json or []),
    ])).strip()
    vec = compute_local_embedding(indexed_text)

    existing = db.query(SceneEmbedding).filter(SceneEmbedding.scene_id == scene.id).first()
    if existing:
        existing.vector_json = vec
        existing.indexed_text = indexed_text
        existing.dimension = EMBEDDING_DIM
        return existing

    emb = SceneEmbedding(
        scene_id=scene.id,
        model_name="local-tfidf-semantic-v1",
        dimension=EMBEDDING_DIM,
        vector_json=vec,
        indexed_text=indexed_text,
    )
    db.add(emb)
    return emb


def semantic_search_scenes(
    db: Session,
    query: str,
    *,
    project_id: str | None = None,
    only_commercial_eligible: bool = False,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Search indexed scenes using natural language returning timestamps, thumbnails, source IDs, and rights status."""
    q_vec = compute_local_embedding(query)
    q_tokens = set(_TOKEN_RE.findall((query or "").lower()))

    rows = (
        db.query(Scene, SceneEmbedding, MediaAsset, LicenseRecord)
        .join(SceneEmbedding, SceneEmbedding.scene_id == Scene.id)
        .join(MediaAsset, MediaAsset.id == Scene.asset_id)
        .outerjoin(LicenseRecord, LicenseRecord.asset_id == MediaAsset.id)
    )
    if project_id:
        rows = rows.filter(Scene.project_id == project_id)

    scored: list[dict[str, Any]] = []
    for scene, emb, asset, lic in rows.all():
        classification = lic.classification if lic else "RIGHTS_UNKNOWN"
        eligible = bool(
            lic
            and classification in COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS
            and lic.commercial_use_allowed
            and lic.modification_allowed
            and lic.human_review_status == "approved"
        )
        if only_commercial_eligible and not eligible:
            continue

        cos = cosine_similarity(q_vec, emb.vector_json or [])
        text_tokens = set(_TOKEN_RE.findall((emb.indexed_text or "").lower()))
        lex = (len(q_tokens & text_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
        score = round(0.65 * max(0.0, cos) + 0.35 * lex, 4)

        scored.append({
            "scene_id": scene.id,
            "asset_id": asset.id,
            "asset_title": asset.title,
            "source_organization": asset.source_organization,
            "scene_index": scene.scene_index,
            "start_seconds": scene.start_seconds,
            "end_seconds": scene.end_seconds,
            "duration_seconds": scene.duration_seconds,
            "thumbnail_path": scene.thumbnail_path,
            "transcript_excerpt": scene.transcript_excerpt,
            "ocr_text": scene.ocr_text,
            "inferred_topics": scene.inferred_topics_json,
            "classification_note": scene.classification_note,
            "visual_quality_score": scene.visual_quality_score,
            "motion_score": scene.motion_score,
            "rights_classification": classification,
            "commercial_eligible": eligible,
            "footage_evidence_type": scene.footage_evidence_type,
            "relevance_score": score,
        })

    scored.sort(key=lambda x: (x["relevance_score"], x["visual_quality_score"]), reverse=True)
    return scored[:limit]
