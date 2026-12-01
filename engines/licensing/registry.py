"""M03 Rights and Provenance Registry: 11-tier classifications, commercial export enforcement, and provenance manifests."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.core.config import atomic_write_json, atomic_write_text
from backend.database.models import AuditEvent, LicenseEvidence, LicenseRecord, MediaAsset, Project

RIGHTS_CLASSIFICATIONS = {
    "VERIFIED_PUBLIC_DOMAIN": {"commercial": True, "modification": True, "redistribution": True, "attribution": False},
    "VERIFIED_CC0": {"commercial": True, "modification": True, "redistribution": True, "attribution": False},
    "VERIFIED_CC_BY": {"commercial": True, "modification": True, "redistribution": True, "attribution": True},
    "VERIFIED_CC_BY_SA": {"commercial": True, "modification": True, "redistribution": True, "attribution": True},
    "VERIFIED_CUSTOM_COMMERCIAL": {"commercial": True, "modification": True, "redistribution": False, "attribution": True},
    "USER_OWNED": {"commercial": True, "modification": True, "redistribution": True, "attribution": False},
    "PERMISSION_DOCUMENTED": {"commercial": True, "modification": True, "redistribution": False, "attribution": True},
    "NONCOMMERCIAL_ONLY": {"commercial": False, "modification": True, "redistribution": False, "attribution": True},
    "NO_DERIVATIVES": {"commercial": False, "modification": False, "redistribution": False, "attribution": True},
    "RIGHTS_UNKNOWN": {"commercial": False, "modification": False, "redistribution": False, "attribution": True},
    "RESTRICTED": {"commercial": False, "modification": False, "redistribution": False, "attribution": True},
}

COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS = {
    k for k, v in RIGHTS_CLASSIFICATIONS.items() if v["commercial"] and v["modification"]
}


def build_license_defaults(classification: str) -> dict[str, bool]:
    if classification not in RIGHTS_CLASSIFICATIONS:
        raise ValueError(f"Invalid rights classification '{classification}'. Must be one of {sorted(RIGHTS_CLASSIFICATIONS)}.")
    info = RIGHTS_CLASSIFICATIONS[classification]
    return {
        "commercial_use_allowed": info["commercial"],
        "modification_allowed": info["modification"],
        "redistribution_allowed": info["redistribution"],
        "attribution_required": info["attribution"],
    }


def evaluate_commercial_eligibility(db: Session, asset_ids: list[str]) -> dict[str, Any]:
    """
    Strictly verify whether every referenced asset is legally cleared for commercial derivative export.
    Blocks RESTRICTED, RIGHTS_UNKNOWN, NONCOMMERCIAL_ONLY, NO_DERIVATIVES, or unapproved records.
    """
    violations: list[dict[str, Any]] = []
    cleared: list[dict[str, Any]] = []

    unique_ids = list(dict.fromkeys([aid for aid in asset_ids if aid]))
    for asset_id in unique_ids:
        asset = db.get(MediaAsset, asset_id)
        if not asset:
            violations.append({
                "asset_id": asset_id,
                "reason": "Referenced media asset record does not exist.",
                "classification": "MISSING",
            })
            continue

        lic = db.query(LicenseRecord).filter(LicenseRecord.asset_id == asset.id).first()
        if not lic:
            violations.append({
                "asset_id": asset.id,
                "title": asset.title,
                "classification": "RIGHTS_UNKNOWN",
                "reason": f"Asset '{asset.title}' has no rights record; commercial export blocked.",
            })
            continue

        if lic.classification not in COMMERCIALLY_ELIGIBLE_CLASSIFICATIONS:
            violations.append({
                "asset_id": asset.id,
                "title": asset.title,
                "classification": lic.classification,
                "reason": f"Asset '{asset.title}' is classified as {lic.classification}, which prohibits commercial documentary export.",
            })
            continue

        if not lic.commercial_use_allowed or not lic.modification_allowed:
            violations.append({
                "asset_id": asset.id,
                "title": asset.title,
                "classification": lic.classification,
                "reason": f"Asset '{asset.title}' license record disallows commercial use or derivative modifications.",
            })
            continue

        if lic.human_review_status != "approved":
            violations.append({
                "asset_id": asset.id,
                "title": asset.title,
                "classification": lic.classification,
                "reason": f"Asset '{asset.title}' rights human review status is '{lic.human_review_status}' (must be 'approved').",
            })
            continue

        cleared.append({
            "asset_id": asset.id,
            "title": asset.title,
            "sha256": asset.sha256,
            "classification": lic.classification,
            "license_identifier": lic.license_identifier,
            "license_url": lic.license_url,
            "attribution_required": lic.attribution_required,
            "attribution_text": lic.attribution_text,
            "source_organization": asset.source_organization,
            "original_url": asset.original_url,
            "creator": asset.creator,
            "is_reconstructed_ai": asset.is_reconstructed_ai,
        })

    return {
        "eligible": len(violations) == 0,
        "cleared_count": len(cleared),
        "violation_count": len(violations),
        "cleared_assets": cleared,
        "violations": violations,
    }


def update_license_record(
    db: Session,
    *,
    asset_id: str,
    classification: str,
    license_identifier: str | None = None,
    license_url: str | None = None,
    attribution_text: str | None = None,
    third_party_restrictions: str | None = None,
    territory_limitations: str | None = None,
    human_review_status: str = "approved",
    reviewer_notes: str = "",
    evidence_text: str | None = None,
    evidence_url: str | None = None,
) -> LicenseRecord:
    defaults = build_license_defaults(classification)
    lic = db.query(LicenseRecord).filter(LicenseRecord.asset_id == asset_id).first()
    if not lic:
        lic = LicenseRecord(asset_id=asset_id)
        db.add(lic)

    lic.classification = classification
    if license_identifier is not None:
        lic.license_identifier = license_identifier
    if license_url is not None:
        lic.license_url = license_url
    if attribution_text is not None:
        lic.attribution_text = attribution_text
    if third_party_restrictions is not None:
        lic.third_party_restrictions = third_party_restrictions
    if territory_limitations is not None:
        lic.territory_limitations = territory_limitations

    lic.commercial_use_allowed = defaults["commercial_use_allowed"]
    lic.modification_allowed = defaults["modification_allowed"]
    lic.redistribution_allowed = defaults["redistribution_allowed"]
    lic.attribution_required = defaults["attribution_required"]
    lic.human_review_status = human_review_status
    lic.reviewer_notes = reviewer_notes
    lic.reviewed_at = datetime.now(timezone.utc)
    db.flush()

    if evidence_text or evidence_url:
        db.add(LicenseEvidence(
            license_record_id=lic.id,
            evidence_type="reviewer_documentation",
            source_url=evidence_url or lic.license_url,
            evidence_text=evidence_text or f"Reviewed as {classification}",
        ))

    asset = db.get(MediaAsset, asset_id)
    db.add(AuditEvent(
        project_id=asset.project_id if asset else None,
        event_type="rights.updated",
        entity_type="license_record",
        entity_id=lic.id,
        summary=f"Rights for asset {asset_id} updated to {classification} (review={human_review_status}).",
    ))
    db.commit()
    db.refresh(lic)
    return lic


def write_provenance_artifacts(
    db: Session,
    *,
    project: Project,
    asset_ids: list[str],
    output_dir: Path,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Generate Source_Credits.txt, License_Report.json, and Provenance_Manifest.json."""
    eligibility = evaluate_commercial_eligibility(db, asset_ids)
    records: list[dict[str, Any]] = []
    credit_lines = [
        f"SOURCE CREDITS & ATTRIBUTION — {project.name}",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "=" * 72,
        "",
    ]

    for item in eligibility["cleared_assets"]:
        lic = db.query(LicenseRecord).filter(LicenseRecord.asset_id == item["asset_id"]).first()
        evidences = (
            db.query(LicenseEvidence).filter(LicenseEvidence.license_record_id == lic.id).all()
            if lic else []
        )
        records.append({
            **item,
            "third_party_restrictions": lic.third_party_restrictions if lic else "",
            "territory_limitations": lic.territory_limitations if lic else "",
            "human_review_status": lic.human_review_status if lic else "unknown",
            "evidence": [
                {"type": e.evidence_type, "source_url": e.source_url, "text": e.evidence_text, "captured_at": e.captured_at.isoformat()}
                for e in evidences
            ],
        })
        credit_lines.append(f"- {item['title']}")
        if item["creator"]:
            credit_lines.append(f"  Creator: {item['creator']}")
        if item["source_organization"]:
            credit_lines.append(f"  Source: {item['source_organization']}")
        if item["original_url"]:
            credit_lines.append(f"  URL: {item['original_url']}")
        credit_lines.append(f"  Rights: {item['classification']} ({item['license_identifier']})")
        if item["attribution_text"]:
            credit_lines.append(f"  Credit: {item['attribution_text']}")
        if item["is_reconstructed_ai"]:
            credit_lines.append("  Notice: Contains AI-reconstructed/enhanced visual details (not unaltered original evidence).")
        credit_lines.append("")

    if not records:
        credit_lines.append("No third-party archival assets referenced in this export.")

    credits_path = output_dir / "Source_Credits.txt"
    license_report_path = output_dir / "License_Report.json"
    provenance_path = output_dir / "Provenance_Manifest.json"

    atomic_write_text(credits_path, "\n".join(credit_lines))
    atomic_write_json(license_report_path, {
        "schema_version": "1.0.0",
        "project_id": project.id,
        "project_name": project.name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "commercial_eligible": eligibility["eligible"],
        "cleared_assets": records,
        "violations": eligibility["violations"],
    })
    atomic_write_json(provenance_path, {
        "schema_version": "1.0.0",
        "project_id": project.id,
        "project_name": project.name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "assets": records,
        "ai_reconstruction_disclosures": [r["asset_id"] for r in records if r.get("is_reconstructed_ai")],
        "extra": extra_metadata or {},
    })

    return {
        "source_credits": str(credits_path),
        "license_report": str(license_report_path),
        "provenance_manifest": str(provenance_path),
    }
