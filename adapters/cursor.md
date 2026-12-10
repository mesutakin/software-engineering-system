# Cursor Adapter

## Discovery locations

- Project: `.agents/skills/ses/SKILL.md` (Cursor also supports `.cursor/skills/ses/SKILL.md`).
- User/global: `~/.agents/skills/ses/SKILL.md` (Cursor also supports `~/.cursor/skills/ses/SKILL.md`).

For shared project installations SES uses `.agents/skills/`, which Cursor documents alongside `.cursor/skills/`. Cursor also recognizes Claude and Codex Skill locations for compatibility.

## Invocation

Type `/` in Agent chat and select `ses` or `ses-help`. Automatic use may occur when the description matches the task; `disable-model-invocation` can be used in host-specific skills where explicit-only invocation is needed. SES does not set that option by default.

## Boundaries

The SES installer chooses the shared `~/.agents/skills/` user path to reduce duplicate copies across compatible hosts. Cursor also supports its own `~/.cursor/skills/` directory; where Cloud Agents or remote workers are involved, follow the current Cursor sync guidance and prefer a project-level `.agents/skills/` install when the repo should carry the Skill.

Official docs: https://cursor.com/docs/skills
