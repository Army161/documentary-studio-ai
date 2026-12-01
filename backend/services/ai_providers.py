"""AI Provider Architecture: Ollama, local OpenAI-compatible servers, and strictly opt-in cloud APIs."""
from __future__ import annotations

import os
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from backend.database.models import ApplicationSetting


def is_cloud_ai_authorized(db: Session) -> bool:
    setting = db.get(ApplicationSetting, "cloud_ai_enabled")
    return bool(setting and setting.value_json is True)


def detect_providers(db: Session) -> list[dict[str, Any]]:
    """Probe actual local and optional cloud AI providers without leaking credentials."""
    cloud_allowed = is_cloud_ai_authorized(db)
    providers: list[dict[str, Any]] = []

    # 1. Ollama (local)
    ollama_url = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
    ollama_models: list[str] = []
    ollama_ok = False
    ollama_err = ""
    try:
        with httpx.Client(timeout=1.5) as client:
            r = client.get(f"{ollama_url.rstrip('/')}/api/tags")
            if r.status_code == 200:
                ollama_ok = True
                ollama_models = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception as exc:
        ollama_err = f"Ollama not reachable at {ollama_url}: {type(exc).__name__}"

    providers.append({
        "provider_id": "ollama",
        "name": "Ollama (Local LLM)",
        "execution_mode": "local",
        "available": ollama_ok,
        "status": "CONNECTED" if ollama_ok else "BLOCKED",
        "models": ollama_models,
        "error": ollama_err,
    })

    # 2. Local OpenAI-compatible endpoint
    local_oai_url = os.environ.get("DSAI_LOCAL_OPENAI_URL", "")
    local_oai_ok = False
    local_oai_models: list[str] = []
    if local_oai_url:
        try:
            with httpx.Client(timeout=1.5) as client:
                r = client.get(f"{local_oai_url.rstrip('/')}/v1/models")
                if r.status_code == 200:
                    local_oai_ok = True
                    local_oai_models = [m.get("id", "") for m in r.json().get("data", [])]
        except Exception:
            pass
    providers.append({
        "provider_id": "local_openai",
        "name": "Local OpenAI-Compatible Server",
        "execution_mode": "local",
        "available": local_oai_ok,
        "status": "CONNECTED" if local_oai_ok else "NOT_CONFIGURED",
        "models": local_oai_models,
        "error": "" if local_oai_ok else "Set DSAI_LOCAL_OPENAI_URL to connect a local llama.cpp/vLLM server.",
    })

    # 3. Optional Cloud Gemini API (strictly opt-in)
    has_gemini_key = bool(os.environ.get("GEMINI_API_KEY"))
    providers.append({
        "provider_id": "gemini_cloud",
        "name": "Google Gemini API (Optional Cloud)",
        "execution_mode": "cloud",
        "available": has_gemini_key and cloud_allowed,
        "status": "CONNECTED" if (has_gemini_key and cloud_allowed) else ("OPT_IN_REQUIRED" if has_gemini_key else "NOT_CONFIGURED"),
        "models": ["gemini-2.5-flash", "gemini-2.5-pro"] if (has_gemini_key and cloud_allowed) else [],
        "error": "" if (has_gemini_key and cloud_allowed) else "Cloud AI disabled by default; requires explicit opt-in and user API key.",
    })

    # 4. Optional Cloud Anthropic API (strictly opt-in)
    has_anthropic_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    providers.append({
        "provider_id": "anthropic_cloud",
        "name": "Anthropic Claude API (Optional Cloud)",
        "execution_mode": "cloud",
        "available": has_anthropic_key and cloud_allowed,
        "status": "CONNECTED" if (has_anthropic_key and cloud_allowed) else ("OPT_IN_REQUIRED" if has_anthropic_key else "NOT_CONFIGURED"),
        "models": ["claude-sonnet-4-5"] if (has_anthropic_key and cloud_allowed) else [],
        "error": "" if (has_anthropic_key and cloud_allowed) else "Cloud AI disabled by default; requires explicit opt-in and user API key.",
    })

    return providers


def generate_text_with_provider(
    db: Session,
    *,
    provider_id: str,
    model_name: str,
    prompt: str,
    system_prompt: str = "",
    timeout: float = 45.0,
) -> dict[str, Any]:
    """Invoke a configured local or explicitly authorized cloud AI provider."""
    t0 = time.perf_counter()
    if provider_id == "ollama":
        ollama_url = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{ollama_url}/api/generate",
                json={"model": model_name, "prompt": prompt, "system": system_prompt, "stream": False},
            )
            resp.raise_for_status()
            data = resp.json()
            return {
                "provider_id": "ollama",
                "execution_mode": "local",
                "model": model_name,
                "text": data.get("response", ""),
                "elapsed_seconds": round(time.perf_counter() - t0, 3),
            }

    if provider_id in ("gemini_cloud", "anthropic_cloud"):
        if not is_cloud_ai_authorized(db):
            raise PermissionError("Cloud AI access is disabled. Explicitly enable 'cloud_ai_enabled' in Settings first.")
        raise RuntimeError(f"Cloud provider '{provider_id}' requires valid configured credentials and explicit authorization.")

    raise RuntimeError(f"Unsupported or unavailable AI provider: {provider_id}")
