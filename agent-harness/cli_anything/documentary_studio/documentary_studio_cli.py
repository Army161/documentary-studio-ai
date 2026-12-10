"""CLI-Anything agent-native Click CLI & interactive REPL for Documentary Studio AI."""
from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path
from typing import Any

import click

from cli_anything.documentary_studio import __version__
from cli_anything.documentary_studio.core.session import CliSession
from cli_anything.documentary_studio.utils.dsai_backend import model_to_dict, open_backend_session
from cli_anything.documentary_studio.utils.repl_skin import ReplSkin


def _emit(ctx: click.Context, payload: Any, human_fn=None) -> None:
    if ctx.obj.get("json_mode"):
        click.echo(json.dumps(payload, indent=2, default=str))
    elif human_fn is not None:
        human_fn(payload)
    else:
        click.echo(json.dumps(payload, indent=2, default=str))


def _resolve_project_id(ctx: click.Context, project_id: str | None) -> str:
    pid = project_id or ctx.obj["session"].project_id
    if not pid:
        raise click.ClickException("No project specified. Pass --project-id or run 'project use <id>' first.")
    return pid


@click.group(invoke_without_command=True)
@click.option("--json", "json_mode", is_flag=True, help="Output machine-readable JSON for AI agent consumption.")
@click.version_option(__version__, prog_name="cli-anything-documentary-studio")
@click.pass_context
def cli(ctx: click.Context, json_mode: bool) -> None:
    """Documentary Studio AI — CLI-Anything agent-native documentary production harness."""
    ctx.ensure_object(dict)
    ctx.obj["json_mode"] = json_mode
    ctx.obj["session"] = CliSession()
    ctx.obj["skin"] = ReplSkin("documentary-studio", version=__version__)
    if ctx.invoked_subcommand is None:
        ctx.invoke(repl)


# ---------------------------------------------------------------------------
# System & Diagnostics
# ---------------------------------------------------------------------------
@cli.group()
def system() -> None:
    """Inspect host hardware, FFmpeg encoders, disk space, and economics."""


@system.command("health")
@click.pass_context
def system_health(ctx: click.Context) -> None:
    """Probe real host hardware, disk capacity, binaries, and AI provider status."""
    with open_backend_session() as db:
        from backend.core.config import get_config, probe_hardware
        from backend.services.ai_providers import detect_providers

        payload = {
            "status": "OK",
            "version": __version__,
            "hardware": probe_hardware(),
            "disk": get_config().disk_status(),
            "ai_providers": detect_providers(db),
        }

    def _human(d: dict[str, Any]) -> None:
        skin: ReplSkin = ctx.obj["skin"]
        hw = d["hardware"]
        skin.info(f"Documentary Studio AI v{d['version']} — Host Diagnostics")
        skin.status("OS / Arch", f"{hw['os']} ({hw['architecture']})")
        skin.status("CPU / RAM", f"{hw['cpu_count_logical']} cores / {hw['ram_available_gb']} of {hw['ram_total_gb']} GB free")
        skin.status("GPU", hw["gpu"]["model"] if hw["gpu"]["detected"] else "None (CPU-only)")
        skin.status("Binaries", f"ffmpeg={hw['ffmpeg_available']} ffprobe={hw['ffprobe_available']} tesseract={hw['tesseract_available']} espeak={hw['espeak_available']}")
        skin.status("Storage", f"{d['disk']['free_gb']} GB free @ {d['disk']['storage_root']}")

    _emit(ctx, payload, _human)


@system.command("economics")
@click.pass_context
def system_economics(ctx: click.Context) -> None:
    """Report real measured production throughput vs. editable economic assumptions."""
    with open_backend_session() as db:
        from engines.economics.telemetry import compute_production_economics
        payload = compute_production_economics(db)
    _emit(ctx, payload)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
@cli.group()
def project() -> None:
    """Create, list, and select documentary projects."""


@project.command("create")
@click.option("--name", required=True, help="Documentary project title.")
@click.option("--topic", default="", help="Editorial topic.")
@click.option("--audience", default="American adults aged 50 and older", help="Target audience profile.")
@click.option("--duration", "target_duration_minutes", default=15, type=int, help="Target runtime in minutes (8-180).")
@click.option("--resolution", default="1080p", help="Target export resolution (720p, 1080p, 1440p, 4K).")
@click.pass_context
def project_create(ctx: click.Context, name: str, topic: str, audience: str, target_duration_minutes: int, resolution: str) -> None:
    """Create a new documentary project and make it active in the CLI session."""
    with open_backend_session() as db:
        from backend.database.models import Project
        proj = Project(
            name=name,
            topic=topic,
            audience_profile=audience,
            target_duration_minutes=target_duration_minutes,
            target_resolution=resolution,
        )
        db.add(proj)
        db.commit()
        db.refresh(proj)
        data = model_to_dict(proj)
    ctx.obj["session"].set_project(data["id"], data["name"])
    _emit(ctx, data, lambda d: ctx.obj["skin"].success(f"Created & selected project '{d['name']}' ({d['id']})"))


