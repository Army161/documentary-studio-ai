"""M16 Graphics and Financial Charts: Real Matplotlib/Pillow dark-theme charts with mandatory data provenance."""
from __future__ import annotations

import csv
import io
import time
from pathlib import Path
from typing import Any

import httpx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from backend.core.config import get_config
from backend.database.models import Graphic
from backend.security.subprocess_safe import run_safe_command

SUPPORTED_GRAPHIC_TYPES = {
    "line_chart",
    "bar_chart",
    "area_chart",
    "pie_chart",
    "comparison_table",
    "historical_timeline",
    "animated_number",
    "lower_third",
    "chapter_card",
    "citation_card",
    "quote_card",
    "educational_diagram",
    "infographic",
}

PUBLIC_ECONOMIC_DATA_CONNECTORS = {
    "us_treasury_fiscal_data": {
        "name": "US Treasury Fiscal Data API",
        "url": "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny",
        "requires_key": False,
    },
    "world_bank": {
        "name": "World Bank Open Data API",
        "url": "https://api.worldbank.org/v2/country/USA/indicator/FP.CPI.TOTL.ZG?format=json&per_page=10",
        "requires_key": False,
    },
    "fred": {"name": "Federal Reserve Economic Data (FRED)", "url": "https://api.stlouisfed.org/fred/series/observations", "requires_key": True},
    "bls": {"name": "Bureau of Labor Statistics (BLS)", "url": "https://api.bls.gov/publicAPI/v2/timeseries/data/", "requires_key": False},
    "bea": {"name": "Bureau of Economic Analysis (BEA)", "url": "https://apps.bea.gov/api/data", "requires_key": True},
    "us_census": {"name": "US Census Bureau API", "url": "https://api.census.gov/data", "requires_key": True},
    "sec_edgar": {"name": "SEC EDGAR Company Facts API", "url": "https://data.sec.gov/api/xbrl/companyfacts/", "requires_key": False},
}


def parse_csv_series(csv_text: str) -> dict[str, Any]:
    reader = csv.reader(io.StringIO(csv_text.strip()))
    rows = [r for r in reader if r]
    if len(rows) < 2:
        raise ValueError("CSV requires a header row and at least one data row.")
    labels: list[str] = []
    values: list[float] = []
    for row in rows[1:]:
        if len(row) >= 2:
            labels.append(row[0].strip())
            values.append(float(row[1].strip().replace(",", "").replace("$", "").replace("%", "")))
    return {"labels": labels, "values": values, "headers": rows[0]}


