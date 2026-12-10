# SES v1.0.0 — release notes (draft)

**Status:** Release candidate; publication is pending GitHub Actions and final Windows/Antigravity checks.

SES (Software Engineering System) is an Agent Skills-compatible engineering workflow package. Version 1.0.0 brings together software engineering standards, task routing, security review guidance, evidence verification, evaluation workflows, project memory/scaffolding, and platform adapters.

## Highlights

- Engineering workflows for architecture, implementation, code review, testing, release readiness, UI/mobile review, and observability.
- Security guidance and read-only evidence provenance validation with explicit trust boundaries.
- A two-stage capability discovery/routing flow that keeps relevance separate from trust, permissions, and authorization.
- Project inspection and opt-in project scaffolding with project-memory support.
- Separate `ses-help` companion Skill and a validated 15-route command catalog.
- Installer safeguards for managed updates, backups, symlinks/junctions, special files, and filesystem traversal errors.
- Cross-platform validation workflows for Ubuntu, macOS, and Windows with Python 3.9, 3.11, and 3.13.

## Final stabilization fixes

- Non-blocking inspection of FIFO package manifests in the Project Engine.
- Refusal of release archive output locations that could cause an archive to include itself.
- Safer terminal help sanitization for control characters and Unicode line separators.
- Expanded Windows reserved-device-name path checks.

## Scope and limitations

- Host-specific runtime behavior must be distinguished from documented integration paths. See `references/platform-adapters.md`.
- Evidence provenance at P1 is current-worktree content verification; it is not commit identity, publisher identity, or cryptographic attestation.
- The package does not bundle an automatic LLM benchmark runner, SAST/SCA engine, browser visual-regression runner, native-device harness, or observability auto-instrumentation.

## Verification

See `reports/v1.0.0-release-gate.md` for the current gate status. This draft must not be published as a stable release until all required external gates are green.
