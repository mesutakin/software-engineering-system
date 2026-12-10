# Design Plans and Implementation Status

This directory contains both historical design proposals and migration plans. The status table below distinguishes implemented runtime behavior from guidance and design-only work; the presence of a proposal does **not** mean that its remaining automation is implemented or enabled.

| Plan | Current state | What is implemented now | What remains |
|---|---|---|---|
| `evaluation-result-integrity-v2-design.md` | Core v2 result contract implemented | v1/v2 validation, explicit full/subset plans, score-free `not_run`, coverage-aware paired comparison, migration utility | Calibrated real-model benchmark runs, statistical analysis, broader host/OS evidence |
| `evidence-provenance-and-verifier-design.md` | P0/P1 local verifier implemented | Typed evidence schema, structural checks, safe local path/hash verification, no network/command execution, legacy evidence stays unverified | P2 Git-commit blob binding; P3 independent reproduction or signed attestation |
| `architecture-fitness-and-evolution.md` | Design only | Guidance and pilot proposal | Fitness/invariant runner, waiver expiry enforcement, ADR lifecycle automation, contract-diff checks |
| `test-coverage-and-safe-script-modularization.md` | Design only | Existing regression tests and current test suite | Coverage measurement, gap-based test additions, modularization only where boundaries and tests justify it |

Additional references in `references/` describe quality gates, stack profiles, web visual QA, native mobile verification, observability/performance and evaluation methodology. They are guidance and workflow specifications, not bundled third-party scanners, browser automation engines, native device farms, or automatic model API runners.

## Status vocabulary

- **Implemented:** code/schema/test exists in this package and is covered by local verification.
- **Guidance:** documentation defines a recommended workflow; automation may not exist.
- **Design only:** proposal is recorded but no runtime feature is claimed.
- **Not verified:** requires a real host, GUI, OS, device, model, or external CI environment that was not available during package preparation.

Keep this table synchronized whenever implementation status changes. Never promote a plan to Implemented based on the document alone.
