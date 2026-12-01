"""M17 Channel Branding: Multi-kit brand management and JSON import/export preserving archival attribution."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.database.models import BrandKit


def create_brand_kit(
    db: Session,
    *,
    channel_name: str,
    primary_color: str = "#38BDF8",
    secondary_color: str = "#6366F1",
    accent_color: str = "#22C55E",
    background_color: str = "#0B1018",
    font_family: str = "DejaVu Sans",
    watermark_text: str | None = None,
    attribution_style: str = "bottom_left_subtle",
    logo_path: str | None = None,
    config: dict[str, Any] | None = None,
) -> BrandKit:
    kit = BrandKit(
        channel_name=channel_name,
        logo_path=logo_path,
        primary_color=primary_color,
        secondary_color=secondary_color,
        accent_color=accent_color,
        background_color=background_color,
        font_family=font_family,
        watermark_text=watermark_text if watermark_text is not None else channel_name,
        attribution_style=attribution_style,
        config_json={
            "preserve_third_party_attribution": True,
            "ownership_notice": "Channel branding identifies the original documentary edition and does not claim copyright over underlying public-domain or licensed third-party archival footage.",
            **(config or {}),
        },
    )
    db.add(kit)
    db.commit()
    db.refresh(kit)
    return kit


def export_brand_kit_dict(kit: BrandKit) -> dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "channel_name": kit.channel_name,
        "primary_color": kit.primary_color,
        "secondary_color": kit.secondary_color,
        "accent_color": kit.accent_color,
        "background_color": kit.background_color,
        "font_family": kit.font_family,
        "watermark_text": kit.watermark_text,
        "attribution_style": kit.attribution_style,
        "config": kit.config_json,
    }
