"""Strict workspace and storage path validation preventing traversal and unauthorized file access."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Iterable

from fastapi import HTTPException, status

from backend.core.config import REPO_ROOT, get_config


_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(name: str, fallback: str = "file") -> str:
    """Strip directory components and dangerous characters from untrusted filenames."""
    base = os.path.basename(name or "").strip().replace("\x00", "")
    base = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not base:
        return fallback
    return base[:180]


def allowed_roots(extra_roots: Iterable[Path] | None = None) -> list[Path]:
    cfg = get_config()
    roots = [
        cfg.storage_root.resolve(),
        (REPO_ROOT / "tests" / "fixtures").resolve(),
    ]
    if extra_roots:
        for r in extra_roots:
            roots.append(Path(r).resolve())
    return roots


def validate_safe_path(
    raw_path: str | Path,
    *,
    allowed_base_dirs: Iterable[Path] | None = None,
    must_exist: bool = False,
    allow_directory: bool = False,
) -> Path:
    """
    Resolve raw_path and ensure it lies strictly inside an allowed root directory.
    Rejects null bytes, path traversal escaping root, symlinks escaping root,
    and arbitrary host filesystem paths (e.g. /etc/passwd).
    """
    raw_str = str(raw_path or "")
    if not raw_str or "\x00" in raw_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_PATH", "message": "Empty or malformed file path."},
        )

    candidate = Path(raw_str)
    if not candidate.is_absolute():
        candidate = get_config().storage_root / candidate

    try:
        resolved = candidate.resolve(strict=False)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_PATH", "message": f"Unable to resolve path: {exc}"},
        )

    bases = [Path(b).resolve() for b in allowed_base_dirs] if allowed_base_dirs is not None else allowed_roots()
    in_bounds = False
    for base in bases:
        try:
            resolved.relative_to(base)
            in_bounds = True
            break
        except ValueError:
            continue

    if not in_bounds:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "PATH_OUT_OF_BOUNDS",
                "message": "Access denied: path lies outside authorized Documentary Studio AI storage boundaries.",
            },
        )

    if must_exist and not resolved.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "FILE_NOT_FOUND", "message": f"File does not exist: {resolved.name}"},
        )

    if must_exist and not allow_directory and resolved.is_dir():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "IS_DIRECTORY", "message": "Expected a file path, got a directory."},
        )

    return resolved
