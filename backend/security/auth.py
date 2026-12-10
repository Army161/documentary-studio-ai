"""Per-session localhost authentication and secret-redacting logging utilities."""
from __future__ import annotations

import logging
import os
import re
import secrets
from typing import Optional

from fastapi import Header, HTTPException, Request, status

_LOCALHOST_CLIENTS = {"127.0.0.1", "::1", "localhost", "testclient"}

_SECRET_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.=]+", re.IGNORECASE),
    re.compile(r"(api[_-]?key[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9\-_\.]+", re.IGNORECASE),
    re.compile(r"(token[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9\-_\.]+", re.IGNORECASE),
    re.compile(r"(AIza[0-9A-Za-z\-_]{20,})"),
    re.compile(r"(sk-[A-Za-z0-9\-_]{16,})"),
    re.compile(r"(ghp_[A-Za-z0-9]{20,})"),
]


def redact_secrets(text: str) -> str:
    """Redact credentials, bearer tokens, and API keys from log strings."""
    result = text
    for pat in _SECRET_PATTERNS:
        result = pat.sub(lambda m: (m.group(1) + "[REDACTED]") if m.lastindex and m.lastindex >= 1 and not m.group(1).startswith(("AIza", "sk-", "ghp_")) else "[REDACTED]", result)
    return result


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            record.args = tuple(redact_secrets(str(a)) if isinstance(a, str) else a for a in record.args)
        return True


def is_remote_mode() -> bool:
    """Return True only when explicit opt-in cloud deployment mode is enabled."""
    return os.environ.get("DSAI_REMOTE_MODE", "").strip().lower() in ("1", "true", "yes")


def get_remote_api_key() -> str:
    return os.environ.get("DSAI_API_KEY", "").strip()


def validate_remote_security_config() -> None:
    """Fail closed if remote mode is enabled without a strong DSAI_API_KEY."""
    if is_remote_mode() and len(get_remote_api_key()) < 16:
        raise RuntimeError(
            "SECURITY ERROR: DSAI_REMOTE_MODE=true requires DSAI_API_KEY to be set (>= 16 characters). "
            "Refusing to start an unauthenticated remote backend."
        )


class SessionAuthManager:
    """Manages per-process session token (local mode) or explicit DSAI_API_KEY (remote mode)."""

    def __init__(self) -> None:
        self._token: str = os.environ.get("DSAI_SESSION_TOKEN") or secrets.token_urlsafe(32)

    @property
    def token(self) -> str:
        return self._token

    def rotate(self) -> str:
        self._token = secrets.token_urlsafe(32)
        return self._token

    def verify(self, candidate: Optional[str]) -> bool:
        if not candidate:
            return False
        if is_remote_mode():
            expected = get_remote_api_key()
            return bool(expected) and secrets.compare_digest(candidate, expected)
        return secrets.compare_digest(candidate, self._token)


auth_manager = SessionAuthManager()


def assert_localhost(request: Request) -> None:
    if is_remote_mode():
        return
    client_host = request.client.host if request.client else "127.0.0.1"
    if client_host not in _LOCALHOST_CLIENTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "LOCALHOST_ONLY",
                "message": "Documentary Studio AI backend accepts localhost connections only.",
            },
        )


def require_session_auth(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_session_token: Optional[str] = Header(default=None),
) -> str:
    """Enforce localhost origin (unless explicit remote mode) and valid Bearer / X-Session-Token."""
    assert_localhost(request)
    token = x_session_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        token = request.query_params.get("token")
    if not auth_manager.verify(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "UNAUTHORIZED",
                "message": (
                    "Valid DSAI_API_KEY Bearer token is required for remote backend access."
                    if is_remote_mode()
                    else "Valid per-session authentication token is required."
                ),
            },
        )
    return token