@project.command("list")
@click.pass_context
def project_list(ctx: click.Context) -> None:
    """List all persisted documentary projects."""
    with open_backend_session() as db:
        from backend.database.models import Project
        rows = [model_to_dict(p) for p in db.query(Project).order_by(Project.updated_at.desc()).all()]

    def _human(items: list[dict[str, Any]]) -> None:
        if not items:
            ctx.obj["skin"].info("No projects created yet.")
            return
        ctx.obj["skin"].table(
            ["ID", "Name", "Duration", "Resolution", "Status"],
            [[i["id"][:8], i["name"], f"{i['target_duration_minutes']}m", i["target_resolution"], i["status"]] for i in items],
        )

    _emit(ctx, {"projects": rows, "count": len(rows)}, lambda d: _human(d["projects"]))


@project.command("use")
@click.argument("project_id")
@click.pass_context
def project_use(ctx: click.Context, project_id: str) -> None:
    """Select an active project for subsequent CLI commands."""
    with open_backend_session() as db:
        from backend.database.models import Project
        proj = db.get(Project, project_id)
        if not proj:
            raise click.ClickException(f"Project '{project_id}' not found.")
        ctx.obj["session"].set_project(proj.id, proj.name)
        data = {"active_project_id": proj.id, "active_project_name": proj.name}
    _emit(ctx, data, lambda d: ctx.obj["skin"].success(f"Active project set to '{d['active_project_name']}' ({d['active_project_id']})"))


# ---------------------------------------------------------------------------
# M01 Discovery, M02 Media, M03 Rights
# ---------------------------------------------------------------------------
@cli.group()
def discover() -> None:
    """Search verified public-domain archives (Internet Archive, Prelinger, NASA, Wikimedia)."""


@discover.command("search")
@click.option("--connector", default="internet_archive", help="Archive connector ID.")
@click.option("--query", required=True, help="Search keywords.")
@click.option("--rows", default=10, type=int, help="Max results per page.")
@click.pass_context
def discover_search(ctx: click.Context, connector: str, query: str, rows: int) -> None:
    """Query a real public archive connector without fabricating results."""
    with open_backend_session():
        from engines.discovery.connectors import unified_search
        res = unified_search(connector, query, rows=rows)
    _emit(ctx, res)


@cli.group()
def media() -> None:
    """Import, probe, and list nondestructive media assets."""


@media.command("import")
@click.argument("source_path")
@click.option("--project-id", default=None)
@click.option("--title", default=None)
@click.option("--classification", default="RIGHTS_UNKNOWN", help="Initial M03 rights classification.")
@click.option("--source-org", default="Local CLI Import")
@click.pass_context
def media_import(ctx: click.Context, source_path: str, project_id: str | None, title: str | None, classification: str, source_org: str) -> None:
    """Import a local video/audio file with real FFprobe metadata, SHA-256 hash, and thumbnail."""
    pid = _resolve_project_id(ctx, project_id)
    with open_backend_session() as db:
        from engines.downloads.importer import import_local_media
        asset, is_dup = import_local_media(
            db,
            source_path=source_path,
            project_id=pid,
            title=title,
            source_organization=source_org,
            classification=classification,
        )
        payload = {"asset": model_to_dict(asset), "is_duplicate": is_dup}
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Imported '{d['asset']['title']}' ({d['asset']['id']}) sha256={d['asset']['sha256'][:12]}"))


@media.command("list")
@click.option("--project-id", default=None)
@click.pass_context
def media_list(ctx: click.Context, project_id: str | None) -> None:
    """List imported media assets."""
    pid = project_id or ctx.obj["session"].project_id
    with open_backend_session() as db:
        from backend.database.models import MediaAsset
        q = db.query(MediaAsset)
        if pid:
            q = q.filter(MediaAsset.project_id == pid)
        assets = [model_to_dict(a) for a in q.order_by(MediaAsset.created_at.desc()).all()]
    _emit(ctx, {"assets": assets, "count": len(assets)})


@cli.group()
def rights() -> None:
    """Manage 11-tier Rights & Provenance Registry clearances."""


