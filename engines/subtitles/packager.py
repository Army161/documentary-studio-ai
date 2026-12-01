"""M18 Subtitles, Chapters, and Publishing Package generator (auto-publish disabled by default)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from backend.core.config import atomic_write_text
from backend.database.models import BrandKit, NarrationSegment, Project, Script, Timeline
from engines.transcription.whisper_engine import _format_srt_ts, _format_vtt_ts


def _format_chapter_ts(seconds: float) -> str:
    total = int(round(max(0.0, seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def generate_subtitles_from_narration(
    segments: list[NarrationSegment],
    output_dir: Path,
) -> dict[str, str]:
    """Generate synchronized SRT and VTT subtitles directly from project narration segments."""
    srt_blocks: list[str] = []
    vtt_blocks = ["WEBVTT", ""]
    cursor = 0.0
    idx = 1

    for seg in segments:
        dur = max(1.0, seg.duration_seconds or 3.0)
        words = seg.text.split()
        # Split into readable ~12-word subtitle captions proportionally across segment duration
        chunk_size = 12
        chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)] or [seg.text]
        per_chunk = dur / len(chunks)
        for c_idx, chunk in enumerate(chunks):
            st = cursor + c_idx * per_chunk
            en = cursor + (c_idx + 1) * per_chunk
            srt_blocks.append(f"{idx}\n{_format_srt_ts(st)} --> {_format_srt_ts(en)}\n{chunk}\n")
            vtt_blocks.append(f"{_format_vtt_ts(st)} --> {_format_vtt_ts(en)}\n{chunk}\n")
            idx += 1
        cursor += dur

    if not srt_blocks:
        srt_blocks.append("1\n00:00:00,000 --> 00:00:03,000\n[Documentary Visual Sequence]\n")
        vtt_blocks.append("00:00:00.000 --> 00:00:03.000\n[Documentary Visual Sequence]\n")

    srt_path = output_dir / "Subtitles.srt"
    vtt_path = output_dir / "Subtitles.vtt"
    atomic_write_text(srt_path, "\n".join(srt_blocks))
    atomic_write_text(vtt_path, "\n".join(vtt_blocks))
    return {"srt": str(srt_path), "vtt": str(vtt_path)}


def generate_thumbnail_image(
    *,
    title: str,
    subtitle: str,
    output_path: Path,
    brand_kit: BrandKit | None = None,
    background_image_path: Path | None = None,
) -> Path:
    """Create a 1280x720 YouTube documentary thumbnail from authorized project visuals + brand kit."""
    bg = brand_kit.background_color if brand_kit else "#0B1018"
    accent = brand_kit.primary_color if brand_kit else "#38BDF8"
    channel = brand_kit.channel_name if brand_kit else "Documentary Studio AI"

    canvas = Image.new("RGB", (1280, 720), bg)
    if background_image_path and background_image_path.exists():
        try:
            src_img = Image.open(background_image_path).convert("RGB").resize((1280, 720))
            overlay = Image.new("RGBA", (1280, 720), (11, 16, 24, 165))
            blended = Image.alpha_composite(src_img.convert("RGBA"), overlay)
            canvas = blended.convert("RGB")
        except Exception:
            pass

    draw = ImageDraw.Draw(canvas)
    draw.rectangle([(0, 0), (1280, 14)], fill=accent)
    draw.rectangle([(64, 520), (1216, 650)], fill="#111827", outline="#263244", width=2)

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    f_big = ImageFont.truetype(font_path, 54) if Path(font_path).exists() else ImageFont.load_default()
    f_med = ImageFont.truetype(font_path, 28) if Path(font_path).exists() else ImageFont.load_default()
    f_sm = ImageFont.truetype(font_path, 22) if Path(font_path).exists() else ImageFont.load_default()

    draw.text((72, 160), title[:42], fill="#E5E7EB", font=f_big)
    if len(title) > 42:
        draw.text((72, 232), title[42:84], fill="#E5E7EB", font=f_big)
    draw.text((88, 546), subtitle[:72], fill="#38BDF8", font=f_med)
    draw.text((88, 594), f"{channel}  •  Source-Backed Educational Documentary", fill="#94A3B8", font=f_sm)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path)
    return output_path


def generate_publishing_package(
    db: Session,
    *,
    project: Project,
    timeline: Timeline,
    script: Script | None,
    narration_segments: list[NarrationSegment],
    output_dir: Path,
    brand_kit: BrandKit | None = None,
    thumbnail_source: Path | None = None,
) -> dict[str, Any]:
    """Generate Chapters.txt, Description.txt, Script.md, Thumbnail.png, and editorial suggestions (no invented metrics)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    subs = generate_subtitles_from_narration(narration_segments, output_dir)

    markers = timeline.chapter_markers_json or [{"title": "Introduction", "start_seconds": 0.0}]
    chapter_lines = [f"{_format_chapter_ts(m.get('start_seconds', 0.0))} {m.get('title', 'Chapter')}" for m in markers]
    chapters_path = output_dir / "Chapters.txt"
    atomic_write_text(chapters_path, "\n".join(chapter_lines) + "\n")

    title_suggestions = [
        f"{project.name}: What the Primary Records Actually Show",
        f"Inside {project.topic or project.name} — A Source-Backed Documentary",
        f"The Complete Guide to {project.topic or project.name} (Verified Archive Edition)",
    ]
    keyword_suggestions = [
        w.lower() for w in (project.topic or project.name).replace("-", " ").split() if len(w) >= 3
    ] + ["documentary", "educational", "archive", "history"]
    keyword_suggestions = list(dict.fromkeys(keyword_suggestions))[:12]

    desc_lines = [
        project.name,
        "",
        project.description or f"An original source-backed educational documentary exploring {project.topic or project.name}.",
        "",
        "CHAPTERS:",
        *chapter_lines,
        "",
        "EDITORIAL NOTE:",
        "Generated title/keyword suggestions are editorial recommendations, NOT measured YouTube search volume or RPM forecasts.",
        "Automatic publishing is disabled by default.",
    ]
    description_path = output_dir / "Description.txt"
    atomic_write_text(description_path, "\n".join(desc_lines) + "\n")

    script_md_lines = [f"# {script.title if script else project.name}", ""]
    if script:
        script_md_lines += [
            f"- **Audience**: {script.audience_profile}",
            f"- **Domain**: {script.domain}",
            f"- **Approval Status**: {script.approval_status}",
            "",
            "## Chapters",
            "",
        ]
        for ch in script.chapters_json or []:
            script_md_lines += [f"### {ch.get('title', 'Chapter')}", "", ch.get("narration", ""), ""]
    script_path = output_dir / "Script.md"
    atomic_write_text(script_path, "\n".join(script_md_lines))

    thumb_path = generate_thumbnail_image(
        title=project.name,
        subtitle=project.topic or "Original Educational Documentary",
        output_path=output_dir / "Thumbnail.png",
        brand_kit=brand_kit,
        background_image_path=thumbnail_source,
    )

    return {
        "artifacts": {
            "subtitles_srt": subs["srt"],
            "subtitles_vtt": subs["vtt"],
            "chapters_txt": str(chapters_path),
            "description_txt": str(description_path),
            "script_md": str(script_path),
            "thumbnail_png": str(thumb_path),
        },
        "editorial_recommendations": {
            "disclaimer": "Generated editorial suggestions only — not measured YouTube analytics, search volume, or projected earnings.",
            "title_suggestions": title_suggestions,
            "keyword_suggestions": keyword_suggestions,
            "auto_publish_enabled": False,
        },
    }
