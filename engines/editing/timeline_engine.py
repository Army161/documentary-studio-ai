"""M14 Intelligent Footage Matching & M15 Nondestructive 11-Track Documentary Timeline Editor."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.database.models import (
    Graphic,
    LicenseRecord,
    MediaAsset,
    NarrationSegment,
    Scene,
    Script,
    Timeline,
    TimelineClip,
    TimelineTrack,
)
from engines.licensing.registry import COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS
from engines.semantic_search.indexer import semantic_search_scenes

REQUIRED_TRACK_DEFINITIONS = [
    ("primary_video", "V1 Primary Video", 0),
    ("secondary_video", "V2 Secondary / B-Roll", 1),
    ("graphics", "G1 Graphics & Charts", 2),
    ("titles", "T1 Titles & Lower Thirds", 3),
    ("branding", "B1 Channel Branding", 4),
    ("source_credits", "C1 Source Credits", 5),
    ("subtitles", "S1 Subtitles", 6),
    ("narration", "A1 Narration", 7),
    ("source_audio", "A2 Source Audio", 8),
    ("music", "A3 Music", 9),
    ("sfx", "A4 Sound Effects", 10),
]


def match_footage_for_script(
    db: Session,
    *,
    project_id: str,
    script: Script,
    only_commercial_eligible: bool = True,
) -> list[dict[str, Any]]:
    """Rank commercially eligible scenes for each chapter with repetition penalty and evidence-type distinction."""
    chapters = script.chapters_json or [{"chapter_index": 0, "title": script.title, "narration": script.full_narration_text}]
    usage_counts: dict[str, int] = {}
    shot_list: list[dict[str, Any]] = []

    # Fallback pool of eligible video assets if scenes weren't indexed yet
    eligible_assets = (
        db.query(MediaAsset, LicenseRecord)
        .join(LicenseRecord, LicenseRecord.asset_id == MediaAsset.id)
        .filter(MediaAsset.project_id == project_id, MediaAsset.media_type == "video")
        .all()
    )
    if only_commercial_eligible:
        eligible_assets = [
            (a, l) for a, l in eligible_assets
            if l.classification in COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS and l.commercial_use_allowed and l.human_review_status == "approved"
        ]

    for ch in chapters:
        query = f"{ch.get('title', '')} {ch.get('visual_cue', '')} {ch.get('narration', '')[:200]}"
        candidates = semantic_search_scenes(
            db,
            query,
            project_id=project_id,
            only_commercial_eligible=only_commercial_eligible,
            limit=12,
        )
        ranked: list[dict[str, Any]] = []
        for cand in candidates:
            used_times = usage_counts.get(cand["scene_id"], 0)
            rep_penalty = used_times * 0.25
            res_bonus = 0.1
            final_score = round(
                0.55 * cand["relevance_score"]
                + 0.25 * cand["visual_quality_score"]
                + res_bonus
                - rep_penalty,
                4,
            )
            ranked.append({**cand, "match_score": final_score})
        ranked.sort(key=lambda x: x["match_score"], reverse=True)

        chosen = ranked[0] if ranked else None
        if chosen:
            usage_counts[chosen["scene_id"]] = usage_counts.get(chosen["scene_id"], 0) + 1
            shot_list.append({
                "chapter_index": ch.get("chapter_index", 0),
                "chapter_title": ch.get("title", ""),
                "selected_scene_id": chosen["scene_id"],
                "selected_asset_id": chosen["asset_id"],
                "asset_title": chosen["asset_title"],
                "source_in_seconds": chosen["start_seconds"],
                "source_out_seconds": chosen["end_seconds"],
                "rights_classification": chosen["rights_classification"],
                "footage_evidence_type": chosen["footage_evidence_type"],
                "evidence_disclaimer": (
                    "Verified event footage"
                    if chosen["footage_evidence_type"] == "verified_event"
                    else "Illustrative archival footage (not presented as direct footage of a specific event)"
                ),
                "match_score": chosen["match_score"],
                "alternates": ranked[1:4],
            })
        elif eligible_assets:
            asset, lic = eligible_assets[len(shot_list) % len(eligible_assets)]
            shot_list.append({
                "chapter_index": ch.get("chapter_index", 0),
                "chapter_title": ch.get("title", ""),
                "selected_scene_id": None,
                "selected_asset_id": asset.id,
                "asset_title": asset.title,
                "source_in_seconds": 0.0,
                "source_out_seconds": min(asset.duration_seconds or 5.0, 8.0),
                "rights_classification": lic.classification,
                "footage_evidence_type": "illustrative",
                "evidence_disclaimer": "Illustrative archival footage (fallback selection from cleared project library)",
                "match_score": 0.5,
                "alternates": [],
            })

    return shot_list


def create_timeline(
    db: Session,
    *,
    project_id: str,
    name: str,
    width: int = 1920,
    height: int = 1080,
    fps: float = 30.0,
) -> Timeline:
    tl = Timeline(project_id=project_id, name=name, width=width, height=height, fps=fps)
    db.add(tl)
    db.flush()
    for ttype, tname, order in REQUIRED_TRACK_DEFINITIONS:
        db.add(TimelineTrack(timeline_id=tl.id, track_type=ttype, name=tname, track_order=order))
    db.commit()
    db.refresh(tl)
    return tl


def _snapshot_clips(db: Session, timeline_id: str) -> list[dict[str, Any]]:
    clips = db.query(TimelineClip).filter(TimelineClip.timeline_id == timeline_id).order_by(TimelineClip.start_seconds.asc()).all()
    return [
        {
            "id": c.id,
            "track_id": c.track_id,
            "asset_id": c.asset_id,
            "narration_segment_id": c.narration_segment_id,
            "graphic_id": c.graphic_id,
            "label": c.label,
            "start_seconds": c.start_seconds,
            "duration_seconds": c.duration_seconds,
            "source_in_seconds": c.source_in_seconds,
            "source_out_seconds": c.source_out_seconds,
            "speed": c.speed,
            "volume": c.volume,
            "fade_in_seconds": c.fade_in_seconds,
            "fade_out_seconds": c.fade_out_seconds,
            "transition_in": c.transition_in,
            "effects_json": c.effects_json,
            "text_content": c.text_content,
            "footage_evidence_type": c.footage_evidence_type,
        }
        for c in clips
    ]


def push_undo_snapshot(db: Session, timeline: Timeline) -> None:
    stack = list(timeline.undo_stack_json or [])
    stack.append({"clips": _snapshot_clips(db, timeline.id)})
    timeline.undo_stack_json = stack[-25:]
    timeline.redo_stack_json = []


def recompute_timeline_duration(db: Session, timeline: Timeline) -> float:
    clips = db.query(TimelineClip).filter(TimelineClip.timeline_id == timeline.id).all()
    max_end = max((c.start_seconds + c.duration_seconds for c in clips), default=0.0)
    timeline.duration_seconds = round(max_end, 3)
    return timeline.duration_seconds


def auto_assemble_timeline(
    db: Session,
    *,
    project_id: str,
    script: Script,
    name: str | None = None,
) -> Timeline:
    """Automatically assemble an editable multitrack first-cut timeline from script, narration, footage matches, and graphics."""
    tl = create_timeline(db, project_id=project_id, name=name or f"{script.title} — First Cut")
    tracks = {
        t.track_type: t
        for t in db.query(TimelineTrack).filter(TimelineTrack.timeline_id == tl.id).all()
    }

    narration_segs = (
        db.query(NarrationSegment)
        .filter(NarrationSegment.project_id == project_id)
        .order_by(NarrationSegment.chapter_index.asc(), NarrationSegment.segment_index.asc())
        .all()
    )
    matches = match_footage_for_script(db, project_id=project_id, script=script, only_commercial_eligible=True)
    graphics = db.query(Graphic).filter(Graphic.project_id == project_id).order_by(Graphic.created_at.asc()).all()

    cursor = 0.0
    chapters = script.chapters_json or []
    markers: list[dict[str, Any]] = []

    num_slots = max(len(chapters), len(narration_segs), len(matches), 1)
    for idx in range(num_slots):
        ch = chapters[idx] if idx < len(chapters) else {"title": f"Chapter {idx + 1}", "narration": ""}
        narr = narration_segs[idx] if idx < len(narration_segs) else None
        match = matches[idx] if idx < len(matches) else (matches[0] if matches else None)

        slot_dur = round(max(2.0, narr.duration_seconds if narr and narr.duration_seconds > 0 else float(ch.get("estimated_seconds") or 4.0)), 3)
        markers.append({"chapter_index": idx, "title": ch.get("title", f"Chapter {idx + 1}"), "start_seconds": round(cursor, 2)})

        if match:
            asset = db.get(MediaAsset, match["selected_asset_id"])
            avail = max(0.5, (asset.duration_seconds or slot_dur) if asset else slot_dur)
            src_in = min(float(match.get("source_in_seconds", 0.0)), max(0.0, avail - 0.5))
            src_out = min(avail, src_in + slot_dur)
            db.add(TimelineClip(
                timeline_id=tl.id,
                track_id=tracks["primary_video"].id,
                asset_id=match["selected_asset_id"],
                label=match["asset_title"],
                start_seconds=round(cursor, 3),
                duration_seconds=slot_dur,
                source_in_seconds=round(src_in, 3),
                source_out_seconds=round(src_out, 3),
                transition_in="crossfade" if idx > 0 else "none",
                effects_json={"ken_burns": True, "scale": 1.0},
                footage_evidence_type=match.get("footage_evidence_type", "illustrative"),
            ))

        if narr:
            db.add(TimelineClip(
                timeline_id=tl.id,
                track_id=tracks["narration"].id,
                narration_segment_id=narr.id,
                label=f"Narration Ch.{idx + 1}",
                start_seconds=round(cursor, 3),
                duration_seconds=slot_dur,
                source_in_seconds=0.0,
                source_out_seconds=narr.duration_seconds,
                volume=1.0,
                fade_in_seconds=0.05,
                fade_out_seconds=0.1,
                text_content=narr.text,
            ))

        # Place title/lower third for each chapter
        db.add(TimelineClip(
            timeline_id=tl.id,
            track_id=tracks["titles"].id,
            label=ch.get("title", f"Chapter {idx + 1}"),
            start_seconds=round(cursor + 0.2, 3),
            duration_seconds=min(3.5, max(1.0, slot_dur - 0.4)),
            text_content=ch.get("title", f"Chapter {idx + 1}"),
        ))

        # Place available project graphic overlay on chapter 1+
        if idx < len(graphics):
            g = graphics[idx]
            db.add(TimelineClip(
                timeline_id=tl.id,
                track_id=tracks["graphics"].id,
                graphic_id=g.id,
                label=g.title,
                start_seconds=round(cursor + 0.5, 3),
                duration_seconds=min(3.5, max(1.0, slot_dur - 0.6)),
                effects_json={"position": "center_overlay", "opacity": 0.95},
            ))

        cursor += slot_dur

    tl.chapter_markers_json = markers
    db.flush()
    recompute_timeline_duration(db, tl)
    db.commit()
    db.refresh(tl)
    return tl


def split_clip(db: Session, timeline: Timeline, clip: TimelineClip, split_at_seconds: float) -> tuple[TimelineClip, TimelineClip]:
    """Nondestructively split a timeline clip at an absolute timeline timestamp."""
    offset = split_at_seconds - clip.start_seconds
    if offset <= 0.1 or offset >= clip.duration_seconds - 0.1:
        raise ValueError("Split point must lie strictly inside the clip duration.")

    push_undo_snapshot(db, timeline)
    orig_dur = clip.duration_seconds
    second_dur = round(orig_dur - offset, 3)
    clip.duration_seconds = round(offset, 3)
    clip.source_out_seconds = round(clip.source_in_seconds + offset, 3)

    second = TimelineClip(
        timeline_id=clip.timeline_id,
        track_id=clip.track_id,
        asset_id=clip.asset_id,
        narration_segment_id=clip.narration_segment_id,
        graphic_id=clip.graphic_id,
        label=f"{clip.label} (Part 2)",
        start_seconds=round(split_at_seconds, 3),
        duration_seconds=second_dur,
        source_in_seconds=round(clip.source_out_seconds, 3),
        source_out_seconds=round(clip.source_out_seconds + second_dur, 3),
        speed=clip.speed,
        volume=clip.volume,
        effects_json=dict(clip.effects_json or {}),
        text_content=clip.text_content,
        footage_evidence_type=clip.footage_evidence_type,
    )
    db.add(second)
    recompute_timeline_duration(db, timeline)
    db.commit()
    db.refresh(clip)
    db.refresh(second)
    return clip, second


def undo_timeline(db: Session, timeline: Timeline) -> bool:
    undo_stack = list(timeline.undo_stack_json or [])
    if not undo_stack:
        return False
    redo_stack = list(timeline.redo_stack_json or [])
    redo_stack.append({"clips": _snapshot_clips(db, timeline.id)})
    prev_state = undo_stack.pop()

    db.query(TimelineClip).filter(TimelineClip.timeline_id == timeline.id).delete()
    for c in prev_state["clips"]:
        db.add(TimelineClip(timeline_id=timeline.id, **c))
    timeline.undo_stack_json = undo_stack
    timeline.redo_stack_json = redo_stack[-25:]
    recompute_timeline_duration(db, timeline)
    db.commit()
    return True


def redo_timeline(db: Session, timeline: Timeline) -> bool:
    redo_stack = list(timeline.redo_stack_json or [])
    if not redo_stack:
        return False
    undo_stack = list(timeline.undo_stack_json or [])
    undo_stack.append({"clips": _snapshot_clips(db, timeline.id)})
    next_state = redo_stack.pop()

    db.query(TimelineClip).filter(TimelineClip.timeline_id == timeline.id).delete()
    for c in next_state["clips"]:
        db.add(TimelineClip(timeline_id=timeline.id, **c))
    timeline.undo_stack_json = undo_stack[-25:]
    timeline.redo_stack_json = redo_stack
    recompute_timeline_duration(db, timeline)
    db.commit()
    return True
