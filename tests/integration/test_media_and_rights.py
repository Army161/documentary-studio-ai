"""Integration tests for M01-M10 including Cases T001, T002, T003, and T004."""
from __future__ import annotations

from pathlib import Path

from engines.downloads.importer import probe_media_file


def test_case_t001_import_valid_media_metadata_and_dedup(api_client, test_fixtures) -> None:
    """Case T001: Import a valid media file -> actual FFprobe metadata, SHA-256, thumbnail, stored record."""
    client, headers = api_client
    proj = client.post("/api/v1/projects", json={"name": "T001 Import Test"}, headers=headers).json()

    resp = client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["video_a"]),
            "project_id": proj["id"],
            "title": "Archival Test Reel A",
            "source_organization": "Synthetic Test Fixture",
            "classification": "VERIFIED_PUBLIC_DOMAIN",
            "license_identifier": "PD-USGov",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    asset = body["asset"]
    assert body["is_duplicate"] is False
    assert asset["width"] == 640
    assert asset["height"] == 360
    assert asset["duration_seconds"] >= 3.5
    assert len(asset["sha256"]) == 64
    assert asset["thumbnail_path"] and Path(asset["thumbnail_path"]).exists()

    # Re-importing identical file detects duplicate via SHA-256
    dup = client.post(
        "/api/v1/media/import-path",
        json={"source_path": str(test_fixtures["video_a"]), "project_id": proj["id"]},
        headers=headers,
    ).json()
    assert dup["is_duplicate"] is True
    assert dup["asset"]["id"] == asset["id"]


def test_case_t002_block_restricted_footage_export(api_client, test_fixtures) -> None:
    """Case T002: Attempt to export restricted footage -> export blocked with clear rights reason."""
    client, headers = api_client
    proj = client.post("/api/v1/projects", json={"name": "T002 Rights Gate Test"}, headers=headers).json()

    imp = client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["restricted_vid"]),
            "project_id": proj["id"],
            "title": "Restricted News Clip",
            "classification": "RESTRICTED",
        },
        headers=headers,
    ).json()
    asset_id = imp["asset"]["id"]

    tl = client.post("/api/v1/timelines", json={"project_id": proj["id"], "name": "Restricted Cut"}, headers=headers).json()
    primary_track = next(t for t in tl["tracks"] if t["track_type"] == "primary_video")
    client.post(
        f"/api/v1/timelines/{tl['timeline']['id']}/clips",
        json={
            "track_id": primary_track["id"],
            "asset_id": asset_id,
            "label": "Restricted Clip",
            "start_seconds": 0.0,
            "duration_seconds": 2.0,
        },
        headers=headers,
    )

    render_resp = client.post(
        "/api/v1/exports/render",
        json={
            "project_id": proj["id"],
            "timeline_id": tl["timeline"]["id"],
            "preset_key": "youtube_720p_fast",
            "commercial_export": True,
        },
        headers=headers,
    )
    assert render_resp.status_code == 403
    detail = render_resp.json()["detail"]
    assert detail["code"] == "RIGHTS_EXPORT_BLOCKED"
    assert "RESTRICTED" in detail["message"]


