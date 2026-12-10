# SES Platform Adapters

SES uses one portable Agent Skill core (`ses/SKILL.md` in this source repository; the release root is `ses/`). Host-specific adapter documents record native discovery paths, invocation and limitations.

Documented host paths and prior v0.6.0 observations. A documented path is not the same as a live SES discovery/invocation test; v0.6.1 host retests remain pending:

- Antigravity App/CLI — native Agent Skills discovery and `/ses` entry.
- Claude Code — native Skills discovery and `/ses` entry.
- Codex — native Agent Skills discovery and `$ses` / picker entry.
- Cursor — native Agent Skills discovery and `/` Skill picker.
- GitHub Copilot — documented Agent Skills discovery/selection; do not assume a custom slash alias.
- DeepSeek — use through the DeepSeek model-provider integration in Codex; standalone DeepSeek Chat Skill loading is not claimed.
- Windsurf — official documentation index lists a Skills guide and a shared `.agents/skills/` cross-agent path is documented; SES-specific Cascade runtime behavior has not been smoke-tested.

The installer copies the same package and does not configure models, API keys, providers, plugins, or permissions.
