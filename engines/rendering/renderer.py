"""M21 Rendering and Export: Real FFmpeg multitrack documentary renderer, FFprobe validation, and export packaging."""
from __future__ import annotations

import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import atomic_write_text, get_config, probe_hardware
from backend.database.models import (
    BrandKit,
    Export,
    ExportPreset,
    Graphic,
    MediaAsset,
    NarrationSegment,
    Project,
    Script,
    Timeline,
    TimelineClip,
    TimelineTrack,
)
from backend.security.paths import sanitize_filename
from backend.security.subprocess_safe import run_safe_command
from engines.downloads.importer import probe_media_file
from engines.licensing.registry import evaluate_commercial_eligibility, write_provenance_artifacts
from engines.quality_control.checker import run_quality_control
from engines.subtitles.packager import generate_publishing_package


def _escape_drawtext(text: str) -> str:
    return (
        (text or "")
        .replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("\n", " ")
    )


def select_video_encoder(preferred_codec: str = "libx264") -> tuple[str, str]:
    """Use verified hardware encoder when actually present; otherwise reliable CPU libx264 fallback."""
    hw = probe_hardware()
    if preferred_codec == "libx264" and "h264_nvenc" in hw.get("hardware_encoders", []):
        return "h264_nvenc", "hardware_nvenc"
    if preferred_codec in hw.get("software_encoders", []):
        return preferred_codec, "cpu_software"
    return "libx264", "cpu_software_fallback"


def build_encoder_args(encoder_name: str, crf: int, *, fast: bool = False) -> list[str]:
    """Return encoder-appropriate quality & preset flags for NVENC vs CPU libx264/libx265."""
    if encoder_name.endswith("_nvenc"):
        return ["-c:v", encoder_name, "-preset", "p2" if fast else "p4", "-cq", str(crf), "-b:v", "0"]
    return ["-c:v", encoder_name, "-preset", "veryfast" if fast else "fast", "-crf", str(crf)]


