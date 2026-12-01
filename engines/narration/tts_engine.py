"""M13 Local AI Narration: Deterministic local TTS (eSpeak NG / Kokoro adapter), caching, normalization, and imported narration."""
from __future__ import annotations

import hashlib
import re
import shutil
import time
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import get_config
from backend.database.models import AIModel, NarrationSegment, Script
from backend.security.paths import validate_safe_path
from backend.security.subprocess_safe import run_safe_command
from engines.downloads.importer import compute_sha256, probe_media_file

AVAILABLE_LOCAL_VOICES = [
    {"voice_id": "en-us", "name": "Documentary Clear (US English)", "engine": "espeak-ng", "speed_base_wpm": 152},
    {"voice_id": "en-us+m3", "name": "Documentary Warm Baritone (US)", "engine": "espeak-ng", "speed_base_wpm": 146},
    {"voice_id": "en-us+f3", "name": "Documentary Clear Alto (US)", "engine": "espeak-ng", "speed_base_wpm": 150},
    {"voice_id": "en-gb", "name": "Documentary Narrator (UK English)", "engine": "espeak-ng", "speed_base_wpm": 148},
]


def apply_pronunciation_dictionary(text: str, dictionary: dict[str, str] | None) -> str:
    if not dictionary:
        return text
    result = text
    for term, phonetic in dictionary.items():
        if term:
            result = re.sub(rf"\b{re.escape(term)}\b", phonetic, result, flags=re.IGNORECASE)
    return result


def synthesize_narration_segment(
    db: Session,
    *,
    project_id: str,
    text: str,
    script_id: str | None = None,
    chapter_index: int = 0,
    segment_index: int = 0,
    voice_id: str = "en-us",
    speed: float = 1.0,
    pause_after_ms: int = 350,
    pronunciation_dict: dict[str, str] | None = None,
    normalize_lufs: float = -14.0,
) -> NarrationSegment:
    """Synthesize a real narration WAV segment locally, cache by hash, normalize loudness, and measure duration."""
    tts_model = db.query(AIModel).filter(AIModel.model_key == "espeak-ng-local").first()
    if tts_model and not tts_model.enabled:
        raise RuntimeError(
            "BLOCKED: Local TTS model 'espeak-ng-local' is disabled in Model Manager. "
            "Enable a local TTS model or import user-recorded narration."
        )
    if not shutil.which("espeak-ng"):
        raise RuntimeError("BLOCKED: No local TTS runtime installed (espeak-ng unavailable). Use imported narration.")

    clean_text = apply_pronunciation_dictionary(text.strip(), pronunciation_dict)
    # Strip citation brackets [1] from spoken output
    spoken_text = re.sub(r"\[\d+\]", "", clean_text).strip() or "Narration segment."

    cfg = get_config()
    narr_dir = cfg.subdir("narration")
    cache_key = hashlib.sha256(f"{voice_id}|{speed:.2f}|{pause_after_ms}|{spoken_text}".encode("utf-8")).hexdigest()[:16]
    final_wav = narr_dir / f"narr_{project_id[:8]}_{cache_key}.wav"

    if not final_wav.exists() or final_wav.stat().st_size == 0:
        raw_wav = cfg.subdir("temp") / f"raw_{cache_key}_{int(time.time())}.wav"
        wpm = max(90, min(260, int(150 * max(0.6, min(1.6, speed)))))
        res = run_safe_command(
            "espeak-ng",
            ["-v", voice_id, "-s", str(wpm), "-w", str(raw_wav), spoken_text],
            timeout=60,
        )
        if res.returncode != 0 or not raw_wav.exists():
            raise RuntimeError(f"Local TTS synthesis failed: {res.stderr[-300:]}")

        # Normalize to studio preset and append configured trailing pause
        pad_sec = max(0.0, pause_after_ms / 1000.0)
        af = f"highpass=f=75,loudnorm=I={normalize_lufs:.1f}:TP=-1.5:LRA=11,apad=pad_dur={pad_sec:.3f}"
        norm = run_safe_command(
            "ffmpeg",
            ["-y", "-i", str(raw_wav), "-af", af, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(final_wav)],
            timeout=60,
        )
        raw_wav.unlink(missing_ok=True)
        if norm.returncode != 0 or not final_wav.exists():
            raise RuntimeError(f"Narration normalization failed: {norm.stderr[-300:]}")

    probe = probe_media_file(final_wav)
    sha = compute_sha256(final_wav)
    seg = NarrationSegment(
        project_id=project_id,
        script_id=script_id,
        chapter_index=chapter_index,
        segment_index=segment_index,
        text=clean_text,
        source_type="local_tts",
        voice_id=voice_id,
        speed=speed,
        pause_after_ms=pause_after_ms,
        audio_path=str(final_wav),
        duration_seconds=probe["duration_seconds"],
        sha256=sha,
        status="READY",
    )
    db.add(seg)
    db.commit()
    db.refresh(seg)
    return seg


def synthesize_script_narration(
    db: Session,
    script: Script,
    *,
    voice_id: str = "en-us",
    speed: float = 1.0,
    pause_after_ms: int = 350,
    pronunciation_dict: dict[str, str] | None = None,
) -> list[NarrationSegment]:
    """Generate cached narration segments for every chapter in a documentary script."""
    db.query(NarrationSegment).filter(NarrationSegment.script_id == script.id).delete()
    db.flush()

    segments: list[NarrationSegment] = []
    chapters = script.chapters_json or [{"chapter_index": 0, "narration": script.full_narration_text}]
    for idx, ch in enumerate(chapters):
        text = (ch.get("narration") or "").strip()
        if not text:
            continue
        seg = synthesize_narration_segment(
            db,
            project_id=script.project_id,
            script_id=script.id,
            chapter_index=int(ch.get("chapter_index", idx)),
            segment_index=idx,
            text=text,
            voice_id=voice_id,
            speed=speed,
            pause_after_ms=pause_after_ms,
            pronunciation_dict=pronunciation_dict,
        )
        segments.append(seg)
    return segments


def import_user_narration(
    db: Session,
    *,
    project_id: str,
    source_audio_path: str | Path,
    text: str = "User-recorded narration",
    script_id: str | None = None,
    chapter_index: int = 0,
    segment_index: int = 0,
) -> NarrationSegment:
    """Import an authorized user-recorded voiceover file as a NarrationSegment."""
    safe_src = validate_safe_path(source_audio_path, must_exist=True, allow_directory=False)
    cfg = get_config()
    dest = cfg.subdir("narration") / f"user_{project_id[:8]}_{int(time.time())}_{safe_src.name}"
    shutil.copy2(safe_src, dest)
    probe = probe_media_file(dest)
    seg = NarrationSegment(
        project_id=project_id,
        script_id=script_id,
        chapter_index=chapter_index,
        segment_index=segment_index,
        text=text,
        source_type="user_recorded",
        voice_id="user_voice",
        speed=1.0,
        pause_after_ms=0,
        audio_path=str(dest),
        duration_seconds=probe["duration_seconds"],
        sha256=compute_sha256(dest),
        status="READY",
    )
    db.add(seg)
    db.commit()
    db.refresh(seg)
    return seg