@rights.command("set")
@click.argument("asset_id")
@click.option("--classification", required=True, help="e.g. VERIFIED_PUBLIC_DOMAIN, VERIFIED_CC0, USER_OWNED, RESTRICTED")
@click.option("--review-status", default="approved")
@click.option("--evidence", default="Reviewed via CLI-Anything harness")
@click.pass_context
def rights_set(ctx: click.Context, asset_id: str, classification: str, review_status: str, evidence: str) -> None:
    """Update an asset's rights classification and record provenance evidence."""
    with open_backend_session() as db:
        from engines.licensing.registry import update_license_record
        lic = update_license_record(
            db,
            asset_id=asset_id,
            classification=classification,
            human_review_status=review_status,
            evidence_text=evidence,
        )
        payload = model_to_dict(lic)
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Rights updated: {d['classification']} ({d['human_review_status']})"))


# ---------------------------------------------------------------------------
# M05 Restoration, M09 Transcription, M10 Scenes
# ---------------------------------------------------------------------------
@cli.command("restore")
@click.argument("asset_id")
@click.option("--preset", default="government_archive", help="Restoration preset.")
@click.pass_context
def restore_cmd(ctx: click.Context, asset_id: str, preset: str) -> None:
    """Run real FFmpeg video restoration on an asset."""
    with open_backend_session() as db:
        from backend.database.models import MediaAsset
        from engines.restoration.processor import restore_video_asset
        asset = db.get(MediaAsset, asset_id)
        if not asset:
            raise click.ClickException(f"Asset '{asset_id}' not found.")
        res = restore_video_asset(asset, preset=preset)
    _emit(ctx, res, lambda d: ctx.obj["skin"].success(f"Restored -> {d['output_path']} ({d['restoration_fps']} fps)"))


@cli.command("transcribe")
@click.argument("asset_id")
@click.option("--model", "model_name", default="tiny.en")
@click.option("--language", default="en")
@click.pass_context
def transcribe_cmd(ctx: click.Context, asset_id: str, model_name: str, language: str) -> None:
    """Transcribe an audio/video asset via real Faster Whisper exporting TXT/JSON/SRT/VTT/ASS."""
    with open_backend_session() as db:
        from backend.database.models import MediaAsset
        from engines.transcription.whisper_engine import transcribe_asset
        asset = db.get(MediaAsset, asset_id)
        if not asset:
            raise click.ClickException(f"Asset '{asset_id}' not found.")
        tr = transcribe_asset(db, asset, model_name=model_name, language=language)
        payload = model_to_dict(tr)
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Transcribed ({d['processing_seconds']}s): {d['full_text'][:120]}"))


@cli.group()
def scenes() -> None:
    """Detect shot boundaries and run natural-language semantic footage search."""


@scenes.command("detect")
@click.argument("asset_id")
@click.pass_context
def scenes_detect(ctx: click.Context, asset_id: str) -> None:
    """Run PySceneDetect + OpenCV + OCR + local semantic indexing."""
    with open_backend_session() as db:
        from backend.database.models import MediaAsset
        from engines.scene_detection.analyzer import detect_and_index_scenes
        asset = db.get(MediaAsset, asset_id)
        if not asset:
            raise click.ClickException(f"Asset '{asset_id}' not found.")
        items = [model_to_dict(s) for s in detect_and_index_scenes(db, asset)]
    _emit(ctx, {"scenes": items, "count": len(items)}, lambda d: ctx.obj["skin"].success(f"Detected & indexed {d['count']} scenes."))


@scenes.command("search")
@click.argument("query")
@click.option("--project-id", default=None)
@click.option("--eligible-only", is_flag=True, default=False)
@click.pass_context
def scenes_search(ctx: click.Context, query: str, project_id: str | None, eligible_only: bool) -> None:
    """Search indexed scenes using natural language."""
    pid = project_id or ctx.obj["session"].project_id
    with open_backend_session() as db:
        from engines.semantic_search.indexer import semantic_search_scenes
        results = semantic_search_scenes(db, query, project_id=pid, only_commercial_eligible=eligible_only)
    _emit(ctx, {"query": query, "results": results, "count": len(results)})


# ---------------------------------------------------------------------------
# M11 Research, M12 Script, M13 Narration, M15 Timeline, M16 Graphics, M21 Render, M22 QC, M23 Models
# ---------------------------------------------------------------------------
@cli.group()
def research() -> None:
    """Manage verified primary sources and audited claims."""


