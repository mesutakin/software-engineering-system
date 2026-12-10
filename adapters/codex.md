# OpenAI Codex Adapter

## Discovery locations

- Project: `.agents/skills/ses/SKILL.md`.
- User/global: `~/.agents/skills/ses/SKILL.md`, or `$CODEX_HOME/skills/ses/SKILL.md` when `CODEX_HOME` is configured.

## Invocation

Use `$ses` for the main Skill and `$ses-help` for the companion help Skill, or choose either in the Skill selector. Task routes follow the selected Skill name, for example `$ses security audit`.

## Boundaries

`AGENTS.md` provides project instructions; it is not a substitute for a Skill. The SES package does not assume a local subagent API, enabled MCP server or automatic tool permission.

Official docs: https://learn.chatgpt.com/docs/build-skills
