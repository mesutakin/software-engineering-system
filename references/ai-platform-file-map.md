# AI Platform File Map

Use this map to keep prompt context small. Give an agent the listed files plus the exact task, changed diff, and real test output. Do not upload the entire Skill package unless the task is a full-package audit.

## General rule

- The host loads `SKILL.md` as the entry point.
- Load only references linked to the task route in [`../commands/command-catalog.json`](../commands/command-catalog.json).
- For review of a change, prefer the changed `git diff`, directly affected source files, corresponding tests, and test output over the full repository.
- Scripts are referenceable tools, not proof that the host can execute them.

## Task-specific minimums

| Task | Minimum files |
|---|---|
| Architecture | `SKILL.md`, `references/architecture-and-design.md`, `references/engineering-workflow.md`, relevant project architecture/config files |
| Security | `SKILL.md`, `references/security-and-threat-modeling.md`, `references/security-audit-workflow.md`, `references/optional-capability-safety.md`, relevant changed source and tests |
| Backend | `SKILL.md`, `references/engineering-workflow.md`, `references/code-quality-and-review.md`, matching `profiles/stacks/<profile>.md`, changed source/tests |
| Frontend/UI | `SKILL.md`, `references/frontend-ui-ux-and-mobile-standards.md`, `references/design-quality-and-visual-qa.md`, `templates/DESIGN.md`, relevant UI/source/tests |
| Mobile | `SKILL.md`, `references/frontend-ui-ux-and-mobile-standards.md`, `references/design-quality-and-visual-qa.md`, `profiles/stacks/native-mobile.md`, platform-specific changed files |
| Testing | `SKILL.md`, `references/testing-and-verification.md`, relevant test/config files, actual command output |
| Release | `SKILL.md`, `INSTALLATION.md`, `scripts/validate_skill.py`, `scripts/build_release.py`, `scripts/update_manifest.py`, release workflow and manifest |
| Project memory | `SKILL.md`, `references/project-engine.md`, `references/project-memory-system.md`, relevant project instructions and generated memory files |
| Command/platform support | `commands/command-catalog.json`, `references/platform-adapters.md`, the single relevant `adapters/<host>.md`, `references/cross-platform-compatibility.md` |

## Tool-specific notes

The file map is tool-neutral. Give Gemini/Antigravity implementation files only when asking it to change code. Give Claude Code the diff, affected code, relevant tests and security references for a read-only review. Give ChatGPT the reports, diff, acceptance criteria and exact test output when asking it to synthesize or adjudicate results. This is a recommended workflow, not a fixed agent hierarchy.

## Platform limits

The open Agent Skills package format is portable, but native discovery, slash syntax and tool permissions are host-specific. See [`platform-adapters.md`](platform-adapters.md); do not infer native support from the presence of a local `SKILL.md`.

## Current AI workflow: minimum attachments

These are task-based examples, not mandatory permanent roles. The same AI can perform different tasks in different sessions; choose the matching file set each time.

### Gemini / Antigravity — implementation request

- Always: `SKILL.md` and the single relevant route's references from `commands/command-catalog.json`.
- For code changes: affected source files, matching tests, relevant schema/configuration, and only the platform adapter if host behavior is part of the task.
- For release work: add `scripts/validate_skill.py`, `scripts/build_release.py`, `scripts/update_manifest.py`, the relevant workflows, `PACKAGE_MANIFEST.json`, and `INSTALLATION.md`.
- Do not attach the ZIP when Gemini can read the open workspace.

### Claude Code — independent review request

- Always: exact changed diff/patch, Gemini's factual implementation report, and actual test output.
- Security review: affected source files, related tests, and only the relevant security references / schemas.
- Platform review: the changed adapter, `commands/command-catalog.json`, `references/platform-adapters.md`, and official-doc URLs/date.
- Ask for analysis/report only when a read-only review is desired; do not attach unrelated reference libraries.

### ChatGPT — synthesis / decision request

- Always: specialist `.md` reports, current acceptance criteria, changed diff summary, exact test output and unresolved questions.
- Attach source files only for disputed findings or when the review depends on line-level implementation details.
- For cross-AI report synthesis, do not resend the entire Skill; provide each report once and identify the release/base revision it reviewed.

The objective is to keep context bounded without hiding necessary evidence. When the minimum file set is insufficient, ask for the one additional file that directly resolves the open question.


| Evidence verification | `scripts/verify_evidence.py`, `schemas/evidence.schema.json`, the specific report JSON, trusted worktree root and relevant source/artifact files |
| AI behavior benchmark | `evaluations/README.md`, `evaluations/benchmark-methodology.md`, scenario fixture paths, run JSONs and exact host/model metadata |
