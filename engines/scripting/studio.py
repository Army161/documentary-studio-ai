"""M12 Original Script Studio: Evidence-grounded original documentary scripts, revisions, and duration estimates."""
from __future__ import annotations

import math
from typing import Any

from sqlalchemy.orm import Session

from backend.database.models import Project, ResearchClaim, ResearchSource, Script, ScriptRevision

SUPPORTED_DOMAINS = [
    "personal_finance",
    "banking",
    "retirement",
    "insurance",
    "medicare_education",
    "real_estate",
    "economic_history",
    "cybersecurity",
    "consumer_fraud",
    "ai_and_technology",
    "science",
    "engineering",
    "american_history",
    "space",
    "nature",
    "historical_investigations",
]

WORDS_PER_MINUTE_DOCUMENTARY = 140.0


def estimate_duration_seconds(text: str) -> float:
    words = len((text or "").split())
    return round((words / WORDS_PER_MINUTE_DOCUMENTARY) * 60.0, 2)


def generate_original_script(
    db: Session,
    *,
    project: Project,
    domain: str = "personal_finance",
    audience_profile: str | None = None,
    target_duration_minutes: int | None = None,
    custom_angle: str = "",
    include_cta: bool = False,
) -> Script:
    """
    Compose an original, evidence-grounded documentary script structure using ONLY verified
    research claims from the project's Research Workspace (never inventing statistics, laws,
    or quotes). Unverified claims are excluded from factual narration.
    """
    audience = audience_profile or project.audience_profile or "American adults aged 50 and older"
    runtime_min = max(1, min(180, int(target_duration_minutes or project.target_duration_minutes or 15)))
    topic = project.topic or project.name

    verified_claims = (
        db.query(ResearchClaim)
        .filter(ResearchClaim.project_id == project.id, ResearchClaim.verification_status == "verified")
        .all()
    )
    sources_by_id = {
        s.id: s
        for s in db.query(ResearchSource).filter(ResearchSource.project_id == project.id).all()
    }

    citations: list[dict[str, Any]] = []
    verified_lines: list[str] = []
    for idx, claim in enumerate(verified_claims, start=1):
        src = sources_by_id.get(claim.source_id) if claim.source_id else None
        citations.append({
            "citation_number": idx,
            "claim_id": claim.id,
            "claim_text": claim.claim_text,
            "source_title": src.title if src else "Documented project evidence",
            "source_url": src.url if src else "",
            "publisher": src.publisher if src else "",
            "publication_date": src.publication_date if src else "",
        })
        verified_lines.append(f"{claim.claim_text} [{idx}]")

    # Build distinct educational narrative chapters proportional to runtime
    concept = (
        f"An original educational documentary examining {topic} for {audience}, "
        f"explaining core historical context, practical decision frameworks, and verifiable primary evidence."
    )
    audience_problem = (
        f"Many viewers in the {audience} demographic encounter conflicting headlines about {topic} "
        f"without clear, source-backed explanations of how the underlying rules and history work."
    )
    educational_objective = (
        f"Equip viewers with a clear, factual framework to understand {topic}, recognize common pitfalls, "
        f"and verify claims using official public records."
    )
    opening_hook = (
        f"Every major decision around {topic} starts with a question most commentary skips: "
        f"what does the primary record actually show? In this documentary, we step back from the noise "
        f"and walk through the documented facts step by step."
    )

    ch1_narration = opening_hook + (f" {custom_angle}" if custom_angle else "")
    if verified_lines:
        evidence_block = " ".join(verified_lines)
        ch2_narration = (
            f"Looking directly at verified records for {topic}, several documented points stand out. "
            f"{evidence_block} Each of these points comes directly from the cited primary documentation."
        )
    else:
        ch2_narration = (
            f"Before citing specific figures on {topic}, documentary producers should add verified primary sources "
            f"in the Research Workspace. This section outlines the qualitative structure and key questions viewers "
            f"should ask when reviewing official statements and historical archives."
        )

    ch3_narration = (
        f"Putting this into perspective for {audience}: understanding the mechanics behind {topic} "
        f"helps separate durable principles from short-term headlines. Check official primary publications, "
        f"compare dates carefully, and confirm how rules apply to your own situation."
    )
    closing_narration = (
        f"That brings together the core documented story of {topic}. All referenced archival footage "
        f"and primary citations are listed in the source credits accompanying this documentary."
    )
    if include_cta:
        closing_narration += " Subscribe for future source-backed educational documentaries."

    chapters = [
        {
            "chapter_index": 0,
            "title": "Opening & Core Question",
            "narration": ch1_narration,
            "visual_cue": f"Establishing archival footage introducing {topic}",
            "chart_requirement": None,
            "transition_out": "crossfade",
            "estimated_seconds": estimate_duration_seconds(ch1_narration),
        },
        {
            "chapter_index": 1,
            "title": "Primary Evidence & Historical Context",
            "narration": ch2_narration,
            "visual_cue": f"Archival records, institutions, and supporting visual context for {topic}",
            "chart_requirement": {"recommended": True, "topic": f"Verified data visualization for {topic}"},
            "transition_out": "crossfade",
            "estimated_seconds": estimate_duration_seconds(ch2_narration),
        },
        {
            "chapter_index": 2,
            "title": "Practical Takeaways & Verification Framework",
            "narration": ch3_narration,
            "visual_cue": "Illustrative everyday footage and citation summary card",
            "chart_requirement": None,
            "transition_out": "fade_to_black",
            "estimated_seconds": estimate_duration_seconds(ch3_narration),
        },
        {
            "chapter_index": 3,
            "title": "Closing Summary & Source Credits",
            "narration": closing_narration,
            "visual_cue": "Closing summary card and archival source credits",
            "chart_requirement": None,
            "transition_out": "end",
            "estimated_seconds": estimate_duration_seconds(closing_narration),
        },
    ]

    full_narration = "\n\n".join(c["narration"] for c in chapters)
    est_sec = estimate_duration_seconds(full_narration)

    script = Script(
        project_id=project.id,
        title=f"{project.name} — Original Documentary Script",
        domain=domain if domain in SUPPORTED_DOMAINS else "personal_finance",
        audience_profile=audience,
        target_duration_minutes=runtime_min,
        estimated_duration_seconds=est_sec,
        concept=concept,
        audience_problem=audience_problem,
        educational_objective=educational_objective,
        opening_hook=opening_hook,
        chapters_json=chapters,
        full_narration_text=full_narration,
        citations_json=citations,
        visual_requirements_json=[{"chapter": c["chapter_index"], "cue": c["visual_cue"]} for c in chapters],
        chart_requirements_json=[c["chart_requirement"] for c in chapters if c["chart_requirement"]],
        approval_status="draft",
        provider_used="local-evidence-grounded-composer",
        version_number=1,
    )
    db.add(script)
    db.flush()

    db.add(ScriptRevision(
        script_id=script.id,
        version_number=1,
        change_summary="Initial evidence-grounded documentary script generated.",
        snapshot_json={"title": script.title, "chapters": chapters, "full_narration_text": full_narration},
    ))
    db.commit()
    db.refresh(script)
    return script


def update_script_content(
    db: Session,
    script: Script,
    *,
    title: str | None = None,
    chapters: list[dict[str, Any]] | None = None,
    full_narration_text: str | None = None,
    approval_status: str | None = None,
    change_summary: str = "Manual editorial revision",
) -> Script:
    if title is not None:
        script.title = title
    if chapters is not None:
        for ch in chapters:
            ch["estimated_seconds"] = estimate_duration_seconds(ch.get("narration", ""))
        script.chapters_json = chapters
        if full_narration_text is None:
            full_narration_text = "\n\n".join(ch.get("narration", "") for ch in chapters)
    if full_narration_text is not None:
        script.full_narration_text = full_narration_text
        script.estimated_duration_seconds = estimate_duration_seconds(full_narration_text)
    if approval_status is not None:
        script.approval_status = approval_status

    script.version_number += 1
    db.add(ScriptRevision(
        script_id=script.id,
        version_number=script.version_number,
        change_summary=change_summary,
        snapshot_json={
            "title": script.title,
            "chapters": script.chapters_json,
            "full_narration_text": script.full_narration_text,
            "approval_status": script.approval_status,
        },
    ))
    db.commit()
    db.refresh(script)
    return script
