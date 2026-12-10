"""Security tests for opt-in remote cloud mode (Vercel frontend -> Docker backend)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.security.auth import validate_remote_security_config


def test_remote_mode_fails_closed_without_strong_api_key(monkeypatch) -> None:
    monkeypatch.setenv("DSAI_REMOTE_MODE", "true")
    monkeypatch.delenv("DSAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="DSAI_API_KEY"):
        validate_remote_security_config()

    monkeypatch.setenv("DSAI_API_KEY", "short")
    with pytest.raises(RuntimeError, match="DSAI_API_KEY"):
        validate_remote_security_config()


def test_remote_mode_never_leaks_key_and_enforces_bearer_auth(isolated_env, monkeypatch) -> None:
    secret_key = "dsai_test_remote_key_9876543210_secure"
    monkeypatch.setenv("DSAI_REMOTE_MODE", "true")
    monkeypatch.setenv("DSAI_API_KEY", secret_key)
    monkeypatch.setenv("DSAI_CORS_ORIGINS", "https://documentary-studio-ai.vercel.app, *")

    from backend.main import _build_allowed_origins, create_app

    origins = _build_allowed_origins(8742)
    assert "https://documentary-studio-ai.vercel.app" in origins
    assert "*" not in origins  # Wildcard strictly rejected

    app = create_app()
    with TestClient(app) as client:
        # /system/session must signal remote_mode=True and NEVER return the secret key
        sess = client.get("/api/v1/system/session")
        assert sess.status_code == 200
        body = sess.json()
        assert body["remote_mode"] is True
        assert body["auth_required"] is True
        assert body["session_token"] is None
        assert secret_key not in sess.text

        # Unauthenticated and wrong-key calls are rejected with 401
        assert client.get("/api/v1/projects").status_code == 401
        assert client.get("/api/v1/projects", headers={"Authorization": "Bearer wrong_key_1234567890"}).status_code == 401

        # Valid DSAI_API_KEY succeeds
        ok = client.get("/api/v1/projects", headers={"Authorization": f"Bearer {secret_key}"})
        assert ok.status_code == 200
