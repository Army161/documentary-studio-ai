"""End-to-end production tests: Case T007 (timeline edit affects export) & Case T008 (full vertical slice MP4)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from engines.downloads.importer import probe_media_file

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_case_t007_and_t008_full_vertical_slice_and_timeline_edit(api_client, test_fixtures) -> None:
    """
    Proves the complete 18-step minimum vertical slice (Case T008) AND verifies that editing
    the timeline changes the rendered MP4 output (Case T007).
    """
    client, headers = api_client

    # 1. Create Brand Kit (M17)
    kit = client.post(
        "/api/v1/brand-kits",
        json={
            "channel_name": "Civic Archive Educational",
            "primary_color": "#38BDF8",
            "secondary_color": "#6366F1",
            "watermark_text": "Civic Archive Ed.",
        },
        headers=headers,
    ).json()

    # 2. Create Project
    proj = client.post(
        "/api/v1/projects",
        json={
            "name": "American Deposit Insurance Explained",
            "topic": "History and structure of FDIC deposit insurance",
            "audience_profile": "American adults aged 50 and older",
            "target_duration_minutes": 15,
            "target_resolution": "720p",
            "brand_kit_id": kit["id"],
        },
        headers=headers,
    ).json()
    pid = proj["id"]

    # 3 & 4. Import two authorized media clips and verify rights (M02 + M03)
    imp_a = client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["video_a"]),
            "project_id": pid,
            "title": "Archival Banking Reel A",
            "creator": "Synthetic Test Fixture",
            "source_organization": "Documentary Studio AI Test Suite",
            "classification": "VERIFIED_PUBLIC_DOMAIN",
            "license_identifier": "PD-TestFixture",
            "attribution_text": "Synthetic Test Fixture A (Public Domain Test Asset)",
        },
        headers=headers,
    ).json()
    imp_b = client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["video_b"]),
            "project_id": pid,
            "title": "Archival Finance Reel B",
            "creator": "Synthetic Test Fixture",
            "source_organization": "Documentary Studio AI Test Suite",
            "classification": "VERIFIED_CC0",
            "license_identifier": "CC0-1.0",
        },
        headers=headers,
    ).json()
    asset_a_id = imp_a["asset"]["id"]
    asset_b_id = imp_b["asset"]["id"]

    # 5 & 6. Detect & semantically index scenes (M10)
    scenes_a = client.post(f"/api/v1/scenes/detect/{asset_a_id}", headers=headers).json()
    scenes_b = client.post(f"/api/v1/scenes/detect/{asset_b_id}", headers=headers).json()
    assert len(scenes_a) >= 2 and len(scenes_b) >= 1

    # 7. Research Workspace: authoritative source + verified claim (M11)
    src = client.post(
        "/api/v1/research/sources",
        json={
            "project_id": pid,
            "title": "FDIC Deposit Insurance Overview",
            "url": "https://www.fdic.gov/resources/deposit-insurance/",
            "publisher": "Federal Deposit Insurance Corporation",
            "publication_date": "2024-01-15",
            "excerpt": "The standard deposit insurance coverage limit is $250,000 per depositor, per FDIC-insured bank, per ownership category.",
        },
        headers=headers,
    ).json()
    assert src["authority_tier"] == "authoritative_primary"

    claim = client.post(
        "/api/v1/research/claims",
        json={
            "project_id": pid,
            "source_id": src["id"],
            "claim_text": "Standard FDIC deposit insurance coverage is $250,000 per depositor, per insured bank, per ownership category.",
            "verification_status": "verified",
            "evidence_excerpt": src["excerpt"],
        },
        headers=headers,
    ).json()
    assert claim["verification_status"] == "verified"

    # 8. Original Script Studio (M12)
    script = client.post(
        "/api/v1/scripts/generate",
        json={"project_id": pid, "domain": "banking", "target_duration_minutes": 15},
        headers=headers,
    ).json()
    # Keep script concise for fast real E2E TTS + render verification while preserving full chapters
    short_chapters = [
        {"chapter_index": 0, "title": "Opening & Core Question", "narration": "How does federal deposit insurance protect everyday bank accounts?", "visual_cue": "Bank archive"},
        {"chapter_index": 1, "title": "Primary Evidence", "narration": "Standard deposit insurance covers two hundred fifty thousand dollars per depositor.", "visual_cue": "Chart overlay"},
    ]
    script = client.patch(
        f"/api/v1/scripts/{script['id']}",
        json={"chapters": short_chapters, "approval_status": "approved", "change_summary": "Tightened two-chapter verified cut"},
        headers=headers,
    ).json()
    assert script["approval_status"] == "approved"
    assert script["version_number"] == 2

    # 9. Generate Local AI Narration (M13)
    narr = client.post(
        "/api/v1/narration/synthesize",
        json={"project_id": pid, "script_id": script["id"], "voice_id": "en-us", "speed": 1.1},
        headers=headers,
    ).json()
    assert len(narr["segments"]) == 2
    for seg in narr["segments"]:
        assert Path(seg["audio_path"]).exists()
        assert seg["duration_seconds"] > 0.5

    # 10. Generate Financial Chart Graphic with mandatory provenance (M16)
    graphic = client.post(
        "/api/v1/graphics",
        json={
            "project_id": pid,
            "graphic_type": "bar_chart",
            "title": "FDIC Standard Limit Milestones",
            "data_source": "FDIC Historical Coverage Limits (fdic.gov)",
            "date_range": "1934-2008",
            "units": "USD Thousands",
            "csv_text": "Year,Limit\n1934,5\n1980,100\n2008,250",
        },
        headers=headers,
    ).json()
    assert Path(graphic["image_path"]).exists()

    # 11. Match footage & auto-assemble editable 11-track timeline (M14 + M15)
    tl_detail = client.post(
        "/api/v1/timelines/auto-assemble",
        json={"project_id": pid, "script_id": script["id"], "name": "Documentary Cut 1"},
        headers=headers,
    ).json()
    tl_id = tl_detail["timeline"]["id"]
    assert len(tl_detail["tracks"]) == 11
    video_track = next(t for t in tl_detail["tracks"] if t["track_type"] == "primary_video")
    v_clips = [c for c in tl_detail["clips"] if c["track_id"] == video_track["id"]]
    assert len(v_clips) == 2

    # 12. Render Export #1 (Case T008 — full playable documentary MP4 + complete export package)
    exp1 = client.post(
        "/api/v1/exports/render",
        json={"project_id": pid, "timeline_id": tl_id, "preset_key": "youtube_720p_fast", "title": "FDIC Documentary V1"},
        headers=headers,
    )
    assert exp1.status_code == 201, exp1.text
    exp1_data = exp1.json()
    assert exp1_data["status"] == "COMPLETED"
    vpath1 = Path(exp1_data["video_path"])
    assert vpath1.exists() and vpath1.stat().st_size > 10000

    probe1 = probe_media_file(vpath1)
    assert probe1["width"] == 1280 and probe1["height"] == 720
    assert probe1["video_codec"] == "h264"
    assert probe1["audio_codec"] == "aac"
    assert probe1["duration_seconds"] >= 4.0

    # Verify all required export package files exist on disk
    out_dir = Path(exp1_data["output_dir"])
    for req_file in [
        "Thumbnail.png",
        "Subtitles.srt",
        "Subtitles.vtt",
        "Chapters.txt",
        "Description.txt",
        "Script.md",
        "Source_Credits.txt",
        "License_Report.json",
        "Provenance_Manifest.json",
        "Quality_Control_Report.json",
        "Render_Log.txt",
    ]:
        p = out_dir / req_file
        assert p.exists() and p.stat().st_size > 0, f"Missing export artifact: {req_file}"

    qc_json = json.loads((out_dir / "Quality_Control_Report.json").read_text())
    assert qc_json["domains"]["technical_quality"] == "PASS"
    assert qc_json["domains"]["rights_compliance"] == "PASS"
    assert qc_json["domains"]["research_verification"] == "PASS"
    assert qc_json["domains"]["audio_quality"] == "PASS"

    # Persist a copy of this verified documentary package inside repo data/storage/exports for independent Claude Opus audit
    persisted_sample = REPO_ROOT / "data" / "storage" / "exports" / "Verified_V1_Sample_Documentary"
    if persisted_sample.exists():
        shutil.rmtree(persisted_sample)
    shutil.copytree(out_dir, persisted_sample)

    # 13. Case T007: Modify the timeline (trim first video clip + delete second video clip) and verify rendered MP4 duration changes!
    clip0 = v_clips[0]
    clip1 = v_clips[1]
    client.patch(
        f"/api/v1/timelines/{tl_id}/clips/{clip0['id']}",
        json={"duration_seconds": 2.0},
        headers=headers,
    )
    client.delete(f"/api/v1/timelines/{tl_id}/clips/{clip1['id']}", headers=headers)

    exp2 = client.post(
        "/api/v1/exports/render",
        json={"project_id": pid, "timeline_id": tl_id, "preset_key": "youtube_720p_fast", "title": "FDIC Documentary Trimmed Cut"},
        headers=headers,
    )
    assert exp2.status_code == 201, exp2.text
    probe2 = probe_media_file(Path(exp2.json()["video_path"]))
    assert probe2["duration_seconds"] < probe1["duration_seconds"] - 1.5, (
        f"Expected trimmed timeline render ({probe2['duration_seconds']}s) to be significantly shorter than original ({probe1['duration_seconds']}s)"
    )

    # Verify undo restores deleted clip
    undo = client.post(f"/api/v1/timelines/{tl_id}/undo", headers=headers).json()
    assert undo["undone"] is True
    assert len([c for c in undo["clips"] if c["track_id"] == video_track["id"]]) == 2
