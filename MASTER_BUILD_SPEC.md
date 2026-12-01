# MASTER BUILD SPECIFICATION — Documentary Studio AI (`DSAI-NEON-V1`)

- **Specification ID**: `DSAI-NEON-V1`
- **Version**: `1.0.0`
- **Release Target**: `verified_v1`
- **Implementation Owner**: Principal Architect / Single Primary Agent
- **Independent Reviewer**: Claude Opus (audit handoff in `HANDOFF/`)
- **Platform Target**: Windows 11 desktop (Tauri 2) + equivalent local browser preview
- **Build & Verification Host**: Ubuntu 24.04.5 LTS x86_64 (2 vCPUs, 7.8 GiB RAM, CPU-only)
- **Economic Constraints**: `$0` mandatory subscriptions, `$0` mandatory paid APIs, `$0` mandatory cloud infrastructure, no mandatory Docker.

## Non-Negotiable Engineering Policies
1. Real functionality only — zero production mock data, zero simulated processing, zero fabricated test results.
2. Nondestructive media editing — original source files are immutable and never automatically deleted.
3. Strict 11-tier Rights & Provenance Registry (`M03`) blocking commercial exports of unapproved/restricted/unknown assets.
4. Persistent SQLite WAL job scheduler (`M20`) with safe cancellation and durable checkpoint crash recovery.
5. Evidence-based completion tracking (`docs/FEATURE_MATRIX.json`) with honest `BLOCKED` reporting for OS/GPU/model-constrained capabilities.
6. Localhost-only API (`127.0.0.1:8742`) with per-session Bearer auth, strict workspace path boundary validation, safe argument-array subprocess execution, and prompt-injection defenses.