def test_case_t003_video_restoration_and_upscaling_real_outputs(api_client, test_fixtures) -> None:
    """Case T003: Run video restoration -> real processed output file validated by FFprobe + before/after stills."""
    client, headers = api_client
    proj = client.post("/api/v1/projects", json={"name": "T003 Restoration Test"}, headers=headers).json()
    imp = client.post(
        "/api/v1/media/import-path",
        json={"source_path": str(test_fixtures["video_a"]), "project_id": proj["id"], "classification": "USER_OWNED"},
        headers=headers,
    ).json()
    asset_id = imp["asset"]["id"]

    res = client.post(
        "/api/v1/restoration/run",
        json={"asset_id": asset_id, "preset": "vintage_film"},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    data = res.json()
    out_path = Path(data["output_path"])
    assert out_path.exists() and out_path.stat().st_size > 1000
    assert Path(data["before_frame_path"]).exists()
    assert Path(data["after_frame_path"]).exists()
    probe = probe_media_file(out_path)
    assert probe["width"] == 640 and probe["height"] == 360 and probe["duration_seconds"] >= 3.5

    # Standard FFmpeg Lanczos upscaling passes; Real-ESRGAN honestly reports BLOCKED on CPU-only host
    up_ok = client.post(
        "/api/v1/upscaling/run",
        json={"asset_id": asset_id, "target_resolution": "720p", "method": "ffmpeg_lanczos"},
        headers=headers,
    )
    assert up_ok.status_code == 200, up_ok.text
    up_probe = probe_media_file(Path(up_ok.json()["output_path"]))
    assert up_probe["width"] == 1280 and up_probe["height"] == 720

    up_blocked = client.post(
        "/api/v1/upscaling/run",
        json={"asset_id": asset_id, "target_resolution": "1080p", "method": "realesrgan_ai"},
        headers=headers,
    )
    assert up_blocked.status_code == 409
    assert up_blocked.json()["detail"]["code"] == "CAPABILITY_BLOCKED"


def test_case_t004_transcribe_spoken_audio_faster_whisper(api_client, test_fixtures) -> None:
    """Case T004: Transcribe known spoken audio using real Faster Whisper -> timestamped segments + 5 export formats."""
    client, headers = api_client
    proj = client.post("/api/v1/projects", json={"name": "T004 Transcription Test"}, headers=headers).json()
    imp = client.post(
        "/api/v1/media/import-path",
        json={"source_path": str(test_fixtures["spoken_wav"]), "project_id": proj["id"], "classification": "USER_OWNED"},
        headers=headers,
    ).json()
    asset_id = imp["asset"]["id"]

    tr_resp = client.post(
        "/api/v1/transcription/run",
        json={"asset_id": asset_id, "model_name": "tiny.en", "language": "en"},
        headers=headers,
    )
    assert tr_resp.status_code == 200, tr_resp.text
    body = tr_resp.json()
    full_text = body["transcript"]["full_text"].lower()
    assert len(body["segments"]) >= 1
    assert any(word in full_text for word in ("documentary", "banking", "history", "hello", "insurance"))
    paths = body["transcript"]["output_paths_json"]
    for fmt in ("txt", "json", "srt", "vtt", "ass"):
        assert fmt in paths and Path(paths[fmt]).exists()


def test_audio_restoration_overlays_and_scene_semantic_search(api_client, test_fixtures) -> None:
    """Verify M04 Overlays, M07 Audio Restoration, M08 Stem Separation, and M10 Scene + Semantic Search."""
    client, headers = api_client
    proj = client.post("/api/v1/projects", json={"name": "Media Intelligence Test"}, headers=headers).json()
    imp = client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["video_a"]),
            "project_id": proj["id"],
            "title": "Historical American Bank Building Archive",
            "classification": "VERIFIED_PUBLIC_DOMAIN",
            "tags": ["banking", "architecture", "finance"],
        },
        headers=headers,
    ).json()
    asset_id = imp["asset"]["id"]

    # M04 Visual Overlays
    ov = client.post(f"/api/v1/overlays/analyze/{asset_id}", headers=headers)
    assert ov.status_code == 200
    assert "clean_source_discovery" in ov.json()

    # M07 Audio Restoration
    aud = client.post("/api/v1/audio/restore", json={"asset_id": asset_id, "target_lufs": -14.0}, headers=headers)
    assert aud.status_code == 200
    assert Path(aud.json()["output_path"]).exists()
    assert len(aud.json()["waveform_peaks"]) > 0

    # M08 Stem separation DSP works; Demucs honestly BLOCKED
    stems_dsp = client.post("/api/v1/audio/separate", json={"asset_id": asset_id, "engine": "ffmpeg_bandpass_midside"}, headers=headers)
    assert stems_dsp.status_code == 200
    for sp in stems_dsp.json()["stems"].values():
        assert Path(sp).exists()
    stems_demucs = client.post("/api/v1/audio/separate", json={"asset_id": asset_id, "engine": "demucs"}, headers=headers)
    assert stems_demucs.status_code == 409

    # M10 Scene Detection + Natural Language Semantic Search
    sc = client.post(f"/api/v1/scenes/detect/{asset_id}", headers=headers)
    assert sc.status_code == 200
    assert len(sc.json()) >= 2  # synthetic clip A has 2 distinct visual scenes!

    search = client.post(
        "/api/v1/scenes/search",
        json={"query": "Historical American bank buildings", "project_id": proj["id"], "only_commercial_eligible": True},
        headers=headers,
    )
    assert search.status_code == 200
    results = search.json()["results"]
    assert len(results) >= 1
    assert results[0]["asset_id"] == asset_id
    assert results[0]["commercial_eligible"] is True
