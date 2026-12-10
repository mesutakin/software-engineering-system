# Task Modes and Proportionate Engineering

## Purpose

Apply enough engineering process to control the actual risk without turning every small change into a heavyweight project. The mode is a workflow depth, not a quality level: both modes require correct work, honest reporting, and protection of user data.

## Light Mode

Use Light Mode when the task is narrow, reversible, and low-risk: a copy change, isolated styling adjustment, small documentation update, localized bug fix, or similarly bounded change.

Required steps:
1. Read the immediate instructions and inspect the affected code path.
2. Identify the expected behavior and the smallest relevant acceptance check.
3. Make a focused change; avoid unrelated cleanup.
4. Run the narrowest relevant test, build, or manual check that is available.
5. Review the diff for accidental changes and report what was not verified.

Do not automatically initialize or refresh project memory, scan every capability, write an ADR, or perform a full threat model for a trivial task. Reuse already verified project context when available.

## Full Engineering Mode

Use Full Engineering Mode for authentication/authorization, sensitive data, payment or financial flows, multi-tenant boundaries, external integrations, database/schema changes, concurrency, deployment/release, public APIs, broad refactors, production incidents, or changes with a large blast radius.

Required steps:
1. Establish project context, constraints, affected components, and trust boundaries.
2. Write acceptance criteria and identify compatibility, privacy, and failure-mode requirements.
3. Assess risks and threats proportionately; load the relevant security, architecture, and stack references.
4. Plan verification before implementation, including regression and rollback/forward-fix considerations.
5. Implement in coherent, reviewable steps.
6. Run relevant tests and deterministic quality/security checks; distinguish tool results from reasoning-based review.
7. Review the diff, update documentation/project memory when warranted, and report residual risks.

## Escalation rules

Start in Light Mode when the task is clearly low risk. Escalate to Full Engineering Mode as soon as inspection reveals sensitive data, security boundaries, schema changes, cross-component effects, production impact, or uncertainty that materially increases risk. Do not downgrade a high-risk task merely to save tokens.

## Approval gates

Mode selection never grants permission. Obtain explicit approval before destructive data changes, deployment/publication, paid services, external transmission of private data, third-party installation, broad permission changes, or production-impacting actions. A plan or dry run is not execution.

## Reference loading

Load only what the task needs:
- UI, frontend, mobile, or visual redesign: `frontend-ui-ux-and-mobile-standards.md` and, for visual quality work, `design-quality-and-visual-qa.md`.
- Guided onboarding: the guided-tour section of `frontend-ui-ux-and-mobile-standards.md`.
- Security assessment: `security-and-threat-modeling.md` and `security-audit-workflow.md`.
- Code quality/refactoring: `code-quality-and-review.md` plus the matching stack profile.
- Evaluation of this Skill: `../evaluations/README.md`.
- Stack-specific implementation: the matching file under `../profiles/stacks/`.
