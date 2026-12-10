"""Unit tests for cli-anything-documentary-studio session locking, backend discovery, and ReplSkin."""
from __future__ import annotations

import json
from pathlib import Path

from cli_anything.documentary_studio.core.session import CliSession, _locked_save_json
from cli_anything.documentary_studio.utils.dsai_backend import locate_repo_root
from cli_anything.documentary_studio.utils.repl_skin import ReplSkin


def test_locked_save_json_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "session.json"
    _locked_save_json(target, {"a": 1, "long": "xxxxxxxxxx"})
    assert json.loads(target.read_text(encoding="utf-8"))["a"] == 1
    # Overwrite with shorter payload to verify proper truncation inside lock
    _locked_save_json(target, {"b": 2})
    assert json.loads(target.read_text(encoding="utf-8")) == {"b": 2}


def test_cli_session_persists_active_project_and_timeline(tmp_path: Path) -> None:
    sf = tmp_path / "cli_sess.json"
    s1 = CliSession(session_path=sf)
    s1.set_project("proj-123", "Test Doc")
    s1.set_timeline("tl-456")

    s2 = CliSession(session_path=sf)
    assert s2.project_id == "proj-123"
    assert s2.project_name == "Test Doc"
    assert s2.timeline_id == "tl-456"


def test_locate_repo_root_finds_backend() -> None:
    root = locate_repo_root()
    assert (root / "backend" / "main.py").exists()
    assert (root / "engines").is_dir()


def test_repl_skin_discovers_canonical_skill_md() -> None:
    skin = ReplSkin("documentary-studio", version="1.0.0")
    sp = skin.skill_path()
    assert sp is not None and sp.exists()
    assert "cli-anything-documentary-studio" in sp.read_text(encoding="utf-8")
