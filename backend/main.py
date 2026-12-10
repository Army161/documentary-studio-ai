"""Documentary Studio AI FastAPI application entrypoint (localhost-only, WAL SQLite, static UI serving)."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api.v1.router import router as api_v1_router
from backend.core.config import REPO_ROOT, get_config
from backend.database.seed import seed_system_catalogs
from backend.database.session import create_all_tables, get_session_factory, init_engine
from backend.security.auth import SecretRedactingFilter, is_remote_mode, validate_remote_security_config
from backend.workers.handlers import register_all_handlers
from backend.workers.scheduler import scheduler

# Configure secret-redacting logging globally
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
for handler in logging.getLogger().handlers:
    handler.addFilter(SecretRedactingFilter())


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    validate_remote_security_config()
    cfg = get_config()
    cfg.ensure_storage_layout()
    init_engine(cfg.db_path)
    create_all_tables()
    register_all_handlers()
    with get_session_factory()() as db:
        seed_system_catalogs(db)
    recovered = scheduler.recover_interrupted_jobs()
    if recovered:
        logging.getLogger("dsai.main").info("Recovered %d interrupted jobs on startup.", recovered)
    yield


def _build_allowed_origins(port: int) -> list[str]:
    origins = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        "tauri://localhost",
        "http://tauri.localhost",
    ]
    extra = os.environ.get("DSAI_CORS_ORIGINS", "")
    for item in extra.split(","):
        origin = item.strip().rstrip("/")
        # Never allow wildcard '*' when allow_credentials=True
        if origin and origin != "*" and origin.startswith(("https://", "http://")):
            if origin not in origins:
                origins.append(origin)
    return origins


def create_app() -> FastAPI:
    cfg = get_config()
    app = FastAPI(
        title=cfg.app_name,
        version=cfg.version,
        description=(
            "Documentary Studio AI workstation backend (remote authenticated mode)."
            if is_remote_mode()
            else "Local-first AI documentary production workstation backend (localhost only)."
        ),
        lifespan=lifespan,
    )

    # Strictly restrict CORS to localhost desktop/web origins plus explicit DSAI_CORS_ORIGINS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_build_allowed_origins(cfg.port),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Session-Token"],
    )

    @app.exception_handler(Exception)
    async def structured_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logging.getLogger("dsai.api").exception("Unhandled API error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": str(exc)}},
        )

    app.include_router(api_v1_router)

    # Serve compiled React/Vite frontend directly if built
    dist_dir = REPO_ROOT / "apps" / "desktop" / "dist"
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="desktop_assets")

    @app.get("/", include_in_schema=False)
    def serve_root():
        index_html = dist_dir / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))
        return {"app": cfg.app_name, "version": cfg.version, "api_docs": "/docs", "status": "OK"}

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path in ("docs", "openapi.json", "redoc"):
            return JSONResponse(status_code=404, content={"error": {"code": "NOT_FOUND", "message": "Route not found."}})
        candidate = dist_dir / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        index_html = dist_dir / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))
        return JSONResponse(status_code=404, content={"error": {"code": "FRONTEND_NOT_BUILT", "message": "Run npm run build in apps/desktop."}})

    return app


app = create_app()
