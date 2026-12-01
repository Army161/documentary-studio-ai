"""Pytest fixtures generating authorized synthetic test media strictly inside tests/fixtures/."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


def _ensure_synthetic_fixtures() -> dict[str, Path]:
    """Generate small deterministic synthetic test video & spoken WAV exclusively for automated tests."""
    video_a = FIXTURES_DIR / "synthetic_archival_clip_a.mp4"
    video_b = FIXTURES_DIR / "synthetic_archival_clip_b.mp4"
    spoken_wav = FIXTURES_DIR / "synthetic_spoken_narration.wav"
    restricted_vid = FIXTURES_DIR / "synthetic_restricted_clip.mp4"

    if not video_a.exists():
        # Two visually distinct 2-second scenes (4s total) + sine audio for PySceneDetect & FFprobe tests
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=#1E3A5F:s=640x360:d=2:r=30",
            "-f", "lavfi", "-i", "testsrc2=s=640x360:d=2:r=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=4:sample_rate=48000",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map", "[v]", "-map", "2:a",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            str(video_a),
        ]
        subprocess.run(cmd, check=True, capture_output=True)

    if not video_b.exists():
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "smptebars=s=640x360:d=3:r=30",
            "-f", "lavfi", "-i", "sine=frequency=520:duration=3:sample_rate=48000",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            str(video_b),
        ]
        subprocess.run(cmd, check=True, capture_output=True)

    if not restricted_vid.exists():
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=#7F1D1D:s=640x360:d=2:r=30",
            "-f", "lavfi", "-i", "sine=frequency=330:duration=2:sample_rate=48000",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            str(restricted_vid),
        ]
        subprocess.run(cmd, check=True, capture_output=True)

    if not spoken_wav.exists():
        subprocess.run(
            [
                "espeak-ng", "-v", "en-us", "-s", "140",
                "-w", str(spoken_wav),
                "Hello, this is a documentary studio test about American banking history and deposit insurance.",
            ],
            check=True,
            capture_output=True,
        )

    return {
        "video_a": video_a,
        "video_b": video_b,
        "restricted_vid": restricted_vid,
        "spoken_wav": spoken_wav,
    }


@pytest.fixture(scope="session")
def test_fixtures() -> dict[str, Path]:
    return _ensure_synthetic_fixtures()


@pytest.fixture()
def isolated_env(tmp_path: Path) -> Generator[dict[str, Path], None, None]:
    from backend.core.config import AppConfig, set_config
    from backend.database.seed import seed_system_catalogs
    from backend.database.session import create_all_tables, get_session_factory, init_engine
    from backend.workers.handlers import register_all_handlers

    storage_root = tmp_path / "storage"
    db_path = tmp_path / "test_dsai.db"
    # Symlink shared pre-downloaded Whisper model cache so tests don't re-download 75MB each run
    shared_models = REPO_ROOT / "data" / "storage" / "models"
    cfg = AppConfig(storage_root=storage_root, db_path=db_path)
    set_config(cfg)
    if shared_models.exists():
        target_whisper = storage_root / "models" / "faster-whisper-tiny.en"
        src_whisper = shared_models / "faster-whisper-tiny.en"
        if src_whisper.exists() and not target_whisper.exists():
            os.symlink(src_whisper, target_whisper)

    init_engine(db_path)
    create_all_tables()
    register_all_handlers()
    with get_session_factory()() as db:
        seed_system_catalogs(db)
    yield {"storage_root": storage_root, "db_path": db_path}


@pytest.fixture()
def api_client(isolated_env: dict[str, Path]) -> Generator[tuple[TestClient, dict[str, str]], None, None]:
    from backend.main import create_app
    app = create_app()
    with TestClient(app) as client:
        sess = client.get("/api/v1/system/session").json()
        headers = {"Authorization": f"Bearer {sess['session_token']}"}
        yield client, headers
