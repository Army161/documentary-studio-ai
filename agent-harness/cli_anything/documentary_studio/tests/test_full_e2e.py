"""Real subprocess E2E tests following CLI-Anything _resolve_cli & real-output verification rules."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


def _resolve_cli(name: str) -> list[str]:
    force = os.environ.get("CLI_ANYTHING_FORCE_INSTALLED", "").strip() == "1"
    path = shutil.which(name)
    if path:
        return [path]
    if force:
        raise RuntimeError(f"{name} not found on PATH. Install with: pip install -e agent-harness/")
    return [sys.executable, "-m", "cli_anything.documentary_studio"]


class TestCLISubprocess:
    CLI_BASE = _resolve_cli("cli-anything-documentary-studio")

    def _run(self, args: list[str], *, env: dict[str, str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            self.CLI_BASE + args,
            env=env,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            check=check,
        )

    def _isolated_env(self, tmp_path: Path) -> dict[str, str]:
        return {
            **os.environ,
            "DSAI_STORAGE_ROOT": str(tmp_path / "storage"),
            "DSAI_DB_PATH": str(tmp_path / "cli_e2e.db"),
            "DSAI_CLI_SESSION": str(tmp_path / "cli_session.json"),
        }

    def test_help_and_version(self, tmp_path: Path) -> None:
        env = self._isolated_env(tmp_path)
        res = self._run(["--help"], env=env, cwd=tmp_path)
        assert "Documentary Studio AI" in res.stdout
        assert "--json" in res.stdout

    def test_system_health_and_models_json(self, tmp_path: Path) -> None:
        env = self._isolated_env(tmp_path)
        h = self._run(["--json", "system", "health"], env=env, cwd=tmp_path)
        data = json.loads(h.stdout)
        assert data["status"] == "OK"
        assert data["hardware"]["ffmpeg_available"] is True

        m = self._run(["--json", "models"], env=env, cwd=tmp_path)
        mdata = json.loads(m.stdout)
        assert mdata["count"] >= 5
        keys = {x["model_key"] for x in mdata["models"]}
        assert "faster-whisper-tiny.en" in keys
        assert "realesrgan-x4plus" in keys

    def test_full_agent_native_documentary_render_e2e(self, tmp_path: Path) -> None:
        """Complete documentary creation -> real FFprobe-validated MP4 strictly through installed CLI subprocesses."""
        env = self._isolated_env(tmp_path)

        # Generate a clean synthetic 3s clip inside storage root (respecting storage boundary guard)
        storage_root = tmp_path / "storage"
        storage_root.mkdir(parents=True, exist_ok=True)
        clip = storage_root / "cli_test_source.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", "testsrc2=s=640x360:d=3:r=30",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3:sample_rate=48000",
                "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k",
                str(clip),
            ],
            check=True,
            capture_output=True,
        )

        # 1. Create project
        p_out = json.loads(self._run(["--json", "project", "create", "--name", "CLI Native Documentary", "--topic", "Banking History"], env=env, cwd=tmp_path).stdout)
        pid = p_out["id"]

        # 2. Import media with public domain rights
        m_out = json.loads(self._run(["--json", "media", "import", str(clip), "--classification", "VERIFIED_PUBLIC_DOMAIN", "--title", "CLI Test Reel"], env=env, cwd=tmp_path).stdout)
        asset_id = m_out["asset"]["id"]
        assert m_out["asset"]["width"] == 640

        # 3. Detect & index scenes
        sc_out = json.loads(self._run(["--json", "scenes", "detect", asset_id], env=env, cwd=tmp_path).stdout)
        assert sc_out["count"] >= 1

        # 4. Generate & approve evidence-grounded script
        script_out = json.loads(self._run(["--json", "script", "generate", "--domain", "banking", "--approve"], env=env, cwd=tmp_path).stdout)
        script_id = script_out["id"]
        assert script_out["approval_status"] == "approved"

        # 5. Synthesize local TTS narration (single concise line for fast E2E)
        narr_out = json.loads(self._run(["--json", "narration", "synthesize", "--script-id", script_id, "--text", "This documentary was produced end to end via the CLI Anything harness."], env=env, cwd=tmp_path).stdout)
        assert narr_out["count"] == 1
        assert Path(narr_out["segments"][0]["audio_path"]).exists()

        # 6. Auto-assemble 11-track timeline
        tl_out = json.loads(self._run(["--json", "timeline", "assemble", "--script-id", script_id], env=env, cwd=tmp_path).stdout)
        assert tl_out["duration_seconds"] > 0

        # 7. Render real MP4 documentary
        exp_out = json.loads(self._run(["--json", "render", "export", "--preset", "youtube_720p_fast", "--title", "CLI_Agent_Doc"], env=env, cwd=tmp_path).stdout)
        assert exp_out["status"] == "COMPLETED"
        mp4_path = Path(exp_out["video_path"])
        assert mp4_path.exists() and mp4_path.stat().st_size > 10000

        # 8. Independent FFprobe verification (never trust exit code alone per CLI-Anything rules)
        ffp = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", "-show_format", str(mp4_path)],
            capture_output=True,
            text=True,
            check=True,
        )
        probe = json.loads(ffp.stdout)
        v_stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
        a_stream = next(s for s in probe["streams"] if s["codec_type"] == "audio")
        assert v_stream["codec_name"] == "h264"
        assert int(v_stream["width"]) == 1280 and int(v_stream["height"]) == 720
        assert a_stream["codec_name"] == "aac"
        assert (mp4_path.parent / "Provenance_Manifest.json").exists()
        assert (mp4_path.parent / "Quality_Control_Report.json").exists()
        print(f"\n  CLI-Rendered MP4: {mp4_path} ({mp4_path.stat().st_size:,} bytes)")