@research.command("add-source")
@click.option("--project-id", default=None)
@click.option("--title", required=True)
@click.option("--url", default="")
@click.option("--publisher", default="")
@click.option("--excerpt", default="")
@click.pass_context
def research_add_source(ctx: click.Context, project_id: str | None, title: str, url: str, publisher: str, excerpt: str) -> None:
    pid = _resolve_project_id(ctx, project_id)
    with open_backend_session() as db:
        from engines.research.workspace import add_research_source
        src = add_research_source(db, project_id=pid, title=title, url=url, publisher=publisher, excerpt=excerpt)
        payload = model_to_dict(src)
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Added source '{d['title']}' ({d['authority_tier']})"))


@research.command("add-claim")
@click.option("--project-id", default=None)
@click.option("--source-id", default=None)
@click.option("--text", "claim_text", required=True)
@click.option("--status", "verification_status", default="verified")
@click.option("--excerpt", default="Documented in linked primary source")
@click.pass_context
def research_add_claim(ctx: click.Context, project_id: str | None, source_id: str | None, claim_text: str, verification_status: str, excerpt: str) -> None:
    pid = _resolve_project_id(ctx, project_id)
    with open_backend_session() as db:
        from engines.research.workspace import add_research_claim
        cl = add_research_claim(db, project_id=pid, source_id=source_id, claim_text=claim_text, verification_status=verification_status, evidence_excerpt=excerpt)
        payload = model_to_dict(cl)
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Recorded claim ({d['verification_status']}): {d['id']}"))


@cli.group()
def script() -> None:
    """Generate and approve evidence-grounded original documentary scripts."""


@script.command("generate")
@click.option("--project-id", default=None)
@click.option("--domain", default="personal_finance")
@click.option("--duration", "target_duration_minutes", default=15, type=int)
@click.option("--approve", is_flag=True, default=False)
@click.pass_context
def script_generate(ctx: click.Context, project_id: str | None, domain: str, target_duration_minutes: int, approve: bool) -> None:
    pid = _resolve_project_id(ctx, project_id)
    with open_backend_session() as db:
        from backend.database.models import Project
        from engines.scripting.studio import generate_original_script, update_script_content
        proj = db.get(Project, pid)
        if not proj:
            raise click.ClickException(f"Project '{pid}' not found.")
        sc = generate_original_script(db, project=proj, domain=domain, target_duration_minutes=target_duration_minutes)
        if approve:
            sc = update_script_content(db, sc, approval_status="approved", change_summary="Approved via CLI")
        payload = model_to_dict(sc)
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Generated script '{d['title']}' ({d['id']}, status={d['approval_status']})"))


@cli.group()
def narration() -> None:
    """Synthesize local normalized narration WAVs from a script or line."""


@narration.command("synthesize")
@click.option("--project-id", default=None)
@click.option("--script-id", default=None)
@click.option("--text", default=None)
@click.option("--voice", default="en-us")
@click.option("--speed", default=1.05, type=float)
@click.pass_context
def narration_synthesize(ctx: click.Context, project_id: str | None, script_id: str | None, text: str | None, voice: str, speed: float) -> None:
    pid = _resolve_project_id(ctx, project_id)
    with open_backend_session() as db:
        from backend.database.models import Script
        from engines.narration.tts_engine import synthesize_narration_segment, synthesize_script_narration
        if script_id and not text:
            sc = db.get(Script, script_id)
            if not sc:
                raise click.ClickException(f"Script '{script_id}' not found.")
            segs = [model_to_dict(s) for s in synthesize_script_narration(db, sc, voice_id=voice, speed=speed)]
        else:
            seg = synthesize_narration_segment(db, project_id=pid, script_id=script_id, text=text or "Documentary narration segment.", voice_id=voice, speed=speed)
            segs = [model_to_dict(seg)]
    _emit(ctx, {"segments": segs, "count": len(segs)}, lambda d: ctx.obj["skin"].success(f"Synthesized {d['count']} narration WAV segment(s)."))


@cli.group()
def timeline() -> None:
    """Auto-assemble and inspect 11-track nondestructive timelines."""


@timeline.command("assemble")
@click.option("--project-id", default=None)
@click.option("--script-id", required=True)
@click.option("--name", default=None)
@click.pass_context
def timeline_assemble(ctx: click.Context, project_id: str | None, script_id: str, name: str | None) -> None:
    pid = _resolve_project_id(ctx, project_id)
    with open_backend_session() as db:
        from backend.database.models import Script
        from engines.editing.timeline_engine import auto_assemble_timeline
        sc = db.get(Script, script_id)
        if not sc:
            raise click.ClickException(f"Script '{script_id}' not found.")
        tl = auto_assemble_timeline(db, project_id=pid, script=sc, name=name)
        payload = model_to_dict(tl)
    ctx.obj["session"].set_timeline(payload["id"])
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Assembled 11-track timeline '{d['name']}' ({d['id']}, {d['duration_seconds']}s)"))


