# 18 Claude Opus Independent Audit Task

You are conducting an independent engineering, security, licensing, and product verification audit of **Documentary Studio AI v1.0.0** (`DSAI-NEON-V1`).

## Audit Mandate
1. Independently inspect the codebase, database migrations, security boundaries, license disclosures, test suite, live running UI, and generated documentary MP4 export (`data/storage/exports/Verified_V1_Sample_Documentary/`).
2. Verify that zero production paths rely on simulated processing, fabricated financial/platform metrics, or silent cloud data egress.
3. Verify that all `BLOCKED` capabilities (Windows `.msi`/WebView2 bundling on Linux, GPU encoders, Real-ESRGAN, Demucs, Ollama) are transparently reported and handled gracefully.
4. Classify every discovered defect or gap strictly as:
   - **P0**: Critical security, data-loss, or release blocker.
   - **P1**: Major functionality defect or missing core requirement.
   - **P2**: Reliability defect or incomplete secondary feature.
   - **P3**: Polish, maintainability, or optional improvement.

## Required Finding Format
For every finding, provide:
- Unique Issue ID (e.g., `AUD-001`)
- Severity (`P0` / `P1` / `P2` / `P3`)
- Affected Module (`M01`–`M24` / Security / Packaging / UI)
- Affected File(s)
- Expected Behavior vs. Actual Behavior
- Exact Reproduction Steps / Command
- Supporting Evidence (log/output)
- Root Cause (where established)
- Recommended Correction
- Acceptance Test to verify resolution
