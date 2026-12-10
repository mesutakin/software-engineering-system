# DeepSeek Coding Adapter

## Documented integration path (not independently smoke-tested)

DeepSeek's official documentation describes configuring DeepSeek as a model provider in OpenAI Codex. In that setup, the active host is Codex; use Codex's Skill locations and invocation semantics.

- Project: `.agents/skills/ses/SKILL.md`.
- User/global: `~/.agents/skills/ses/SKILL.md` or the configured Codex home `skills/` directory.
- Invocation: `$ses` / `$ses-help` or the Codex Skill selector.

## Important limitation

This adapter does **not** claim that the standalone DeepSeek Chat website or every DeepSeek product has native Agent Skills discovery. For another DeepSeek coding harness, use its own documented Agent Skills support or provide `SKILL.md` and task-specific references manually.

Official docs: https://api-docs.deepseek.com/quick_start/agent_integrations/codex/
