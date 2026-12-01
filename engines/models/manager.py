"""M23 Local AI Model Manager: Verified registry, license checks, authorization gates, compatibility tests, and toggles."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import get_config, probe_hardware
from backend.database.models import AIModel, ModelLicense


def list_models_with_licenses(db: Session) -> list[dict[str, Any]]:
    hw = probe_hardware()
    rows = db.query(AIModel, ModelLicense).outerjoin(ModelLicense, ModelLicense.model_id == AIModel.id).all()
    items: list[dict[str, Any]] = []
    for m, lic in rows:
        compatible = (hw["ram_total_gb"] >= m.min_ram_gb) and (not m.requires_gpu or hw["gpu"]["detected"])
        effective_status = m.status
        blocked_reason = m.blocked_reason
        if not m.enabled:
            effective_status = "DISABLED_UNAVAILABLE"
            blocked_reason = "Model has been explicitly disabled by the user."
        elif not m.installed and m.requires_gpu and not hw["gpu"]["detected"]:
            effective_status = "BLOCKED"
            blocked_reason = blocked_reason or "Requires GPU hardware not detected on this machine."

        items.append({
            "id": m.id,
            "model_key": m.model_key,
            "display_name": m.display_name,
            "category": m.category,
            "provider": m.provider,
            "version": m.version,
            "download_url": m.download_url,
            "size_mb": m.size_mb,
            "min_ram_gb": m.min_ram_gb,
            "requires_gpu": m.requires_gpu,
            "hardware_compatible": compatible,
            "installed": m.installed,
            "active": m.active and m.enabled,
            "enabled": m.enabled,
            "status": effective_status,
            "blocked_reason": blocked_reason,
            "local_path": m.local_path,
            "license": {
                "software_license": lic.software_license if lic else "UNKNOWN",
                "weights_license": lic.weights_license if lic else "UNKNOWN",
                "dataset_license": lic.dataset_license if lic else "UNKNOWN",
                "commercial_use_permitted": lic.commercial_use_permitted if lic else False,
                "redistribution_permitted": lic.redistribution_permitted if lic else False,
                "attribution_required": lic.attribution_required if lic else True,
                "license_url": lic.license_url if lic else "",
                "notes": lic.notes if lic else "",
            },
        })
    return items


def set_model_enabled(db: Session, model_key: str, enabled: bool) -> AIModel:
    m = db.query(AIModel).filter(AIModel.model_key == model_key).first()
    if not m:
        raise KeyError(f"Model '{model_key}' not found.")
    m.enabled = enabled
    if not enabled:
        m.active = False
        m.status = "DISABLED_UNAVAILABLE"
        m.blocked_reason = "Model disabled by user."
    else:
        m.status = "INSTALLED" if m.installed else ("BLOCKED" if m.requires_gpu and not probe_hardware()["gpu"]["detected"] else "NOT_INSTALLED")
        if m.installed:
            m.active = True
            m.blocked_reason = ""
    db.commit()
    db.refresh(m)
    return m


def test_model_compatibility(db: Session, model_key: str) -> dict[str, Any]:
    m = db.query(AIModel).filter(AIModel.model_key == model_key).first()
    if not m:
        raise KeyError(f"Model '{model_key}' not found.")
    hw = probe_hardware()
    checks = {
        "enabled": m.enabled,
        "installed": m.installed,
        "ram_sufficient": hw["ram_total_gb"] >= m.min_ram_gb,
        "gpu_requirement_met": (not m.requires_gpu) or hw["gpu"]["detected"],
    }
    passed = all(checks.values())
    return {
        "model_key": m.model_key,
        "compatible_and_ready": passed,
        "status": "READY" if passed else ("DISABLED_UNAVAILABLE" if not m.enabled else "BLOCKED"),
        "checks": checks,
        "host_ram_gb": hw["ram_total_gb"],
        "host_gpu_detected": hw["gpu"]["detected"],
        "blocked_reason": "" if passed else (m.blocked_reason or "Hardware or installation requirement unmet."),
    }


def remove_model(db: Session, model_key: str, *, confirm: bool = False) -> dict[str, Any]:
    if not confirm:
        raise PermissionError("Model removal requires explicit confirmation (confirm=true).")
    m = db.query(AIModel).filter(AIModel.model_key == model_key).first()
    if not m:
        raise KeyError(f"Model '{model_key}' not found.")
    cfg = get_config()
    models_root = cfg.subdir("models").resolve()
    if m.local_path and m.local_path not in ("builtin",):
        p = Path(m.local_path).resolve()
        try:
            p.relative_to(models_root)
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            elif p.is_file():
                p.unlink(missing_ok=True)
        except ValueError:
            pass
    m.installed = False
    m.active = False
    m.local_path = None
    m.status = "NOT_INSTALLED"
    db.commit()
    return {"model_key": model_key, "removed": True}
