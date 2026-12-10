# SES Command Catalog

The machine-readable source of truth is [`command-catalog.json`](command-catalog.json).

## Entry points

- **`ses`** — the main engineering Skill. Select it in the host's native Skill picker or use the host-specific invocation documented in `references/platform-adapters.md`.
- **`ses-help`** — the companion help Skill. It lists all task routes, explains host-specific invocation, and tells the agent which references/scripts are relevant.
- **Terminal:** `python -I scripts/ses_cli.py help` prints the same catalogue without loading the full Skill into an AI context. Use `help <topic>` for a focused view.

## Task routes

Invoke a task route through the main Skill, for example `/ses review` in hosts with slash Skill invocation, `$ses security audit` in Codex, or by selecting `ses` and entering `ui review`. Task routes are **not separate native slash commands**.

| Group | Task route | Purpose |
|---|---|---|
| Project | `project init` | Initialize project context and optional memory scaffold. |
| Project | `project status` | Inspect current project context. |
| Project | `project refresh` | Refresh verified project memory. |
| Design | `architecture` | Architecture and design analysis. |
| Quality | `review` | Code quality and maintainability review. |
| Security | `security audit` | Evidence-led security audit. |
| Verification | `test` | Test planning and verification. |
| UI/Mobile | `ui review` | UI/UX, accessibility and responsive/mobile review. |
| UI/Mobile | `visual qa` | Actual screenshot/browser/device QA when available. |
| Quality | `quality gates` | Inspect configured project quality gates. |
| Observability | `observability review` | Review logging, metrics, tracing and operational signals. |
| Security | `evidence verify` | Verify local evidence provenance without executing commands or using the network. |
| Verification | `evaluation benchmark` | Validate and compare recorded evaluation runs. |
| UI/Mobile | `mobile verify` | Review native mobile implementation and device verification evidence. |
| Release | `release check` | Package and release-readiness checks. |

See [`../references/ai-platform-file-map.md`](../references/ai-platform-file-map.md) for minimum-file guidance.
