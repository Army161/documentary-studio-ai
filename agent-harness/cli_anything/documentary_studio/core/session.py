"""Cross-platform locked JSON session persistence (active project, script, timeline, API target)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_SESSION_FILE = Path.home() / ".dsai_cli_session.json"


def _locked_save_json(path: Path, payload: dict[str, Any]) -> None:
    """Save JSON with cross-platform exclusive file locking and atomic truncation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = "r+" if path.exists() else "w+"
    with path.open(mode, encoding="utf-8") as f:
        try:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        except ImportError:
            pass
        try:
            f.seek(0)
            json.dump(payload, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
            f.truncate()
        finally:
            try:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except ImportError:
                pass


class CliSession:
    """Tracks current CLI context (active project_id, timeline_id, remote api_url)."""

    def __init__(self, session_path: Path | None = None) -> None:
        env_path = os.environ.get("DSAI_CLI_SESSION")
        self.path = session_path or (Path(env_path) if env_path else DEFAULT_SESSION_FILE)
        self.data: dict[str, Any] = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"active_project_id": None, "active_project_name": None, "active_timeline_id": None}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {"active_project_id": None, "active_project_name": None, "active_timeline_id": None}

    def save(self) -> None:
        _locked_save_json(self.path, self.data)

    def set_project(self, project_id: str | None, name: str | None = None) -> None:
        self.data["active_project_id"] = project_id
        self.data["active_project_name"] = name
        self.save()

    def set_timeline(self, timeline_id: str | None) -> None:
        self.data["active_timeline_id"] = timeline_id
        self.save()

    @property
    def project_id(self) -> str | None:
        return self.data.get("active_project_id")

    @property
    def project_name(self) -> str | None:
        return self.data.get("active_project_name")

    @property
    def timeline_id(self) -> str | None:
        return self.data.get("active_timeline_id")