@cli.group()
def render() -> None:
    """Render real FFprobe-validated documentary MP4 exports with provenance & QC."""


@render.command("export")
@click.option("--project-id", default=None)
@click.option("--timeline-id", default=None)
@click.option("--preset", default="youtube_720p_fast")
@click.option("--title", default=None)
@click.pass_context
def render_export(ctx: click.Context, project_id: str | None, timeline_id: str | None, preset: str, title: str | None) -> None:
    """Compile the multitrack timeline into a real playable documentary MP4 + complete export package."""
    pid = _resolve_project_id(ctx, project_id)
    tid = timeline_id or ctx.obj["session"].timeline_id
    if not tid:
        raise click.ClickException("No timeline specified. Pass --timeline-id or run 'timeline assemble' first.")
    with open_backend_session() as db:
        from backend.database.models import Project, Timeline
        from engines.rendering.renderer import render_documentary_export
        proj = db.get(Project, pid)
        tl = db.get(Timeline, tid)
        if not proj or not tl:
            raise click.ClickException("Project or timeline not found.")
        try:
            exp = render_documentary_export(db, project=proj, timeline=tl, preset_key=preset, title=title, commercial_export=True)
        except PermissionError as exc:
            raise click.ClickException(str(exc))
        payload = model_to_dict(exp)
    _emit(ctx, payload, lambda d: ctx.obj["skin"].success(f"Rendered {d['video_path']} ({d['duration_seconds']}s, {d['file_size_bytes']} bytes)"))


@cli.command("models")
@click.pass_context
def models_cmd(ctx: click.Context) -> None:
    """List local AI models, licenses, and honest availability/BLOCKED states."""
    with open_backend_session() as db:
        from engines.models.manager import list_models_with_licenses
        items = list_models_with_licenses(db)

    def _human(d: dict[str, Any]) -> None:
        ctx.obj["skin"].table(
            ["Model Key", "Category", "License", "Status"],
            [[m["model_key"], m["category"], m["license"]["weights_license"], m["status"]] for m in d["models"]],
        )

    _emit(ctx, {"models": items, "count": len(items)}, _human)


# ---------------------------------------------------------------------------
# Default Interactive Branded REPL (CLI-Anything Phase 3 Step 7)
# ---------------------------------------------------------------------------
@cli.command("repl")
@click.pass_context
def repl(ctx: click.Context) -> None:
    """Start the interactive Documentary Studio AI CLI-Anything REPL."""
    skin: ReplSkin = ctx.obj["skin"]
    session: CliSession = ctx.obj["session"]
    skin.print_banner()
    commands_help = {
        "system health": "Inspect host CPU/RAM/GPU/FFmpeg/Ollama diagnostics",
        "project create --name <n>": "Create and select a documentary project",
        "project list": "List all saved projects",
        "discover search --query <q>": "Search live public-domain archives",
        "media import <path>": "Import video/audio with FFprobe + SHA-256",
        "rights set <asset_id> --classification <c>": "Set 11-tier rights clearance",
        "scenes detect <asset_id>": "Detect & semantically index scenes",
        "transcribe <asset_id>": "Run Faster Whisper transcription",
        "script generate --approve": "Generate & approve evidence-grounded script",
        "narration synthesize --script-id <id>": "Generate local TTS narration WAVs",
        "timeline assemble --script-id <id>": "Auto-assemble editable 11-track timeline",
        "render export --preset youtube_720p_fast": "Render FFprobe-validated MP4 + QC + credits",
        "models": "Inspect AI model licenses & BLOCKED status",
        "exit / quit": "Leave interactive REPL",
    }
    while True:
        try:
            line = input(skin.prompt_text(session.project_name)).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            skin.print_goodbye()
            break
        if not line:
            continue
        if line in ("exit", "quit", "q"):
            skin.print_goodbye()
            break
        if line in ("help", "?"):
            skin.help(commands_help)
            continue
        try:
            argv = shlex.split(line)
            cli.main(args=argv, prog_name="cli-anything-documentary-studio", standalone_mode=False)
        except SystemExit:
            pass
        except Exception as exc:
            skin.error(str(exc))


def main() -> None:
    cli(prog_name="cli-anything-documentary-studio")


if __name__ == "__main__":
    main()
