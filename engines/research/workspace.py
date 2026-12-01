"""M11 Research and Factual Verification Workspace with claim classification and prompt-injection defense."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy.orm import Session

from backend.database.models import ResearchClaim, ResearchSource
from backend.security.prompt_defense import detect_prompt_injection, sanitize_untrusted_text

AUTHORITATIVE_DOMAINS = (
    ".gov",
    ".edu",
    "federalreserve.gov",
    "fdic.gov",
    "ssa.gov",
    "medicare.gov",
    "cms.gov",
    "sec.gov",
    "bls.gov",
    "bea.gov",
    "census.gov",
    "treasury.gov",
    "ftc.gov",
    "consumerfinance.gov",
    "nih.gov",
    "nist.gov",
    "nasa.gov",
    "loc.gov",
    "archives.gov",
    "worldbank.org",
)

VALID_CLAIM_STATUSES = {"verified", "disputed", "inferred", "outdated", "unverified"}


def evaluate_authority_tier(url: str, publisher: str = "") -> str:
    host = (urlparse(url).hostname or "").lower()
    combined = f"{host} {publisher.lower()}"
    if any(dom in combined for dom in AUTHORITATIVE_DOMAINS):
        return "authoritative_primary"
    if host:
        return "secondary_web"
    return "manual_reference"


def add_research_source(
    db: Session,
    *,
    project_id: str,
    title: str,
    url: str = "",
    publisher: str = "",
    publication_date: str = "",
    excerpt: str = "",
    fetch_live: bool = False,
) -> ResearchSource:
    """Ingest a research source, scan for prompt-injection payloads, and classify authority tier."""
    raw_excerpt = excerpt
    if fetch_live and url.startswith(("http://", "https://")):
        parsed = urlparse(url)
        if parsed.hostname in ("127.0.0.1", "localhost", "::1"):
            raise PermissionError("Localhost URL fetching is blocked for external research sources.")
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
                r = client.get(url)
                r.raise_for_status()
                # Strip HTML tags minimally for plain-text excerpt
                text_only = re.sub(r"<[^>]+>", " ", r.text)
                text_only = re.sub(r"\s+", " ", text_only).strip()
                raw_excerpt = (excerpt + "\n" + text_only[:3000]).strip()
        except Exception as exc:
            raw_excerpt = (excerpt + f"\n[Live fetch unavailable: {exc}]").strip()

    injections = detect_prompt_injection(raw_excerpt) + detect_prompt_injection(title)
    safe_excerpt = sanitize_untrusted_text(raw_excerpt, 8000)
    safe_title = sanitize_untrusted_text(title, 400)

    src = ResearchSource(
        project_id=project_id,
        title=safe_title,
        url=url,
        publisher=sanitize_untrusted_text(publisher, 200),
        authority_tier=evaluate_authority_tier(url, publisher),
        publication_date=publication_date,
        access_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        excerpt=safe_excerpt,
        sanitized_notes="Prompt-injection patterns detected and neutralized." if injections else "Sanitized as untrusted data.",
        prompt_injection_flagged=bool(injections),
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return src


def add_research_claim(
    db: Session,
    *,
    project_id: str,
    claim_text: str,
    source_id: str | None = None,
    verification_status: str = "unverified",
    evidence_excerpt: str = "",
    reviewer_notes: str = "",
) -> ResearchClaim:
    if verification_status not in VALID_CLAIM_STATUSES:
        raise ValueError(f"Invalid claim status '{verification_status}'. Valid: {sorted(VALID_CLAIM_STATUSES)}")

    # Enforce strict policy: cannot mark verified without a linked source or evidence excerpt
    effective_status = verification_status
    notes = reviewer_notes
    outdated = False
    if verification_status == "verified" and not source_id and not evidence_excerpt.strip():
        effective_status = "unverified"
        notes = (notes + " Downgraded to unverified: verified claims require supporting source evidence.").strip()

    if source_id:
        src = db.get(ResearchSource, source_id)
        if src and src.publication_date:
            m = re.search(r"(19|20)\d{2}", src.publication_date)
            if m and int(m.group(0)) <= datetime.now(timezone.utc).year - 5:
                outdated = True

    # Detect potential contradictions with existing project claims sharing key numbers/terms
    contradiction_notes = ""
    existing = db.query(ResearchClaim).filter(ResearchClaim.project_id == project_id).all()
    new_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", claim_text))
    new_words = set(re.findall(r"[a-z]{5,}", claim_text.lower()))
    for prev in existing:
        prev_words = set(re.findall(r"[a-z]{5,}", prev.claim_text.lower()))
        prev_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", prev.claim_text))
        if len(new_words & prev_words) >= 3 and new_nums and prev_nums and new_nums != prev_nums:
            contradiction_notes = f"Numeric discrepancy detected vs claim {prev.id[:8]} ('{prev.claim_text[:80]}...')."
            break

    claim = ResearchClaim(
        project_id=project_id,
        source_id=source_id,
        claim_text=sanitize_untrusted_text(claim_text, 2000),
        verification_status=effective_status,
        evidence_excerpt=sanitize_untrusted_text(evidence_excerpt, 2000),
        contradiction_notes=contradiction_notes,
        outdated_warning=outdated,
        reviewer_notes=notes,
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)
    return claim


def audit_project_research(db: Session, project_id: str) -> dict[str, Any]:
    sources = db.query(ResearchSource).filter(ResearchSource.project_id == project_id).all()
    claims = db.query(ResearchClaim).filter(ResearchClaim.project_id == project_id).all()
    counts = {s: 0 for s in VALID_CLAIM_STATUSES}
    for c in claims:
        counts[c.verification_status] = counts.get(c.verification_status, 0) + 1
    unsupported = [c.id for c in claims if c.verification_status in ("unverified", "disputed")]
    outdated = [c.id for c in claims if c.outdated_warning]
    contradictions = [c.id for c in claims if c.contradiction_notes]
    return {
        "source_count": len(sources),
        "authoritative_source_count": sum(1 for s in sources if s.authority_tier == "authoritative_primary"),
        "claim_count": len(claims),
        "status_breakdown": counts,
        "unsupported_claim_ids": unsupported,
        "outdated_claim_ids": outdated,
        "contradiction_claim_ids": contradictions,
        "ready_for_factual_narration": len(unsupported) == 0,
    }
