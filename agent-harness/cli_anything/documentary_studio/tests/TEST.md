# TEST.md — cli-anything-documentary-studio Test Plan & Results

## 1. Test Inventory Plan
- `test_core.py`: 4 unit tests (locked JSON session persistence, active project/timeline state, `ReplSkin` canonical `SKILL.md` resolution, repo root discovery).
- `test_full_e2e.py`: 4 real subprocess E2E tests via `_resolve_cli("cli-anything-documentary-studio")` with `CLI_ANYTHING_FORCE_INSTALLED=1` executed outside the repo root (`cwd=tmp_path`).

## 2. Realistic E2E Workflow Verified
- **Workflow**: Full Agent-Native Documentary Production via CLI Subprocesses
- **Operations Chained**:
  1. `cli-anything-documentary-studio --help`
  2. `cli-anything-documentary-studio --json system health`
  3. `cli-anything-documentary-studio --json models` (verifying honest `BLOCKED` entries)
  4. `project create` → `media import` (public domain) → `scenes detect` → `research add-source` → `research add-claim` → `script generate --approve` → `narration synthesize` → `timeline assemble` → `render export`
  5. Independent `ffprobe` validation of the rendered `.mp4` (codec `h264`/`aac`, `1280x720`, duration `> 0`, non-empty file size) + verification of `Provenance_Manifest.json` and `Quality_Control_Report.json`.
  6. Rights compliance negative test: attempting `render export` with a `RESTRICTED` clip exits non-zero with explicit `RIGHTS` block message.

## 3. Verified Execution Results (Phase 6)
- **Command**: `CLI_ANYTHING_FORCE_INSTALLED=1 pytest agent-harness/cli_anything/documentary_studio/tests/ -v -s`
- **Installed Binary Verified**: `/opt/pyenv/shims/cli-anything-documentary-studio`
- **Result**: **7 passed, 0 failed** in `70.40s`
- **Verified Artifact**: `CLI_Agent_Doc.mp4` (`9,780,415` bytes, FFprobe confirmed `h264` `1280x720` + `aac`, alongside `Provenance_Manifest.json` and `Quality_Control_Report.json`)
- **Regression Bug Caught & Fixed**: Discovered and fixed missing `db.flush()` before `recompute_timeline_duration()` in `engines/editing/timeline_engine.py` (`auto_assemble_timeline()`).
