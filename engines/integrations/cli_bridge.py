"""CLI-Anything & Craft-Anything safe external bridge (zero API keys, zero MCP servers required).

Detects installed PEP 420 `cli-anything-*` harnesses and optional `craft-anything-cli` (strictly
restricted to read-only --clean-room inspection; never enables --deep reverse engineering).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

CLI_ANYTHING_MEDIA_HARNESSES: list[dict[str, str]] = [
    {
        "id": "cli-anything-documentary-studio",
        "software": "Documentary Studio AI",
        "category": "workstation",
        "role": "Self agent-native CLI + REPL for all 24 studio modules",
        "install_cmd": "pip install -e agent-harness/",
    },
    {
        "id": "cli-anything-ollama",
        "software": "Ollama",
        "category": "ai",
        "role": "Local LLM model management & inference via CLI (zero cloud API keys)",
        "install_cmd": "cli-anything-hub install ollama",
    },
    {
        "id": "cli-anything-shotcut",
        "software": "Shotcut",
        "category": "video",
        "role": "External MLT/FFmpeg timeline & render interop",
        "install_cmd": "cli-anything-hub install shotcut",
    },
    {
        "id": "cli-anything-kdenlive",
        "software": "Kdenlive",
        "category": "video",
        "role": "External multitrack NLE project interop",
        "install_cmd": "cli-anything-hub install kdenlive",
    },
    {
        "id": "cli-anything-audacity",
        "software": "Audacity",
        "category": "audio",
        "role": "External audio mastering & DSP chain interop",
        "install_cmd": "cli-anything-hub install audacity",
    },
    {
        "id": "cli-anything-gimp",
        "software": "GIMP",
        "category": "image",
        "role": "Batch raster thumbnail & poster authoring",
        "install_cmd": "cli-anything-hub install gimp",
    },
    {
        "id": "cli-anything-inkscape",
        "software": "Inkscape",
        "category": "image",
        "role": "SVG vector brand kit & lower-third export",
        "install_cmd": "cli-anything-hub install inkscape",
    },
    {
        "id": "cli-anything-blender",
        "software": "Blender",
        "category": "3d",
        "role": "Headless 3D title sequences, animated maps & intros",
        "install_cmd": "cli-anything-hub install blender",
    },
    {
        "id": "cli-anything-obs-studio",
        "software": "OBS Studio",
        "category": "streaming",
        "role": "Local screen/voiceover recording automation",
        "install_cmd": "cli-anything-hub install obs-studio",
    },
    {
        "id": "cli-anything-videocaptioner",
        "software": "VideoCaptioner",
        "category": "video",
        "role": "Styled captioning & subtitle translation interop",
        "install_cmd": "cli-anything-hub install videocaptioner",
    },
]

ALLOWED_BRIDGE_BINARIES = frozenset(
    {h["id"] for h in CLI_ANYTHING_MEDIA_HARNESSES} | {"cli-anything-hub", "craft-anything-cli"}
)


def _probe_binary_version(binary_path: str) -> str:
    try:
        res = subprocess.run([binary_path, "--version"], capture_output=True, text=True, timeout=4, shell=False, check=False)
        out = (res.stdout or res.stderr or "").strip()
        return out.splitlines()[0][:120] if out else "installed"
    except Exception:
        return "installed"


def detect_cli_ecosystem() -> dict[str, Any]:
    """Probe installed CLI-Anything harnesses and optional Craft-Anything CLI cleanly without side effects."""
    harnesses: list[dict[str, Any]] = []
    for entry in CLI_ANYTHING_MEDIA_HARNESSES:
        path = shutil.which(entry["id"])
        harnesses.append({
            **entry,
            "installed": path is not None,
            "path": path,
            "version_info": _probe_binary_version(path) if path else None,
            "status": "CONNECTED" if path else "NOT_INSTALLED",
        })

    hub_path = shutil.which("cli-anything-hub")
    craft_path = shutil.which("craft-anything-cli")

    return {
        "cli_anything_hub": {
            "installed": hub_path is not None,
            "path": hub_path,
            "status": "CONNECTED" if hub_path else "NOT_INSTALLED",
            "install_cmd": "pip install cli-anything-hub",
        },
        "cli_anything_harnesses": harnesses,
        "installed_count": sum(1 for h in harnesses if h["installed"]),
        "craft_anything": {
            "binary": "craft-anything-cli",
            "repo": "https://github.com/Army161/craft-anything",
            "license": "Apache-2.0",
            "installed": craft_path is not None,
            "path": craft_path,
            "version_info": _probe_binary_version(craft_path) if craft_path else None,
            "status": "CONNECTED_CLEAN_ROOM" if craft_path else "OPTIONAL_NOT_INSTALLED",
            "security_policy": (
                "Restricted to read-only --clean-room visual/format inspection only. "
                "Deep reverse-engineering (--deep), Frida instrumentation, and ADB modules are disabled "
                "inside Documentary Studio AI to preserve least-privilege security boundaries."
            ),
            "install_cmd": "git clone https://github.com/Army161/craft-anything && cd craft-anything && cargo install --path apps/craft-anything-cli",
        },
    }


def run_safe_bridge_probe(tool_id: str) -> dict[str, Any]:
    """Run a strictly read-only --help / doctor probe on an allowlisted CLI-Anything or Craft-Anything binary."""
    if tool_id not in ALLOWED_BRIDGE_BINARIES:
        raise PermissionError(f"Tool '{tool_id}' is not in the CLI bridge security allowlist.")
    path = shutil.which(tool_id)
    if not path:
        return {"tool_id": tool_id, "status": "NOT_INSTALLED", "output": f"{tool_id} is not installed on PATH."}

    args = [path, "--clean-room", "doctor"] if tool_id == "craft-anything-cli" else [path, "--help"]
    res = subprocess.run(args, capture_output=True, text=True, timeout=10, shell=False, check=False)
    return {
        "tool_id": tool_id,
        "status": "OK" if res.returncode == 0 else "ERROR",
        "returncode": res.returncode,
        "output": (res.stdout or res.stderr or "")[:2000],
    }
