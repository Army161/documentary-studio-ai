"""Integration tests for Guided YouTube Documentary Generator, YouTube Kit Studio, and CLI-Anything/Craft-Anything safe bridge."""
from __future__ import annotations

from pathlib import Path

from engines.downloads.importer import probe_media_file


def test_guided_youtube_generator_blocks_missing_and_restricted_footage(api_client, test_fixtures) -> None:
    """Guided YouTube generator must enforce real M03 rights clearance and refuse empty or restricted projects."""
    client, headers = api_client

    empty_proj = client.post("/api/v1/projects", json={"name": "Empty YT Project"}, headers=headers).json()
    r_empty = client.post(
        f"/api/v1/projects/{empty_proj['id']}/generate-youtube-documentary",
        json={"domain": "personal_finance", "target_duration_minutes": 8, "preset_key": "youtube_720p_fast"},
        headers=headers,
    )
    assert r_empty.status_code == 400
    assert r_empty.json()["detail"]["code"] == "NO_VIDEO_ASSETS"

    restricted_proj = client.post("/api/v1/projects", json={"name": "Restricted YT Project"}, headers=headers).json()
    client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["restricted_vid"]),
            "project_id": restricted_proj["id"],
            "title": "Restricted Clip",
            "classification": "RESTRICTED",
        },
        headers=headers,
    )
    r_blocked = client.post(
        f"/api/v1/projects/{restricted_proj['id']}/generate-youtube-documentary",
        json={"domain": "personal_finance", "target_duration_minutes": 8, "preset_key": "youtube_720p_fast"},
        headers=headers,
    )
    assert r_blocked.status_code == 403
    assert r_blocked.json()["detail"]["code"] == "RIGHTS_EXPORT_BLOCKED"


def test_guided_youtube_generator_end_to_end_and_youtube_kit(api_client, test_fixtures) -> None:
    """Guided YouTube generator renders a real FFprobe-valid MP4 and serves a complete copy-ready YouTube kit."""
    client, headers = api_client

    proj = client.post(
        "/api/v1/projects",
        json={
            "name": "Retirement Inflation Archive",
            "topic": "Historical US Treasury Savings Bonds",
            "target_duration_minutes": 10,
        },
        headers=headers,
    ).json()

    imp = client.post(
        "/api/v1/media/import-path",
        json={
            "source_path": str(test_fixtures["video_a"]),
            "project_id": proj["id"],
            "title": "US Treasury Archival Footage",
            "source_organization": "US National Archives",
            "classification": "VERIFIED_PUBLIC_DOMAIN",
            "license_identifier": "PD-USGov",
        },
        headers=headers,
    )
    assert imp.status_code == 201, imp.text

    gen = client.post(
        f"/api/v1/projects/{proj['id']}/generate-youtube-documentary",
        json={
            "domain": "personal_finance",
            "target_duration_minutes": 8,
            "preset_key": "youtube_720p_fast",
            "burn_subtitles": False,
            "title": "Treasury Savings Bonds Explained",
        },
        headers=headers,
    )
    assert gen.status_code == 201, gen.text
    body = gen.json()
    exp = body["export"]
    assert exp["status"] == "COMPLETED"
    assert exp["video_path"] and Path(exp["video_path"]).exists()

    meta = probe_media_file(Path(exp["video_path"]))
    assert meta["duration_seconds"] > 0
    assert meta["width"] == 1280 and meta["height"] == 720

    kit_resp = client.get(f"/api/v1/exports/{exp['id']}/youtube-kit", headers=headers)
    assert kit_resp.status_code == 200, kit_resp.text
    kit = kit_resp.json()
    assert kit["export_id"] == exp["id"]
    assert kit["thumbnail_path"] and Path(kit["thumbnail_path"]).exists()
    assert len(kit["description"]) > 20
    assert "00:00" in kit["chapters"]
    assert len(kit["title_suggestions"]) >= 3
    assert len(kit["keyword_suggestions"]) >= 3
    assert "NOT measured YouTube search volume" in kit["editorial_disclaimer"]
    assert "Automatic YouTube upload is disabled" in kit["editorial_disclaimer"]


def test_cli_bridge_detection_probe_and_allowlist_security(api_client) -> None:
    """CLI-Anything + Craft-Anything Clean-Room bridge detects local harness and blocks non-allowlisted tools."""
    client, headers = api_client

    resp = client.get("/api/v1/integrations/cli-bridge", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    harnesses = {h["id"]: h for h in data["cli_anything_harnesses"]}
    assert "cli-anything-documentary-studio" in harnesses
    assert harnesses["cli-anything-documentary-studio"]["status"] == "CONNECTED"
    assert "cli-anything-ollama" in harnesses
    assert "cli-anything-shotcut" in harnesses

    craft = data["craft_anything"]
    assert craft["license"] == "Apache-2.0"
    assert "--clean-room" in craft["security_policy"]
    assert "Frida" in craft["security_policy"]

    probe_ok = client.post(
        "/api/v1/integrations/cli-bridge/cli-anything-documentary-studio/probe",
        headers=headers,
    )
    assert probe_ok.status_code == 200, probe_ok.text
    assert probe_ok.json()["status"] == "OK"
    assert "documentary" in probe_ok.json()["output"].lower()

    for forbidden in ("bash", "rm", "sh"):
        blocked = client.post(f"/api/v1/integrations/cli-bridge/{forbidden}/probe", headers=headers)
        assert blocked.status_code == 403
        assert blocked.json()["detail"]["code"] == "TOOL_NOT_ALLOWLISTED"
