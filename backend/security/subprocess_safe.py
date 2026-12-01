"""Safe argument-array-only subprocess execution with binary allowlisting."""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


ALLOWED_BINARIES = frozenset({"ffmpeg", "ffprobe", "tesseract", "espeak-ng", "piper"})


@dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str
    command: list[str]


def resolve_allowed_binary(binary_name: str) -> str:
    if binary_name not in ALLOWED_BINARIES:
        raise PermissionError(f"Binary '{binary_name}' is not in the security allowlist.")
    path = shutil.which(binary_name)
    if not path:
        raise FileNotFoundError(f"Required binary '{binary_name}' is not installed on PATH.")
    return path


def run_safe_command(
    binary_name: str,
    args: Sequence[str],
    *,
    timeout: int = 300,
    cwd: Path | None = None,
) -> CommandResult:
    """Execute an allowlisted binary with explicit argument list (never shell=True)."""
    binary_path = resolve_allowed_binary(binary_name)
    for arg in args:
        if "\x00" in arg:
            raise ValueError("Null byte detected in subprocess argument.")
    cmd = [binary_path, *args]
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )
    return CommandResult(
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        command=cmd,
    )


def spawn_safe_process(
    binary_name: str,
    args: Sequence[str],
    *,
    cwd: Path | None = None,
) -> subprocess.Popen[str]:
    """Spawn a cancellable allowlisted subprocess without invoking a shell."""
    binary_path = resolve_allowed_binary(binary_name)
    for arg in args:
        if "\x00" in arg:
            raise ValueError("Null byte detected in subprocess argument.")
    cmd = [binary_path, *args]
    return subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        shell=False,
    )
