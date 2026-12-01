# 11 Security Report — Documentary Studio AI v1.0.0

## Verified Security Controls
1. **Localhost-Only Network Binding**:
   - FastAPI binds strictly to `127.0.0.1:8742` (`backend/core/config.py`, `start.ps1`).
   - `assert_localhost()` rejects non-localhost remote client IPs with `HTTP 403 LOCALHOST_ONLY`.
   - CORS explicitly allowlists only localhost Vite/FastAPI/Tauri origins (`backend/main.py`).
   - Never exposed to `0.0.0.0` or the public internet.
2. **Per-Session Authentication**:
   - Cryptographically random 256-bit per-process Bearer token (`secrets.token_urlsafe(32)`) enforced via `require_session_auth` (`backend/security/auth.py`).
   - Verified by `test_session_auth_required`: unauthenticated and wrong-token requests return `HTTP 401`.
3. **Strict Workspace & Storage Path Boundary Guard (Case T009)**:
   - `validate_safe_path()` resolves symlinks and rejects null bytes, `..` traversal, and arbitrary host paths outside `storage_root` / `tests/fixtures`.
   - Verified by `test_case_t009_unauthorized_local_file_path_rejected`: `/etc/passwd`, `../../../etc/passwd`, and `/etc/hosts` return `HTTP 403 PATH_OUT_OF_BOUNDS`.
4. **SSRF & Download Protection**:
   - `download_authorized_url()` restricts schemes to `http`/`https`, blocks `127.0.0.1`/`localhost`/`::1`/`169.254.*`, sanitizes filenames, and enforces `max_download_bytes`.
   - Verified by `test_ssrf_localhost_download_rejected` (`HTTP 403`).
5. **Command Injection Prevention**:
   - `backend/security/subprocess_safe.py` uses explicit argument lists (`shell=False`), null-byte rejection, timeouts, and an explicit binary allowlist (`ffmpeg`, `ffprobe`, `tesseract`, `espeak-ng`, `piper`).
   - Verified by `test_subprocess_binary_allowlist_and_secret_redaction`.
6. **Secret Redaction & Zero Secret Exposure**:
   - `SecretRedactingFilter` attaches to root Python logging and scrubs Bearer tokens, `api_key`, `token`, `AIza*`, `sk-*`, `ghp_*`.
   - `.gitignore` excludes `.env`, `*.key`, `*.pem`, `*.token`, and local `data/`.
7. **Prompt-Injection Defense**:
   - `backend/security/prompt_defense.py` scans and neutralizes prompt-injection directives in external archive metadata, web excerpts, and OCR text.
   - Verified by `test_prompt_injection_defense`.
8. **Tauri 2 Least-Privilege Shell**:
   - `apps/desktop/src-tauri/capabilities/default.json` grants only `core:default`; CSP restricts `connect-src` to `'self' http://127.0.0.1:8742`.
9. **Privacy & Cloud Defaults**:
   - `telemetry_enabled = false`, `cloud_ai_enabled = false`, `auto_publish_enabled = false` by default.
   - Original source media is immutable and never deleted when projects are deleted or `uninstall.ps1` runs without explicit confirmation.

## Residual Security Review Items for Windows 11 Target
- Verify Windows Credential Manager integration if/when optional user cloud API keys are persisted via GUI instead of environment variables.
- Run `pip-audit` / `npm audit` against latest advisories prior to publishing a signed Windows installer.
