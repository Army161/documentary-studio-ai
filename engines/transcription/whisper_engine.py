"""M09 Transcription: Real Faster Whisper CPU/GPU transcription with TXT/JSON/SRT/VTT/ASS exports."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import atomic_write_json, atomic_write_text, get_config
from backend.database.models import AIModel, MediaAsset, Transcript, TranscriptSegment
from backend.security.subprocess_safe import run_safe_command

_MODEL_CACHE: dict[str, Any] = {}


def _format_srt_ts(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms_part = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_part:03d}"


def _format_vtt_ts(seconds: float) -> str:
    return _format_srt_ts(seconds).replace(",", ".")


def _format_ass_ts(seconds: float) -> str:
    cs = int(round(max(0.0, seconds) * 100))
    h, rem = divmod(cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs_part = divmod(rem, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs_part:02d}"


def export_transcript_formats(transcript_id: str, segments: list[dict[str, Any]]) -> dict[str, str]:
    cfg = get_config()
    out_dir = cfg.subdir("transcripts") / transcript_id
    out_dir.mkdir(parents=True, exist_ok=True)

    txt_lines = [s["text"].strip() for s in segments if s["text"].strip()]
    srt_lines: list[str] = []
    vtt_lines = ["WEBVTT", ""]
    ass_lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,DejaVu Sans,42,&H00E5E7EB,&H0038BDF8,&H000B1018,&H800B1018,0,0,0,0,100,100,0,0,1,2,1,2,40,40,48,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for idx, seg in enumerate(segments, start=1):
        st = float(seg["start_seconds"])
        en = max(st + 0.1, float(seg["end_seconds"]))
        txt = seg["text"].strip()
        srt_lines.append(f"{idx}\n{_format_srt_ts(st)} --> {_format_srt_ts(en)}\n{txt}\n")
        vtt_lines.append(f"{_format_vtt_ts(st)} --> {_format_vtt_ts(en)}\n{txt}\n")
        ass_txt = txt.replace("\n", "\\N")
        ass_lines.append(f"Dialogue: 0,{_format_ass_ts(st)},{_format_ass_ts(en)},Default,,0,0,0,,{ass_txt}")

    paths = {
        "txt": str(atomic_write_text(out_dir / "transcript.txt", "\n".join(txt_lines))),
        "json": str(atomic_write_json(out_dir / "transcript.json", {"transcript_id": transcript_id, "segments": segments})),
        "srt": str(atomic_write_text(out_dir / "transcript.srt", "\n".join(srt_lines))),
        "vtt": str(atomic_write_text(out_dir / "transcript.vtt", "\n".join(vtt_lines))),
        "ass": str(atomic_write_text(out_dir / "transcript.ass", "\n".join(ass_lines))),
    }
    return paths


def _get_whisper_model(model_name: str = "tiny.en") -> Any:
    if model_name in _MODEL_CACHE:
        return _MODEL_CACHE[model_name]
    from faster_whisper import WhisperModel
    cfg = get_config()
    model_dir = cfg.subdir("models") / f"faster-whisper-{model_name}"
    model_dir.mkdir(parents=True, exist_ok=True)
    model = WhisperModel(model_name, device="cpu", compute_type="int8", download_root=str(model_dir))
    _MODEL_CACHE[model_name] = model
    return model


def transcribe_asset(
    db: Session,
    asset: MediaAsset,
    *,
    model_name: str = "tiny.en",
    language: str | None = "en",
) -> Transcript:
    """Transcribe an audio or video asset using real Faster Whisper and persist all 5 subtitle/text formats."""
    model_row = db.query(AIModel).filter(AIModel.model_key == f"faster-whisper-{model_name}").first()
    if model_row and not model_row.enabled:
        raise RuntimeError(f"BLOCKED: Transcription model 'faster-whisper-{model_name}' is disabled in Model Manager.")

    src = Path(asset.file_path)
    if not src.exists():
        raise FileNotFoundError(f"Media file missing: {src}")

    cfg = get_config()
    wav_path = cfg.subdir("temp") / f"transcribe_{asset.id}_{int(time.time())}.wav"
    res = run_safe_command(
        "ffmpeg",
        ["-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)],
        timeout=120,
    )
    if res.returncode != 0 or not wav_path.exists():
        raise RuntimeError(f"Failed to extract 16kHz WAV for transcription: {res.stderr[-300:]}")

    t0 = time.perf_counter()
    try:
        import numpy as np
        import soundfile as sf

        audio_array, _sr = sf.read(str(wav_path), dtype="float32")
        if audio_array.ndim > 1:
            audio_array = np.mean(audio_array, axis=1, dtype=np.float32)
        model = _get_whisper_model(model_name)
        seg_iter, info = model.transcribe(audio_array, language=language, word_timestamps=True, vad_filter=False)
        raw_segments = list(seg_iter)
    finally:
        wav_path.unlink(missing_ok=True)
    elapsed = round(time.perf_counter() - t0, 3)

    # Mark model as installed in registry if it succeeded
    if model_row and not model_row.installed:
        model_row.installed = True
        model_row.active = True
        model_row.status = "INSTALLED"
        model_row.blocked_reason = ""

    transcript = Transcript(
        asset_id=asset.id,
        project_id=asset.project_id,
        engine_name="faster-whisper",
        model_name=model_name,
        language=getattr(info, "language", language or "en"),
        language_probability=round(float(getattr(info, "language_probability", 1.0)), 4),
        duration_seconds=round(float(getattr(info, "duration", asset.duration_seconds or 0.0)), 3),
        processing_seconds=elapsed,
    )
    db.add(transcript)
    db.flush()

    seg_dicts: list[dict[str, Any]] = []
    full_parts: list[str] = []
    for idx, seg in enumerate(raw_segments):
        words = [
            {
                "word": w.word.strip(),
                "start": round(float(w.start), 3),
                "end": round(float(w.end), 3),
                "probability": round(float(w.probability), 3),
            }
            for w in (seg.words or [])
        ]
        # Convert avg_logprob (-1..0) to approximate 0..1 confidence indicator
        avg_lp = float(getattr(seg, "avg_logprob", -0.3))
        conf = round(max(0.0, min(1.0, 1.0 + avg_lp / 2.0)), 3)
        text_clean = seg.text.strip()
        full_parts.append(text_clean)
        row = TranscriptSegment(
            transcript_id=transcript.id,
            segment_index=idx,
            start_seconds=round(float(seg.start), 3),
            end_seconds=round(float(seg.end), 3),
            text=text_clean,
            confidence=conf,
            words_json=words,
        )
        db.add(row)
        seg_dicts.append({
            "segment_index": idx,
            "start_seconds": row.start_seconds,
            "end_seconds": row.end_seconds,
            "text": text_clean,
            "confidence": conf,
            "words": words,
        })

    transcript.full_text = " ".join(full_parts).strip()
    transcript.output_paths_json = export_transcript_formats(transcript.id, seg_dicts)
    db.commit()
    db.refresh(transcript)
    return transcript