def render_documentary_export(
    db: Session,
    *,
    project: Project,
    timeline: Timeline,
    preset_key: str = "youtube_1080p",
    title: str | None = None,
    burn_subtitles: bool | None = None,
    commercial_export: bool = True,
) -> Export:
    """
    Render a real playable documentary MP4 from the multitrack timeline, validate with FFprobe,
    run Automated QC, and generate the complete Documentary_Title/ export package.
    Strictly blocks commercial exports if any referenced asset fails M03 rights verification.
    """
    export_title = title or project.name
    safe_dir_name = sanitize_filename(export_title.replace(" ", "_"), fallback="Documentary_Export")

    preset = db.query(ExportPreset).filter(ExportPreset.preset_key == preset_key).first()
    width = preset.width if preset else 1920
    height = preset.height if preset else 1080
    fps = preset.fps if preset else 30.0
    crf = preset.crf if preset else 20
    audio_bitrate = preset.audio_bitrate if preset else "192k"
    container = preset.container if preset else "mp4"
    do_burn = burn_subtitles if burn_subtitles is not None else (preset.burn_subtitles if preset else False)

    tracks = {t.id: t for t in db.query(TimelineTrack).filter(TimelineTrack.timeline_id == timeline.id).all()}
    clips = (
        db.query(TimelineClip)
        .filter(TimelineClip.timeline_id == timeline.id)
        .order_by(TimelineClip.start_seconds.asc())
        .all()
    )

    video_clips = [c for c in clips if tracks.get(c.track_id) and tracks[c.track_id].track_type == "primary_video" and c.asset_id]
    narr_clips = [c for c in clips if tracks.get(c.track_id) and tracks[c.track_id].track_type == "narration" and c.narration_segment_id]
    graphic_clips = [c for c in clips if tracks.get(c.track_id) and tracks[c.track_id].track_type == "graphics" and c.graphic_id]
    title_clips = [c for c in clips if tracks.get(c.track_id) and tracks[c.track_id].track_type == "titles"]

    referenced_asset_ids = [c.asset_id for c in clips if c.asset_id]

    export = Export(
        project_id=project.id,
        timeline_id=timeline.id,
        preset_key=preset_key,
        title=export_title,
        status="RUNNING",
    )
    db.add(export)
    db.commit()
    db.refresh(export)

    # STRICT M03 RIGHTS GATE
    if commercial_export:
        eligibility = evaluate_commercial_eligibility(db, referenced_asset_ids)
        if not eligibility["eligible"]:
            reasons = "; ".join(v["reason"] for v in eligibility["violations"])
            export.status = "BLOCKED"
            export.blocked_reason = f"Commercial export blocked by Rights Registry: {reasons}"
            db.commit()
            db.refresh(export)
            raise PermissionError(export.blocked_reason)

    if not video_clips:
        export.status = "FAILED"
        export.blocked_reason = "Timeline contains no primary video clips to render."
        db.commit()
        raise ValueError(export.blocked_reason)

    cfg = get_config()
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output_dir = cfg.subdir("exports") / f"{safe_dir_name}_{ts_tag}"
    output_dir.mkdir(parents=True, exist_ok=True)
    temp_dir = cfg.subdir("temp") / f"render_{export.id[:12]}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    render_logs: list[str] = [
        f"Documentary Studio AI v1.0.0 — Render Log",
        f"Project: {project.name} ({project.id})",
        f"Timeline: {timeline.name} ({timeline.id})",
        f"Preset: {preset_key} ({width}x{height} @ {fps}fps)",
    ]

    encoder_name, encoder_mode = select_video_encoder(preset.video_codec if preset else "libx264")
    render_logs.append(f"Selected video encoder: {encoder_name} ({encoder_mode})")

    t0 = time.perf_counter()
    try:
        # Step 1: Render each primary video clip to a normalized segment honoring exact trim, duration, order, speed, and fades
        seg_files: list[Path] = []
        first_thumb: Path | None = None
        for idx, clip in enumerate(video_clips):
            asset = db.get(MediaAsset, clip.asset_id)
            if not asset or not Path(asset.file_path).exists():
                raise FileNotFoundError(f"Source media asset missing for clip '{clip.label}'.")
            if first_thumb is None and asset.thumbnail_path and Path(asset.thumbnail_path).exists():
                first_thumb = Path(asset.thumbnail_path)

            seg_out = temp_dir / f"vseg_{idx:03d}.mp4"
            clip_dur = max(0.25, float(clip.duration_seconds))
            src_in = max(0.0, float(clip.source_in_seconds))

            vf_parts = [
                f"scale={width}:{height}:force_original_aspect_ratio=decrease",
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black",
                f"fps={fps}",
                "setsar=1",
            ]
            if clip.speed and abs(clip.speed - 1.0) > 0.05:
                vf_parts.append(f"setpts={1.0 / max(0.25, min(4.0, clip.speed)):.4f}*PTS")
            if clip.fade_in_seconds and clip.fade_in_seconds > 0:
                vf_parts.append(f"fade=t=in:st=0:d={clip.fade_in_seconds:.2f}")
            if clip.fade_out_seconds and clip.fade_out_seconds > 0 and clip_dur > clip.fade_out_seconds:
                vf_parts.append(f"fade=t=out:st={clip_dur - clip.fade_out_seconds:.2f}:d={clip.fade_out_seconds:.2f}")

            # Loop short source clips smoothly if narration segment exceeds clip length
            res = run_safe_command(
                "ffmpeg",
                [
                    "-y",
                    "-stream_loop", "-1",
                    "-ss", f"{src_in:.3f}",
                    "-i", asset.file_path,
                    "-t", f"{clip_dur:.3f}",
                    "-vf", ",".join(vf_parts),
                    "-an",
                    *build_encoder_args(encoder_name, crf, fast=True),
                    "-pix_fmt", "yuv420p",
                    str(seg_out),
                ],
                timeout=180,
            )
            if res.returncode != 0 or not seg_out.exists():
                raise RuntimeError(f"Failed rendering video clip {idx}: {res.stderr[-400:]}")
            seg_files.append(seg_out)
            render_logs.append(f"Rendered clip {idx + 1}/{len(video_clips)}: '{clip.label}' ({clip_dur:.2f}s)")

        # Concatenate primary video sequence
        video_base = temp_dir / "video_base.mp4"
        if len(seg_files) == 1:
            shutil.copy2(seg_files[0], video_base)
        else:
            concat_txt = temp_dir / "vconcat.txt"
            concat_txt.write_text("\n".join(f"file '{sf.resolve().as_posix()}'" for sf in seg_files), encoding="utf-8")
            r_cat = run_safe_command(
                "ffmpeg",
                ["-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_base)],
                timeout=120,
            )
            if r_cat.returncode != 0 or not video_base.exists():
                raise RuntimeError(f"Video concatenation failed: {r_cat.stderr[-400:]}")

        base_probe = probe_media_file(video_base)
        total_video_dur = max(0.5, base_probe["duration_seconds"])

        # Step 2: Assemble synchronized narration / source audio track
        audio_track = temp_dir / "audio_mix.wav"
        narration_models: list[NarrationSegment] = []
        audio_seg_files: list[Path] = []
        for idx, nc in enumerate(narr_clips):
            nseg = db.get(NarrationSegment, nc.narration_segment_id)
            if nseg and Path(nseg.audio_path).exists():
                narration_models.append(nseg)
                a_out = temp_dir / f"aseg_{idx:03d}.wav"
                r_a = run_safe_command(
                    "ffmpeg",
                    ["-y", "-i", nseg.audio_path, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(a_out)],
                    timeout=60,
                )
                if r_a.returncode == 0 and a_out.exists():
                    audio_seg_files.append(a_out)

        if audio_seg_files:
            if len(audio_seg_files) == 1:
                shutil.copy2(audio_seg_files[0], audio_track)
            else:
                aconcat = temp_dir / "aconcat.txt"
                aconcat.write_text("\n".join(f"file '{af.resolve().as_posix()}'" for af in audio_seg_files), encoding="utf-8")
                run_safe_command("ffmpeg", ["-y", "-f", "concat", "-safe", "0", "-i", str(aconcat), "-c", "copy", str(audio_track)], timeout=60)
            # Pad or trim audio to match video duration cleanly
            padded_audio = temp_dir / "audio_final.wav"
            run_safe_command(
                "ffmpeg",
                ["-y", "-i", str(audio_track), "-af", f"apad=whole_dur={total_video_dur:.3f}", "-t", f"{total_video_dur:.3f}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(padded_audio)],
                timeout=60,
            )
            if padded_audio.exists():
                audio_track = padded_audio
        else:
            # Extract original audio from first clip if present, else clean silent stereo track
            first_asset = db.get(MediaAsset, video_clips[0].asset_id)
            has_src_audio = bool(first_asset and first_asset.audio_codec)
            if has_src_audio and first_asset:
                run_safe_command(
                    "ffmpeg",
                    ["-y", "-stream_loop", "-1", "-i", first_asset.file_path, "-t", f"{total_video_dur:.3f}", "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(audio_track)],
                    timeout=60,
                )
            if not audio_track.exists():
                run_safe_command(
                    "ffmpeg",
                    ["-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{total_video_dur:.3f}", "-c:a", "pcm_s16le", str(audio_track)],
                    timeout=30,
                )

        # Step 3: Generate publishing artifacts (SRT/VTT/Chapters/Description/Script/Thumbnail) & Provenance
        brand_kit = db.get(BrandKit, project.brand_kit_id) if project.brand_kit_id else None
        script = (
            db.query(Script)
            .filter(Script.project_id == project.id)
            .order_by(Script.updated_at.desc())
            .first()
        )
        pub_pkg = generate_publishing_package(
            db,
            project=project,
            timeline=timeline,
            script=script,
            narration_segments=narration_models,
            output_dir=output_dir,
            brand_kit=brand_kit,
            thumbnail_source=first_thumb,
        )
        prov_artifacts = write_provenance_artifacts(
            db,
            project=project,
            asset_ids=referenced_asset_ids,
            output_dir=output_dir,
            extra_metadata={"preset": preset_key, "encoder": encoder_name},
        )

        # Step 4: Composite graphics overlays, brand watermark, lower-third titles, optional burned subtitles, and final audio mux
        final_video_path = output_dir / f"{safe_dir_name}.{container}"
        font_file = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        font_opt = f":fontfile={font_file}" if Path(font_file).exists() else ""

        inputs = ["-i", str(video_base), "-i", str(audio_track)]
        filter_chains: list[str] = []
        current_v = "[0:v]"
        next_in_idx = 2

        # Overlay up to 3 graphics clips on the timeline at their exact scheduled windows
        for gclip in graphic_clips[:3]:
            g = db.get(Graphic, gclip.graphic_id)
            if g and g.image_path and Path(g.image_path).exists():
                inputs += ["-i", g.image_path]
                g_scaled = f"[g{next_in_idx}]"
                g_out = f"[vg{next_in_idx}]"
                gw = int(width * 0.52)
                st = max(0.0, float(gclip.start_seconds))
                en = min(total_video_dur, st + max(0.5, float(gclip.duration_seconds)))
                filter_chains.append(f"[{next_in_idx}:v]scale={gw}:-1{g_scaled}")
                filter_chains.append(
                    f"{current_v}{g_scaled}overlay=(W-w)/2:(H-h)/2:enable='between(t,{st:.2f},{en:.2f})'{g_out}"
                )
                current_v = g_out
                next_in_idx += 1

        # Drawtext overlays: Channel watermark + chapter lower thirds
        draw_filters: list[str] = []
        if brand_kit and brand_kit.watermark_text:
            wm = _escape_drawtext(brand_kit.watermark_text)
            draw_filters.append(
                f"drawtext=text='{wm}'{font_opt}:fontsize=22:fontcolor=white@0.70:box=1:boxcolor=#0B1018@0.55:boxborderw=8:x=w-tw-28:y=24"
            )
        for tclip in title_clips[:5]:
            txt = _escape_drawtext(tclip.text_content or tclip.label)
            if txt:
                st = max(0.0, float(tclip.start_seconds))
                en = min(total_video_dur, st + max(0.5, float(tclip.duration_seconds)))
                draw_filters.append(
                    f"drawtext=text='{txt}'{font_opt}:fontsize=30:fontcolor=#E5E7EB:box=1:boxcolor=#111827@0.82:boxborderw=14:x=48:y=h-120:enable='between(t,{st:.2f},{en:.2f})'"
                )
        if do_burn:
            srt_esc = pub_pkg["artifacts"]["subtitles_srt"].replace("\\", "/").replace(":", "\\:")
            draw_filters.append(f"subtitles='{srt_esc}'")

        if draw_filters:
            filter_chains.append(f"{current_v}{','.join(draw_filters)}[vfinal]")
            current_v = "[vfinal]"

        cmd_args = ["-y", *inputs]
        if filter_chains:
            cmd_args += ["-filter_complex", ";".join(filter_chains), "-map", current_v, "-map", "1:a"]
        else:
            cmd_args += ["-map", "0:v", "-map", "1:a"]

        acodec = preset.audio_codec if preset else "aac"
        cmd_args += [
            *build_encoder_args(encoder_name, crf, fast=False),
            "-pix_fmt", "yuv420p",
            "-c:a", acodec,
            "-b:a", audio_bitrate,
            "-shortest",
        ]
        if container == "mp4":
            cmd_args += ["-movflags", "+faststart"]
        cmd_args.append(str(final_video_path))

        r_final = run_safe_command("ffmpeg", cmd_args, timeout=300)
        if r_final.returncode != 0 or not final_video_path.exists():
            raise RuntimeError(f"Final documentary composite failed: {r_final.stderr[-600:]}")

        elapsed = round(time.perf_counter() - t0, 3)
        final_probe = probe_media_file(final_video_path)
        render_logs.append(f"Final video rendered: {final_video_path.name} ({final_probe['width']}x{final_probe['height']}, {final_probe['duration_seconds']}s, {final_probe['file_size_bytes']} bytes) in {elapsed}s")

        render_log_path = output_dir / "Render_Log.txt"
        atomic_write_text(render_log_path, "\n".join(render_logs) + "\n")

        all_artifacts = {
            "video": str(final_video_path),
            **pub_pkg["artifacts"],
            **prov_artifacts,
            "render_log": str(render_log_path),
        }

        export.output_dir = str(output_dir)
        export.video_path = str(final_video_path)
        export.status = "COMPLETED"
        export.duration_seconds = final_probe["duration_seconds"]
        export.file_size_bytes = final_probe["file_size_bytes"]
        export.render_seconds = elapsed
        export.encoder_used = f"{encoder_name} ({encoder_mode})"
        export.artifacts_json = all_artifacts
        export.ffprobe_json = {
            "width": final_probe["width"],
            "height": final_probe["height"],
            "fps": final_probe["fps"],
            "duration_seconds": final_probe["duration_seconds"],
            "video_codec": final_probe["video_codec"],
            "audio_codec": final_probe["audio_codec"],
            "sample_rate": final_probe["sample_rate"],
            "file_size_bytes": final_probe["file_size_bytes"],
        }
        export.completed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(export)

        # Step 5: Run Automated QC and save Quality_Control_Report.json inside export directory
        qc_report = run_quality_control(db, project=project, export=export, timeline=timeline)
        all_artifacts["quality_control_report"] = str(output_dir / "Quality_Control_Report.json")
        export.artifacts_json = all_artifacts
        db.commit()
        db.refresh(export)
        return export
    except Exception as exc:
        export.status = "FAILED"
        export.blocked_reason = str(exc)
        db.commit()
        raise
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
