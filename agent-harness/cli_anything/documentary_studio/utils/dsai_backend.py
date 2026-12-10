"""Real backend bridge for cli-anything-documentary-studio.

Locates the Documentary Studio AI codebase regardless of caller CWD, initializes the real
SQLite WAL database + system catalog, and executes real FastAPI/engine operations (never mocked).
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator


def locate_repo_root() -> Path:
    """Locate the documentary-studio-ai repository root reliably from any working directory."""
    env_root = os.environ.get("DSAI_REPO_ROOT")
    if env_root and (Path(env_root) / "backend" / "main.py").exists():
        return Path(env_root).resolve()

    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "backend" / "main.py").exists() and (parent / "engines").is_dir():
            return parent

    cwd = Path.cwd().resolve()
    for cand in [cwd, *cwd.parents]:
        if (cand / "backend" / "main.py").exists() and (cand / "engines").is_dir():
            return cand

    raise RuntimeError(
        "Unable to locate Documentary Studio AI repository (backend/main.py). "
        "Set DSAI_REPO_ROOT=/path/to/documentary-studio-ai or install in editable mode inside the repo."
    )


def ensure_backend_importable() -> Path:
    root = locate_repo_root()
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root


@contextmanager
def open_backend_session() -> Generator[Any, None, None]:
    """Open an initialized SQLite WAL SQLAlchemy session wired to DSAI_DB_PATH / DSAI_STORAGE_ROOT."""
    ensure_backend_importable()
    from backend.core.config import AppConfig, set_config
    from backend.database.seed import seed_system_catalogs
    from backend.database.session import create_all_tables, get_session_factory, init_engine

    root = locate_repo_root()
    storage_root = Path(os.environ.get("DSAI_STORAGE_ROOT", str(root / "data" / "storage"))).resolve()
    db_path = Path(os.environ.get("DSAI_DB_PATH", str(root / "data" / "documentary_studio.db"))).resolve()

    cfg = AppConfig(storage_root=storage_root, db_path=db_path)
    set_config(cfg)
    init_engine(db_path)
    create_all_tables()
    factory = get_session_factory()
    with factory() as db:
        seed_system_catalogs(db)
        yield db


def model_to_dict(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for col in obj.__table__.columns:
        val = getattr(obj, col.name)
        out[col.name] = val.isoformat() if hasattr(val, "isoformat") else val
    return out
