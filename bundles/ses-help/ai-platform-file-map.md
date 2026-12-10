# SES Help — Minimum Files Map

The main Skill is installed beside this companion as `../ses/SKILL.md`. Use the paths below to request only the minimum context for a task; do not attach the complete package by default.

## Minimum files

| Task | Minimum files from the adjacent `ses` package |
|---|---|
| Architecture | `../ses/SKILL.md`, `../ses/references/architecture-and-design.md`, `../ses/references/engineering-workflow.md`, relevant project contracts |
| Security | `../ses/SKILL.md`, `../ses/references/security-and-threat-modeling.md`, `../ses/references/security-audit-workflow.md`, relevant source/tests and evidence schema |
| Backend | `../ses/SKILL.md`, `../ses/references/engineering-workflow.md`, `../ses/references/code-quality-and-review.md`, matching stack profile and changed source/tests |
| Frontend/UI | `../ses/SKILL.md`, `../ses/references/frontend-ui-ux-and-mobile-standards.md`, `../ses/references/design-quality-and-visual-qa.md`, `../ses/templates/DESIGN.md`, affected components |
| Native mobile | `../ses/SKILL.md`, `../ses/references/native-mobile-verification.md`, `../ses/profiles/stacks/native-mobile.md`, affected native source/configuration |
| Evaluation | `../ses/evaluations/README.md`, `../ses/evaluations/scenarios/scenarios.json`, matching result/schema and exact output |
| Evidence verification | `../ses/scripts/verify_evidence.py`, `../ses/schemas/evidence.schema.json`, report JSON and the trusted local worktree root |
| Platform/routing | `../ses/commands/command-catalog.json`, `../ses/references/platform-adapters.md`, one relevant adapter, `../ses/scripts/capability_router.py` |
| Release | `../ses/INSTALLATION.md`, `../ses/scripts/validate_skill.py`, `../ses/scripts/build_release.py`, manifest, workflows and actual test output |

## Task-based AI guidance

- Gemini/Antigravity: implementation files only for the assigned task, plus the corresponding tests and schema.
- Claude Code: exact diff, affected code, tests, relevant security references and real command output for a read-only review.
- ChatGPT: specialist reports, acceptance criteria, diff summary, actual test output and disputed source files only.

This is a flexible file-selection guide, not a fixed division of labor. One AI may perform different roles in separate sessions. Give the minimum files needed for the current task; ask for one additional file when a specific claim cannot be verified.

## Platform caveat

The host discovers this help Skill and its adjacent `ses` package through its own documented mechanism. The presence of these files does not prove GUI discovery, slash command support or workflow execution in every host. See `../ses/references/platform-adapters.md`.