def fetch_public_economic_series(connector_id: str, timeout: float = 10.0) -> dict[str, Any]:
    """Attempt live retrieval from official public economic APIs; never fabricate fallback numbers."""
    info = PUBLIC_ECONOMIC_DATA_CONNECTORS.get(connector_id)
    if not info:
        raise ValueError(f"Unknown economic connector: {connector_id}")
    if info["requires_key"]:
        return {
            "connector_id": connector_id,
            "status": "API_KEY_REQUIRED",
            "message": f"{info['name']} requires a user-supplied free API key.",
            "labels": [],
            "values": [],
        }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
            r = client.get(info["url"])
            r.raise_for_status()
            payload = r.json()
            if connector_id == "world_bank" and isinstance(payload, list) and len(payload) > 1:
                pts = [p for p in payload[1] if p.get("value") is not None]
                pts.reverse()
                return {
                    "connector_id": connector_id,
                    "status": "OK",
                    "data_source": "World Bank Open Data (FP.CPI.TOTL.ZG — US CPI Inflation)",
                    "units": "Annual %",
                    "labels": [str(p["date"]) for p in pts],
                    "values": [round(float(p["value"]), 2) for p in pts],
                }
            if connector_id == "us_treasury_fiscal_data":
                rows = payload.get("data", [])[-10:]
                return {
                    "connector_id": connector_id,
                    "status": "OK",
                    "data_source": "US Treasury Fiscal Data — Debt to the Penny",
                    "units": "USD Trillions",
                    "labels": [str(row.get("record_date", "")) for row in rows],
                    "values": [round(float(row.get("tot_pub_debt_out_amt", 0)) / 1e12, 3) for row in rows],
                }
            return {"connector_id": connector_id, "status": "OK", "raw_keys": list(payload.keys())[:10]}
    except Exception as exc:
        return {
            "connector_id": connector_id,
            "status": "UNAVAILABLE",
            "message": f"Live API call unavailable ({exc}). Upload verified CSV/JSON data manually.",
            "labels": [],
            "values": [],
        }


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def generate_graphic(
    db: Session,
    *,
    project_id: str,
    graphic_type: str,
    title: str,
    data_source: str,
    date_range: str = "",
    units: str = "",
    last_updated: str = "",
    methodology: str = "",
    data: dict[str, Any] | None = None,
    style: dict[str, Any] | None = None,
    render_animation: bool = False,
) -> Graphic:
    """
    Generate a real high-DPI PNG (and optional animated MP4 clip) for financial charts or editorial cards.
    Enforces non-empty data_source so fabricated unattributed financial data is rejected.
    """
    if graphic_type not in SUPPORTED_GRAPHIC_TYPES:
        raise ValueError(f"Unsupported graphic_type '{graphic_type}'.")
    if not (data_source or "").strip():
        raise ValueError("Mandatory provenance error: 'data_source' must be provided for every factual graphic.")

    st = style or {}
    bg_color = st.get("background_color", "#0B1018")
    panel_color = st.get("panel_color", "#111827")
    accent = st.get("primary_color", "#38BDF8")
    secondary = st.get("secondary_color", "#6366F1")
    text_color = "#E5E7EB"
    muted = "#94A3B8"

    cfg = get_config()
    out_dir = cfg.subdir("graphics")
    ts_tag = int(time.time())
    png_path = out_dir / f"graphic_{project_id[:8]}_{graphic_type}_{ts_tag}.png"
    payload = data or {}

    if graphic_type in ("line_chart", "bar_chart", "area_chart", "pie_chart"):
        labels = payload.get("labels") or []
        values = payload.get("values") or []
        if not labels or not values or len(labels) != len(values):
            raise ValueError("Chart requires matching non-empty 'labels' and 'values' arrays.")
        fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=150)
        fig.patch.set_facecolor(bg_color)
        ax.set_facecolor(panel_color)

        if graphic_type == "line_chart":
            ax.plot(labels, values, color=accent, linewidth=3.0, marker="o", markersize=7)
        elif graphic_type == "area_chart":
            ax.plot(labels, values, color=accent, linewidth=2.5)
            ax.fill_between(range(len(labels)), values, color=accent, alpha=0.25)
            ax.set_xticks(range(len(labels)))
            ax.set_xticklabels(labels)
        elif graphic_type == "bar_chart":
            bars = ax.bar(labels, values, color=accent, edgecolor=secondary, linewidth=1.2)
            for b, v in zip(bars, values):
                ax.text(b.get_x() + b.get_width() / 2.0, b.get_height(), f"{v:g}", ha="center", va="bottom", color=text_color, fontsize=10)
        elif graphic_type == "pie_chart":
            palette = [accent, secondary, "#22C55E", "#F59E0B", "#EC4899", "#14B8A6"]
            ax.pie(values, labels=labels, autopct="%1.1f%%", colors=palette[: len(values)], textprops={"color": text_color})

        if graphic_type != "pie_chart":
            ax.grid(color="#263244", linestyle="--", linewidth=0.7, alpha=0.7)
            ax.tick_params(colors=text_color, labelsize=11)
            for spine in ax.spines.values():
                spine.set_color("#263244")
            if units:
                ax.set_ylabel(units, color=muted, fontsize=12)

        ax.set_title(title, color=text_color, fontsize=18, fontweight="bold", pad=16)
        footer = f"Source: {data_source}"
        if date_range:
            footer += f"  |  Period: {date_range}"
        if units:
            footer += f"  |  Units: {units}"
        if last_updated:
            footer += f"  |  Updated: {last_updated}"
        fig.text(0.02, 0.02, footer, color=muted, fontsize=9)
        plt.tight_layout(rect=(0.0, 0.05, 1.0, 1.0))
        fig.savefig(png_path, facecolor=fig.get_facecolor())
        plt.close(fig)
    else:
        # Render crisp 1920x1080 editorial card via Pillow
        img = Image.new("RGBA", (1920, 1080), bg_color)
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([(120, 120), (1800, 960)], radius=24, fill=panel_color, outline="#263244", width=3)
        draw.rectangle([(120, 120), (1800, 134)], fill=accent)

        f_title = _load_font(56)
        f_body = _load_font(34)
        f_meta = _load_font(24)

        draw.text((180, 190), title[:80], fill=text_color, font=f_title)
        body_text = str(payload.get("subtitle") or payload.get("body") or payload.get("value") or "")
        if graphic_type == "comparison_table" and payload.get("rows"):
            y = 300
            for row in payload["rows"][:8]:
                line = "   |   ".join(str(cell) for cell in row)
                draw.text((180, y), line[:95], fill=text_color, font=f_body)
                y += 64
        else:
            draw.text((180, 320), body_text[:180], fill="#CBD5E1", font=f_body)

        footer = f"Source: {data_source}" + (f" | {date_range}" if date_range else "")
        draw.text((180, 880), footer[:110], fill=muted, font=f_meta)
        img.convert("RGB").save(png_path)

    video_path_str: str | None = None
    if render_animation and png_path.exists():
        mp4_path = png_path.with_suffix(".mp4")
        res = run_safe_command(
            "ffmpeg",
            [
                "-y",
                "-loop", "1",
                "-i", str(png_path),
                "-t", "4",
                "-vf", "scale=1920:1080,fade=t=in:st=0:d=0.4,fade=t=out:st=3.5:d=0.4",
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-r", "30",
                str(mp4_path),
            ],
            timeout=60,
        )
        if res.returncode == 0 and mp4_path.exists():
            video_path_str = str(mp4_path)

    graphic = Graphic(
        project_id=project_id,
        graphic_type=graphic_type,
        title=title,
        data_source=data_source,
        date_range=date_range,
        units=units,
        last_updated=last_updated,
        methodology=methodology,
        data_json=payload,
        style_json=st,
        image_path=str(png_path),
        video_path=video_path_str,
    )
    db.add(graphic)
    db.commit()
    db.refresh(graphic)
    return graphic
